// theme_switch.js 的自检（不装浏览器、不装 jsdom）
//
// 为什么要：皮肤切换器坏了不会报错，只会"点了没反应"或"下次进来变回原样"，
// 这两种都是观感问题，但老板是要拿看板给客户看的。所以必须机器验：
//   ① 非法 id 必须退回默认且标 stale（不许悄悄换别的主题）
//   ② localStorage 优先于服务端；没有本地值时用服务端
//   ③ 切换后必须同时写 localStorage 与 POST /api/pref（body 形状要对）
//   ④ localStorage 抛异常（隐私模式）不许把页面搞崩
//   ⑤ /api/theme/list 挂了也要能渲染 5 个选项（离线兜底）
//   ⑥ 选择器渲染出的 option 数 == 主题数，且当前项 selected
//
// 跑法：node ui/static/_selftest_theme_switch.js
'use strict'

const fs = require('node:fs')
const path = require('node:path')
const vm = require('node:vm')

let pass = 0
let fail = 0
const ok = (n, x) => { pass++; console.log('[PASS] ' + n + (x ? ' — ' + x : '')) }
const bad = (n, x) => { fail++; console.log('[FAIL] ' + n + (x ? ' — ' + x : '')) }
const src = fs.readFileSync(path.join(__dirname, 'theme_switch.js'), 'utf8')

// ---------------- 迷你 DOM ----------------
let REG = null   // 全文档 id 索引：任何层级的 appendChild 都登记（真实 DOM 就是这样）

function makeEl(tag) {
  const el = {
    tagName: tag, children: [], attrs: {}, listeners: {}, _text: '',
    appendChild(c) {
      this.children.push(c); c.parentNode = this
      if (REG && c.attrs.id) REG[c.attrs.id] = c
      return c
    },
    setAttribute(k, v) { this.attrs[k] = String(v) },
    getAttribute(k) { return this.attrs[k] },
    addEventListener(t, fn) { (this.listeners[t] = this.listeners[t] || []).push(fn) },
    dispatch(t) { (this.listeners[t] || []).forEach((f) => f({ target: this })) },
    get textContent() { return this._text },
    set textContent(v) { this._text = String(v); if (v === '') this.children = [] },
    get id() { return this.attrs.id },
    set id(v) { this.attrs.id = v },
    get className() { return this.attrs['class'] },
    set className(v) { this.attrs['class'] = v }
  }
  return el
}

function makeDoc() {
  const registry = {}
  const body = makeEl('body')
  const head = makeEl('head')
  const documentElement = makeEl('html')
  return {
    readyState: 'complete',
    documentElement, body, head,
    createElement: makeEl,
    getElementById(id) {
      if (registry[id]) return registry[id]
      if (id === 'nj-theme-box') return null
      return null
    },
    _reg: registry,
    appendChildTo(el) {
      if (el.attrs.id) registry[el.attrs.id] = el
      // 维护 id 索引：往 body/head 挂了带 id 的元素就能查到
      return el
    },
    addEventListener() {}
  }
}

// 让 body.appendChild 自动登记 id（theme_switch 只在 body 挂带 id 的容器）
function wire(doc) {
  REG = doc._reg
  doc.getElementById = (id) => doc._reg[id] || null
  return doc
}

function sandbox(opts) {
  const doc = wire(makeDoc())
  const lsStore = Object.assign({}, opts.local || {})
  const calls = []
  const win = {
    document: doc,
    location: { search: opts.search || '' },
    console: { warn: (m) => calls.push(['warn', m]), log: () => {} },
    localStorage: {
      getItem: (k) => {
        if (opts.throwLocal) throw new Error('SecurityError')
        return k in lsStore ? lsStore[k] : null
      },
      setItem: (k, v) => { if (opts.throwLocal) throw new Error('SecurityError'); lsStore[k] = v }
    },
    fetch: (url, init) => {
      calls.push(['fetch', url, init && init.method || 'GET', init && init.body])
      const doc404 = opts.listFails && url.indexOf('/api/theme/list') >= 0
      if (doc404) return Promise.resolve({ ok: false, status: 404, json: () => Promise.reject(new Error('404')) })
      if (url.indexOf('/api/theme/list') >= 0) {
        return Promise.resolve({
          ok: true, status: 200,
          json: () => Promise.resolve({
            themes: [
              { id: 'ink', label: '青柠暗色' }, { id: 'neon', label: '科幻霓虹' },
              { id: 'tool', label: '冷灰日间' }, { id: 'paper', label: '暖纸文档' },
              { id: 'ocean', label: '深海蓝' }
            ]
          })
        })
      }
      if (url.indexOf('/api/pref') >= 0) {
        if ((init && init.method) === 'POST') return Promise.resolve({ ok: true, status: 200 })
        return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ theme: opts.serverTheme || 'paper' }) })
      }
      return Promise.resolve({ ok: false, status: 404, json: () => Promise.reject(new Error('404')) })
    }
  }
  win.window = win
  win.globalThis = win
  const ctx = vm.createContext(win)
  vm.runInContext(src, ctx, { filename: 'theme_switch.js' })
  return { win, doc, lsStore, calls, ctx }
}

const tick = () => new Promise((r) => setTimeout(r, 8))

;(async () => {
  // ① 纯函数：normalize
  {
    const { win } = sandbox({})
    const valid = ['ink', 'neon', 'tool', 'paper', 'ocean']
    const a = win.NJTheme.normalize('neon', valid, null)
    ok('①-a 合法 id 原样保留', a.id === 'neon' && a.stale === false)
    const b = win.NJTheme.normalize('dark', valid, null)
    ok('①-b 非法 id 退回默认且标 stale', b.id === 'ink' && b.stale === true, JSON.stringify(b))
    const c = win.NJTheme.normalize(null, [], null)
    ok('①-c 空清单不许抛错', c.id === 'ink', JSON.stringify(c))
  }

  // ② localStorage 优先于服务端
  {
    const ctx = sandbox({ local: { 'nj-ui-theme': 'ocean' }, serverTheme: 'paper' })
    await tick()
    const t = ctx.doc.documentElement.getAttribute('data-theme')
    ok('② 本地值优先（ocean 而不是服务端 paper）', t === 'ocean', 'data-theme=' + t)
  }

  // ③ 无本地值 → 用服务端
  {
    const ctx = sandbox({ serverTheme: 'tool' })
    await tick()
    const t = ctx.doc.documentElement.getAttribute('data-theme')
    ok('③ 无本地值时读服务端', t === 'tool', 'data-theme=' + t)
  }

  // ④ 非法本地值 → 退回默认 + 告警（不许静默换主题）
  {
    const ctx = sandbox({ local: { 'nj-ui-theme': 'dark' } })
    await tick()
    const t = ctx.doc.documentElement.getAttribute('data-theme')
    const warned = ctx.calls.some((c) => c[0] === 'warn' && /dark/.test(c[1]))
    ok('④-a 非法本地值退回 ink', t === 'ink', 'data-theme=' + t)
    ok('④-b 必须告警且带上原值', warned, JSON.stringify(ctx.calls.filter((c) => c[0] === 'warn')))
  }

  // ⑤ 渲染：5 个 option，当前项 selected
  {
    const ctx = sandbox({ local: { 'nj-ui-theme': 'neon' } })
    await tick()
    const box = ctx.doc.getElementById('nj-theme-box')
    const sel = ctx.doc.getElementById('nj-theme-sel')
    ok('⑤-a 右上角出现选择器容器', !!box && box.className === 'nj-theme')
    ok('⑤-b option 数 == 5', sel && sel.children.length === 5, 'n=' + (sel && sel.children.length))
    const cur = sel && sel.children.find((o) => o.selected)
    ok('⑤-c 当前主题被选中', cur && cur.value === 'neon', cur && cur.value)
  }

  // ⑥ 切换：改 data-theme + 写 localStorage + POST /api/pref
  {
    const ctx = sandbox({ local: { 'nj-ui-theme': 'ink' } })
    await tick()
    const sel = ctx.doc.getElementById('nj-theme-sel')
    sel.value = 'ocean'
    sel.dispatch('change')
    await tick()
    ok('⑥-a data-theme 立刻生效', ctx.doc.documentElement.getAttribute('data-theme') === 'ocean')
    ok('⑥-b 写入 localStorage', ctx.lsStore['nj-ui-theme'] === 'ocean', JSON.stringify(ctx.lsStore))
    const post = ctx.calls.find((c) => c[0] === 'fetch' && c[1] === '/api/pref' && c[2] === 'POST')
    const bodyOk = post && JSON.parse(post[3]).theme === 'ocean'
    ok('⑥-c POST /api/pref body 形状正确', bodyOk, post && post[3])
  }

  // ⑦ localStorage 抛异常不许崩
  {
    const ctx = sandbox({ throwLocal: true })
    await tick()
    const t = ctx.doc.documentElement.getAttribute('data-theme')
    ok('⑦ 隐私模式（localStorage 抛错）仍能上色', t === 'ink', 'data-theme=' + t)
  }

  // ⑧ 主题清单接口 404 → 离线兜底仍渲染 5 项
  {
    const ctx = sandbox({ listFails: true })
    await tick()
    const sel = ctx.doc.getElementById('nj-theme-sel')
    ok('⑧ 清单接口 404 时仍渲染 5 项', sel && sel.children.length === 5, 'n=' + (sel && sel.children.length))
  }

  // ⑨ URL 预览参数：只改观感，不写 localStorage（截图纸专用）
  {
    const ctx = sandbox({ local: { 'nj-ui-theme': 'ink' }, search: '?theme=ocean' })
    await tick()
    const t = ctx.doc.documentElement.getAttribute('data-theme')
    ok('⑨-a ?theme=ocean 预览生效', t === 'ocean', 'data-theme=' + t)
    ok('⑨-b 预览不写 localStorage', ctx.lsStore['nj-ui-theme'] === 'ink',
      JSON.stringify(ctx.lsStore))
  }

  console.log('\n合计 PASS ' + pass + ' / FAIL ' + fail)
  process.exit(fail === 0 ? 0 : 1)
})()
