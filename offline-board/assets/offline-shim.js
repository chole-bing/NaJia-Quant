/* ============================================================================
   离线版 fetch 拦截层（offline-shim.js）
   ----------------------------------------------------------------------------
   为什么要有这一层：看板页面的每一块数据都来自 fetch('/api/xxx')。离线版要
   能被双击打开（file://），既没有服务端、也不允许 file:// 下发起同源请求，
   所以把 /api/* 的读取重定向到 assets/snapshot.js 里的静态快照。

   为什么是拦截 fetch 而不是改页面：页面里 /api/ 调用散落在 overview.html 内联
   脚本、nav_common.js、probe_banner.js、job_history.js 四处，逐个改必然漏；
   拦截一处的语义等价于「把服务端搬到本地」，页面代码零改动，也就不会和线上
   版本分叉。

   三条铁律（改这个文件时必须守住）：
     1. **返回服务端原始信封**。快照里存的就是 {ok, endpoint, data, ...}，这里
        原样吐出去；api() 在 nav_common.js 里做 .data 解包，行为与在线逐字节一致。
     2. **不许编数据**。路径不在快照里就返回明确失败（503 + 说明缺什么），让页面
        走它自己的「无法判定」分支。离线版宁可显示"取不到"，也不能显示假数。
     3. **写操作不许假装成功**（/api/pref 除外，它只是主题偏好，落 localStorage
        就够）。假装成功的后果是用户以为改了，刷新后它又变回去。
   ========================================================================== */
(function () {
  'use strict';

  var SNAP = window.__NJ_SNAP__ || {};
  var SNAP_AT = window.__NJ_SNAP_AT__ || '未知时间';
  var realFetch = window.fetch ? window.fetch.bind(window) : null;

  /* POST 里只有「主题偏好」值得模拟成功：页面已经先写 localStorage，
     服务端那份只是跨设备同步，离线时没有意义，报错反而会让换肤流程弹红条。 */
  var WRITE_OK = { '/api/pref': true };

  function normPath(url) {
    var u = String(url || '');
    u = u.replace(/^[a-z]+:\/\/[^/]*/i, '');   // 去 origin（含 file://）
    u = u.split('#')[0].split('?')[0];         // 去 hash / query
    if (u.charAt(0) !== '/') u = '/' + u;
    return u;
  }

  function makeResponse(payload, status) {
    var text = JSON.stringify(payload);
    return {
      ok: status >= 200 && status < 300,
      status: status,
      statusText: status === 503 ? 'Offline Snapshot Miss' : 'OK',
      url: '',
      headers: {
        get: function (k) {
          return String(k).toLowerCase() === 'content-type' ? 'application/json; charset=utf-8' : null;
        }
      },
      text: function () { return Promise.resolve(text); },
      json: function () { return Promise.resolve(JSON.parse(text)); },
      clone: function () { return makeResponse(payload, status); }
    };
  }

  function offlineMiss(path, method) {
    return makeResponse({
      ok: false,
      endpoint: path,
      method: method,
      source: 'offline-snapshot',
      offline: true,
      http: 503,
      error: {
        code: 'OFFLINE_SNAPSHOT_MISS',
        message: '离线快照没有这个接口：' + path,
        detail: '快照时间 ' + SNAP_AT + '。离线版只含总览所需数据；' +
                '要含更多接口请回到项目里跑 tools/build.py（会把 ENDPOINTS 全部重抓）。'
      }
    }, 503);
  }

  window.fetch = function (input, init) {
    var url = (typeof input === 'string') ? input
      : (input && input.url) ? input.url
        : String(input);
    var method = ((init && init.method) || (input && input.method) || 'GET').toUpperCase();
    var path = normPath(url);

    // 非 /api/ 的请求（主题字体、图标等）仍走真 fetch；file:// 下失败是预期内的
    if (path.indexOf('/api/') !== 0) {
      if (realFetch) return realFetch(input, init);
      return Promise.reject(new Error('离线版：非 /api/ 请求且无原生 fetch'));
    }

    if (method === 'GET' && Object.prototype.hasOwnProperty.call(SNAP, path)) {
      return Promise.resolve(makeResponse(SNAP[path], 200));
    }

    if (method !== 'GET' && WRITE_OK[path]) {
      return Promise.resolve(makeResponse({
        ok: true, endpoint: path, method: method, source: 'offline-snapshot',
        offline: true, data: { saved: false, note: '离线版不落盘，仅本机 localStorage 生效' }
      }, 200));
    }

    return Promise.resolve(offlineMiss(path, method));
  };

  // 排障用：控制台里 window.__NJ_OFFLINE__ 能看到快照覆盖了哪些接口
  window.__NJ_OFFLINE__ = {
    snapshotAt: SNAP_AT,
    endpoints: Object.keys(SNAP).sort(),
    has: function (p) { return Object.prototype.hasOwnProperty.call(SNAP, normPath(p)); }
  };
})();
