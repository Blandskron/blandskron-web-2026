(function () {
  "use strict";

  var article = document.querySelector(".blog-content");
  if (!article) return;

  var math = /\$\$[\s\S]+?\$\$|\$(?:\\.|[^$\\\n])+\$/;
  var walker = document.createTreeWalker(article, NodeFilter.SHOW_TEXT, {
    acceptNode: function (node) {
      return node.parentElement.closest("pre, code, script, style, noscript, textarea, option")
        ? NodeFilter.FILTER_REJECT
        : NodeFilter.FILTER_ACCEPT;
    }
  });
  var textNode;
  while ((textNode = walker.nextNode()) && !math.test(textNode.nodeValue)) {}
  if (!textNode) return;

  var katexBase = "https://cdn.jsdelivr.net/npm/katex@0.16.8/dist/";
  var mathStylesReady = false;
  var renderMath = function () {
    if (!mathStylesReady || typeof window.renderMathInElement !== "function") return;
    window.renderMathInElement(article, {
      delimiters: [
        { left: "$$", right: "$$", display: true },
        { left: "$", right: "$", display: false }
      ]
    });
    article.querySelectorAll(".katex-display").forEach(function (formula) {
      formula.tabIndex = 0;
    });
  };
  var stylesheet = document.createElement("link");
  stylesheet.rel = "stylesheet";
  stylesheet.href = katexBase + "katex.min.css";
  stylesheet.onload = function () {
    mathStylesReady = true;
    renderMath();
  };
  document.head.appendChild(stylesheet);

  var loadScript = function (source, onLoad) {
    var script = document.createElement("script");
    script.src = source;
    script.defer = true;
    script.onload = onLoad;
    document.body.appendChild(script);
  };

  loadScript(katexBase + "katex.min.js", function () {
    loadScript(katexBase + "contrib/auto-render.min.js", renderMath);
  });
}());
