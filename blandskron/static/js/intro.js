(function () {
  "use strict";

  const root = document.documentElement;
  if (!root.hasAttribute("data-intro-page") || location.hash ||
      !document.getElementById("intro-styles")?.sheet) return;

  const navigation = performance.getEntriesByType?.("navigation")[0];
  const sameSite = document.referrer && new URL(document.referrer).origin === location.origin;
  if (!navigation || navigation.type === "back_forward" ||
      (navigation.type !== "reload" && sameSite)) return;

  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
  if (!reducedMotion.matches && !window.CSS?.supports("mask-image", "url(logo.png)")) return;

  const logoUrl = document.currentScript.dataset.introLogo;
  if (!logoUrl) return;

  // Play the intro once per browser session; later visits load the page directly.
  const seenKey = "blandskron-intro-seen";
  try {
    if (sessionStorage.getItem(seenKey)) return;
  } catch (error) {
    // Storage may be blocked; the intro still plays.
  }

  const holdMs = 7000;
  const exitMs = 200;
  const logo = new Image();
  let intro;
  let frame;
  let holdTimer;
  let exitTimer;
  let watchdog = window.setTimeout(finish, 500);
  let locked = [];

  root.classList.add("intro-loading");
  window.addEventListener("keydown", handleKey, true);
  window.addEventListener("pagehide", finish);

  function finish() {
    root.classList.remove("intro-loading", "intro-active", "intro-leaving");
    if (intro) intro.hidden = true;
    locked.forEach(element => { element.inert = false; });
    window.clearTimeout(watchdog);
    window.clearTimeout(holdTimer);
    window.clearTimeout(exitTimer);
    window.cancelAnimationFrame(frame);
    logo.onload = null;
    logo.onerror = null;
    window.removeEventListener("keydown", handleKey, true);
    window.removeEventListener("pagehide", finish);
  }

  function handleKey(event) {
    if (event.key === "Escape") {
      event.preventDefault();
      finish();
    } else if (event.key === "Tab") {
      event.preventDefault();
    }
  }

  function reveal() {
    if (reducedMotion.matches) {
      finish();
      return;
    }

    // Keep the page inert during the short fade, when it can be seen again.
    locked = Array.from(document.body.children).filter(element => element !== intro && !element.inert);
    locked.forEach(element => { element.inert = true; });
    root.classList.replace("intro-active", "intro-leaving");
    exitTimer = window.setTimeout(finish, exitMs);
  }

  function showLogo() {
    intro = document.querySelector(".site-intro");
    if (!intro) {
      frame = window.requestAnimationFrame(showLogo);
      return;
    }

    intro.style.setProperty("--intro-hold", `${holdMs}ms`);
    intro.hidden = false;
    root.classList.replace("intro-loading", "intro-active");
    try {
      sessionStorage.setItem(seenKey, "1");
    } catch (error) {
      // Without storage the intro plays again on the next visit.
    }
    window.clearTimeout(watchdog);
    // Start the hold after the logo had a frame to paint. A watchdog also
    // releases the page if rendering callbacks are suspended.
    watchdog = window.setTimeout(finish, holdMs + exitMs + 100);
    frame = window.requestAnimationFrame(() => {
      frame = window.requestAnimationFrame(() => {
        holdTimer = window.setTimeout(reveal, holdMs);
      });
    });
  }

  logo.onload = showLogo;
  logo.onerror = finish;
  logo.src = logoUrl;
}());
