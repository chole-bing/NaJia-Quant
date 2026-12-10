/* 看板「作业历史」每行的展示纯函数（内部编号 · BOARD-STALE-FAILREG）。
 *
 * 为什么单独一个文件：这段判断原来在 nav_common.js 里内联，只做了一件事 ——
 * 按 action 取 started_at 最大的那条，然后 status 原样上色。于是有 3 个坑：
 *   ① 3 天前因 404 失败一次、之后再没跑过 → 界面永久红着，看不出「那是 3 天前」；
 *   ② `rejected`（跑批独占被拒 / 前置未满足）与 `failed`（真挂）同一个红 ——
 *      把「系统在正常拒绝并发」显示成「系统坏了」；
 *   ③ 没有任何「上次成功是什么时候」，所以读的人无法判断这条链现在还能不能用。
 * 挪成纯函数后，这些判断可以被 node 直接测（scripts/selftest_job_history.mjs），
 * 不再靠「看截图觉得对」。
 *
 * 输入：
 *   byAction  —— GET /api/job 的 `last_by_action`（每动作 {last, last_success_at,
 *                last_success_age_hours, fail_count, status_effective}）
 *   actions   —— 13 个动作名（保证没跑过的动作也有一行，而不是整行消失）
 *   nowMs     —— 当前毫秒（显式传入，方便测试固定时间）
 * 输出：
 *   {rows:[{action,status,tone,exit_code,started_at,age_text,age_hours,job_id,
 *           stale,note,last_success_text,fail_count}],
 *    n_fail, n_stale, n_rejected, open}
 *
 * tone 语义：ok / danger（真故障）/ warn（非故障但需注意）/ info（在跑）/ t3（无记录）
 */
(function (root) {
  'use strict';

  function esc(s) {
    return String(s === null || s === undefined ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function parseMs(iso) {
    if (!iso) return null;
    var t = Date.parse(String(iso));
    return isNaN(t) ? null : t;
  }

  function ageHours(iso, nowMs) {
    var t = parseMs(iso);
    if (t === null) return null;
    return (nowMs - t) / 3600000;
  }

  function ageText(h) {
    if (h === null || h === undefined) return '时间未知';
    if (h < 0) return '刚刚';
    if (h < 1) return Math.max(1, Math.round(h * 60)) + ' 分钟前';
    if (h < 24) return Math.round(h) + ' 小时前';
    return Math.round(h / 24) + ' 天前';
  }

  function toneOf(status) {
    var s = String(status || 'none');
    if (s === 'success') return 'ok';
    if (s === 'failed' || s === 'timeout') return 'danger';
    if (s === 'rejected') return 'warn';     // 前置未满足，不是故障
    if (s === 'stopped' || s === 'cancelled') return 'warn';
    if (s === 'running') return 'info';
    return 't3';
  }

  /** 陈旧阈值：非成功状态超过这么多小时 → 标「陈旧」。
   *  取 24 小时是因为看板一天至少被看一次；跨天还没人再跑过，就必须显式说
   *  「此后未再运行」，否则读的人会以为刚刚坏掉。 */
  var STALE_HOURS = 24;

  function noteOf(status, h, lastSuccessText) {
    var s = String(status || 'none');
    if (s === 'rejected') {
      return '前置条件未满足（跑批独占 / 参数不合），不是故障；' +
        (lastSuccessText ? '上次成功 ' + lastSuccessText : '本动作尚无成功记录');
    }
    if (s === 'failed' || s === 'timeout') {
      if (h !== null && h > STALE_HOURS) {
        return '陈旧失败：' + ageText(h) + '，此后未再运行；' +
          (lastSuccessText ? '上次成功 ' + lastSuccessText : '本动作从未成功过');
      }
      return '最近一次失败；' + (lastSuccessText ? '上次成功 ' + lastSuccessText : '本动作从未成功过');
    }
    if (s === 'success') return '';
    if (s === 'running') return '正在运行';
    if (s === 'none') return '从未运行过（没有任何作业记录）';
    return '';
  }

  function summarize(byAction, actions, nowMs) {
    var ba = byAction || {};
    var keys = [];
    (actions || []).forEach(function (a) { if (a && keys.indexOf(a) < 0) keys.push(a); });
    Object.keys(ba).forEach(function (a) { if (keys.indexOf(a) < 0) keys.push(a); });

    var rows = [];
    var nFail = 0, nStale = 0, nRejected = 0;
    keys.forEach(function (a) {
      var rec = ba[a] || {};
      var last = rec.last || {};
      var status = rec.status_effective || last.status || 'none';
      var h = ageHours(last.started_at, nowMs);
      var okH = (rec.last_success_age_hours === null || rec.last_success_age_hours === undefined)
        ? ageHours(rec.last_success_at, nowMs)
        : rec.last_success_age_hours;
      var okText = rec.last_success_at
        ? String(rec.last_success_at).replace('T', ' ').slice(0, 16) + '（' + ageText(okH) + '）'
        : '';
      var stale = (status !== 'success' && status !== 'running' && status !== 'none'
        && h !== null && h > STALE_HOURS);
      if (status === 'failed' || status === 'timeout') nFail += 1;
      if (stale) nStale += 1;
      if (status === 'rejected') nRejected += 1;
      rows.push({
        action: a,
        status: status,
        tone: toneOf(status),
        exit_code: (last.exit_code === undefined || last.exit_code === null) ? null : last.exit_code,
        started_at: last.started_at || null,
        age_hours: h === null ? null : Math.round(h * 10) / 10,
        age_text: last.started_at ? ageText(h) : '从未运行',
        job_id: last.job_id || null,
        stale: stale,
        fail_count: rec.fail_count || 0,
        last_success_text: okText,
        note: noteOf(status, h, okText)
      });
    });

    // 排序：需要人看的排前面 —— 陈旧失败 > 新鲜失败 > rejected > 其他非成功 > 成功 > 无记录
    var rank = function (r) {
      if (r.tone === 'danger' && r.stale) return 0;
      if (r.tone === 'danger') return 1;
      if (r.status === 'rejected') return 2;
      if (r.tone === 'warn') return 3;
      if (r.status === 'none') return 5;
      return 4;
    };
    rows.sort(function (x, y) {
      var d = rank(x) - rank(y);
      if (d !== 0) return d;
      return String(x.action) < String(y.action) ? -1 : 1;
    });

    return {
      rows: rows,
      n_fail: nFail,
      n_stale: nStale,
      n_rejected: nRejected,
      open: (nFail + nRejected) > 0
    };
  }

  /** 摘要文案：折叠状态下那一行。必须能一眼看出「几条真故障 / 几条陈旧」。 */
  function headline(sum) {
    var s = sum || {};
    if (!s.n_fail && !s.n_rejected) return '· 全部成功/无记录';
    var bits = [];
    if (s.n_fail) bits.push(s.n_fail + ' 个失败');
    if (s.n_stale) bits.push('其中 ' + s.n_stale + ' 个陈旧（>24h 未再运行）');
    if (s.n_rejected) bits.push(s.n_rejected + ' 个前置未满足（非故障）');
    return '· ' + bits.join('，');
  }

  var api = {
    summarize: summarize,
    headline: headline,
    ageText: ageText,
    toneOf: toneOf,
    esc: esc,
    STALE_HOURS: STALE_HOURS
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  root.NJJobHistory = api;
})(typeof window !== 'undefined' ? window : this);
