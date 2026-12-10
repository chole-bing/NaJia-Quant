/* probe_banner.js · 把看板上那条 F 折减红灯改成「读真源」（内部编号）
 *
 * 为什么有它：overview.html / risk.html 的红灯横幅原先写死
 *   「dry 已持续 300 个交易日（校准期 60），超期 240」
 * 而 2026-12-01 实测真值是 311 / 251。注释却写着「数据源 P11」——
 * 这是最坏的一种假：它长得像读出来的。
 *
 * 规矩：
 *   1. 数字只来自 /api/probes/latest 返回的 facts 结构化字段；
 *   2. 取不到 / 字段缺 → 显式「无法判定 + 缺什么」，**不回落到写死的旧数**；
 *   3. render() 是纯函数，不碰 DOM，供 node 做四个反例。
 */
(function (root) {
  'use strict';

  function render(payload) {
    var d = payload || {};
    var b = d.banner;
    if (d.ok === false || !b) {
      var why = d.message || '接口没有返回横幅内容';
      return {
        tone: 'unknown',
        source: d.source || '未知',
        text: '【无法判定】F 折减状态：' + why + '（不显示任何数字）'
      };
    }
    var n = b.numbers;
    if (!n || typeof n.dry_days !== 'number' || typeof n.overdue !== 'number') {
      return {
        tone: 'unknown',
        source: d.source || '未知',
        text: '【无法判定】F 折减状态：探针没有给出结构化数字（facts），不拿中文里的数凑'
      };
    }
    return {
      tone: b.tone || 'unknown',
      source: d.source || '未知',
      text: String(b.text || '')
    };
  }

  var COLORS = { danger: '#8b1a1a', ok: '#14532d', unknown: '#4a4a1f' };

  function paint(el, out) {
    if (!el) { return; }
    el.textContent = out.text;
    el.style.background = COLORS[out.tone] || COLORS.unknown;
    el.setAttribute('data-tone', out.tone);
    el.setAttribute('data-source', out.source);
    el.setAttribute('title', '数据源：' + out.source + '（每轮由 scripts/run_probes.py 重写）');
  }

  function refresh() {
    var el = document.getElementById('nf65-f-red-banner');
    if (!el) { return; }
    fetch('/api/probes/latest', { cache: 'no-store' })
      .then(function (r) { return r.json(); })
      .then(function (d) { paint(el, render(d)); })
      .catch(function (e) {
        // 接口挂了也必须说人话：不知道就说不知道，别拿上一轮的数顶着。
        paint(el, {
          tone: 'unknown',
          source: '接口失败',
          text: '【无法判定】F 折减状态：/api/probes/latest 取不到（' + e.message + '），不显示任何数字'
        });
      });
  }

  root.ProbeBanner = { render: render, refresh: refresh, paint: paint };

  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', refresh);
    } else {
      refresh();
    }
  }
})(typeof window !== 'undefined' ? window : globalThis);
