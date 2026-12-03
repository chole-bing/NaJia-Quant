// 纳佳量化工作台 · dsh 面板桥（宿主半边，CommonJS）
//
// 作用只有两件：
//   1. dsh 启动时探测看板服务（127.0.0.1:8877）是否在跑，不在则按需拉起
//      —— 用户明确要求「不做开机自启」，所以这里用「随 dsh 懒启动」代替系统启动项
//   2. 暴露 /api/njquant/status 与 /api/njquant/start，供浏览器面板读状态 / 手动重启
//
// 与 @local/dsh-webui-quant-workbench 的区别：那个指向 8787（QuantDeck，另一个项目），
// 本插件指向 8877（纳佳量化工作台），且只做最小动作，不碰任何数据。
'use strict'

const { spawn } = require('node:child_process')
const { existsSync } = require('node:fs')
const { join } = require('node:path')
const net = require('node:net')
// 身份探活要发一次 HTTP。用 node:http 而**不是**全局 fetch：
// fetch 走 undici，中断 in-flight 响应会触发 assert(!this.paused) 打掉 dsh 宿主进程。
const http = require('node:http')

const name = 'njquant-board'
// 为什么把 agents / agentDefaultModel 加进 inject：
//   B 路径要在插件内部直连 dsh 的 agent 服务（/api/njquant/ask），
//   而 cordis 的 inject 是「这些服务就绪才 apply」的门闩。
//
// ⚠ 回退办法（记在这里，出问题时照做即可）：
//   若 dsh 升级后不再提供 agents / agentDefaultModel，apply 将不被调用，
//   表现为「右下角的纳佳看板按钮消失」。此时把本行改回 ['webServer']，
//   并注释掉 apply 里 /api/njquant/ask 那一段，插件立刻恢复原状。
const inject = ['webServer', 'agents', 'agentDefaultModel']

// agents.js 单独 try：它加载失败不该把整个插件（含看板按钮与 status 路由）拖死
let runAgent = null
try {
  runAgent = require('./agents.js').runOnce
} catch (e) {
  console.error('[njquant-board] agents.js 加载失败，/api/njquant/ask 将返回 503: ' + (e && e.message))
}

/** 读 JSON 请求体（带上限，避免被灌爆内存）。 */
function readJson(req, limit) {
  return new Promise((resolve, reject) => {
    let buf = ''
    req.on('data', (chunk) => {
      buf += chunk
      if (buf.length > (limit || 128 * 1024)) {
        reject(new Error('请求体过大'))
        req.destroy()
      }
    })
    req.on('end', () => {
      try { resolve(JSON.parse(buf || '{}')) } catch (e) { reject(e) }
    })
    req.on('error', reject)
  })
}

// ── 取证探针（临时）─────────────────────────────────────────────────────────
// 本插件在 dsh 里反复"不出现"，而 patch 组合层已确认能读到它，剩下只有两种可能：
//   (A) 模块压根没被 import       (B) import 了但 apply 没跑 / webServer 取不到
// 二者在外部完全无差别，故在关键节点落盘。dsh 是 GUI 进程，stderr 看不到，
// 只能写文件。定位完成后本段可整块删除。
const BOOT_LOG = 'C:/Users/14997/.dsh/njquant-boot.log'
// 测试进程会给每一行打上 [自检进程] 前缀。
// 为什么必须区分：这个日志由**任何 require 到本模块的进程**写入，不只是 dsh 宿主。
// 我 2026-11-25 14:15~14:17 跑探活自检时留下了几行「模块已被 import」，
// 时间和真 dsh 启动完全无法区分 —— 而「mtime 新 = 已生效」这个误判
// 刚刚才让我们白跑了 6 天旧插件。日志必须自带"谁写的"。
// 真正的判据只有两条，且只能由 apply() 产生：
//   「路由 register 完成（status / start / ask / skills）」（四条）
//   「工单消费者已启动（事件驱动 fs.watch…）」
const IS_SELFTEST = process.env.NJQUANT_SELFTEST === '1'

// 让代码自己报"我是谁、我在哪"，因为日志此前答不了这个问题。
// 2026-11-25 14:40 那次 dsh 启动写下「两条路由已 register 完成」——那是 11-18 版本的措辞，
// 而两处正本当时早已是四条路由的新版。进一步查发现：我自己造的备份目录
// （.dsh/_bak_njquant_*/local-plugins/njquant-board、local-plugins/njquant-board._bak_*）
// 里躺着的正是 11-18 旧代码，dsh 扫描插件时命中了它们。
// 备份已全部移出 .dsh（见 _bak/dsh-plugin-备份-20261125/）。
// 从今往后，每行日志带文件字节数，首行带完整路径与构建标记 —— 一眼能看出跑的是哪一版。
const SELF_PATH = String(__filename).replace(/\\/g, '/')
const SELF_SIZE = (() => {
  try { return require('node:fs').statSync(__filename).size } catch (e) { return -1 }
})()
// 构建标记：改动本文件时必须手动更新这一行，否则日志里的标记会说谎。
const BUILD = 'b20261125-1440-identity-probe+ticket-worker+3state'

function trace(msg) {
  try {
    require('node:fs').appendFileSync(
      BOOT_LOG,
      new Date().toISOString() + ' [pid ' + process.pid + ']'
      + (IS_SELFTEST ? ' [自检进程]' : '') + ' [' + SELF_SIZE + 'B ' + BUILD + '] '
      + msg + '\n'
    )
  } catch (e) { /* 探针自身永不抛错 */ }
}
trace('模块已被 import  路径=' + SELF_PATH)

const QUANT_HOME = process.env.NJQUANT_HOME
  || 'E:/Deepseek Harness Project/纳佳量化工作台/quant'
const BOARD_PORT = 8877
const BOARD_URL = 'http://127.0.0.1:' + BOARD_PORT

let boardChild = null

// ── 身份探活（2026-11-25 重写）──────────────────────────────────────────────
// 旧实现只做纯 TCP 连接，能连通就返回 true。这有个致命盲点：
//   **能连通 ≠ 连的是我们。** 8877 是写死的端口，谁都能占。已实测踩到：
//     ① 一个 13:25 启动的 `python -m ui.server` 成为 dsh 重启后的孤儿进程，
//        继续占着 8877；
//     ② 任何别的项目/工具选了 8877 也一样。
//   盲点造成的后果不是"报错"而是**所有信号都正常、结果是错的**：
//     startBoard() 因为 up=true 永不触发 → iframe 加载的是别人的页面
//     → 状态灯还是绿的 → 用户在别人的界面上操作，以为在看纳佳看板。
//
// 新判据：先 TCP、再问一个只有我们会答的问题 ——
//   GET /api/meta/health → data.service 必须含「纳佳量化工作台」。
//   返回结构体而不是布尔，让调用方能区分三种状态：
//     { listening:false }                没人在听   → 该启动
//     { listening:true, ours:false }     别人占着   → 拒绝启动并报出对方身份
//     { listening:true, ours:true }      是我们     → 已就绪
//
// 为什么用 node:http 而不是 fetch：
//   undici 在 AbortSignal 中断 in-flight 响应时会触发内部断言
//   assert(!this.paused)，直接把 dsh 宿主进程打掉（所以旧版连 HTTP 都不敢发）。
//   node:http 没有这个坑，且能显式 destroy() 不留半开连接。
const HEALTH_PATH = '/api/meta/health'
const IDENTITY_MARK = '纳佳量化工作台'
const PROBE_TIMEOUT_MS = 1200
const TCP_TIMEOUT_MS = 800

function probeBoard(port) {
  const PORT = port || BOARD_PORT
  return new Promise((resolve) => {
    let settled = false
    let phase = 'tcp'
    const done = (val) => { if (!settled) { settled = true; resolve(val) } }
    const closed = () => done({ listening: false, ours: false, service: '', reason: 'closed' })

    const sock = net.connect(PORT, '127.0.0.1')
    sock.setTimeout(TCP_TIMEOUT_MS)
    // phase 判据不能省：connect 之后我们会主动 destroy 这条 socket 去发 HTTP，
    // 若销毁过程中迟到一个 error/timeout，会把已经开始的 HTTP 探活误判成"没人在听"。
    sock.once('connect', () => {
      phase = 'http'
      try { sock.destroy() } catch (e) { /* ignore */ }
      askIdentity()
    })
    sock.once('timeout', () => { if (phase === 'tcp') closed() })
    sock.once('error', () => { if (phase === 'tcp') closed() })

    function askIdentity() {
      let req
      try {
        req = http.request({
          host: '127.0.0.1', port: PORT, path: HEALTH_PATH, method: 'GET',
          timeout: PROBE_TIMEOUT_MS,
          headers: { Accept: 'application/json', Connection: 'close' },
        }, (res) => {
          let buf = ''
          res.setEncoding('utf8')
          res.on('data', (c) => {
            buf += c
            if (buf.length > 64 * 1024) { try { res.destroy() } catch (e) { /* ignore */ } }
          })
          res.on('end', () => {
            let svc = ''
            try {
              const j = JSON.parse(buf)
              svc = String((j && j.data && j.data.service) || (j && j.service) || '')
            } catch (e) { /* 不是 JSON → 肯定不是我们的服务 */ }
            const ours = svc.indexOf(IDENTITY_MARK) >= 0
            done({
              listening: true, ours, service: svc,
              reason: ours ? 'ok' : (svc ? 'foreign' : 'foreign-not-selfidentifying'),
            })
          })
          res.on('error', () => done({ listening: true, ours: false, service: '', reason: 'foreign-read-error' }))
        })
      } catch (e) {
        // new 就抛（比如参数非法）也无法改变"端口有人在听"这个事实
        return done({ listening: true, ours: false, service: '', reason: 'foreign-http-error' })
      }
      req.on('timeout', () => { try { req.destroy() } catch (e) { /* ignore */ } done({ listening: true, ours: false, service: '', reason: 'foreign-timeout' }) })
      req.on('error', () => done({ listening: true, ours: false, service: '', reason: 'foreign-http-error' }))
      req.end()
    }
  })
}

/** 兼容旧调用点：只关心"我们的看板是否就绪"。 */
function isBoardUp() {
  return probeBoard().then((p) => p.ours)
}

/** 端口被非本看板程序占用时的统一话术，status / start 两处共用。 */
function foreignHint(p) {
  return '8877 被其他程序占用：' + (p && p.service ? p.service : '对方未自报身份')
    + '。看板无法在该端口启动，请先结束占用进程（' + (p && p.reason || 'unknown') + '）'
}


function startBoard() {
  if (boardChild && !boardChild.killed) return true
  const py = join(QUANT_HOME, '.venv', 'Scripts', 'python.exe')
  if (!existsSync(py)) {
    console.warn('[njquant-board] 找不到 venv python：' + py)
    return false
  }
  try {
    const child = spawn(py, ['-m', 'ui.server', '--port', String(BOARD_PORT), '--quiet'], {
      cwd: QUANT_HOME,
      stdio: ['ignore', 'ignore', 'ignore'],
      windowsHide: true,
    })
    boardChild = child
    child.on('error', (e) => console.warn('[njquant-board] 看板服务启动失败: ' + (e && e.message)))
    child.on('exit', (code) => {
      if (boardChild === child) boardChild = null
      if (code) console.warn('[njquant-board] 看板服务退出，code=' + code)
    })
    return true
  } catch (e) {
    console.warn('[njquant-board] spawn 异常: ' + (e && e.message))
    return false
  }
}

// ── 文件工单消费者（事件驱动）──────────────────────────────────────────────
// 为什么是「插件扫文件」而不是「看板跨域调本插件的 HTTP」：
//   看板跑在 8877，dsh webServer 是随机端口（每次重启都变），两者不同源。
//   磁盘是两边都能碰的公共面：
//       看板写 state/ask/<id>.json  →  本插件立刻被 fs.watch 唤醒  →  用对应 skill 处理
//       →  写 <id>.answer.json  →  看板轮询 /api/ask?id= 拿到
//
// 2026-11-19 改版：定时轮巡 → 事件驱动
//   旧做法：setInterval 每 5s 扫一次（更早的方案是 dsh automation 每 10 分钟扫一次，
//   用户明确说「不要每 10 分钟轮巡」）。轮询的毛病不是慢，是**空转**：
//   没人提问时也在扫盘，且延迟被间隔下限锁死。
//   新做法：fs.watch 监听目录，谁写文件谁负责唤醒（延迟 ≈ 一次事件分发）；
//   另留 60s 兜底扫描，只防 watch 丢事件（Windows 上极少数情况），不再是主通道。
//   同时写 state/ask/_consumer.json 心跳，让看板能回答「dsh 到底在不在处理」——
//   此前这个状态只能靠「pending 不降」猜。
const ASK_DIR = join(QUANT_HOME, 'state', 'ask')
// 心跳刻意放在**目录外**：放 ASK_DIR 里会自己触发 fs.watch 事件，
// 每次心跳又唤一次扫描，扫描再写心跳 —— 自激循环，空转烧 CPU。
const HB_PATH = join(QUANT_HOME, 'state', 'ask_consumer.json')
const TICKET_BACKSTOP_MS = 60000   // 兜底扫描间隔，只在 watch 丢事件时才有用
const DEBOUNCE_MS = 120            // 一次提问会触发多次 fs 事件，合并成一次处理
// 并发上限：每张工单是一个独立 agent 会话，同时开太多会抢模型配额、也让看板更难用。
// 超出的不丢，留在 pending 里；谁跑完谁立刻回头捞下一张（见 finally 里的 re-pump），
// 所以排队延迟是「上一张跑完」而不是「等下一次扫描」。
const MAX_CONCURRENT = 3
const inflight = new Set()
let workerStarted = false
let processed = 0
let failed = 0
let lastEventAt = null
let lastPumpAt = null

function writeAnswerAtomic(path, payload) {
  const fs = require('node:fs')
  const tmp = path + '.tmp'
  try {
    fs.writeFileSync(tmp, JSON.stringify(payload, null, 1), 'utf8')
    fs.renameSync(tmp, path)
  } catch (e) {
    console.warn('[njquant-board] 写答案失败: ' + (e && e.message))
  }
}

/** 心跳 + 运行态。看板 /api/ask 的 summary.consumer 读的就是这个文件。 */
function beat(mode) {
  const fs = require('node:fs')
  const payload = {
    pid: process.pid,
    mode: mode || 'watch',
    beat_at: new Date().toISOString(),
    started_at: startedAt,
    last_event_at: lastEventAt,
    last_pump_at: lastPumpAt,
    processed,
    failed,
    handled: processed + failed,
    inflight: inflight.size,
    dir: ASK_DIR,
  }
  try {
    const tmp = HB_PATH + '.tmp'
    fs.writeFileSync(tmp, JSON.stringify(payload, null, 1), 'utf8')
    fs.renameSync(tmp, HB_PATH)
  } catch (e) { /* 心跳写不了不该影响处理 */ }
}
const startedAt = new Date().toISOString()

async function pumpTickets(ctx) {
  const fs = require('node:fs')
  lastPumpAt = new Date().toISOString()
  let names = []
  try {
    names = fs.readdirSync(ASK_DIR).filter(
      (n) => n.endsWith('.json') && !n.endsWith('.answer.json')
        && !n.endsWith('.tmp') && !n.startsWith('_')
    )
  } catch (e) {
    beat()
    return // 目录还没建（看板从没提过问），不是错误
  }

  for (const n of names) {
    if (inflight.size >= MAX_CONCURRENT) break
    const id = n.slice(0, -5)
    if (inflight.has(id)) continue
    const ansPath = join(ASK_DIR, id + '.answer.json')
    if (existsSync(ansPath)) continue

    let ticket
    try {
      ticket = JSON.parse(fs.readFileSync(join(ASK_DIR, n), 'utf8'))
    } catch (e) {
      continue
    }
    if (!ticket || !ticket.question) continue
    // 只处理 pending；显式标了别的状态就跳过（留给人工）
    if (ticket.status && ticket.status !== 'pending') continue

    inflight.add(id)
    const skill = String(ticket.skill || 'ask')
    const mode = String(ticket.mode || '')
    trace('取到工单 ' + id + ' skill=' + skill + ' mode=' + (mode || '(默认)'))
    beat()
    ;(async () => {
      const started = Date.now()
      try {
        const out = await runAgent(ctx, skill, ticket.question, ticket.context, ticket.profile)
        writeAnswerAtomic(ansPath, {
          id: id,
          status: 'done',
          answer: out.text || '(agent 没有产出文本，可能被中断)',
          finished_at: new Date().toISOString(),
          model: out.model,
          provider: out.provider,
          skill: out.skill,
          mode: mode || null,
          depth: out.depth,
          ms: Date.now() - started,
          session_id: out.sessionId,
        })
        processed += 1
        trace('工单完成 ' + id + ' mode=' + (mode || '-') + ' depth=' + out.depth
          + ' ms=' + (Date.now() - started))
      } catch (e) {
        writeAnswerAtomic(ansPath, {
          id: id,
          status: 'failed',
          answer: '处理失败：' + ((e && e.message) || String(e)),
          finished_at: new Date().toISOString(),
          code: (e && e.code) || 'FAILED',
          mode: mode || null,
        })
        failed += 1
        trace('工单失败 ' + id + ' code=' + ((e && e.code) || 'FAILED'))
      } finally {
        inflight.delete(id)
        beat()
        // 自己回头捞下一张：不靠轮询间隔，也不占用新的扫描
        setTimeout(() => {
          pumpTickets(ctx).catch((e) => console.warn('[njquant-board] 续捞异常: ' + (e && e.message)))
        }, 60)
      }
    })()
  }
  beat()
}

/**
 * 启动消费者。
 *   ① 立刻排空积压（dsh 关着时提的问，一开机就该有答案）
 *   ② fs.watch 事件驱动（主通道）
 *   ③ 60s 兜底扫描（只防丢事件）
 *   ④ 20s 心跳（让看板能判断在线，而不是猜）
 */
function startTicketWorker(ctx) {
  if (workerStarted) return
  workerStarted = true
  const fs = require('node:fs')
  try { fs.mkdirSync(ASK_DIR, { recursive: true }) } catch (e) { /* ignore */ }

  let mode = 'watch'
  let timer = null
  const onEvent = () => {
    lastEventAt = new Date().toISOString()
    if (timer) return
    timer = setTimeout(() => {
      timer = null
      pumpTickets(ctx).catch((e) => console.warn('[njquant-board] pump 异常: ' + (e && e.message)))
    }, DEBOUNCE_MS)
  }

  try {
    const w = fs.watch(ASK_DIR, { persistent: false }, onEvent)
    w.on('error', (e) => {
      mode = 'poll'
      trace('fs.watch 出错，降级为 3s 轮巡: ' + (e && e.message))
    })
    trace('工单消费者已启动（事件驱动 fs.watch，兜底 ' + TICKET_BACKSTOP_MS + 'ms，目录 ' + ASK_DIR + '）')
  } catch (e) {
    mode = 'poll'
    trace('fs.watch 不可用，降级为 3s 轮巡: ' + (e && e.message))
  }

  // 降级模式的轮巡；watch 模式下只是兜底
  const backstop = mode === 'poll' ? 3000 : TICKET_BACKSTOP_MS
  beat(mode)
  pumpTickets(ctx).catch((e) => console.warn('[njquant-board] 首轮排空异常: ' + (e && e.message)))
  setInterval(() => {
    pumpTickets(ctx).catch((e) => console.warn('[njquant-board] 兜底扫描异常: ' + (e && e.message)))
  }, backstop)
  setInterval(() => beat(mode), 20000)
}

function apply(ctx) {
  // 懒启动：dsh 一开就把看板拉起来（用户不做系统级自启）
  // 三分支，缺一不可：
  //   没人在听       → 启动
  //   别人占着 8877  → 明确报出来，既不抢占端口，也**不把别人的服务当自己的**
  //   是我们         → 什么都不做
  // 旧版只有两分支（up → 跳过 / !up → 启动），"别人占着"被并进 up=true，
  // 于是永远不启动、界面还能用，只是用的是别人的界面。
  probeBoard().then((p) => {
    if (p.ours) return
    if (p.listening) {
      trace('⚠ 8877 被非本看板程序占用，拒绝启动 service=' + (p.service || '?') + ' reason=' + p.reason)
      console.warn('[njquant-board] ' + foreignHint(p))
      return
    }
    startBoard()
  })

  trace('apply 被调用')
  const webServer = ctx.get('webServer')
  trace('ctx.get("webServer") -> ' + (webServer === undefined ? 'undefined（服务未就绪，将 return）' : typeof webServer))
  if (webServer === undefined) {
    console.error('[njquant-board] webServer 不可用，状态路由未注册（面板仍可用）')
    return
  }

  const send = (res, obj, status) => {
    res.writeHead(status || 200, {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store',
    })
    res.end(JSON.stringify(obj))
  }

  webServer.register({
    kind: 'exact',
    path: '/api/njquant/status',
    handler: async (req, res) => {
      const p = await probeBoard()
      send(res, {
        ok: true,
        // running 的语义变了：旧版「端口上有人听」→ 现在「听的是我们的看板」。
        // 这不是吹毛求疵：旧语义下端口被占也会显示绿灯，用户会以为在看本看板。
        running: p.ours,
        listening: p.listening,
        foreign: p.listening && !p.ours,
        service: p.service,
        reason: p.reason,
        url: BOARD_URL,
        hint: p.ours ? null : (p.listening ? foreignHint(p) : '看板未启动，点「启动服务」'),
      })
    },
  })

  webServer.register({
    kind: 'exact',
    path: '/api/njquant/start',
    handler: async (req, res) => {
      const p0 = await probeBoard()
      if (p0.ours) {
        return send(res, { ok: true, running: true, started: false, reason: 'already-running', service: p0.service })
      }
      if (p0.listening) {
        // 关键：这里**不 spawn**。端口已在别人手里，spawn 只会得到一个
        // "Address already in use" 的退出码，然后把真正的病因（端口被占）盖掉。
        trace('start 被拒：8877 被占用 service=' + (p0.service || '?') + ' reason=' + p0.reason)
        return send(res, {
          ok: false, running: false, started: false, foreign: true,
          service: p0.service, reason: p0.reason, error: foreignHint(p0),
        })
      }
      const started = startBoard()
      // 给服务 1.2 秒起来再回报，避免面板立刻刷新仍看到「未启动」
      await new Promise((r) => setTimeout(r, 1200))
      const p1 = await probeBoard()
      send(res, {
        ok: p1.ours,
        running: p1.ours,
        started,
        service: p1.service,
        reason: p1.reason,
        error: p1.ours ? null
          : (started ? '已在后台拉起，但 1.2s 内还没自报身份，稍后刷新再看'
                     : '启动失败：找不到 venv python 或 spawn 异常，见 dsh 控制台'),
      })
    },
  })
  // ── /api/njquant/ask：看板 → dsh agent 直连（B 路径）────────────────────
  // 与 8877 的文件工单通道并存，两者定位不同：
  //   · 本条：实时、能带当前屏上下文、返回结构化的 JSON
  //   · 文件工单：保底，不需要 dsh 配合，dsh 关着也能先把问题存下来
  webServer.register({
    kind: 'exact',
    path: '/api/njquant/ask',
    handler: async (req, res) => {
      // 只允许本机：agent 在这个会话里能跑命令，绝不能变成对外的远程执行入口
      const ra = (req.socket && req.socket.remoteAddress) || ''
      const loopback = ra === '127.0.0.1' || ra === '::1' || ra === '::ffff:127.0.0.1'
      if (!loopback) return send(res, { ok: false, error: '仅允许本机调用' }, 403)
      if (req.method !== 'POST') return send(res, { ok: false, error: '只接受 POST' }, 405)

      if (typeof runAgent !== 'function') {
        return send(res, { ok: false, code: 'NO_AGENTS',
          error: 'agents.js 未加载，无法调用 agent 服务' }, 503)
      }

      let body
      try {
        body = await readJson(req)
      } catch (e) {
        return send(res, { ok: false, error: '请求体不是合法 JSON：' + (e && e.message) }, 400)
      }
      const question = String(body.question || '').trim()
      if (!question) return send(res, { ok: false, error: 'question 不能为空' }, 400)
      if (question.length > 4000) return send(res, { ok: false, error: 'question 过长（上限 4000 字符）' }, 400)

      const skill = String(body.skill || 'ask')
      const started = Date.now()
      try {
        // body.profile 是看板按页面给的档位（depth/timeoutMs/maxTurns/emphasis）；
        // 没有就沿用技能画像默认值 —— 直连调用也要能分档，否则只有工单通道能分。
        const out = await runAgent(ctx, skill, question, body.context, body.profile)
        trace('ask 完成 skill=' + skill + ' mode=' + (body.mode || '-')
          + ' depth=' + out.depth + ' ms=' + (Date.now() - started))
        return send(res, { ok: true, data: out })
      } catch (e) {
        const code = (e && e.code) || 'FAILED'
        const status = (code === 'NO_AGENTS' || code === 'NO_MODEL') ? 503 : 500
        trace('ask 失败 skill=' + skill + ' code=' + code + ' msg=' + (e && e.message))
        console.error('[njquant-board] ask 失败: ' + (e && e.message))
        return send(res, { ok: false, code, error: (e && e.message) || String(e) }, status)
      }
    },
  })

  // 技能清单：前端据此知道有哪些 agent、各自的定位与超时，不必硬编码
  // ?reload=1 → 重新读 skills.json（改完参数不想重启 dsh 时用这个）
  webServer.register({
    kind: 'exact',
    path: '/api/njquant/skills',
    handler: async (req, res) => {
      try {
        const mod = require('./agents.js')
        const wantReload = String((req.url || '')).includes('reload=1')
        let reloaded = false
        if (wantReload && typeof mod.reloadProfiles === 'function') {
          reloaded = mod.reloadProfiles()
          trace('skills.json 已重新加载 reloaded=' + reloaded)
        }
        const P = mod.PROFILES
        const rows = Object.keys(P).map((k) => ({
          skill: k,
          label: P[k].label,
          enabled: P[k].enabled !== false,
          model: P[k].model || '(跟随 dsh 默认)',
          timeout_ms: P[k].timeoutMs,
          depth: P[k].depth,
          max_turns: P[k].maxTurns,
          include_context: P[k].includeContext !== false,
          has_extra: Boolean(P[k].extraSystem),
          source: P[k].source,
        }))
        send(res, { ok: true, reloaded, cfg_path: mod.CFG_PATH, data: rows })
      } catch (e) {
        send(res, { ok: false, error: (e && e.message) || String(e) }, 503)
      }
    },
  })

  trace('路由 register 完成（status / start / ask / skills）')

  // 工单消费者：只有 agents.js 加载成功才启动，否则扫到了也处理不了
  if (typeof runAgent === 'function') {
    startTicketWorker(ctx)
  } else {
    trace('跳过工单消费者（agents.js 未加载）')
  }
}

module.exports = { name, inject, apply }
// 仅给自检脚本用：能单独拉起消费者 / 探活器，不必起真的 dsh 宿主。
// 生产路径永远走 apply()，这里不导出 runAgent 等内部件，避免被当成外部接口。
// probeBoard 收进自检导出，是因为「探活判据对不对」只能靠真起/真关端口来验，
// 光看代码看不出它在"端口被占"时会给什么答案。
module.exports._selftest = { startTicketWorker, pumpTickets, ASK_DIR, HB_PATH, probeBoard, BOARD_PORT }
