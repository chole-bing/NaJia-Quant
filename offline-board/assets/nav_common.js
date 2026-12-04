/* 纳佳量化工作台 · 导航与公共交互
 * 无构建、无第三方依赖、无业务计算。
 * 只做：导航渲染 / fetch 封装 / 枚举下发 / 徽章 / 空态 / 错误态（含重试）/ 格式化输出。
 * 约定：所有百分比与金额均由后端 presenter 预格式化，本文件不参与任何比值换算。
 */
(function (global) {
  'use strict';

  var NAV = [
    { href: 'index.html', key: '', label: '总览', tag: '读', hint: '今天要不要动手' },
    { href: 'mining.html', key: 'a', label: '因子挖掘', tag: 'A', hint: '建任务 · 跑轮次 · 过五闸门' },
    { href: 'convert.html', key: 'b', label: '通达信转换', tag: 'B', hint: '公式 → 代码 → 校验' },
    { href: 'pitch.html', key: 'c', label: '盘感转策略', tag: 'C', hint: '问句式口述 → config.json' },
    { href: 'risk.html', key: 'd', label: '风控网关', tag: 'D', hint: '九步传导链 → 指令表' },
    { href: 'review.html', key: 'e', label: '绩效复盘', tag: 'E', hint: '三通道入账 · 干预审批' },
    { href: 'params.html', key: 'params', label: '参数台', tag: 'P', hint: '66 项参数 · 三处真源' },
    { href: 'admin.html', key: 'admin', label: '控制台', tag: '控', hint: '全链路巡检 · 数据流 · 参数总控' },
    { href: 'trace.html', key: 'trace', label: '运行追踪', tag: 'T', hint: 'HR-44 · 每步用了哪些参数 · 无记录显式标注' },
    { href: 'help.html', key: 'help', label: '说明', tag: '?', hint: '术语表 · 不骗你' }
  ];

  var state = {
    enums: null,
    enumsPromise: null,
    health: null,
    lastSource: null
  };

  /* ---------------- 基础工具 ---------------- */

  function esc(s) {
    if (s === null || s === undefined) return '';
    return String(s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  // 缺字段兜底：一律显示「暂无」
  function dash(v) {
    if (v === null || v === undefined || v === '') return '暂无';
    return esc(v);
  }

  function has(v) {
    return !(v === null || v === undefined || v === '');
  }

  function int(v) {
    var n = Number(v);
    if (!isFinite(n)) return '暂无';
    return n.toLocaleString('zh-CN');
  }

  function fixed(v, d) {
    var n = Number(v);
    if (!isFinite(n)) return '暂无';
    return n.toFixed(d === undefined ? 2 : d);
  }

  function ApiError(status, message, detail) {
    this.name = 'ApiError';
    this.status = status;
    this.message = message;
    this.detail = detail || '';
  }
  ApiError.prototype = Object.create(Error.prototype);

  /* ---------------- 接口调用 ---------------- */

  /* ---------------- 未接线动作：界面可见置灰 + 命令行替代 ---------------- */
  // 后端返回 NOT_WIRED 时（这些动作在本项目里由命令行/调度器完成，没有 HTTP 执行器），
  // 除了 JSON 之外必须让人在界面上看见：① 顶部常驻提示条列出全部 13 条与替代命令；
  // ② 点过的那颗按钮立刻置灰并挂 title=命令行（不让它反复点、反复失败）。
  var notWiredCache = null;

  function markNotWired(el, data) {
    if (!el || !el.classList) return;
    el.classList.add('is-disabled');
    el.setAttribute('disabled', 'disabled');
    el.setAttribute('aria-disabled', 'true');
    el.style.opacity = '0.45';
    el.style.cursor = 'not-allowed';
    el.title = '未接线：' + (data.message || '') + '\n命令行：' + (data.real_entry || '');
  }

  function paintNotWiredBanner(cat) {
    if (!cat || !cat.items || !cat.items.length) return;
    if (document.getElementById('nowired-bar')) return;
    var bar = document.createElement('div');
    bar.id = 'nowired-bar';
    bar.setAttribute('role', 'status');
    bar.style.cssText = 'position:sticky;top:0;z-index:60;background:var(--banner-bg);color:var(--banner-fg);' +
      'border-bottom:1px solid var(--banner-line);font-size:12px;line-height:1.6;padding:6px 12px;';
    var rows = cat.items.map(function (it) {
      return '<li style="margin:2px 0"><span style="opacity:.85">' + esc(it.endpoint) +
        '</span> → <code style="color:var(--banner-hl)">' + esc(it.real_entry) + '</code></li>';
    }).join('');
    // 数字只许从清单本身派生（items.length），不读任何 count 字段、也不写在文案里：
    // 这条清单就是动作表里那几个没有执行入口的动作，条数必须与动作表一致。
    var nAction = cat.items.length;
    var chans = (cat.channels && cat.channels.length) ? cat.channels : [];
    var chanRows = chans.map(function (it) {
      return '<li style="margin:2px 0"><span style="opacity:.85">' + esc(it.endpoint) +
        '</span> → <code style="color:var(--banner-hl)">' + esc(it.real_entry) + '</code>' +
        ' <span style="opacity:.7">（通道级，不计入上面的动作数）</span></li>';
    }).join('');
    bar.innerHTML = '<div><b>⚠ ' + nAction + ' 个动作没有 HTTP 执行入口</b>' +
      '：界面上已置灰，点了不会成功。真实入口是命令行（展开看全部）：' +
      (chans.length
        ? '<span style="opacity:.85">另有 ' + chans.length + ' 条通道级未接线，见展开项末尾。</span>'
        : '') +
      '<details style="margin-top:2px"><summary style="cursor:pointer">展开命令行替代清单</summary>' +
      '<ul style="margin:4px 0 4px 18px;padding:0">' + rows + chanRows + '</ul></details></div>';
    if (document.body && document.body.firstChild) {
      document.body.insertBefore(bar, document.body.firstChild);
    } else if (document.body) {
      document.body.appendChild(bar);
    }
  }

  function loadNotWired() {
    if (notWiredCache) { paintNotWiredBanner(notWiredCache); return; }
    api('/api/meta/not_wired').then(function (d) {
      notWiredCache = d;
      paintNotWiredBanner(d);
    }, function () { /* 清单读不到：不弹错，页面照常 */ });
  }

  /* M4 作业轮询：2s 一次，结束后按真实 exit_code 报成功/失败 + 日志尾部 */
  function pollJob(jobId) {
    var t0 = Date.now();
    function tick() {
      fetch('/api/job/' + encodeURIComponent(jobId), { headers: { 'Accept': 'application/json' } })
        .then(function (r) { return r.json(); })
        .then(function (d) {
          if (!d || d.ok !== true) {
            toast('作业状态读取失败：' + ((d && d.message) || '未知原因'), 'danger');
            return;
          }
          var secs = Math.round((Date.now() - t0) / 1000);
          if (d.status === 'running') { global.setTimeout(tick, 2000); return; }
          var head = d.job_id + ' ' + d.status + '（' + secs + 's，exit=' + d.exit_code + '）';
          if (d.status === 'success') {
            toast('作业完成：' + head, 'ok');
          } else {
            toast('作业失败：' + head + '\n' + (d.log_tail || d.finished_reason || ''), 'danger');
          }
        }, function () {
          toast('作业状态轮询失败（服务不可达）', 'danger');
        });
    }
    global.setTimeout(tick, 1200);
  }

  function api(path, opts) {
    opts = opts || {};
    var trigger = document.activeElement;   // 记住是哪颗按钮发的请求，NOT_WIRED 时置灰它
    var init = { method: opts.method || 'GET', headers: { 'Accept': 'application/json' } };
    if (opts.body !== undefined && opts.body !== null) {
      init.method = opts.method || 'POST';
      init.headers['Content-Type'] = 'application/json; charset=utf-8';
      init.body = (typeof opts.body === 'string') ? opts.body : JSON.stringify(opts.body);
    }
    return fetch(path, init).then(function (res) {
      return res.text().then(function (text) {
        var body = null;
        try { body = text ? JSON.parse(text) : null; } catch (e) { body = null; }
        // HR-72：错误体有两种形态，旧版只认第一种，于是 409 的具体原因被吞掉，
        // 老板只看到「JOB_RUNNING / HTTP 409」，不知道是谁在跑、要不要重试。
        //   形态 A（_send_error_json）：{ok:false, error:{code,message,detail}}
        //   形态 B（ActionError）：    {ok:false, error_code, message, action}
        var eb = (body && body.error) || {};
        if (!res.ok) {
          var msg = eb.message || (body && body.message) || eb.code ||
            (body && body.error_code) || ('HTTP ' + res.status);
          var detail = eb.detail || (body && body.detail) || (body && body.hint) || text.slice(0, 300);
          throw new ApiError(res.status, msg, detail);
        }
        if (!body || body.ok !== true) {
          var msg2 = eb.message || (body && body.message) || eb.code ||
            (body && body.error_code) || '返回结构不符合契约';
          throw new ApiError((body && body.http) || res.status, msg2,
            eb.detail || (body && body.detail) || text.slice(0, 300));
        }
        state.lastSource = body.source || 'unknown';
        if (body.data && body.data.job_id) {
          // M4：动作端点返回 job_id = 真的起了子进程。2s 轮询到结束，
          // 失败时把真实日志尾部贴出来（不再出现「浏览器里不能执行」）。
          toast('已提交作业：' + (body.data.action || '') + ' → ' + body.data.job_id, 'ok');
          pollJob(body.data.job_id);
        }
        return body.data;
      });
    }, function (err) {
      // 网络层失败（断网 / 连接被拒 / 服务已停）：也必须以 ApiError 形式交给页面 catch
      throw new ApiError(0, '网络不可达：' + ((err && err.message) || 'fetch 失败'), '请确认 ui/server.py 仍在运行');
    });
  }

  /* ---------------- 错误态 / 空态 ---------------- */

  function errorHtml(o) {
    o = o || {};
    var title = o.title || '加载失败';
    var parts = [];
    parts.push('<div class="errbox fade-in" role="alert">');
    parts.push('<div class="errbox__title">' + esc(title) + '</div>');
    parts.push('<div class="small">' + esc(o.hint || '接口没有返回可用数据，页面其余部分仍可正常浏览。') + '</div>');
    if (o.detail) parts.push('<div class="errbox__detail">' + esc(o.detail) + '</div>');
    if (o.status) parts.push('<div class="errbox__detail">HTTP 状态：' + esc(o.status) + '</div>');
    parts.push('<div class="row">');
    if (o.retry === false) {
      parts.push('<span class="pill-note">已按只读屏规则隐藏重试入口，可用浏览器刷新。</span>');
    } else {
      parts.push('<a href="#" class="btn btn--sm js-retry" role="button">重试</a>');
    }
    parts.push('<span class="pill-note js-err-extra"></span>');
    parts.push('</div></div>');
    return parts.join('');
  }

  function emptyHtml(o) {
    o = o || {};
    // R28-05（裁定 B_keep_mark_real）：空态必须自证是「数据缺失」还是「尚未接入」。
    // 没有这两样东西的空态，读者只会当成页面坏了——所以每块强制带徽标 + 截止日/补齐路径。
    var _kind = o.kind === 'real' ? '真实' : '占位';
    var _kcls = o.kind === 'real' ? 'b--ok' : 'b--ph';
    var _meta = o.as_of ? ('数据截止 ' + esc(o.as_of)) : ('缺 ' + esc(o.missing || '当日产物'));
    var _fix = o.fix ? (' · 补齐：' + esc(o.fix)) : '';
    return '<div class="empty fade-in">' +
      '<div class="empty__title"><span class="badge ' + _kcls + '">' + _kind + '</span> ' +
      esc(o.title || '还没有数据') + '</div>' +
      '<div class="small empty__meta">' + _meta + _fix + '</div>' +
      '<div class="small">' + esc(o.hint || '完成上一步后这里会出现内容。') + '</div>' +
      (o.action ? '<div class="row">' + o.action + '</div>' : '') +
      '</div>';
  }

  function loadingHtml(msg) {
    return '<div class="loading">' + esc(msg || '加载中') + '</div>';
  }

  function toApiError(err) {
    if (err instanceof ApiError) return err;
    return new ApiError(0, (err && err.message) || '未知错误', '');
  }

  // 统一的失败渲染：容器内出现「加载失败 + 重试」，不白屏、不弹窗
  function renderError(container, err, onRetry, opts) {
    if (!container) return;
    var e = toApiError(err);
    var o = opts || {};
    var html = errorHtml({
      title: o.title || '加载失败',
      hint: o.hint,
      detail: e.detail || e.message,
      status: e.status || '',
      retry: o.retry
    });
    container.innerHTML = html;
    if (o.retry === false) return;
    var btn = container.querySelector('.js-retry');
    if (btn) {
      btn.addEventListener('click', function (ev) {
        ev.preventDefault();
        container.innerHTML = loadingHtml(o.loading || '重试中');
        try { onRetry(); } catch (x) { renderError(container, x, onRetry, opts); }
      });
    }
  }

  /* ---------------- 枚举（白名单制，动态下发） ---------------- */

  function enums() {
    if (state.enums) return Promise.resolve(state.enums);
    if (state.enumsPromise) return state.enumsPromise;
    state.enumsPromise = api('/api/meta/enums').then(function (data) {
      state.enums = (data && data.enums) || {};
      return state.enums;
    }, function (err) {
      state.enumsPromise = null;
      throw err;
    });
    return state.enumsPromise;
  }

  function enumItems(key) {
    if (!state.enums) return [];
    var arr = state.enums[key];
    return Array.isArray(arr) ? arr : [];
  }

  function enumLabel(key, value) {
    var items = enumItems(key);
    for (var i = 0; i < items.length; i++) {
      if (String(items[i].value) === String(value)) return items[i].label || value;
    }
    return has(value) ? String(value) : '暂无';
  }

  function badge(status, label) {
    var items = enumItems('status');
    var found = null;
    for (var i = 0; i < items.length; i++) {
      if (String(items[i].value) === String(status)) { found = items[i]; break; }
    }
    var kind = (found && found.badge) || 'plain';
    var text = label || (found ? found.label : (has(status) ? status : '暂无'));
    return '<span class="badge badge--' + esc(kind) + '">' + esc(text) + '</span>';
  }

  function fillSelect(select, enumKey, current) {
    if (!select) return Promise.resolve();
    return enums().then(function () {
      var items = enumItems(enumKey);
      if (!items.length) {
        select.innerHTML = '<option value="">暂无枚举</option>';
        return;
      }
      select.innerHTML = items.map(function (it) {
        var sel = (current !== undefined && current !== null && String(it.value) === String(current)) ? ' selected' : '';
        return '<option value="' + esc(it.value) + '"' + sel + '>' + esc(it.label || it.value) + '</option>';
      }).join('');
    });
  }

  /* ---------------- 导航（左侧栏，2026-11-18 改造） ----------------
   * 改造原因：八屏 + 控制台共九个入口，顶部横排一挤就换行/溢出；
   * 侧栏竖排既省横向空间（dsh 里是 iframe，横向更贵），也留出了状态位。
   * 实现约束：
   *   1. 只注入一份 <style>（本文件即是唯一来源，页面不写一行导航样式）
   *   2. 变量优先取 ui_common.css（--card/--line/--p1/--p2），取不到回退 tokens.css（--card2/--acc）
   *      —— 参数台只引 tokens.css，七屏引 ui_common.css，两套变量名不同，这里必须双兼容
   *   3. data-nav 容器原地隐藏，侧栏是 fixed 独立层，不改任何页面的 DOM 结构
   */

  var SNAV_W = 208;
  var SNAV_W_MINI = 58;
  var PREF_KEY = 'nj.snav.collapsed';

  var SNAV_CSS = [
    /* 布局：body 让出侧栏宽度。用 html.ui-snav 提权，压过页面的 body 规则 */
    'html.ui-snav body{padding-left:' + SNAV_W + 'px}',
    'html.ui-snav--mini body{padding-left:' + SNAV_W_MINI + 'px}',
    /* 参数台自带 .top 品牌区，有侧栏后重复了，隐藏掉，右侧药丸保留 */
    'html.ui-snav .top .brand{display:none}',
    'html.ui-snav .top{justify-content:flex-end}',

    '.snav{position:fixed;top:0;left:0;bottom:0;width:' + SNAV_W + 'px;z-index:60;display:flex;flex-direction:column;',
    '  background:var(--card,var(--card2));border-right:1px solid var(--line);',
    '  backdrop-filter:blur(12px);transition:width .16s ease}',
    'html.ui-snav--mini .snav{width:' + SNAV_W_MINI + 'px}',

    '.snav__head{position:relative;display:flex;align-items:center;gap:8px;height:52px;flex:none;',
    '  padding:0 10px 0 13px;border-bottom:1px solid var(--line)}',
    '.snav__brand{display:flex;align-items:center;gap:8px;min-width:0;flex:1 1 auto;',
    '  color:var(--t1);text-decoration:none}',
    '.snav__brand:hover{text-decoration:none}',
    '.snav__mark{flex:none;display:grid;place-items:center;width:24px;height:24px;border-radius:var(--r-sm,4px);',
    '  background:var(--p2,var(--acc-a10));border:1px solid var(--acc-line,var(--p2));',
    '  color:var(--p1,var(--acc-fg-strong));font:600 11px/1 var(--mono,monospace);letter-spacing:.04em}',
    '.snav__name{font-weight:600;font-size:13px;line-height:1.25;white-space:nowrap;overflow:hidden}',
    '.snav__name small{display:block;font-weight:400;font-size:10px;letter-spacing:.06em;',
    '  color:var(--t3)}',
    '.snav__toggle{flex:none;width:20px;height:20px;padding:0;display:grid;place-items:center;',
    '  border:1px solid var(--line2,var(--line));border-radius:4px;background:transparent;',
    '  color:var(--t3);font:12px/1 var(--mono,monospace);cursor:pointer}',
    '.snav__toggle:hover{color:var(--t1);border-color:var(--acc-line,var(--p2))}',

    '.snav__list{flex:1 1 auto;overflow-y:auto;overflow-x:hidden;padding:8px 7px;',
    '  display:flex;flex-direction:column;gap:2px}',
    '.snav__link{display:flex;align-items:center;gap:9px;padding:7px 9px;border-radius:var(--r-sm,4px);',
    '  border-left:2px solid transparent;color:var(--t2);text-decoration:none;',
    '  font-size:13px;white-space:nowrap}',
    '.snav__link:hover{background:var(--head,var(--card2));color:var(--t1);text-decoration:none}',
    '.snav__link[aria-current="page"]{background:var(--p2,var(--acc-a10));',
    '  border-left-color:var(--link,var(--acc));color:var(--p1,var(--acc-fg-strong));font-weight:600}',
    '.snav__tag{flex:none;width:16px;text-align:center;font:600 10px/1 var(--mono,monospace);',
    '  color:var(--t3);letter-spacing:.02em}',
    '.snav__link[aria-current="page"] .snav__tag{color:inherit}',
    '.snav__label{overflow:hidden;text-overflow:ellipsis}',

    '.snav__foot{flex:none;padding:8px 9px 10px;border-top:1px solid var(--line);',
    '  display:flex;flex-direction:column;gap:3px}',
    '.snav__stat{display:flex;align-items:center;gap:5px;font-size:11px;color:var(--t3);',
    '  white-space:nowrap;overflow:hidden}',
    '.snav__dot{flex:none;width:5px;height:5px;border-radius:50%;background:var(--sem-idle)}',
    '.snav__dot--ok{background:var(--sem-ok,var(--ok))}',
    '.snav__dot--bad{background:var(--sem-danger,var(--bad))}',
    '.snav__ver{font-size:10px;color:var(--t3);font-family:var(--mono,monospace);',
    '  white-space:nowrap;overflow:hidden;text-overflow:ellipsis}',

    /* 收起态：只留标签轨，文字全隐，鼠标悬停由 title 兜底 */
    'html.ui-snav--mini .snav__name,html.ui-snav--mini .snav__label,',
    'html.ui-snav--mini .snav__stat,html.ui-snav--mini .snav__ver{display:none}',
    'html.ui-snav--mini .snav__head{justify-content:center;padding:0}',
    'html.ui-snav--mini .snav__brand{flex:0 0 auto}',
    'html.ui-snav--mini .snav__toggle{position:absolute;right:-9px;top:17px;width:16px;height:16px;',
    '  border-radius:0 4px 4px 0;background:var(--card,var(--card2));z-index:61}',
    'html.ui-snav--mini .snav__list{padding:8px 4px;align-items:stretch}',
    'html.ui-snav--mini .snav__link{justify-content:center;padding:9px 0;border-left-width:0;gap:0}',
    'html.ui-snav--mini .snav__tag{width:auto;font-size:11px}',
    'html.ui-snav--mini .snav__foot{display:none}'
  ].join('\n');

  function currentKey() {
    // OFFLINE: file:// 下 pathname 带磁盘路径，改从文件名反推 NAV.key
    var m = String((global.location && global.location.pathname) || '')
      .split('/').pop().replace(/\.html?$/, '');
    var M = {"index": "", "mining": "a", "convert": "b", "pitch": "c", "risk": "d", "review": "e", "params": "params", "admin": "admin", "trace": "trace", "help": "help"};
    return Object.prototype.hasOwnProperty.call(M, m) ? M[m] : '';
  }

  function injectSnavCss() {
    if (document.getElementById('ui-snav-css')) return;
    var st = document.createElement('style');
    st.id = 'ui-snav-css';
    st.textContent = SNAV_CSS;
    (document.head || document.documentElement).appendChild(st);
  }

  function prefCollapsed() {
    try {
      var v = global.localStorage.getItem(PREF_KEY);
      if (v === '1') return true;
      if (v === '0') return false;
    } catch (e) { /* 隐私模式读不到 localStorage，按宽度走 */ }
    // 无手工偏好时按可用宽度判断：dsh 里是 iframe，通常 < 1180，自动收成标签轨
    return (global.innerWidth || 1440) < 1180;
  }

  function applyCollapsed(collapsed) {
    var root = document.documentElement;
    if (!root || !root.classList) return;
    if (collapsed) root.classList.add('ui-snav--mini');
    else root.classList.remove('ui-snav--mini');
    var btn = document.querySelector('[data-snav-toggle]');
    if (btn) {
      btn.textContent = collapsed ? '›' : '‹';
      btn.title = collapsed ? '展开侧栏' : '收起侧栏';
      btn.setAttribute('aria-expanded', collapsed ? 'false' : 'true');
    }
  }

  function buildNav() {
    // OFFLINE-GUARD：没有 [data-nav] 容器就不建侧栏（离线单屏版不需要）
    if (!document.querySelector('[data-nav]')) return;
    var host = document.querySelector('[data-nav]');
    injectSnavCss();
    if (document.documentElement.classList) document.documentElement.classList.add('ui-snav');
    // data-nav 容器只作「本页要挂导航」的开关用，侧栏是 fixed 独立层，不需要它留在文档流里
    if (host) host.style.display = 'none';

    var cur = currentKey();
    var links = NAV.map(function (n) {
      var on = (n.key === cur);
      return '<a class="snav__link" href="' + n.href + '"' +
        (on ? ' aria-current="page"' : '') +
        ' title="' + esc((n.hint ? n.hint + ' · ' : '') + n.label) + '">' +
        '<span class="snav__tag">' + esc(n.tag) + '</span>' +
        '<span class="snav__label">' + esc(n.label) + '</span></a>';
    }).join('');

    var aside = document.createElement('aside');
    aside.className = 'snav';
    aside.id = 'ui-snav';
    aside.innerHTML =
      '<div class="snav__head">' +
      '<a class="snav__brand" href="index.html" title="纳佳量化工作台 · 总览">' +
      '<span class="snav__mark">纳</span>' +
      '<span class="snav__name">纳佳量化<small>工作台 · 九屏</small></span></a>' +
      '<button class="snav__toggle" data-snav-toggle type="button" aria-expanded="true" title="收起侧栏">‹</button>' +
      '</div>' +
      '<nav class="snav__list">' + links + '</nav>' +
      '<div class="snav__foot">' +
      '<div class="snav__stat"><span class="snav__dot" data-snav-dot></span><span data-snav-health>自检中…</span></div>' +
      '<div class="snav__ver" data-snav-ver>版本 暂无</div>' +
      '</div>';
    document.body.appendChild(aside);

    applyCollapsed(prefCollapsed());
    var btn = aside.querySelector('[data-snav-toggle]');
    if (btn) {
      btn.addEventListener('click', function () {
        var next = !document.documentElement.classList.contains('ui-snav--mini');
        applyCollapsed(next);
        try { global.localStorage.setItem(PREF_KEY, next ? '1' : '0'); } catch (e) { /* 忽略 */ }
      });
    }

    api('/api/meta/health').then(function (d) {
      var el = aside.querySelector('[data-snav-health]');
      var dot = aside.querySelector('[data-snav-dot]');
      var v = aside.querySelector('[data-snav-ver]');
      if (el) el.textContent = d.stub_mode ? '本地只读 · 干跑' : '真实数据模式';
      if (dot && dot.classList) dot.className = 'snav__dot snav__dot--ok';
      if (v) v.textContent = '版本 ' + (d.version || '暂无');
      state.health = d;
    }, function () {
      var el = aside.querySelector('[data-snav-health]');
      var dot = aside.querySelector('[data-snav-dot]');
      var v = aside.querySelector('[data-snav-ver]');
      if (el) el.textContent = '自检不可用';
      if (dot && dot.classList) dot.className = 'snav__dot snav__dot--bad';
      if (v) v.textContent = '版本 暂无';
    });
  }

  /* ---------------- hash 状态（刷新不丢） ---------------- */

  var hash = {
    parse: function () {
      var s = (global.location && global.location.hash) || '';
      s = s.replace(/^#/, '');
      var out = {};
      if (!s) return out;
      s.split('&').forEach(function (kv) {
        if (!kv) return;
        var i = kv.indexOf('=');
        var k = i < 0 ? kv : kv.slice(0, i);
        var v = i < 0 ? '' : kv.slice(i + 1);
        out[decodeURIComponent(k)] = decodeURIComponent(v);
      });
      return out;
    },
    get: function (k, dflt) {
      var o = hash.parse();
      return (k in o) ? o[k] : (dflt === undefined ? null : dflt);
    },
    set: function (k, v) {
      var o = hash.parse();
      o[k] = String(v);
      var s = Object.keys(o).map(function (key) {
        return encodeURIComponent(key) + '=' + encodeURIComponent(o[key]);
      }).join('&');
      try {
        history.replaceState(null, '', '#' + s);
      } catch (e) {
        global.location.hash = s;
      }
    },
    onChange: function (fn) {
      global.addEventListener('hashchange', function () { fn(hash.parse()); });
    }
  };

  /* ---------------- 轻提示（点了必须要有反应） ---------------- */

  function toast(msg, kind) {
    var wrap = document.querySelector('.toast-wrap');
    if (!wrap) {
      wrap = document.createElement('div');
      wrap.className = 'toast-wrap';
      document.body.appendChild(wrap);
    }
    var box = document.createElement('div');
    box.className = 'toast banner' + (kind ? ' banner--' + kind : '');
    box.innerHTML = '<div class="banner__body">' + esc(msg) + '</div>';
    wrap.appendChild(box);
    global.setTimeout(function () {
      if (box.parentNode) box.parentNode.removeChild(box);
    }, kind === 'danger' ? 9000 : 4500);
  }

  // 危险操作二次确认：弹窗 + 手输「确认」+ 显示影响范围，三者缺一不可
  // opts: {title, warning, scopeHtml, scopeOptions:[{value,label}], needReason, confirmWord}
  function confirmDanger(opts) {
    opts = opts || {};
    var word = opts.confirmWord || '确认';
    return new Promise(function (resolve) {
      var back = document.createElement('div');
      back.className = 'modal-back';
      var scopeSelect = '';
      if (opts.scopeOptions && opts.scopeOptions.length) {
        scopeSelect = '<div class="field"><label>影响范围</label><select data-scope-select>' +
          opts.scopeOptions.map(function (o) {
            return '<option value="' + esc(o.value) + '">' + esc(o.label) + '</option>';
          }).join('') + '</select></div>';
      }
      var reasonBox = opts.needReason
        ? '<div class="field"><label>原因（会写进干预账本）</label>' +
          '<textarea data-reason placeholder="例如：上证 50 跌破 60 日均线且 F_volume M2 触发"></textarea></div>'
        : '';
      back.innerHTML =
        '<div class="modal card" role="dialog" aria-modal="true">' +
        '<div class="card__head"><h2>' + esc(opts.title || '危险操作确认') + '</h2></div>' +
        '<div class="card__body stack">' +
        '<div class="banner banner--danger"><div class="banner__body">' + esc(opts.warning || '此操作不可撤销。') +
        '</div></div>' +
        '<div class="small"><b>影响范围</b></div><div class="small t2" data-scope>' +
        (opts.scopeHtml || esc(opts.scope || '暂无')) + '</div>' +
        scopeSelect + reasonBox +
        '<div class="field"><label>请输入「' + esc(word) + '」两个汉字以继续</label>' +
        '<input type="text" data-confirm-input autocomplete="off" placeholder="' + esc(word) + '"></div>' +
        '<div class="form-actions"><button class="btn btn--danger" data-ok disabled>我确认执行</button>' +
        '<button class="btn" data-cancel>取消</button></div>' +
        '</div></div>';
      document.body.appendChild(back);
      var input = back.querySelector('[data-confirm-input]');
      var ok = back.querySelector('[data-ok]');
      function close(val) {
        if (back.parentNode) back.parentNode.removeChild(back);
        resolve(val);
      }
      input.addEventListener('input', function () {
        ok.disabled = (input.value.trim() !== word);
      });
      ok.addEventListener('click', function () {
        var scopeEl = back.querySelector('[data-scope-select]');
        var reasonEl = back.querySelector('[data-reason]');
        close({
          confirmed: true,
          typed: input.value.trim(),
          scope: scopeEl ? scopeEl.value : '',
          reason: reasonEl ? reasonEl.value.trim() : ''
        });
      });
      back.querySelector('[data-cancel]').addEventListener('click', function () { close({ confirmed: false }); });
      input.focus();
    });
  }

  /* ---------------- 启动 ---------------- */

  /* R31-03 作业历史：页面加载时拉一次 /api/job 列表，把 13 个动作的「最近一次作业」
     渲染出来。为什么必须有这块：以前前端只在用户点完按钮后按 job_id 轮询自己那一单，
     页面一刷新，「上次为什么失败」就永久消失（b/package 失败挂了 3 天，界面上一个字
     都没有）。失败行必须给出 status / exit_code / 日志前 20 行，不许只显示成功。 */
  var jobHistoryDone = false;

  /* R47：原 jobBadge() 只按 status 上色、不看时效，是 BOARD-STALE-FAILREG 的成因之一
     （3 天前的 failed 与 1 分钟前的 failed 同色）。上色与文案已整体挪进
     /static/job_history.js 的纯函数，这里不再保留同名实现 —— 留一份备用的等价逻辑
     等于给「下次又改回写死」留了后门。 */

  function paintJobHistory(d) {
    if (jobHistoryDone || !document.body) return;
    jobHistoryDone = true;
    var lib = global.NJJobHistory;
    if (!lib) {
      // R47：模块没加载成功时**不许**退回老逻辑（老逻辑正是 BOARD-STALE-FAILREG 的成因：
      // 失败没有时效、rejected 与 failed 同色）。明说加载失败，让人修脚本标签。
      var bad = document.createElement('section');
      bad.id = 'nj-job-history';
      bad.style.cssText = 'margin:24px 0 8px;padding:10px 12px;border:1px solid var(--line2);' +
        'border-radius:8px;background:var(--head,var(--card2));color:var(--sem-danger)';
      bad.textContent = '作业历史不可用：/static/job_history.js 未加载（404 或脚本被拦），' +
        '无法判断「失败是刚刚还是 3 天前」。刷新页面后仍如此请检查该文件是否存在。';
      (document.querySelector('main') || document.body).appendChild(bad);
      return;
    }
    var sum = lib.summarize(d && d.last_by_action, (d && d.actions) || [], Date.now());
    var jobs = (d && d.jobs) || [];

    var TONE = {
      ok: 'var(--sem-ok)', danger: 'var(--sem-danger)', warn: 'var(--sem-warn)',
      info: 'var(--t2)', t3: 'var(--t3)'
    };

    var rows = sum.rows.map(function (r) {
      var line = '<tr data-action="' + lib.esc(r.action) + '">' +
        '<td><code>' + lib.esc(r.action) + '</code></td>' +
        '<td><b style="color:' + (TONE[r.tone] || 'var(--t3)') + '">' + lib.esc(r.status) + '</b>' +
        (r.stale ? ' <span style="color:var(--sem-warn)">·陈旧</span>' : '') + '</td>' +
        '<td>' + (r.exit_code === null ? '-' : lib.esc(String(r.exit_code))) + '</td>' +
        '<td>' + lib.esc(r.started_at || '-') + '<div style="opacity:.65;font-size:12px">' +
        lib.esc(r.age_text) + '</div></td>' +
        '<td style="opacity:.7">' + lib.esc(r.job_id || '-') + '</td></tr>';
      if (r.note) {
        var col = r.tone === 'danger' ? 'var(--sem-danger)'
          : (r.tone === 'warn' ? 'var(--sem-warn)' : 'var(--t3)');
        line += '<tr><td colspan="5" style="padding-left:18px;color:' + col + ';font-size:13px">' +
          lib.esc(r.note) +
          (r.fail_count > 1 ? '（该动作历史失败 ' + r.fail_count + ' 次）' : '') + '</td></tr>';
      }
      if (r.tone === 'danger' && r.job_id) {
        line += '<tr><td colspan="5" style="padding-left:18px">' +
          '<pre data-log-for="' + lib.esc(r.job_id) + '" style="white-space:pre-wrap;margin:4px 0;' +
          'max-height:220px;overflow:auto;opacity:.85;font-size:12px">日志读取中…</pre></td></tr>';
      }
      return line;
    }).join('');

    var box = document.createElement('section');
    box.id = 'nj-job-history';
    box.setAttribute('data-src', '/api/job');
    box.style.cssText = 'margin:24px 0 8px;padding:10px 12px;border:1px solid var(--line2);' +
      'border-radius:8px;background:var(--head,var(--card2))';
    box.innerHTML = '<details' + (sum.open ? ' open' : '') + '>' +
      '<summary style="cursor:pointer">作业历史（13 个动作的最近一次）' +
      '<span style="color:' + (sum.n_fail ? 'var(--sem-danger)' : 'var(--t3)') + '">' +
      lib.esc(lib.headline(sum)) + '</span></summary>' +
      '<table style="width:100%;border-collapse:collapse;margin-top:8px;font-size:13px">' +
      '<thead><tr style="text-align:left;opacity:.7"><th>动作</th><th>状态</th>' +
      '<th>exit_code</th><th>开始时间 / 距今</th><th>job_id</th></tr></thead>' +
      '<tbody>' + rows + '</tbody></table>' +
      '<div style="opacity:.6;margin-top:6px">数据源 GET /api/job（13 动作 + 每动作最近一次 + ' +
      '最近一次成功）；「陈旧」= 非成功状态且距今 &gt; ' + lib.STALE_HOURS + ' 小时，' +
      '表示此后未再运行，不等于此刻在坏。</div>' +
      '</details>';
    var host = document.querySelector('main') || document.body;
    host.appendChild(box);

    // 失败作业补日志：只补真故障（danger），rejected 不补 —— 它不是故障，日志没意义。
    var want = sum.rows.filter(function (r) {
      return r.tone === 'danger' && r.job_id;
    }).slice(0, 3);
    want.forEach(function (r) {
      fetch('/api/job/' + encodeURIComponent(r.job_id), { headers: { 'Accept': 'application/json' } })
        .then(function (resp) { return resp.json(); })
        .then(function (dd) {
          var pre = box.querySelector('pre[data-log-for="' + r.job_id + '"]');
          if (!pre) return;
          var txt = (dd && (dd.log_tail || dd.error_summary)) || '（该作业没有日志内容）';
          pre.textContent = String(txt).split('\n').slice(0, 20).join('\n');
        }, function () { /* 读不到日志不影响历史表本身 */ });
    });
  }

  function loadJobHistory() {
    if (typeof fetch !== 'function') return;
    fetch('/api/job', { headers: { 'Accept': 'application/json' } })
      .then(function (r) { return r.json(); })
      .then(function (d) { paintJobHistory(d); },
        function () { /* 服务不可达：不弹错，页面照常 */ });
  }

  function mount() {
    buildNav();
    // M4：13 个动作已全部接通 POST /api/job/<action>，顶部「N 个动作没有 HTTP 入口」
    // 横幅已删除，不再请求 /api/meta/not_wired（该清单现在恒为 0 条）。
    // 窗口变窄/变宽时按同一规则重新判断——但用户手工点过就尊重手工选择，不再自动翻转
    var rsTimer = null;
    global.addEventListener('resize', function () {
      if (rsTimer) global.clearTimeout(rsTimer);
      rsTimer = global.setTimeout(function () {
        var manual = null;
        try { manual = global.localStorage.getItem(PREF_KEY); } catch (e) { manual = null; }
        if (manual !== null) return;
        applyCollapsed((global.innerWidth || 1440) < 1180);
      }, 160);
    });
    // 任何漏网的 promise 拒绝都不许变成未捕获异常（断网下页面也要活着）
    global.addEventListener('unhandledrejection', function (ev) {
      ev.preventDefault();
      if (global.console && console.warn) console.warn('[ui] 未处理的异步失败（已拦截）', ev.reason);
    });
    loadJobHistory();
  }

  var UI = {
    NAV: NAV,
    esc: esc,
    dash: dash,
    has: has,
    int: int,
    fixed: fixed,
    api: api,
    ApiError: ApiError,
    errorHtml: errorHtml,
    emptyHtml: emptyHtml,
    loadingHtml: loadingHtml,
    renderError: renderError,
    enums: enums,
    enumItems: enumItems,
    enumLabel: enumLabel,
    badge: badge,
    fillSelect: fillSelect,
    hash: hash,
    toast: toast,
    confirmDanger: confirmDanger,
    mount: mount,
    state: state,
    currentKey: currentKey
  };

  // 「问 dsh」内联对话条：全站共享，由导航统一加载。
  // 放在这里而不是每页 <script>：八个页面各加一遍必然漏，而且以后加屏还得记得加。
  //
  // 2026-11-19 改版：浮层 → 按页内联。PAGE_ASK_SLOT 是「哪个页面把对话块放在哪」的
  // 唯一真源。页面里写 <div data-ask-slot="KEY"></div> 即可；KEY 不在此表或槽位不存在时，
  // ask_widget.js 会回退到 <main> 末尾，保证不会因为漏写而整块消失。
  var PAGE_ASK_SLOT = {
    '/': 'overview',        // 总览：今日状态讲完之后
    '/a': 'mining',         // 因子挖掘：任务列表上方（先问再建任务）
    '/b': 'convert',        // 公式转换：公式输入框下面（翻译结果旁直接追问）
    '/c': 'pitch',          // 盘感转策略：策略类型之后（转译时最需要问）
    '/d': 'risk',           // 风控网关：四组参数之前（改闸门前先问清连锁）
    '/e': 'review',         // 绩效复盘：导入记账之后（看完结果再问归因）
    '/params': 'params',    // 参数台：数据溯源之后、参数网格之前
    '/admin': 'admin',      // 控制台：巡检之前（排障第一站）
    '/help': 'help'         // 说明页：术语表之后（问「这词什么意思」）
  };

  function loadAsk() {
    if (document.getElementById('nj-ask-loader')) return;
    // 把本页该用的槽位名交给 ask_widget.js，避免两个文件各维护一份映射
    var p = (location.pathname || '/').replace(/\/+$/, '') || '/';
    global.__njAskSlot = PAGE_ASK_SLOT[p] || PAGE_ASK_SLOT[p + '/'] || '';
    var s = document.createElement('script');
    s.id = 'nj-ask-loader';
    s.src = '/static/ask_widget.js';
    s.defer = true;
    document.head.appendChild(s);
  }

  // HR-67 皮肤：挂在这里而不是让 11 个页面各加一行 <script>——
  // 少一个页面漏加就少一屏能换肤，而"漏了哪一页"没有任何检查能发现。
  function loadTheme() {
    if (document.getElementById('nj-theme-loader')) return;
    var s = document.createElement('script');
    s.id = 'nj-theme-loader';
    s.src = '/static/theme_switch.js';
    s.defer = true;
    document.head.appendChild(s);
  }

  global.UI = UI;
  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', mount);
    } else {
      mount();
    }
    /* loadAsk();  [OFFLINE: 关闭，见 tools/build.py] */
    /* loadTheme();  [OFFLINE: 关闭，见 tools/build.py] */
  }
})(typeof window !== 'undefined' ? window : this);
