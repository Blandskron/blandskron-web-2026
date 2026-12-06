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

  var katexBase = "https://cdn.jsdelivr.net/npm/katex@0.19.1/dist/";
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
  stylesheet.integrity = "sha384-WwGtaC6ywCHxA5cstpj/3+xIZvTez8dq2IcBQaXRkenHZ7FVVq1ZROtURwfbtTlG";
  stylesheet.crossOrigin = "anonymous";
  stylesheet.onload = function () {
    mathStylesReady = true;
    renderMath();
  };
  document.head.appendChild(stylesheet);

  var loadScript = function (source, integrity, onLoad) {
    var script = document.createElement("script");
    script.src = source;
    script.integrity = integrity;
    script.crossOrigin = "anonymous";
    script.defer = true;
    script.onload = onLoad;
    document.body.appendChild(script);
  };

  loadScript(katexBase + "katex.min.js", "sha384-a1WQdjRj162i159OYq041X6I4K8NenkrI09LlPmiHg0YOb7CR+wJOraXwK9abpnE", function () {
    loadScript(katexBase + "contrib/auto-render.min.js", "sha384-bjyGPfbij8/NDKJhSGZNP/khQVgtHUE5exjm4Ydllo42FwIgYsdLO2lXGmRBf5Mz", renderMath);
  });
}());
