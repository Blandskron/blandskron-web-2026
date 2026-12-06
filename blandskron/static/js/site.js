// Shared site interactions. Kept outside templates so every page uses one source of truth.
(function () {
  "use strict";

  var reloadButton = document.querySelector("[data-reload-page]");
  if (reloadButton) reloadButton.addEventListener("click", function () { window.location.reload(); });

  if (document.documentElement.hasAttribute("data-intro-page")) {
    // Apply smooth scrolling to navigation initiated from the landing.
    document.addEventListener("click", function () {
      document.documentElement.classList.add("landing-smooth-scroll");
    }, { capture: true, once: true });
  }

  var heroPortraits = document.querySelector("[data-hero-portraits]");
  if (heroPortraits) {
    var portraits = heroPortraits.querySelectorAll("[data-portrait-slot]");
    var portraitMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    var portraitTimer;
    var introStates = ".intro-loading, .intro-active, .intro-leaving";
    var root = document.documentElement;

    function rotatePortraits() {
      portraits.forEach(function (portrait) {
        var slot = Number(portrait.dataset.portraitSlot);
        portrait.dataset.portraitSlot = slot === 1 ? portraits.length : slot - 1;
      });
    }

    function restartPortraitTimer() {
      window.clearInterval(portraitTimer);
      if (portraitMotion.matches || document.hidden || root.matches(introStates)) return;
      portraitTimer = window.setInterval(function () {
        if (!heroPortraits.matches(":focus-visible")) rotatePortraits();
      }, 3000);
    }

    heroPortraits.addEventListener("click", function () {
      rotatePortraits();
      restartPortraitTimer();
    });
    heroPortraits.disabled = false;
    portraitMotion.addEventListener("change", restartPortraitTimer);
    document.addEventListener("visibilitychange", restartPortraitTimer);
    if (root.matches(introStates)) {
      var introObserver = new MutationObserver(function () {
        if (root.matches(introStates)) return;
        introObserver.disconnect();
        restartPortraitTimer();
      });
      introObserver.observe(root, { attributes: true, attributeFilter: ["class"] });
    } else {
      restartPortraitTimer();
    }
  }


  var mobileButton = document.getElementById("mobileMenuBtn");
  var mobileMenu = document.getElementById("mobileMenu");
  if (mobileButton && mobileMenu) {
    var desktop = window.matchMedia("(min-width: 48rem)");
    var menuIsOpen = function () { return mobileButton.getAttribute("aria-expanded") === "true"; };
    var setMenuOpen = function (open) {
      mobileMenu.classList.toggle("hidden", !open);
      mobileButton.setAttribute("aria-expanded", String(open));
    };

    mobileButton.addEventListener("click", function () {
      setMenuOpen(!menuIsOpen());
    });

    document.addEventListener("keydown", function (event) {
      if (event.key !== "Escape" || !menuIsOpen()) return;
      event.preventDefault();
      setMenuOpen(false);
      mobileButton.focus();
    });

    function closeMenuFromOutside(event) {
      if (menuIsOpen() && !mobileMenu.contains(event.target) && !mobileButton.contains(event.target)) {
        setMenuOpen(false);
      }
    }

    document.addEventListener("click", closeMenuFromOutside);
    document.addEventListener("focusin", closeMenuFromOutside);
    desktop.addEventListener("change", function () {
      if (desktop.matches) setMenuOpen(false);
    });

    mobileMenu.addEventListener("click", function (event) {
      if (event.target.closest("a[href]")) setMenuOpen(false);
    });
  }

  document.addEventListener("click", function (event) {
    if (event.defaultPrevented || event.button || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    var link = event.target.closest("a[href]");
    if (!link || !link.hash || link.origin !== location.origin || link.pathname !== location.pathname ||
        link.search !== location.search || (link.target && link.target !== "_self")) return;

    var target = document.getElementById(link.hash.slice(1));
    if (!target) return;
    if (!target.hasAttribute("tabindex")) target.setAttribute("tabindex", "-1");
    target.focus({ preventScroll: true });
  });

  var flashWrap = document.getElementById("flashWrap");
  if (flashWrap) {
    var flashItems = flashWrap.querySelectorAll(".flash-item");
    if (flashItems.length) {
      window.setTimeout(function () {
        flashItems.forEach(function (item) {
          item.style.opacity = "0";
          item.style.transform = "translateY(-6px)";
        });
        window.setTimeout(function () { flashWrap.remove(); }, 600);
      }, 5000);
    }
  }

  var revealElements = document.querySelectorAll(".fade-up");
  if (revealElements.length) {
    var reveal = function (element) { element.classList.add("is-visible"); };
    var reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (reducedMotion || !("IntersectionObserver" in window)) {
      revealElements.forEach(reveal);
    } else {
      var observer = new IntersectionObserver(function (entries, currentObserver) {
        entries.forEach(function (entry) {
          if (!entry.isIntersecting) return;
          reveal(entry.target);
          currentObserver.unobserve(entry.target);
        });
      }, {
        // Tall articles can never reach a 12% intersection ratio. Any visible
        // portion is enough to activate the optional transform enhancement.
        threshold: 0,
        rootMargin: "0px 0px -36px 0px"
      });
      revealElements.forEach(function (element) { observer.observe(element); });

      // Keep the page usable if an observer callback is delayed by hydration,
      // syntax highlighting, math rendering, or a browser-specific issue.
      window.setTimeout(function () {
        revealElements.forEach(reveal);
      }, 1500);
    }
  }

  var statsFlow = document.querySelector(".stats-flow");
  if (statsFlow) {
    var statsViewport = statsFlow.querySelector(".stats-flow__viewport");
    var statsTrack = statsFlow.querySelector(".stats-flow__track");
    var statsMotion = window.matchMedia("(prefers-reduced-motion: no-preference)");
    var statsCopy = statsTrack.firstElementChild.cloneNode(true);
    statsCopy.setAttribute("aria-hidden", "true");
    statsCopy.inert = true;
    statsTrack.append(statsCopy);

    function syncStatsMotion() {
      statsFlow.toggleAttribute("data-carousel", statsMotion.matches);
      if (statsMotion.matches) {
        statsViewport.tabIndex = 0;
        statsViewport.setAttribute("role", "group");
        statsViewport.setAttribute("aria-label", "Carrusel de métricas");
        statsViewport.setAttribute("aria-description", "Pulsa Espacio para pausar o reanudar.");
      } else {
        statsViewport.removeAttribute("tabindex");
        statsViewport.removeAttribute("role");
        statsViewport.removeAttribute("aria-label");
        statsViewport.removeAttribute("aria-description");
      }
    }

    statsViewport.addEventListener("keydown", function (event) {
      if (event.key !== " " || !statsMotion.matches) return;
      event.preventDefault();
      if (!event.repeat) statsFlow.toggleAttribute("data-paused");
    });
    statsMotion.addEventListener("change", syncStatsMotion);
    syncStatsMotion();
  }

  var whatsapp = document.querySelector(".wa-float");
  if (whatsapp) {
    var header = document.getElementById("site-header");
    var controls = document.querySelectorAll([
      "main a[href]:not(.wa-float)", "main button:not([disabled])", "main input:not([type=hidden])",
      "main textarea", "main select", "footer a[href]",
    ].join(","));
    var placementFrame;

    function placeWhatsApp() {
      placementFrame = null;
      var style = getComputedStyle(whatsapp);
      var width = whatsapp.offsetWidth;
      var height = whatsapp.offsetHeight;
      if (!width || !height) return;

      var edge = Number.parseFloat(whatsapp.dataset.side === "left" ? style.left : style.right);
      var bottom = document.documentElement.clientHeight - Number.parseFloat(style.bottom);
      var right = document.documentElement.clientWidth - edge - width;
      var topLimit = header.getBoundingClientRect().bottom + 6;
      var rects = Array.from(controls).flatMap(function (control) {
        return Array.from(control.getClientRects());
      }).filter(function (rect) {
        return rect.width && rect.height && rect.bottom >= topLimit && rect.top <= bottom;
      }).sort(function (a, b) { return b.bottom - a.bottom; });

      function freeBottom(left) {
        return rects.reduce(function (y, rect) {
          if (rect.left < left + width + 6 && rect.right > left - 6 && rect.top < y + 6 && rect.bottom > y - height - 6) {
            return rect.top - 6;
          }
          return y;
        }, bottom);
      }

      var rightBottom = freeBottom(right);
      var leftBottom = rightBottom - height < topLimit ? freeBottom(edge) : -Infinity;
      var useLeft = leftBottom > rightBottom;
      whatsapp.dataset.side = useLeft ? "left" : "right";
      whatsapp.style.setProperty("--wa-lift", Math.max(0, bottom - Math.max(topLimit + height, useLeft ? leftBottom : rightBottom)) + "px");
    }

    function scheduleWhatsAppPlacement() {
      if (placementFrame == null) placementFrame = window.requestAnimationFrame(placeWhatsApp);
    }

    window.addEventListener("scroll", scheduleWhatsAppPlacement, { passive: true, capture: true });
    window.addEventListener("resize", scheduleWhatsAppPlacement);
    window.addEventListener("load", scheduleWhatsAppPlacement);
    document.addEventListener("click", scheduleWhatsAppPlacement);
    document.addEventListener("focusin", scheduleWhatsAppPlacement);
    scheduleWhatsAppPlacement();
  }

  var footerNavigation = document.querySelector(".footer-pill");
  if (footerNavigation && "IntersectionObserver" in window) {
    var footerMotion = window.matchMedia("(prefers-reduced-motion: no-preference)");
    var footerObserver = new IntersectionObserver(function (entries, observer) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        if (footerMotion.matches) entry.target.src = entry.target.dataset.footerAnimation;
        observer.unobserve(entry.target);
      });
    }, { threshold: 0.5 });

    if (footerMotion.matches) {
      footerNavigation.querySelectorAll("[data-footer-animation]").forEach(function (icon) {
        footerObserver.observe(icon);
      });
    }
  }
}());
