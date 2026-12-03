/* 纳佳量化工作台 · 导航与公共交互
 * 无构建、无第三方依赖、无业务计算。
 * 只做：导航渲染 / fetch 封装 / 枚举下发 / 徽章 / 空态 / 错误态（含重试）/ 格式化输出。
 * 约定：所有百分比与金额均由后端 presenter 预格式化，本文件不参与任何比值换算。
 */
(function (global) {
  'use strict';

  var NAV = [
    { href: '/', key: '', label: '总览', tag: '读' },
    { href: '/a', key: 'a', label: '因子挖掘', tag: 'A' },
    { href: '/b', key: 'b', label: '通达信转换', tag: 'B' },
    { href: '/c', key: 'c', label: '盘感转策略', tag: 'C' },
    { href: '/d', key: 'd', label: '风控网关', tag: 'D' },
    { href: '/e', key: 'e', label: '绩效复盘', tag: 'E' },
    { href: '/help', key: 'help', label: '说明', tag: '?' }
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

  function api(path, opts) {
    opts = opts || {};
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
        if (!res.ok) {
          var msg = (body && body.error && body.error.message) ? body.error.message : ('HTTP ' + res.status);
          throw new ApiError(res.status, msg, (body && body.error && body.error.detail) ? body.error.detail : text.slice(0, 300));
        }
        if (!body || body.ok !== true) {
          throw new ApiError(res.status, (body && body.error && body.error.message) || '返回结构不符合契约', text.slice(0, 300));
        }
        state.lastSource = body.source || 'unknown';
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
    return '<div class="empty fade-in">' +
      '<div class="empty__title">' + esc(o.title || '还没有数据') + '</div>' +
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

  /* ---------------- 导航 ---------------- */

  function currentKey() {
    var p = (global.location && global.location.pathname) || '/';
    p = p.replace(/\/+$/, '');
    if (p === '' || p === '/index.html') return '';
    if (p === '/help') return 'help';
    return p.replace(/^\//, '');
  }

  function buildNav() {
    var host = document.querySelector('[data-nav]');
    if (!host) return;
    var cur = currentKey();
    var links = NAV.map(function (n) {
      var on = (n.key === cur);
      return '<a class="nav__link" href="' + n.href + '"' + (on ? ' aria-current="page"' : '') + '>' +
        (n.tag && n.tag !== '读' ? '<span class="muted">' + esc(n.tag) + '</span>' : '') +
        '<span>' + esc(n.label) + '</span></a>';
    }).join('');
    host.innerHTML =
      '<a class="nav__brand" href="/">纳佳量化工作台 <small>七屏 · 本地</small></a>' +
      '<div class="nav__links">' + links + '</div>' +
      '<div class="nav__meta">' +
      '<span data-health>自检中…</span>' +
      '<span data-version>版本 暂无</span>' +
      '</div>';

    api('/api/meta/health').then(function (d) {
      var el = host.querySelector('[data-health]');
      if (el) el.innerHTML = d.stub_mode ? '桩数据模式' : '真实数据模式';
      var v = host.querySelector('[data-version]');
      if (v) v.textContent = '版本 ' + (d.version || '暂无');
      state.health = d;
    }, function () {
      var el = host.querySelector('[data-health]');
      if (el) el.textContent = '自检不可用';
      var v = host.querySelector('[data-version]');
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

  function mount() {
    buildNav();
    // 任何漏网的 promise 拒绝都不许变成未捕获异常（断网下页面也要活着）
    global.addEventListener('unhandledrejection', function (ev) {
      ev.preventDefault();
      if (global.console && console.warn) console.warn('[ui] 未处理的异步失败（已拦截）', ev.reason);
    });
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

  global.UI = UI;
  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', mount);
    } else {
      mount();
    }
  }
})(typeof window !== 'undefined' ? window : this);
