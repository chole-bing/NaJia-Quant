/* 离线版统一换肤按钮（offline-theme.js）
 * ---------------------------------------------------------------------------
 * 为什么要它：线上由 theme_switch.js 给每页挂皮肤控件；离线版关掉了它（它从
 * /static/ 绝对路径加载，file:// 下必然 404）。这里用纯本地实现补上。
 *
 * overview.html 自带 #ov-theme 圆点，本脚本检测到就整段跳过，不会出现两套。
 * 其余九页由本脚本注入同一套按钮，保证美术在任意页都能切浅色看效果。
 *
 * 主题清单来自 snapshot.js 的 /api/theme/list（服务端原始信封），不硬编码 id；
 * 所以项目新增主题后，只要重跑 build.py 抓快照，这里自动多一个圆点。
 */
(function () {
  'use strict';

  function boot() {
    // 参数台自带完整换肤 UI（params.html 里的 THEMES + 切换函数），别塞第二套
    if (/(^|\/)params\.html?$/.test(String(location.pathname || ''))) return;
    var existing = document.getElementById('ov-theme');
    if (existing && existing.querySelector('button')) return;   // overview 自带

    var snap = window.__NJ_SNAP__ || {};
    var env = snap['/api/theme/list'] || {};
    var data = env.data || {};
    var themes = (data.themes || []).slice();
    if (!themes.length) return;                                 // 清单缺失就别画空条

    var PREVIEW = {
      ink: '#C9F16A', neon: '#A855F7', tool: '#4F46E5',
      paper: '#F5F2EA', ocean: '#2F6FD0'
    };

    var css = document.createElement('style');
    css.textContent =
      '#ov-theme{position:fixed;top:8px;right:12px;z-index:70;display:flex;align-items:center;gap:5px;' +
      'padding:4px 7px;border:1px solid var(--line2);border-radius:999px;' +
      'background:var(--bar-bg,var(--card));backdrop-filter:blur(8px);box-shadow:var(--shadow)}' +
      '#ov-theme .ts-label{font-size:10px;color:var(--t3);letter-spacing:.04em;margin-right:2px}' +
      '#ov-theme button{position:relative;width:24px;height:24px;padding:0;border-radius:50%;' +
      'cursor:pointer;border:1px solid var(--line2);font-size:0;line-height:0;color:transparent;' +
      'text-align:center;transition:transform .12s ease}' +
      '#ov-theme button::after{content:"";position:absolute;inset:2px;border-radius:50%;' +
      'border:1px solid rgba(0,0,0,.14);pointer-events:none}' +
      '#ov-theme button:hover{transform:scale(1.1)}' +
      '#ov-theme button[aria-pressed="true"]{border-color:var(--acc);box-shadow:0 0 0 2px var(--acc-a35)}';
    document.head.appendChild(css);

    var box = document.createElement('nav');
    box.id = 'ov-theme';
    box.setAttribute('aria-label', '风格选择');
    var label = document.createElement('span');
    label.className = 'ts-label';
    label.textContent = '风格';
    box.appendChild(label);

    var KEY = 'nj-ui-theme';
    var forced = null;
    try { forced = new URLSearchParams(location.search).get('theme'); } catch (e) { forced = null; }
    var saved = null;
    try { saved = localStorage.getItem(KEY); } catch (e) { saved = null; }

    function apply(id, remember) {
      var hit = themes.filter(function (t) { return t.id === id; })[0];
      if (!hit) return false;
      document.documentElement.setAttribute('data-theme', id);
      Array.prototype.forEach.call(box.querySelectorAll('button'), function (b) {
        b.setAttribute('aria-pressed', String(b.getAttribute('data-t') === id));
        b.title = (hit.label || id) + '（' + id + '）';
      });
      if (remember) { try { localStorage.setItem(KEY, id); } catch (e) {} }
      return true;
    }

    themes.forEach(function (t, i) {
      var b = document.createElement('button');
      b.type = 'button';
      b.setAttribute('data-t', t.id);
      b.setAttribute('aria-label', t.label || t.id);
      b.textContent = String(i + 1);
      b.style.background = PREVIEW[t.id] || (data.default ? '#888' : '#888');
      b.addEventListener('click', function () { apply(t.id, true); });
      box.appendChild(b);
    });
    document.body.appendChild(box);

    if (!apply(forced, false) && !apply(saved, false)) apply(data.default || 'ink', false);
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
