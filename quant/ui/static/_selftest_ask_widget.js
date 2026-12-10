// ask_widget.js 的 DOM 契约 + 多轮会话自检（不装浏览器、不装 jsdom）
//
// 为什么要有：这个文件只被 <script> 加载，语法错了 node --check 能发现，
// 但「取错元素 / 档位没回填 / 切会话历史没归位 / 离线把消息直接丢了」这类错
// 只有真跑起来才会暴露。看板是要在客户面前点的，不能靠"我觉得没问题"。
//
// 做法：手搓一个够用的迷你 DOM（只实现控件用到的那几个 API），把
// ask_widget.js 丢进 vm 里跑。每个场景一套独立沙箱 + 独立 localStorage 桩，
// 覆盖：
//   ① 本页意图回填；② 通道状态；③ 提交体仍带 intent+mode；
//   ④ 新建/切换会话与草稿/历史归位；⑤ 多轮 history；
//   ⑥ dsh 离线排队 → 上线自动投递且不重复；⑦ 清空/删除后撤销恢复；
//   ⑧ 坏 localStorage 容错；⑨ localStorage 持久化恢复；⑩ 导出 Markdown。
//
// 跑法：node ui/static/_selftest_ask_widget.js
'use strict'

const fs = require('node:fs')
const path = require('node:path')
const vm = require('node:vm')

let pass = 0
let fail = 0
const ok = (n, x) => { pass++; console.log('[PASS] ' + n + (x ? ' — ' + x : '')) }
const bad = (n, x) => { fail++; console.log('[FAIL] ' + n + (x ? ' — ' + x : '')) }

const KEY = 'njquant.ask.sessions.v1'
const INTENTS = [{ intent: 'risk', skill: 'ask', mode: 'fast', why: '风控要秒判' }]
const src = fs.readFileSync(path.join(__dirname, 'ask_widget.js'), 'utf8')

const tick = () => new Promise((r) => setTimeout(r, 0))
async function settle(n) { for (let i = 0; i < (n || 3); i++) await tick() }

// ── 迷你 DOM（每个场景独立，避免 id 串味） ─────────────────────────────────
function makeEnv(seedStorage) {
  const registry = new Map()
  const allEls = []

  function mkEl(tag) {
    const e = {
      tagName: String(tag).toUpperCase(),
      children: [],
      className: '',
      id: '',
      style: {},
      hidden: false,
      disabled: false,
      value: '',
      textContent: '',
      attrs: {},
      handlers: {},
      _html: '',
      appendChild(c) { this.children.push(c); return c },
      removeChild(c) {
        const i = this.children.indexOf(c)
        if (i >= 0) this.children.splice(i, 1)
        return c
      },
      addEventListener(t, fn) { (this.handlers[t] = this.handlers[t] || []).push(fn) },
      setAttribute(k, v) { this.attrs[k] = String(v) },
      getAttribute(k) { return k in this.attrs ? this.attrs[k] : null },
      focus() {},
      select() {},
      click() { this.fire('click') },
      fire(t, ev) { (this.handlers[t] || []).forEach((f) => f(Object.assign({ key: '' }, ev || {}))) },
    }
    Object.defineProperty(e, 'innerHTML', {
      get() { return this._html },
      set(v) {
        this._html = String(v)
        // 真 DOM 里 innerHTML 赋值会清空子节点；这里必须一致，否则重复渲染会越积越多
        this.children.length = 0
        // 从 HTML 串里"长"出带 id 的子元素（够这个控件用；不实现完整解析）
        const re = /id="([^"]+)"/g
        let m
        while ((m = re.exec(this._html))) {
          if (!registry.has(m[1])) {
            const isSel = m[1].indexOf('mode') >= 0 || m[1].indexOf('skill') >= 0
            const child = mkEl(isSel ? 'select' : (m[1] === 'nj-ask-q' ? 'textarea' : 'div'))
            child.id = m[1]
            registry.set(m[1], child)
            allEls.push(child)
          }
        }
        if (this.tagName === 'SELECT') {
          const op = /<option value="([^"]+)"/.exec(this._html)
          if (op) this.value = op[1]
        }
      },
    })
    return e
  }

  const head = mkEl('head')
  const bodyEl = mkEl('body')
  const slot = mkEl('div')

  const document = {
    readyState: 'complete',
    head,
    body: bodyEl,
    title: '风控网关',
    createElement: mkEl,
    getElementById: (id) => registry.get(id) || null,
    querySelector: (sel) => (sel.indexOf('data-ask-slot') >= 0 ? slot : null),
    addEventListener() {},
  }

  const map = new Map(Object.entries(seedStorage || {}))
  const storage = {
    getItem: (k) => (map.has(k) ? map.get(k) : null),
    setItem: (k, v) => { map.set(k, String(v)) },
    removeItem: (k) => { map.delete(k) },
    dump: () => Object.fromEntries(map),
  }

  const st = { online: true, posts: [], answers: {}, seq: 0, failPost: false, statusFail: 0 }
  function fetchStub(url, opt) {
    if (opt && opt.method === 'POST') {
      st.posts.push({ url, body: JSON.parse(opt.body) })
      if (st.failPost) return Promise.resolve({ ok: false, status: 500, json: () => Promise.resolve({}) })
      st.seq += 1
      const id = 'T-' + st.seq
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ data: { id } }) })
    }
    if (st.statusFail) {
      return Promise.resolve({ ok: false, status: st.statusFail, json: () => Promise.resolve({}) })
    }
    if (url.indexOf('id=') >= 0) {
      const id = decodeURIComponent(url.split('id=')[1])
      const ans = st.answers[id] || ''
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({
          data: { id, answer: ans, status: ans ? 'done' : 'pending', waiting_seconds: ans ? 2 : null },
        }),
      })
    }
    const consumer = st.online
      ? { alive: true, mode: 'watch', handled: 3 }
      : { alive: false, mode: 'watch', note: '心跳已过期（99s）' }
    return Promise.resolve({
      ok: true,
      json: () => Promise.resolve({
        data: { summary: { consumer }, intents: INTENTS },
      }),
    })
  }

  const win = {
    location: { pathname: '/d', search: '' },
    __njAskSlot: 'risk',
    localStorage: storage,
    document,
    fetch: fetchStub,
    setTimeout,
    setInterval,
    clearTimeout,
  }
  const sandbox = {
    window: win,
    location: win.location,
    document,
    fetch: fetchStub,
    URLSearchParams: URLSearchParams,
    setTimeout,
    setInterval,
    clearTimeout,
    Blob: typeof Blob !== 'undefined' ? Blob : undefined,
    URL: typeof URL !== 'undefined' ? URL : undefined,
    console,
  }
  sandbox.globalThis = sandbox
  win.window = win
  vm.createContext(sandbox)

  return {
    sandbox, document, registry, slot, storage, st,
    run() { vm.runInContext(src, sandbox, { filename: 'ask_widget.js' }) },
    T() { return sandbox.window.__njAskTest },
  }
}

async function main() {
  // ── 场景 A：在线、正常存储，跑完整业务流 ────────────────────────────────
  const A = makeEnv()
  try {
    A.run()
    ok('脚本可执行（无运行时异常）')
  } catch (e) {
    bad('脚本可执行（无运行时异常）', e.message)
    process.exit(1)
  }

  const root = A.slot.children[0]
  if (root && String(root.className).indexOf('nj-ask') >= 0) ok('已挂载到本页预留槽位')
  else bad('已挂载到本页预留槽位', 'slot.children=' + A.slot.children.length)

  const q = A.document.getElementById('nj-ask-q')
  const skill = A.document.getElementById('nj-ask-skill')
  const mode = A.document.getElementById('nj-ask-mode')
  const go = A.document.getElementById('nj-ask-go')
  const tip = A.document.getElementById('nj-ask-mode-tip')
  const T = A.T()

  if (q && skill && mode && go) ok('输入框/技能/档位/提交按钮都在')
  else bad('控件齐全', [q, skill, mode, go].map(Boolean).join(','))

  await settle(4) // 等 build 里那次 refresh 的微任务

  if (skill.value === 'ask' && mode.value === 'fast') {
    ok('本页意图回填技能与档位', 'skill=' + skill.value + ' mode=' + mode.value)
  } else {
    bad('本页意图回填技能与档位', 'skill=' + skill.value + ' mode=' + mode.value)
  }
  if (tip && /快判/.test(tip.innerHTML)) ok('档位提示文案已渲染', tip.innerHTML.slice(0, 40))
  else bad('档位提示文案已渲染', tip && tip.innerHTML)
  if (/dsh 在线/.test(T.text('nj-ask-ctx'))) ok('通道状态渲染为在线', T.text('nj-ask-ctx'))
  else bad('通道状态渲染为在线', T.text('nj-ask-ctx'))

  // 新建 / 切换 / 草稿归位
  const s1 = T.active().id
  T.newSession()
  const s2 = T.active().id
  if (T.store().sessions.length === 2 && T.active().title === '新会话 2') {
    ok('新建会话', 'title=' + T.active().title)
  } else {
    bad('新建会话', JSON.stringify(T.store().sessions.map((s) => s.title)))
  }

  q.value = '这是草稿'
  T.switchTo(s1)
  const emptyDraft = q.value === ''
  T.switchTo(s2)
  if (emptyDraft && q.value === '这是草稿') ok('切换会话后草稿归位', 'q=' + q.value)
  else bad('切换会话后草稿归位', 'q=' + q.value)

  // 第一轮提交
  q.value = '第一问：闸门是否太严'
  T.submit()
  await settle(3)
  const p1 = A.st.posts[A.st.posts.length - 1]
  if (p1 && p1.body.intent === 'risk' && p1.body.mode === 'fast') {
    ok('提交请求体携带 intent+mode', JSON.stringify({ intent: p1.body.intent, mode: p1.body.mode, skill: p1.body.skill }))
  } else {
    bad('提交请求体携带 intent+mode', p1 ? JSON.stringify(p1.body).slice(0, 120) : '没有发出 POST')
  }
  if (p1 && p1.body.session_id === s2 && p1.body.turn === 1) {
    ok('提交体带 session_id 与 turn', p1.body.session_id + ' / ' + p1.body.turn)
  } else {
    bad('提交体带 session_id 与 turn', p1 && JSON.stringify({ sid: p1.body.session_id, turn: p1.body.turn }))
  }
  if (T.active().title === '第一问：闸门是否太严') ok('首条问题自动生成会话标题', T.active().title)
  else bad('首条问题自动生成会话标题', T.active().title)

  const renamed = T.rename('测试会话')
  if (renamed && T.active().title === '测试会话' && T.turns().length === 1) {
    ok('重命名会话（不再被首条问题覆盖）', T.active().title)
  } else {
    bad('重命名会话（不再被首条问题覆盖）', T.active().title)
  }

  // 回填答案 → 最近完成
  A.st.answers['T-1'] = '答一：闸门不严，是数据缺 3 天'
  T.poll()
  await settle(3)
  const t1 = T.turns()[0]
  if (t1 && t1.a.indexOf('答一') === 0) ok('答案落回当前会话', t1.status)
  else bad('答案落回当前会话', t1 && t1.a)
  if (/第一问/.test(T.text('nj-ask-recent')) && /2s/.test(T.text('nj-ask-recent'))) {
    ok('最近完成显示问题与耗时', T.text('nj-ask-recent'))
  } else {
    bad('最近完成显示问题与耗时', T.text('nj-ask-recent'))
  }

  // 第二轮：必须自动带上一轮上下文
  q.value = '第二问：缺的那 3 天怎么补'
  T.submit()
  await settle(3)
  const p2 = A.st.posts[A.st.posts.length - 1]
  if (p2 && p2.body.turn === 2 && p2.body.history.length === 1 && p2.body.history[0].a.indexOf('答一') === 0) {
    ok('第二轮自动带入上一轮', 'turn=' + p2.body.turn + ' history=' + p2.body.history.length)
  } else {
    bad('第二轮自动带入上一轮', p2 && JSON.stringify({ turn: p2.body.turn, hist: p2.body.history }))
  }
  if (p2 && p2.body.context && p2.body.context.history && p2.body.context.history.length === 1) {
    ok('历史同时作为 context 传后端', 'context.history=' + p2.body.context.history.length)
  } else {
    bad('历史同时作为 context 传后端', p2 && JSON.stringify(p2.body.context).slice(0, 120))
  }
  A.st.answers['T-2'] = '答二：重跑 11-03 到 11-05'
  T.poll()
  await settle(3)

  // 离线排队
  A.st.online = false
  await T.refresh(false)
  await settle(2)
  if (/dsh 离线/.test(T.text('nj-ask-ctx'))) ok('离线状态如实渲染', T.text('nj-ask-ctx'))
  else bad('离线状态如实渲染', T.text('nj-ask-ctx'))

  const postsBeforeQueue = A.st.posts.length
  q.value = '离线时提的问题'
  T.submit()
  await settle(3)
  if (T.store().queue.length === 1 && A.st.posts.length === postsBeforeQueue) {
    ok('离线提交进入排队区且不直接发 POST', 'queue=' + T.store().queue.length)
  } else {
    bad('离线提交进入排队区', 'queue=' + T.store().queue.length + ' posts+' + (A.st.posts.length - postsBeforeQueue))
  }
  if (/dsh 离线，1 条排队中，上线后自动投递/.test(T.text('nj-ask-queue'))) {
    ok('排队区明示条数与自动投递', T.text('nj-ask-queue'))
  } else {
    bad('排队区明示条数与自动投递', T.text('nj-ask-queue'))
  }
  const queuedTurn = T.turns()[T.turns().length - 1]
  if (queuedTurn.status === 'queued' && !queuedTurn.a) ok('离线消息不丢、标记 queued')
  else bad('离线消息不丢、标记 queued', queuedTurn.status)

  // 上线 → 自动投递，且重复刷新不重复投
  A.st.online = true
  const postsBeforeFlush = A.st.posts.length
  await T.refresh(false)
  await settle(6)
  if (T.store().queue.length === 0 && A.st.posts.length === postsBeforeFlush + 1) {
    ok('上线后自动投递排队消息', 'posts+' + (A.st.posts.length - postsBeforeFlush))
  } else {
    bad('上线后自动投递排队消息', 'queue=' + T.store().queue.length + ' posts+' + (A.st.posts.length - postsBeforeFlush))
  }
  const flushed = T.turns()[T.turns().length - 1]
  if (flushed.askId === 'T-3' && flushed.status === 'pending') ok('投递后拿到工单 id', flushed.askId)
  else bad('投递后拿到工单 id', flushed.askId + '/' + flushed.status)

  await T.refresh(false)
  await settle(3)
  if (A.st.posts.length === postsBeforeFlush + 1 && T.store().queue.length === 0) {
    ok('重复刷新不重复投递', 'posts=' + A.st.posts.length)
  } else {
    bad('重复刷新不重复投递', 'posts=' + A.st.posts.length)
  }

  // 清空全部 → 撤销恢复
  const sessionsBefore = T.store().sessions.length
  T.clearAll()
  const cleared = T.store().sessions.length === 1
  T.undo()
  const restored = T.store().sessions.length === sessionsBefore &&
    T.store().sessions.some((s) => s.title === '测试会话' && s.turns.length === 3)
  if (cleared && restored) ok('清空全部后可撤销恢复', sessionsBefore + ' 个会话回来了')
  else bad('清空全部后可撤销恢复', 'cleared=' + cleared + ' n=' + T.store().sessions.length)

  // 删除所选 → 撤销恢复
  const beforeDel = T.store().sessions.length
  const activeId = T.active().id
  T.del()
  const afterDel = T.store().sessions.length
  T.undo()
  if (afterDel === beforeDel - 1 && T.store().sessions.length === beforeDel && T.active().id === activeId) {
    ok('删除所选后可撤销恢复', 'active=' + T.active().title)
  } else {
    bad('删除所选后可撤销恢复', 'before=' + beforeDel + ' after=' + afterDel + ' now=' + T.store().sessions.length)
  }

  // 导出 Markdown
  T.switchTo(T.store().sessions.filter((s) => s.title === '测试会话')[0].id)
  const md = T.markdown()
  if (/^# 测试会话/m.test(md) && /第一问/.test(md) && /答一/.test(md) && /第二问/.test(md)) {
    ok('导出 Markdown 含会话标题与问答', 'len=' + md.length)
  } else {
    bad('导出 Markdown 含会话标题与问答', md.slice(0, 80))
  }

  // ── 场景 B：坏 localStorage 不能把控件带崩 ─────────────────────────────
  const B = makeEnv({ [KEY]: '{这不是合法 JSON' })
  try {
    B.run()
    await settle(3)
    const bStore = B.T().store()
    const note = B.T().text('nj-ask-note')
    if (bStore.sessions.length === 1 && /损坏/.test(note)) {
      ok('坏 localStorage 回退空会话并给出可读提示', note.slice(0, 30))
    } else {
      bad('坏 localStorage 回退空会话并给出可读提示', 'sessions=' + bStore.sessions.length + ' note=' + note)
    }
    if (B.document.getElementById('nj-ask-go') && B.slot.children.length === 1) {
      ok('坏数据下控件仍可用')
    } else {
      bad('坏数据下控件仍可用')
    }
  } catch (e) {
    bad('坏 localStorage 回退空会话并给出可读提示', e.message)
  }

  // ── 场景 C：localStorage 持久化恢复（重开页面） ─────────────────────────
  const saved = A.storage.dump()
  const C = makeEnv(saved)
  try {
    C.run()
    await settle(3)
    const cStore = C.T().store()
    const aStore = A.T().store()
    const sameTurns = JSON.stringify(cStore.sessions.map((s) => s.turns.length)) ===
      JSON.stringify(aStore.sessions.map((s) => s.turns.length))
    if (cStore.sessions.length === aStore.sessions.length && cStore.activeId === aStore.activeId && sameTurns) {
      ok('重开页面后会话与轮次从 localStorage 恢复', 'sessions=' + cStore.sessions.length)
    } else {
      bad('重开页面后会话与轮次从 localStorage 恢复',
        JSON.stringify({ n: cStore.sessions.length, turns: cStore.sessions.map((s) => s.turns.length) }))
    }
  } catch (e) {
    bad('重开页面后会话与轮次从 localStorage 恢复', e.message)
  }

  // ── 场景 D：接口 404 时必须给人话，不能只甩 HTTP 码 ─────────────────────
  const D = makeEnv()
  D.st.statusFail = 404
  try {
    D.run()
    await settle(3)
    const txt = D.T().text('nj-ask-ctx')
    if (/通道状态读取失败/.test(txt) && /接口不存在/.test(txt) && /重启服务/.test(txt)) {
      ok('接口 404 给出可读原因（不是裸 HTTP 码）', txt)
    } else {
      bad('接口 404 给出可读原因（不是裸 HTTP 码）', txt)
    }
  } catch (e) {
    bad('接口 404 给出可读原因（不是裸 HTTP 码）', e.message)
  }

  console.log('\n合计 PASS ' + pass + ' / FAIL ' + fail)
  process.exit(fail ? 1 : 0)
}

main().catch((e) => {
  console.error('[FATAL] ' + (e && e.stack ? e.stack : e))
  process.exit(1)
})
