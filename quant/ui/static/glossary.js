/* 术语悬浮（BOARD-UNDERSTANDABILITY / 内部编号b）
 * 做什么：读 /static/glossary.json，在页面正文里给术语首次出现处加下划虚线 + 悬浮解释。
 * 为什么不改 HTML：术语会重复出现在很多页，逐页手写 span 一定会漂；这里只认 glossary.json 一份真源。
 * 安全边界：只处理文本节点，跳过 script/style/svg/a/code/pre/textarea/已有 data-term；
 *          每个术语每页最多替换一次；异步失败就静默不装饰（宁可没有悬浮，不许页面报错）。
 */
(function () {
  var SKIP = ["SCRIPT", "STYLE", "SVG", "A", "CODE", "PRE", "TEXTAREA", "INPUT", "BUTTON", "H1", "H2"];
  var MAX_PER_TERM = 1;

  function decorate(map) {
    var terms = Object.keys(map).sort(function (a, b) { return b.length - a.length; });
    if (!terms.length) return;
    var rx = new RegExp("(" + terms.map(function (t) {
      return t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    }).join("|") + ")", "g");
    var used = {};
    var walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, {
      acceptNode: function (n) {
        if (!n.nodeValue || !n.nodeValue.trim()) return NodeFilter.FILTER_REJECT;
        var p = n.parentNode;
        if (!p || SKIP.indexOf(p.tagName) >= 0 || p.hasAttribute("data-term")) return NodeFilter.FILTER_REJECT;
        return NodeFilter.FILTER_ACCEPT;
      }
    });
    var targets = [];
    var node;
    while ((node = walker.nextNode())) targets.push(node);

    targets.forEach(function (node) {
      var text = node.nodeValue;
      map && (rx.lastIndex = 0);
      if (!rx.test(text)) return;
      var frag = document.createDocumentFragment();
      var last = 0, m;
      rx.lastIndex = 0;
      while ((m = rx.exec(text)) !== null) {
        var term = m[1];
        if ((used[term] || 0) >= MAX_PER_TERM) continue;
        used[term] = (used[term] || 0) + 1;
        if (m.index > last) frag.appendChild(document.createTextNode(text.slice(last, m.index)));
        var span = document.createElement("span");
        span.setAttribute("data-term", term);
        span.className = "glossary-term";
        span.textContent = term;
        span.title = map[term].one_line;
        span.setAttribute("data-more", map[term].more);
        frag.appendChild(span);
        last = m.index + term.length;
      }
      if (last === 0) return;
      if (last < text.length) frag.appendChild(document.createTextNode(text.slice(last)));
      node.parentNode.replaceChild(frag, node);
    });

    var css = document.createElement("style");
    css.textContent = ".glossary-term{border-bottom:1px dashed currentColor;cursor:help}" +
      "#glossary-pop{position:fixed;z-index:9999;max-width:340px;padding:10px 12px;border-radius:8px;" +
      "background:#fff;color:#1f2328;border:1px solid #d0d7de;box-shadow:0 6px 20px rgba(0,0,0,.12);" +
      "font-size:13px;line-height:1.6;display:none}" +
      "#glossary-pop b{display:block;margin-bottom:4px}";
    document.head.appendChild(css);

    var pop = document.createElement("div");
    pop.id = "glossary-pop";
    document.body.appendChild(pop);
    document.addEventListener("mouseover", function (e) {
      var t = e.target.closest("[data-term]");
      if (!t) { pop.style.display = "none"; return; }
      pop.innerHTML = "<b></b><span></span>";
      pop.querySelector("b").textContent = t.getAttribute("data-term");
      pop.querySelector("span").textContent = t.getAttribute("data-more") || t.title;
      var r = t.getBoundingClientRect();
      pop.style.display = "block";
      pop.style.left = Math.max(8, Math.min(r.left, window.innerWidth - 356)) + "px";
      pop.style.top = (r.bottom + 6) + "px";
    });
  }

  function boot() {
    fetch("/static/glossary.json", { cache: "no-store" })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (!d || !d.terms) return;
        var map = {};
        d.terms.forEach(function (t) { if (t && t.term) map[t.term] = t; });
        decorate(map);
      })
      .catch(function () { /* 失败不装饰，绝不打断页面 */ });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
