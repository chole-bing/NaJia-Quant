// 工单消费者自检（不需要真 dsh 宿主）
//
// 验的三件事，恰好是「用户说 dsh 不及时」的三个可能原因：
//   ① 积压排空：dsh 关着时提的问，启动后是否立刻处理（而不是等下一个周期）
//   ② 事件驱动：新工单落地到被取件的延迟（旧实现被 5s/10min 轮询间隔锁死）
//   ③ 心跳可见：看板能不能判断「消费者在不在」，而不是靠 pending 不降去猜
//
// 用假 ctx：agents 返回 null → 任务会以 NO_AGENTS 失败，但**取件链路是通的**。
// 这正好把「通道是否工作」和「模型是否可用」两件事分开验。
//
// 跑法：node dsh-plugin/njquant-board/_selftest_watch.js
'use strict'

const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')
// 必须在 require host.js 之前置位：host.js 一被 require 就往 dsh 启动日志写一行，
// 不打标记的话自检产生的行与真 dsh 启动产生的行无法区分。
process.env.NJQUANT_SELFTEST = '1'

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'njq-watch-'))
const askDir = path.join(tmp, 'state', 'ask')
fs.mkdirSync(askDir, { recursive: true })
process.env.NJQUANT_HOME = tmp

let pass = 0
let fail = 0
function ok(name, extra) { pass++; console.log('[PASS] ' + name + (extra ? ' — ' + extra : '')) }
function bad(name, extra) { fail++; console.log('[FAIL] ' + name + (extra ? ' — ' + extra : '')) }

const host = require('./lib/host.js')
const st = host._selftest

// 假上下文：webServer 不需要（我们直接调 startTicketWorker），agents 刻意给 null
const ctx = { get: (k) => (k === 'webServer' ? { register() {} } : null) }

function writeTicket(id, extra) {
  const t = Object.assign({
    id, question: '自检问题', skill: 'ask', mode: 'fast',
    profile: { depth: 1, timeoutMs: 60000, maxTurns: 6, emphasis: '档位=快判' },
    context: {}, status: 'pending',
    created_at: new Date().toISOString(),
  }, extra || {})
  fs.writeFileSync(path.join(askDir, id + '.json'), JSON.stringify(t, null, 1), 'utf8')
  return Date.now()
}

function waitFor(pred, timeoutMs) {
  return new Promise((resolve) => {
    const t0 = Date.now()
    const tick = () => {
      if (pred()) return resolve(Date.now() - t0)
      if (Date.now() - t0 > timeoutMs) return resolve(-1)
      setTimeout(tick, 20)
    }
    tick()
  })
}

async function main() {
  // ① 积压：启动前就存在的工单
  writeTicket('20260101-000001-aaaa')
  // 「_」开头的是通道元数据，必须被跳过（否则会被当工单处理）
  fs.writeFileSync(path.join(askDir, '_meta.json'), '{"note":"should be ignored"}', 'utf8')

  const t0 = Date.now()
  st.startTicketWorker(ctx)

  const backlog = await waitFor(
    () => fs.existsSync(path.join(askDir, '20260101-000001-aaaa.answer.json')), 4000)
  if (backlog >= 0) ok('启动即排空积压工单', (Date.now() - t0) + 'ms')
  else bad('启动即排空积压工单', '4s 内没有答案文件')

  if (fs.existsSync(path.join(askDir, '_meta.answer.json'))) bad('跳过 _ 前缀元数据文件', '被当成工单处理了')
  else ok('跳过 _ 前缀元数据文件')

  // ② 事件驱动延迟：新工单落地 → 被取件
  const t1 = writeTicket('20260101-000002-bbbb')
  const latency = await waitFor(
    () => fs.existsSync(path.join(askDir, '20260101-000002-bbbb.answer.json')), 4000)
  if (latency >= 0 && latency < 1500) ok('fs.watch 事件驱动延迟', latency + 'ms（阈值 1500ms）')
  else if (latency >= 0) bad('fs.watch 事件驱动延迟', latency + 'ms 超过 1500ms（退化成轮询了？）')
  else bad('fs.watch 事件驱动延迟', '4s 内没有答案文件')

  // 答案里应带 mode/depth，证明档位确实传到了 agent 层
  try {
    const ans = JSON.parse(fs.readFileSync(
      path.join(askDir, '20260101-000002-bbbb.answer.json'), 'utf8'))
    if (ans.mode === 'fast') ok('答案回写携带档位', 'mode=' + ans.mode + ' code=' + ans.code)
    else bad('答案回写携带档位', 'mode=' + JSON.stringify(ans.mode))
    // 假 ctx 下必然失败，但必须是 NO_AGENTS 而不是别的（证明是「模型不可用」而非「通道坏了」）
    if (ans.status === 'failed' && ans.code === 'NO_AGENTS') {
      ok('失败原因可区分', 'NO_AGENTS（通道通，模型不可用）')
    } else {
      bad('失败原因可区分', 'status=' + ans.status + ' code=' + ans.code)
    }
  } catch (e) {
    bad('答案回写可解析', e.message)
  }

  // ③ 并发上限 + 完成续捞：一次灌 5 张
  //    假 ctx 下每张都立刻以 NO_AGENTS 失败，所以「续捞」是否生效看得最清楚：
  //    若没有续捞，超出的 2 张要等 60s 兜底扫描；有续捞则在毫秒级被捞走。
  const burst = []
  for (let i = 0; i < 5; i++) burst.push('20260101-00001' + i + '-cccc')
  burst.forEach((id) => writeTicket(id))
  const burstMs = await waitFor(
    () => burst.every((id) => fs.existsSync(path.join(askDir, id + '.answer.json'))), 5000)
  if (burstMs >= 0) ok('并发灌单全部被处理（完成即续捞）', '5 张 / ' + burstMs + 'ms')
  else {
    const left = burst.filter((id) => !fs.existsSync(path.join(askDir, id + '.answer.json')))
    bad('并发灌单全部被处理（完成即续捞）', '仍有 ' + left.length + ' 张未处理')
  }

  // ④ 心跳
  const hb = st.HB_PATH
  const beatAge = await waitFor(() => fs.existsSync(hb), 2000)
  if (beatAge >= 0) {
    try {
      const d = JSON.parse(fs.readFileSync(hb, 'utf8'))
      ok('心跳文件存在', 'mode=' + d.mode + ' handled=' + d.handled + ' inflight=' + d.inflight)
      if (d.mode === 'watch') ok('心跳标记事件驱动模式')
      else bad('心跳标记事件驱动模式', 'mode=' + d.mode)
      // handled = 成功 + 失败：假 ctx 下两个工单都会以 NO_AGENTS 失败，
      // 但「被处理过」这件事必须被计数，否则看板看不出消费者到底在不在干活
      if (d.handled >= 7) ok('心跳计数已累计', 'handled=' + d.handled + '（2 张首轮 + 5 张并发）')
      else bad('心跳计数已累计', 'handled=' + d.handled + '（应 >= 7）')
      // 心跳必须在工单目录之外，否则会自己触发 watch 形成自激
      if (path.dirname(hb) !== askDir) ok('心跳落在工单目录外（防自激）')
      else bad('心跳落在工单目录外（防自激）', hb)
    } catch (e) {
      bad('心跳可解析', e.message)
    }
  } else {
    bad('心跳文件存在', '2s 内没有 ' + hb)
  }

  console.log('\n合计 PASS ' + pass + ' / FAIL ' + fail)
  try { fs.rmSync(tmp, { recursive: true, force: true }) } catch (e) {}
  process.exit(fail ? 1 : 0)
}

main().catch((e) => { console.error(e); process.exit(1) })
