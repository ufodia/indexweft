// Two bundles of cubic curves share a moving seam. Draw in a fixed design
// space so the marks, labels and passing light stay attached on small screens.
(() => {
  "use strict";
  const canvas = document.querySelector("#weave");
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const button = document.querySelector("#motion");
  const reduce = matchMedia("(prefers-reduced-motion: reduce)");
  const tr = document.documentElement.lang === "tr";
  let playing = !reduce.matches, visible = false, frame = 0, time = 0, previous = 0;
  let scale = 1, compact = false;
  const {sin, cos, PI} = Math;
  const tau = 2 * PI;
  function paintGradient(stops) {
    const g = ctx.createLinearGradient(0, 0, 800, 0);
    stops.forEach(([position, color]) => g.addColorStop(position, color));
    return g;
  }

  function strand(u, mint) {
    const a = sin(time * .42);
    const b = cos(time * .38);
    const d = sin(PI * u);
    const p = new Path2D();
    if (mint) {
      p.moveTo(-12, 300 + 180*u);
      p.bezierCurveTo(173, 230 + 245*u + a*28, 261 - 112*u, 642 - 245*u,
        456 - 84*u, 491 - 199*u + d*42 + a*14);
      p.bezierCurveTo(620 - 100*u, 362 - 157*u + b*32, 623 + 29*u,
        4 + 383*u, 870, 119 + 269*u - a*30);
    } else {
      p.moveTo(-15, 468 + 65*u);
      p.bezierCurveTo(237 + 21*u, 551 - 390*u, 221 + 40*u, 152 + 192*u + a*25,
        398 + d*74 - 30*u, 103 + 262*u + a*18);
      p.bezierCurveTo(587 + d*20 - 97*u, 48 + 331*u + b*18,
        557 + 170*u, 674 - 415*u - a*60, 886, 417 - 394*u);
    }
    return p;
  }

  function bundle(mint, color) {
    const count = compact ? 54 : 78;
    ctx.strokeStyle = color;
    for (let i = 0; i <= count; i++) {
      const u = i / count;
      const path = strand(u, mint);
      ctx.globalAlpha = (.28 + .68 * (1 - u)**2) * (mint ? .83 : 1);
      ctx.lineWidth = compact ? 1.5 : 1.12;
      ctx.stroke(path);
      if (i % 4 === 0) {
        ctx.globalAlpha = .86;
        ctx.lineWidth = compact ? 3.2 : 2.4;
        ctx.setLineDash([.3, 11 + u*5]);
        ctx.lineDashOffset = -time * 4;
        ctx.stroke(path);
        ctx.setLineDash([]);
      }
      if (i % 17 === 0) {
        ctx.globalAlpha = .94;
        ctx.lineWidth = 2.2;
        ctx.setLineDash([36, 1210]);
        ctx.lineDashOffset = -(time * 86 + i * 103) % 1246;
        ctx.stroke(path);
        ctx.setLineDash([]);
      }
    }
    ctx.globalAlpha = 1;
  }

  function mark(x, y, label, dx, dy, tint) {
    const side = Math.sign(dx);
    const size = Math.min(23, Math.max(14, 12 / scale));
    ctx.font = size + "px Consolas, monospace";
    ctx.textBaseline = "middle";
    ctx.textAlign = side > 0 ? "left" : "right";
    ctx.strokeStyle = tint + "aa";
    ctx.lineWidth = Math.max(1, .7 / scale);
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.lineTo(x + dx * .68, y + dy);
    ctx.lineTo(x + dx, y + dy);
    ctx.stroke();
    ctx.fillStyle = "#dce6e0";
    ctx.fillText(label, x + dx + side*9, y + dy);
    const r = Math.max(4.5, 3 / scale);
    ctx.beginPath();
    ctx.arc(x, y, r*2.45, 0, tau);
    ctx.fillStyle = "#0c211cdd";
    ctx.fill();
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(x, y, r, 0, tau);
    ctx.fillStyle = tint;
    ctx.shadowBlur = 11;
    ctx.shadowColor = tint;
    ctx.fill();
    ctx.shadowBlur = 0;
  }

  function draw() {
    ctx.clearRect(0, 0, 800, 650);
    const glow = ctx.createRadialGradient(512, 300, 20, 512, 300, 353);
    glow.addColorStop(0, "#57864d21");
    glow.addColorStop(1, "#19372600");
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, 800, 650);
    ctx.fillStyle = "#93bfa141";
    for (let x = 130; x < 830; x += 32) {
      for (let y = 40; y < 630; y += 32) {
        const cross = (x-130)%160 === 0 && (y-40)%128 === 0;
        if (cross) {
          ctx.fillRect(x-4, y, 9, 1);
          ctx.fillRect(x, y-4, 1, 9);
        } else ctx.fillRect(x, y, 1.4, 1.4);
      }
    }
    ctx.lineCap = "round";
    bundle(true, paintGradient([[0,"#46998100"],[.16,"#8dffce32"],[.35,"#82efcb"],
      [.58,"#40a788"],[.74,"#296958"],[.97,"#b6ffd9"]]));
    bundle(false, paintGradient([[0,"#a8de6200"],[.14,"#85c45551"],[.34,"#c6ff72"],
      [.5,"#edffa6"],[.67,"#92d455"],[.8,"#d3ff71"],[1,"#79b54d"]]));
    mark(398, 103 + 18*sin(time*.42), "hreflang", -82, -33, "#dbff91");
    mark(456, 491 + 14*sin(time*.42), "301 → /en/", compact ? 36 : 65, 54, "#8cf8d4");
    mark(240, 305 + 12*sin(time*.42), "canonical", -49, -78, "#dcff91");
  }

  function resize() {
    const {width, height} = canvas.getBoundingClientRect();
    if (!width || !height) return;
    const dpr = Math.min(devicePixelRatio || 1, 2, 1800 / width);
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    scale = width / 800;
    const sy = Math.min(height / 650, scale * 1.17);
    compact = width < 570;
    ctx.setTransform(scale*dpr, 0, 0, sy*dpr, 0, (height - sy*650) * dpr / 2);
    draw();
  }

  function animate(now) {
    if (!previous) previous = now;
    if (now - previous >= 32) {
      time += Math.min(now - previous, 80) / 1000;
      previous = now;
      draw();
    }
    frame = requestAnimationFrame(animate);
  }
  function sync() {
    cancelAnimationFrame(frame);
    previous = 0;
    if (playing && visible && !document.hidden) frame = requestAnimationFrame(animate);
    button.querySelector("use").setAttribute("href", playing ? "#pause" : "#play");
    const labels = tr ? ["Animasyonu başlat", "Animasyonu duraklat"] : ["Play animation", "Pause animation"];
    button.setAttribute("aria-label", labels[Number(playing)]);
  }
  button.addEventListener("click", () => { playing = !playing; sync(); });
  reduce.addEventListener("change", () => { playing = !reduce.matches; sync(); });
  document.addEventListener("visibilitychange", sync);
  new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; sync(); }).observe(canvas);
  new ResizeObserver(resize).observe(canvas);
  button.hidden = false;
  resize();
  sync();
})();
