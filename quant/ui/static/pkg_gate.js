/* B 屏「出包」前置闸门的文案纯函数（内部编号）。
 *
 * 为什么单独一个文件：这段逻辑原来写死在 convert.html 的静态 HTML 里，
 * 内容是「当前 0 个包可升级（b/packages 不存在）」——而 b/packages 里明明有包，
 * 页面于是每天在客户面前说一句假话。挪成纯函数后，三条分支可以被 node 直接测
 * （scripts/selftest_pkg_gate.mjs），不再靠「看截图觉得对」。
 *
 * 输入：/api/b/report 返回的 packages 数组（元素含 package_id / rank）
 * 输出：{hidden, cls, title, note}
 *   0 个包            → 横幅显示，danger，说「0 个」+ NO_PKG
 *   全部 official     → 横幅显示，danger，说「全部已是 official」+ ALL_OFFICIAL + 下一步
 *   有非 official     → 隐藏（有可升级对象，不打扰）
 *   列表读不到        → 由调用方处理（banner--warn，明说「未知不等于 0」）
 */
(function (root) {
  'use strict';

  function text(pkgs) {
    var list = (pkgs || []).filter(function (p) { return p && p.package_id; });
    if (!list.length) {
      return {
        hidden: false,
        cls: 'banner banner--danger',
        title: '当前 0 个包可升级（b/packages 下没有 package.json）',
        note: '点「出包」会前置返回 409（NO_PKG）+ 原因，不会起作业等 exit_code=3。'
      };
    }
    var official = list.filter(function (p) {
      return String(p.rank || '').toLowerCase() === 'official';
    });
    var ids = list.map(function (p) {
      return p.package_id + '(' + (p.rank || 'rank未知') + ')';
    }).join('、');
    if (official.length === list.length) {
      return {
        hidden: false,
        cls: 'banner banner--danger',
        title: '当前 ' + list.length + ' 个包全部已是 official，没有可升级对象',
        note: ids + '。点「出包」会返回 409（ALL_OFFICIAL）；下一步先跑 ①源码入库 → ②公式翻译 产出 draft 包，再出包。'
      };
    }
    return { hidden: true, cls: 'banner banner--danger', title: '', note: '' };
  }

  var api = { text: text };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  root.PkgGate = api;
})(typeof window !== 'undefined' ? window : globalThis);
