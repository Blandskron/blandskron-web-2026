(function () {
  "use strict";

  const storageKey = "blandskron-theme";
  const system = matchMedia("(prefers-color-scheme: light)");
  const root = document.documentElement;
  let preference = "system";
  let controls;

  function applyPreference(value) {
    preference = value === "light" || value === "dark" ? value : "system";
    const activeTheme = preference === "system" ? (system.matches ? "light" : "dark") : preference;
    root.dataset.theme = activeTheme;
    if (controls) {
      const label = activeTheme === "dark" ? "Cambiar al tema claro" : "Cambiar al tema oscuro";
      controls.toggle.setAttribute("aria-label", label);
      controls.toggle.title = label;
      controls.system.setAttribute("aria-pressed", String(preference === "system"));
    }
  }

  function savePreference(value) {
    applyPreference(value);
    try {
      localStorage.setItem(storageKey, preference);
    } catch {
      // The current page still supports switching if storage is unavailable.
    }
  }

  try {
    applyPreference(localStorage.getItem(storageKey));
  } catch {
    applyPreference("system");
  }

  system.addEventListener("change", () => {
    if (preference === "system") applyPreference(preference);
  });

  window.addEventListener("storage", event => {
    if (event.key === storageKey || event.key === null) applyPreference(event.newValue);
  });

  document.addEventListener("DOMContentLoaded", () => {
    const picker = document.querySelector("[data-theme-picker]");
    if (!picker) return;

    controls = {
      toggle: picker.querySelector("[data-theme-toggle]"),
      system: picker.querySelector("[data-theme-system]"),
    };
    applyPreference(preference);
    picker.hidden = false;
    controls.toggle.addEventListener("click", () => {
      savePreference(root.dataset.theme === "dark" ? "light" : "dark");
    });
    controls.system.addEventListener("click", () => savePreference("system"));
  }, { once: true });
}());
