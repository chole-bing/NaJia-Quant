// 看板皮肤切换器（HR-67）
//
// 为什么单独一个文件而不是塞进 nav_common.js：
//   nav_common.js 是「导航骨架」，主题是「外观偏好」，两者变更频率不同。
//   但入口只有一处（nav_common.js 动态加载本文件），所以任何页面都不用改。
//
// 三处存储的优先级（冲突时以本设备显式选择为准）：
//   ① localStorage['njquant.theme.v1'] —— 本浏览器立刻生效，无网络也能切
//   ② POST /api/pref {theme}           —— 服务端落盘，换宿主/清缓存后读回
//   ③ DEFAULT_THEME                    —— 前两者都没有时的出厂值
//
// 一个必须守的约束：**不许静默改主题**。localStorage 里存了个不存在的 id
// （比如上一版留下的 'dark'），要退回默认值并在控制台说一句，不许悄悄换成别的主题——
// 用户看到"皮肤自己变了"却查不到原因，比报错更难查。
//
// 自测：node ui/static/_selftest_theme_switch.js（不装浏览器）
(function (global) {
  'use strict'

  var KEY = 'nj-ui-theme'
  var ENDPOINT = '/api/theme/list'
  // 离线兜底：只用于「接口挂了也要能渲染选择器」，不是第二份真源。
  // 真源是 ui/api/pref.py 的 THEMES；这里缺一个主题的后果是离线时少一个选项，
  // 不会导致存储里出现非法 id（normalize 会拦）。
  var FALLBACK = [
    { id: 'ink', label: '青柠暗色' },
    { id: 'neon', label: '科幻霓虹' },
    { id: 'tool', label: '冷灰日间' },
    { id: 'paper', label: '暖纸文档' },
    { id: 'ocean', label: '深海蓝' }
  ]

  function ids(list) {
    return (list || []).map(function (t) { return t && t.id }).filter(Boolean)
  }

  /** 把任意输入收敛成合法 id；不合法 → 返回 fallbackId 且 stale=true（调用方要提示）。 */
  function normalize(raw, valid, fallbackId) {
    var v = valid && valid.length ? valid : ['ink']
    var fb = fallbackId && v.indexOf(fallbackId) >= 0 ? fallbackId : v[0]
    if (raw && v.indexOf(raw) >= 0) return { id: raw, stale: false }
    return { id: fb, stale: !!raw }
  }

  function readLocal() {
    try { return global.localStorage.getItem(KEY) } catch (e) { return null }
  }

  function writeLocal(id) {
    try { global.localStorage.setItem(KEY, id) } catch (e) { /* 隐私模式：写不进就只活这一次 */ }
  }

  function apply(id) {
    if (global.document && global.document.documentElement) {
      global.document.documentElement.setAttribute('data-theme', id)
    }
    return id
  }

  function loadList() {
    if (typeof global.fetch !== 'function') return Promise.resolve(FALLBACK)
    return global.fetch(ENDPOINT, { headers: { Accept: 'application/json' } })
      .then(function (r) { return r.ok ? r.json() : Promise.reject(new Error('HTTP ' + r.status)) })
      .then(function (doc) {
        var list = (doc && doc.themes) || []
        return list.length ? list : FALLBACK
      })
      .catch(function () { return FALLBACK })
  }

  function loadServerPref() {
    if (typeof global.fetch !== 'function') return Promise.resolve(null)
    return global.fetch('/api/pref', { headers: { Accept: 'application/json' } })
      .then(function (r) { return r.ok ? r.json() : null })
      .then(function (doc) { return doc && (doc.theme || doc.id) ? (doc.theme || doc.id) : null })
      .catch(function () { return null })
  }

  function saveServer(id) {
    if (typeof global.fetch !== 'function') return Promise.resolve(false)
    return global.fetch('/api/pref', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json; charset=utf-8', Accept: 'application/json' },
      body: JSON.stringify({ theme: id })
    }).then(function (r) { return r.ok }).catch(function () { return false })
  }

  function styleOnce() {
    if (!global.document || global.document.getElementById('nj-theme-css')) return
    var st = global.document.createElement('style')
    st.id = 'nj-theme-css'
    st.textContent =
      '.nj-theme{position:fixed;right:14px;top:10px;z-index:60;display:flex;align-items:center;' +
      'gap:6px;padding:4px 8px;border-radius:8px;background:var(--card);color:var(--t2);' +
      'border:1px solid var(--line);font:11.5px/1.4 var(--font);box-shadow:0 2px 10px rgba(0,0,0,.18)}' +
      '.nj-theme select{background:var(--card2);color:var(--t1);border:1px solid var(--line2);' +
      'border-radius:6px;padding:2px 4px;font:11.5px var(--font);outline:none;cursor:pointer}' +
      '.nj-theme select:focus-visible{outline:2px solid var(--acc);outline-offset:1px}' +
      '@media print{.nj-theme{display:none}}'
    global.document.head.appendChild(st)
  }

  function mount(list, current, onChange) {
    var doc = global.document
    if (!doc || !doc.body) return null
    var box = doc.getElementById('nj-theme-box')
    if (!box) {
      box = doc.createElement('div')
      box.id = 'nj-theme-box'
      box.className = 'nj-theme'
      var lab = doc.createElement('label')
      lab.setAttribute('for', 'nj-theme-sel')
      lab.textContent = '皮肤'
      var sel = doc.createElement('select')
      sel.id = 'nj-theme-sel'
      sel.setAttribute('aria-label', '看板皮肤')
      box.appendChild(lab)
      box.appendChild(sel)
      doc.body.appendChild(box)
      sel.addEventListener('change', function () { onChange(sel.value) })
    }
    var sel2 = doc.getElementById('nj-theme-sel')
    sel2.textContent = ''
    list.forEach(function (t) {
      var o = doc.createElement('option')
      o.value = t.id
      o.textContent = t.label || t.id
      if (t.id === current) o.selected = true
      sel2.appendChild(o)
    })
    return sel2
  }

  /** 从 URL 取预览主题：`?theme=ocean`。只用于截图/排障，**不写盘、不记 localStorage**。 */
  function urlTheme() {
    try {
      var q = (global.location && global.location.search) || ''
      var m = /[?&]theme=([a-z0-9_-]+)/i.exec(q)
      return m ? m[1].toLowerCase() : null
    } catch (e) { return null }
  }

  function boot() {
    // 页面自己带选择器（当前只有总览页的 #ov-theme）→ 让它 owns 这件事。
    // 两个选择器同时挂会出现两个控件、两套按键状态，而用户只会以为"有一个坏了"。
    if (global.document && global.document.getElementById('ov-theme')) {
      if (global.console) console.info('[theme] 本页已有自带选择器，跳过全局挂载')
      return
    }
    var localId = readLocal()
    var preview = urlTheme()          // 预览优先级最高，但不改变持久化状态
    // 先用本地值上色（避免闪白），再异步对齐服务端。
    if (localId) apply(localId)
    loadList().then(function (list) {
      var valid = ids(list)
      if (preview) {
        var pv = normalize(preview, valid, null)
        if (pv.stale && global.console) {
          console.warn('[theme] URL 预览主题 ' + preview + ' 不在清单内，已退回 ' + pv.id)
        }
        return { list: list, valid: valid, id: pv.id }
      }
      var start = normalize(localId, valid, null)
      if (!localId) {
        return loadServerPref().then(function (srv) {
          var s = normalize(srv, valid, null)
          return { list: list, valid: valid, id: s.id }
        })
      }
      if (start.stale && global.console) {
        console.warn('[theme] localStorage 里的主题 ' + localId + ' 不在清单内，已退回 ' + start.id)
      }
      return { list: list, valid: valid, id: start.id }
    }).then(function (ctx) {
      styleOnce()
      apply(ctx.id)
      mount(ctx.list, ctx.id, function (next) {
        var n = normalize(next, ctx.valid, null)
        apply(n.id)
        writeLocal(n.id)
        saveServer(n.id)
      })
    }).catch(function () { /* 外观失败不许影响看板主功能 */ })
  }

  global.NJTheme = {
    KEY: KEY, FALLBACK: FALLBACK, normalize: normalize, apply: apply, boot: boot,
    ids: ids, _mount: mount, _styleOnce: styleOnce
  }

  if (global.document) {
    if (global.document.readyState === 'loading') {
      global.document.addEventListener('DOMContentLoaded', boot)
    } else {
      boot()
    }
  }
})(typeof window !== 'undefined' ? window : globalThis)
