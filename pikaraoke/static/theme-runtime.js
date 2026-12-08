/*
 * Theme runtime for the splash screen.
 *
 * Theme scripts (themes/<id>/splash.js) register themselves with:
 *
 *   PikaraokeTheme.register("my-theme", {
 *     mount(layer, ctx) { ... },   // layer: full-screen, click-through <div>
 *     unmount() { ... }            // stop timers / animation frames
 *   });
 *
 * `ctx.assetUrl("images/foo.svg")` resolves a file inside the theme folder.
 * Assets can be swapped live via PikaraokeTheme.apply({theme, css, js, images}),
 * which is triggered by the "theme_changed" socket event.
 */
(function () {
  "use strict";

  let current = null; // { id, hooks }
  let activeTheme = "none";

  function layer() {
    let el = document.getElementById("theme-layer");
    if (!el) {
      el = document.createElement("div");
      el.id = "theme-layer";
      el.setAttribute("aria-hidden", "true");
      document.body.appendChild(el);
    }
    return el;
  }

  function ctxFor(id) {
    return {
      id,
      assetUrl: (path) => `/theme/${encodeURIComponent(id)}/${path}`,
      reducedMotion: window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches,
    };
  }

  function unmountCurrent() {
    if (current && current.hooks && typeof current.hooks.unmount === "function") {
      try {
        current.hooks.unmount();
      } catch (e) {
        console.error("Theme unmount failed", e);
      }
    }
    current = null;
    const el = document.getElementById("theme-layer");
    if (el) el.innerHTML = "";
  }

  function register(id, hooks) {
    if (id !== activeTheme) return; // stale script from a previous theme
    unmountCurrent();
    current = { id, hooks };
    if (hooks && typeof hooks.mount === "function") {
      try {
        hooks.mount(layer(), ctxFor(id));
      } catch (e) {
        console.error("Theme mount failed", e);
      }
    }
  }

  function apply(assets) {
    if (!assets) return;
    unmountCurrent();
    document.querySelectorAll("[data-theme-asset]").forEach((el) => el.remove());

    activeTheme = assets.theme || "none";
    document.documentElement.setAttribute("data-ui-theme", activeTheme);

    // Swap images a theme replaces (logo, favicon); restore defaults otherwise
    const images = assets.images || {};
    document.querySelectorAll("[data-theme-image]").forEach((el) => {
      const src = images[el.getAttribute("data-theme-image")] || el.getAttribute("data-default-src");
      if (!src) return;
      if (el.tagName === "LINK") el.href = src;
      else el.src = src;
    });

    (assets.css || []).forEach((href) => {
      const link = document.createElement("link");
      link.rel = "stylesheet";
      link.href = href;
      link.setAttribute("data-theme-asset", "");
      document.head.appendChild(link);
    });
    (assets.js || []).forEach((src) => {
      const script = document.createElement("script");
      script.src = src;
      script.setAttribute("data-theme-asset", "");
      document.head.appendChild(script);
    });
  }

  window.PikaraokeTheme = {
    register,
    apply,
    get active() {
      return activeTheme;
    },
    _setInitial(id) {
      activeTheme = id || "none";
    },
  };
})();
