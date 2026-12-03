// 纳佳量化工作台 · 浏览器半边
// 悬浮按钮 + 全屏遮罩 + iframe（复用 dsh 里已验证可用的注入模式）。
// iframe 直连本地看板 127.0.0.1:8877；服务的启停由宿主半边 /api/njquant/* 负责。
window.__ModuleLoader__.load({
  id: '@local/njquant-board',
  factory: (require) => {
    var module = { exports: {} }

    const BASE = 'http://127.0.0.1:8877'
    // ── 必须与 ui/static/nav_common.js 的 NAV 数组逐项对齐 ──────────────────
    // 曾经这里只有 8 项、漏了 /admin（控制台），后果不是"少一个按钮"这么轻：
    //   · 看板里 9 条路由全部可达，但从 dsh 浮层进来只能到 8 条，
    //     /admin 变成"只有手动敲 127.0.0.1:8877/admin 才看得见"的隐藏页；
    //   · /admin 恰好是唯一能看「全链路巡检 / 数据流 / 参数总控」的页面，
    //     验收时从 dsh 侧点一圈会得出"没有控制台"的错误结论。
    // 判定标准：本数组的 key 集合必须等于 server.py 的 PAGES 键集合。
    // 自动校验见 quant/scripts/verify_board.py 的 check_plugin_pages()。
    const PAGES = [
      { key: '/', label: '总览' },
      { key: '/a', label: '因子挖掘' },
      { key: '/b', label: '通达信转换' },
      { key: '/c', label: '盘感转策略' },
      { key: '/d', label: '风控网关' },
      { key: '/e', label: '绩效复盘' },
      { key: '/params', label: '参数台' },
      { key: '/admin', label: '控制台' },
      { key: '/trace', label: '运行追踪' },
      { key: '/help', label: '说明' },
    ]

    const CSS = [
      // 刻意避开 @local/dsh-webui-quant-workbench 的 #qw-launcher（right:20px;bottom:20px;z-index:9998）。
      // 那个是用户从 GitHub 部署的 QuantDeck（127.0.0.1:8787），与本看板（8877）是两个项目；
      // 两者坐标若相同会精确重叠、只能看见其中一个。这里上移到 bottom:80px 并降 1 层 z-index。
      '#njq-launcher{position:fixed;right:20px;bottom:80px;z-index:9997;display:inline-flex;align-items:center;gap:7px;padding:10px 16px;border-radius:12px;border:none;background:#1f6f4a;color:#fff;font:600 14px system-ui,"PingFang SC","Microsoft YaHei",sans-serif;cursor:pointer;box-shadow:0 6px 20px rgba(15,110,86,.38);transition:background .15s,transform .15s;}',
      '#njq-launcher:hover{background:#185c3d;transform:translateY(-1px);}',
      '#njq-overlay{position:fixed;left:0;right:0;bottom:0;top:32px;z-index:9999;display:none;flex-direction:column;background:#0A0C0B;}',
      '#njq-overlay .njq_bar{display:flex;align-items:center;gap:6px;padding:8px 12px;border-bottom:1px solid #222a26;flex-wrap:wrap;background:#0E1210;flex:none;}',
      '#njq-overlay .njq_title{font:600 14px system-ui,"PingFang SC","Microsoft YaHei",sans-serif;color:#E9EDE9;margin-right:8px;}',
      '#njq-overlay .njq_btn{appearance:none;border:1px solid #2b342f;background:#151b18;color:#b9c4be;font:500 13px system-ui,"PingFang SC","Microsoft YaHei",sans-serif;line-height:18px;padding:4px 10px;border-radius:7px;cursor:pointer;}',
      '#njq-overlay .njq_btn:hover{background:#1d2723;color:#E9EDE9;}',
      '#njq-overlay .njq_btn[data-on="1"]{background:#C9F16A;color:#0A0C0B;border-color:transparent;}',
      '#njq-overlay .njq_stat{margin-left:auto;font:500 12px system-ui,"PingFang SC","Microsoft YaHei",sans-serif;color:#6D7873;}',
      '#njq-overlay .njq_close{appearance:none;border:1px solid #2b342f;background:#151b18;color:#6D7873;font:500 13px system-ui,sans-serif;padding:4px 10px;border-radius:7px;cursor:pointer;}',
      '#njq-overlay .njq_close:hover{background:#2a1518;color:#FF5C7A;border-color:#4a2028;}',
      '#njq-overlay .njq_frame{flex:1;min-height:0;border:none;width:100%;background:#0A0C0B;}',
    ].join('')

    let mounted = false
    let els = null
    let curPage = '/'

    function ensureCss() {
      if (typeof document === 'undefined') return
      if (document.getElementById('njq-style')) return
      const s = document.createElement('style')
      s.id = 'njq-style'
      s.textContent = CSS
      document.head.appendChild(s)
    }

    function setPage(key) {
      curPage = key
      if (!els) return
      els.frame.src = BASE + key
      Object.keys(els.pageBtns).forEach((k) => {
        els.pageBtns[k].setAttribute('data-on', k === key ? '1' : '0')
      })
    }

    function refreshStatus() {
      fetch('/api/njquant/status')
        .then((r) => r.json())
        .then((d) => {
          if (!els) return
          paint(d)
        })
        .catch(() => {
          if (!els) return
          els.status.textContent = '看板○ 状态未知'
          els.status.title = ''
          els.status.style.color = '#6D7873'
        })
    }

    // 三态，不是两态。
    // 「8877 被别的程序占了」必须单独显示：这个状态最容易被误读成"看板正常" ——
    // 端口确实有人应答、iframe 确实能打开，只是开的是别人的页面。
    // 旧版这里只有 running/未启动 两态，端口被占时会亮红灯写"未启动"，
    // 而真正的原因（有别的服务在 8877 上）一个字都没有。
    function paint(d) {
      if (!els) return
      const st = els.status
      if (d && d.running) {
        st.textContent = '看板● 已连接'
        st.style.color = '#35E08A'
        st.title = (d.service || '') + '  ' + (d.url || '')
      } else if (d && d.foreign) {
        st.textContent = '看板✖ 端口被占'
        st.style.color = '#FF9F1C'
        st.title = d.hint || ('8877 被占用：' + (d.service || '对方未自报身份'))
      } else {
        st.textContent = '看板○ 未启动'
        st.style.color = '#FF5C7A'
        st.title = (d && d.hint) || '点「启动服务」'
      }
    }

    function startService() {
      if (!els) return
      els.status.textContent = '正在启动看板服务…'
      els.status.title = ''
      els.status.style.color = '#6D7873'
      fetch('/api/njquant/start', { method: 'POST' })
        .then((r) => r.json())
        .then((d) => {
          if (!els) return
          if (d && d.ok) {
            setPage(curPage)
            refreshStatus()
            return
          }
          // 失败时**不**立刻 refreshStatus：那会把具体病因（端口被占 / spawn 失败）
          // 覆盖成一句笼统的"未启动"，用户就失去了唯一的线索。
          els.status.textContent = d && d.foreign ? '看板✖ 端口被占' : '看板✖ 启动失败'
          els.status.style.color = d && d.foreign ? '#FF9F1C' : '#FF5C7A'
          els.status.title = (d && d.error) || '原因未知，见 dsh 控制台'
        })
        .catch(() => { els.status.textContent = '启动失败，请手工运行 ui.server'; els.status.style.color = '#FF5C7A' })
    }

    function toggle() {
      if (!els) return
      const open = els.overlay.getAttribute('data-open') === '1'
      if (open) {
        els.overlay.style.display = 'none'
        els.overlay.setAttribute('data-open', '0')
      } else {
        els.overlay.style.display = 'flex'
        els.overlay.setAttribute('data-open', '1')
        setPage(curPage)
        refreshStatus()
      }
    }

    function mount() {
      if (mounted || typeof document === 'undefined') return
      if (document.getElementById('njq-launcher')) { mounted = true; return }

      const launcher = document.createElement('button')
      launcher.id = 'njq-launcher'
      launcher.type = 'button'
      launcher.textContent = '纳佳看板'
      launcher.title = '纳佳量化工作台 · 本地 8877（不是右下角蓝色的 QuantDeck 量化工作台，那个是 8787）'
      launcher.onclick = toggle
      document.body.appendChild(launcher)

      // 动态避让：@local/dsh-webui-quant-workbench（QuantDeck，8787）的 #qw-launcher
      // 占 (right:20px, bottom:20px)。它在就把我们上移到 78px，它不在就回落到标准位置。
      // 不写死，是因为两个插件的加载顺序不保证，且用户可能随时卸掉那个插件。
      const placeLauncher = () => {
        const occupied = document.getElementById('qw-launcher')
        launcher.style.bottom = occupied ? '80px' : '20px'
      }
      placeLauncher()
      setTimeout(placeLauncher, 1500)
      if (typeof MutationObserver !== 'undefined') {
        const obs = new MutationObserver(placeLauncher)
        obs.observe(document.body, { childList: true })
        setTimeout(() => { try { obs.disconnect() } catch (e) { /* ignore */ } }, 10000)
      }

      const overlay = document.createElement('div')
      overlay.id = 'njq-overlay'
      overlay.setAttribute('data-open', '0')

      const bar = document.createElement('div')
      bar.className = 'njq_bar'

      const title = document.createElement('span')
      title.className = 'njq_title'
      title.textContent = '纳佳量化工作台'
      bar.appendChild(title)

      const pageBtns = {}
      PAGES.forEach((p) => {
        const b = document.createElement('button')
        b.className = 'njq_btn'
        b.type = 'button'
        b.textContent = p.label
        b.onclick = () => setPage(p.key)
        bar.appendChild(b)
        pageBtns[p.key] = b
      })

      const status = document.createElement('span')
      status.className = 'njq_stat'
      status.textContent = '检测中…'
      bar.appendChild(status)

      const startBtn = document.createElement('button')
      startBtn.className = 'njq_btn'
      startBtn.type = 'button'
      startBtn.textContent = '启动服务'
      startBtn.onclick = startService
      bar.appendChild(startBtn)

      const newWin = document.createElement('button')
      newWin.className = 'njq_btn'
      newWin.type = 'button'
      newWin.textContent = '新窗口'
      newWin.onclick = () => window.open(BASE + curPage, '_blank')
      bar.appendChild(newWin)

      const close = document.createElement('button')
      close.className = 'njq_close'
      close.type = 'button'
      close.textContent = '✕ 关闭'
      close.onclick = toggle
      bar.appendChild(close)

      const frame = document.createElement('iframe')
      frame.className = 'njq_frame'
      frame.title = '纳佳量化工作台'
      frame.src = 'about:blank'

      overlay.appendChild(bar)
      overlay.appendChild(frame)
      document.body.appendChild(overlay)

      els = { launcher, overlay, frame, status, pageBtns }
      mounted = true
    }

    function apply(ctx) {
      ensureCss()
      if (typeof document !== 'undefined') {
        if (document.body) mount()
        else document.addEventListener('DOMContentLoaded', mount, { once: true })
      }
    }

    module.exports = { name: 'njquant-board', inject: [], apply }
    return module.exports
  }
})
