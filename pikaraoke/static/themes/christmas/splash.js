/*
 * Christmas theme – splash screen overlay.
 *
 * - soft warm vignette
 * - a swagged string of twinkling fairy lights along the top edge
 * - light, slow snowfall (canvas; paused while a song is playing)
 * - a low snow drift along the bottom edge
 */
(function () {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";
  const BULB_COLORS = ["#ff4d5e", "#ffd36b", "#4fd68a", "#fff2c9", "#ff9e4a", "#7cc8ff"];

  function svg(tag, attrs) {
    const el = document.createElementNS(SVG_NS, tag);
    for (const k in attrs) el.setAttribute(k, attrs[k]);
    return el;
  }

  // ---------------------------------------------------------------- lights
  function buildLights(container) {
    const width = window.innerWidth;
    const swagWidth = Math.max(220, Math.min(340, width / 6));
    const swags = Math.max(2, Math.round(width / swagWidth));
    const sw = width / swags;
    const sag = Math.min(70, sw * 0.22);
    const top = 16; // leave room so the wire's anchor points aren't cut off by the screen edge
    const height = top + sag + 30;

    const root = svg("svg", {
      class: "xmas-lights",
      width: width,
      height: height,
      viewBox: `0 0 ${width} ${height}`,
    });

    const defs = svg("defs", {});
    BULB_COLORS.forEach((c, i) => {
      const g = svg("radialGradient", { id: `xmas-bulb-${i}`, cx: "40%", cy: "35%", r: "70%" });
      g.appendChild(svg("stop", { offset: "0", "stop-color": "#ffffff", "stop-opacity": "0.95" }));
      g.appendChild(svg("stop", { offset: "0.35", "stop-color": c }));
      g.appendChild(svg("stop", { offset: "1", "stop-color": c, "stop-opacity": "0.85" }));
      defs.appendChild(g);
    });
    root.appendChild(defs);

    // Wire: one quadratic swag per segment
    let d = `M0 ${top}`;
    for (let i = 0; i < swags; i++) {
      const x0 = i * sw;
      d += ` Q${x0 + sw / 2} ${top + sag * 2} ${x0 + sw} ${top}`;
    }
    root.appendChild(svg("path", { d, fill: "none", stroke: "#1e3a29", "stroke-width": 2, "stroke-linecap": "round" }));

    // Bulbs along each swag
    const perSwag = Math.max(5, Math.round(sw / 42));
    let n = 0;
    for (let i = 0; i < swags; i++) {
      const x0 = i * sw;
      for (let j = 1; j < perSwag; j++) {
        const t = j / perSwag;
        const x = x0 + sw * t;
        const y = top + 4 * sag * t * (1 - t); // quadratic bezier with control point at top + 2*sag
        const slope = (4 * sag * (1 - 2 * t)) / sw; // dy/dx of the wire
        const angle = (Math.atan(slope) * 180) / Math.PI;
        const colorIdx = n % BULB_COLORS.length;
        const color = BULB_COLORS[colorIdx];
        const twinkle = (2.2 + Math.random() * 2.6).toFixed(2) + "s";
        const delay = (-Math.random() * 5).toFixed(2) + "s";

        const g = svg("g", { transform: `translate(${x.toFixed(1)} ${y.toFixed(1)}) rotate(${angle.toFixed(1)})` });
        g.style.setProperty("--twinkle", twinkle);
        g.style.setProperty("--delay", delay);
        const glow = svg("circle", { class: "glow", cx: 0, cy: 14, r: 15, fill: color });
        glow.style.setProperty("--twinkle", twinkle);
        glow.style.setProperty("--delay", delay);
        g.appendChild(glow);
        g.appendChild(svg("rect", { x: -3, y: -1, width: 6, height: 6, rx: 1.2, fill: "#2b3a31" }));
        const bulb = svg("ellipse", { class: "bulb", cx: 0, cy: 12, rx: 5, ry: 8, fill: `url(#xmas-bulb-${colorIdx})` });
        bulb.style.setProperty("--twinkle", twinkle);
        bulb.style.setProperty("--delay", delay);
        g.appendChild(bulb);
        root.appendChild(g);
        n++;
      }
    }
    container.appendChild(root);
    return root;
  }

  // ----------------------------------------------------------------- drift
  function buildDrift(container) {
    const root = svg("svg", { class: "xmas-drift", viewBox: "0 0 1000 100", preserveAspectRatio: "none" });
    const defs = svg("defs", {});
    const grad = svg("linearGradient", { id: "xmas-drift-fill", x1: 0, y1: 0, x2: 0, y2: 1 });
    grad.appendChild(svg("stop", { offset: "0", "stop-color": "#eef5ff", "stop-opacity": "0.75" }));
    grad.appendChild(svg("stop", { offset: "1", "stop-color": "#ffffff", "stop-opacity": "0.95" }));
    defs.appendChild(grad);
    const back = svg("linearGradient", { id: "xmas-drift-back", x1: 0, y1: 0, x2: 0, y2: 1 });
    back.appendChild(svg("stop", { offset: "0", "stop-color": "#c9d9ee", "stop-opacity": "0.35" }));
    back.appendChild(svg("stop", { offset: "1", "stop-color": "#dfe9f7", "stop-opacity": "0.6" }));
    defs.appendChild(back);
    root.appendChild(defs);
    root.appendChild(
      svg("path", {
        d: "M0 55 C120 30 220 62 340 46 S560 22 700 44 S900 34 1000 40 L1000 100 L0 100 Z",
        fill: "url(#xmas-drift-back)",
      })
    );
    root.appendChild(
      svg("path", {
        d: "M0 72 C90 58 180 80 290 70 S480 50 620 66 S830 78 1000 60 L1000 100 L0 100 Z",
        fill: "url(#xmas-drift-fill)",
      })
    );
    container.appendChild(root);
    return root;
  }

  // ------------------------------------------------------------------ snow
  function createSnow(container, reducedMotion) {
    const canvas = document.createElement("canvas");
    canvas.className = "xmas-snow";
    container.appendChild(canvas);
    const ctx = canvas.getContext("2d");
    const videoContainer = document.getElementById("video-container");

    let w = 0;
    let h = 0;
    let flakes = [];
    let raf = null;
    let last = 0;

    function makeFlake(randomY) {
      const depth = Math.random(); // 0 = far, 1 = near
      return {
        x: Math.random() * w,
        y: randomY ? Math.random() * h : -10,
        r: 0.8 + depth * 2.6,
        speed: 12 + depth * 38, // px / second
        drift: 6 + Math.random() * 14,
        phase: Math.random() * Math.PI * 2,
        freq: 0.2 + Math.random() * 0.5,
        alpha: 0.35 + depth * 0.5,
      };
    }

    function resize() {
      w = canvas.width = window.innerWidth;
      h = canvas.height = window.innerHeight;
      const target = Math.round(Math.min(110, (w * h) / 18000) * (reducedMotion ? 0.4 : 1));
      flakes = Array.from({ length: target }, () => makeFlake(true));
    }

    function songIsPlaying() {
      return videoContainer && videoContainer.style.display !== "none" && videoContainer.offsetParent !== null;
    }

    function render(now, dt) {
      ctx.clearRect(0, 0, w, h);
      ctx.fillStyle = "#ffffff";
      const t = now / 1000;
      for (const f of flakes) {
        f.y += f.speed * dt;
        const x = f.x + Math.sin(t * f.freq + f.phase) * f.drift;
        if (f.y - f.r > h) Object.assign(f, makeFlake(false));
        ctx.globalAlpha = f.alpha;
        ctx.beginPath();
        ctx.arc(x, f.y, f.r, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.globalAlpha = 1;
    }

    function loop(now) {
      raf = requestAnimationFrame(loop);
      const dt = Math.min(0.1, (now - (last || now)) / 1000);
      last = now;
      // Hidden behind the karaoke video: skip work to keep weak devices (Raspberry Pi) cool.
      if (document.hidden || songIsPlaying()) return;
      render(now, dt);
    }

    resize();
    if (reducedMotion) {
      render(0, 0); // static dusting of snow instead of animation
    } else {
      raf = requestAnimationFrame(loop);
    }

    return {
      resize() {
        resize();
        if (reducedMotion) render(0, 0);
      },
      stop() {
        if (raf) cancelAnimationFrame(raf);
        raf = null;
      },
    };
  }

  // ----------------------------------------------------------------- mount
  let snow = null;
  let lights = null;
  let layerRef = null;
  let resizeTimer = null;

  function onResize() {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      if (snow) snow.resize();
      if (lights && layerRef) {
        const next = buildLights(layerRef);
        lights.replaceWith(next);
        lights = next;
      }
    }, 200);
  }

  PikaraokeTheme.register("christmas", {
    mount(layer, ctx) {
      layerRef = layer;
      const vignette = document.createElement("div");
      vignette.className = "xmas-vignette";
      layer.appendChild(vignette);
      snow = createSnow(layer, ctx.reducedMotion);
      buildDrift(layer);
      lights = buildLights(layer);
      window.addEventListener("resize", onResize);
    },
    unmount() {
      window.removeEventListener("resize", onResize);
      clearTimeout(resizeTimer);
      if (snow) snow.stop();
      snow = lights = layerRef = null;
    },
  });
})();
