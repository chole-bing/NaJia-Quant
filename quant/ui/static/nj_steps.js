<script>
/* NJ-STEPS：页头面包屑/链路文案 → 胶囊步骤条（无依赖，无匹配则不动 DOM） */
(function () {
  if (window.__NJ_STEPS__) return; window.__NJ_STEPS__ = 1;
  function build(el, chain) {
    var t = (el.textContent || '').trim();
    var m = t.match(/^([^：]{2,14})：(.+)$/);
    if (!m) return;
    var parts = m[2].split('→').map(function (s) { return s.trim(); }).filter(Boolean);
    if (parts.length < 3) return;
    var ph = el.closest('.page-head'); if (!ph) return;
    var w = document.createElement('div');
    w.className = 'nj-steps' + (chain ? ' nj-steps--chain' : '');
    w.setAttribute('role', 'list');
    var lab = document.createElement('span');
    lab.className = 'nj-steps__label';
    lab.textContent = m[1];
    w.appendChild(lab);
    parts.forEach(function (s2, i) {
      var st = document.createElement('span');
      st.className = 'nj-step'; st.setAttribute('role', 'listitem'); st.title = s2;
      var n = document.createElement('i'); n.textContent = String(i + 1);
      st.appendChild(n); st.appendChild(document.createTextNode(s2));
      w.appendChild(st);
    });
    ph.appendChild(w);
    el.style.display = 'none';
  }
  Array.prototype.forEach.call(document.querySelectorAll('.page-head .crumb'), function (el) { build(el, false); });
  Array.prototype.forEach.call(document.querySelectorAll('.page-head p'), function (el) {
    if (el.children.length === 0 && (el.textContent || '').indexOf('→') >= 0) build(el, true);
  });
})();
</script>
