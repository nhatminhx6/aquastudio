// Hồ cá vẽ bằng canvas. Cá được cắt thành lát dọc rồi uốn từng lát để đuôi quẫy.
export function makeTank(cv, o) {
  const ctx = cv.getContext('2d'), mq = window.matchMedia('(prefers-reduced-motion: reduce)');
  const src = o.src, sp = {};
  // Loại cá có thể kèm cỡ: 'ca-than-tien@7cm' dùng ảnh 'ca-than-tien'.
  const goc = (k) => k.split('@')[0], to = (k) => (o.dan ? !o.dan.includes(goc(k)) : goc(k) === 'angel');
  const rnd = (a, b) => a + Math.random() * (b - a), clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const box = o.area || [0.06, 0.12, 0.94, 0.88];
  let W = 0, H = 0, fish = [], food = [], vong = [], bub = [], mote = [], mouse = null, raf = 0, last = 0, clock = rnd(0, 50), seen = true, dead = false;
  const host = cv.parentElement, gon = window.innerWidth < 700, nhip = gon ? 30 : 0;
  const nghi = (f) => ('requestIdleCallback' in window ? requestIdleCallback(f, { timeout: 800 }) : setTimeout(f, 50));
  Object.keys(src).forEach((k) => {
    const im = new Image();
    im.onload = () => nghi(() => {
      const r = to(k) ? 640 : 480, w = gon ? r * 0.6 | 0 : r, h = Math.round(w * im.height / im.width);
      sp[k] = [0.5, 0.24, 0].map((tint) => {
        const c = document.createElement('canvas'); c.width = w; c.height = h;
        const g = c.getContext('2d'); g.imageSmoothingQuality = 'high'; g.drawImage(im, 0, 0, w, h);
        g.globalCompositeOperation = 'source-atop'; g.fillStyle = 'rgba(8,74,88,' + tint + ')'; g.fillRect(0, 0, w, h);
        return c;
      });
      cv.classList.add('live');
      if (mq.matches) still();
    });
    im.src = src[k];
  });
  const len = (f) => o.size(f.k, W, H) * (0.62 + 0.38 * f.z) * (o.vat ? f.co : 1);
  const add = (k, drop) => fish.push({ k, co: rnd(0.88, 1.08), x: W * rnd(box[0], box[2]), y: drop ? -10 : H * rnd(box[1], box[3]), z: rnd(0, 1), vx: rnd(-30, 30), vy: drop ? 60 : 0,
    ph: rnd(0, 6), dir: Math.random() < 0.5 ? -1 : 1, tilt: 0, a: 0, tx: 0, ty: 0, tt: 0, ox: rnd(-1, 1), oy: rnd(-1, 1) });
  const sync = (drop) => {
    if (!W) return;
    const want = o.count();
    new Set([...Object.keys(want), ...fish.map((f) => f.k)]).forEach((k) => {
      const live = fish.filter((f) => f.k === k && !f.gone);
      for (let i = live.length; i < (want[k] || 0); i++) add(k, drop);
      for (let i = (want[k] || 0); i < live.length; i++) live[i].gone = true;
    });
    fish.sort((a, b) => a.z - b.z);
    if (mq.matches) still();
  };
  const step = (dt) => {
    clock += dt;
    const hut = o.hut ?? 1, troi = { x: W * (0.5 + (box[2] - box[0]) * 0.36 * Math.sin(clock * 0.21)) + W * ((box[0] + box[2]) / 2 - 0.5), y: H * ((box[1] + box[3]) / 2 + (box[3] - box[1]) * 0.3 * Math.sin(clock * 0.34 + 1)) };
    // hut: đàn cá bị con trỏ kéo mạnh tới đâu, 1 là bơi hẳn tới chỗ con trỏ.
    const school = mouse && !o.shy ? { x: troi.x + (mouse.x - troi.x) * hut, y: troi.y + (mouse.y - troi.y) * hut } : troi;
    const neons = fish.filter((f) => !to(f.k));
    fish.forEach((f) => {
      const L = len(f), big = to(f.k);
      let tx, ty, pull = big ? 0.5 : 1.1, max = (big ? 0.34 : 2.6) * L + 12;
      let bite = null, bd = 1e9;
      food.forEach((p) => { const d = Math.hypot(p.x - f.x, p.y - f.y); if (d < bd) { bd = d; bite = p; } });
      if (bite) { tx = bite.x; ty = bite.y; pull = 3; max *= 2.1; if (bd < L * 0.3 + 6) bite.eaten = true; }
      else if (big) {
        f.tt -= dt;
        if (f.tt <= 0) { f.tt = rnd(4, 9); f.tx = W * rnd(box[0], box[2]); f.ty = H * rnd(box[1] + 0.05, box[3] - 0.05); }
        if (mouse && o.greet && hut === 1) { tx = mouse.x + f.ox * L * 0.9; ty = mouse.y + f.oy * L * 0.5; } else { tx = f.tx; ty = f.ty; }
      } else {
        const r = Math.min(W * 0.3, L * (1 + Math.sqrt(neons.length) * 0.75));
        tx = school.x + f.ox * r + Math.sin(clock * 0.7 + f.ph) * L * 0.4; ty = school.y + f.oy * r * 0.5;
      }
      let ax = (tx - f.x) * pull, ay = (ty - f.y) * pull;
      fish.forEach((g) => {
        if (g === f || goc(f.k) !== goc(g.k)) return;
        const dx = f.x - g.x, dy = f.y - g.y, d = Math.hypot(dx, dy) || 1, near = L * (big ? 0.95 : 0.7);
        if (d < near) { const q = (near - d) / near * max * 3; ax += dx / d * q; ay += dy / d * q; }
      });
      f.vx += clamp(ax, -max * 2, max * 2) * dt; f.vy += clamp(ay, -max * 1.2, max * 1.2) * dt;
      f.vx *= 1 - 0.7 * dt; f.vy *= 1 - 1.4 * dt;
      const v = Math.hypot(f.vx, f.vy);
      if (v > max) { f.vx *= max / v; f.vy *= max / v; }
      f.x += f.vx * dt; f.y += f.vy * dt;
      if (f.x < L * 0.4) f.vx += max * 2 * dt; if (f.x > W - L * 0.4) f.vx -= max * 2 * dt;
      const half = L * (big ? 0.5 : 0.16);
      const tren = H * (o.matNuoc || 0) + half * 1.25; // không trồi lên khỏi mặt nước
      if (f.y < tren) f.vy += max * 3 * dt;
      if (f.y > H * box[3] - half * 0.4) f.vy -= max * 2 * dt;
      if (Math.abs(f.vx) > max * 0.08) f.face = Math.sign(f.vx);
      f.dir += ((f.face || Math.sign(f.dir)) - f.dir) * Math.min(1, dt * (big ? 2.2 : 6));
      f.tilt += (clamp(Math.atan2(f.vy, Math.abs(f.vx) + L * 0.3), -0.4, 0.4) - f.tilt) * Math.min(1, dt * 3);
      f.ph += dt * (big ? 2.2 + v * 0.03 : 6 + v * 0.07);
      f.a = clamp(f.a + (f.gone ? -1.6 : 1.6) * dt, 0, 1);
    });
    fish = fish.filter((f) => !(f.gone && f.a <= 0));
    vong.forEach((v) => { v.t += dt; }); vong = vong.filter((v) => v.t < 1.4);
    food.forEach((p) => { p.y += 26 * dt; p.x += Math.sin(clock * 2 + p.s) * 8 * dt; if (p.y > H * 0.95) p.eaten = true; });
    food = food.filter((p) => !p.eaten);
    bub.forEach((b) => { b.y -= b.v * dt; b.x += Math.sin(clock * 3 + b.s) * 10 * dt; if (b.y < -10) { b.y = H + rnd(0, H * 0.5); b.x = W * b.home + rnd(-14, 14); } });
    mote.forEach((m) => { m.x += m.v * dt; m.y += Math.sin(clock * 0.5 + m.s) * 4 * dt; if (m.x > W) m.x = 0; });
  };
  const draw = () => {
    ctx.clearRect(0, 0, W, H);
    ctx.fillStyle = '#dff6ee';
    mote.forEach((m) => { ctx.globalAlpha = 0.12 + 0.2 * Math.abs(Math.sin(clock * 0.6 + m.s)); ctx.beginPath(); ctx.arc(m.x, m.y, m.r, 0, 7); ctx.fill(); });
    ctx.strokeStyle = '#eafffb';
    bub.forEach((b) => { ctx.globalAlpha = 0.5; ctx.lineWidth = 1; ctx.beginPath(); ctx.arc(b.x, b.y, b.r, 0, 7); ctx.stroke(); });
    const veCa = (f) => {
      const set = sp[goc(f.k)]; if (!set) return;
      const im = set[f.z < 0.33 ? 0 : f.z < 0.66 ? 1 : 2], L = len(f), h = L * im.height / im.width, n = clamp(Math.ceil(L / (gon ? 7 : 5)), 7, 44), sw = im.width / n;
      ctx.save(); ctx.globalAlpha = f.a; ctx.translate(f.x, f.y);
      ctx.scale((f.dir < 0 ? -1 : 1) * Math.max(Math.abs(f.dir), 0.14), 1); ctx.rotate(f.tilt);
      let px = L / 2;
      for (let i = n - 1; i >= 0; i--) {
        const back = 1 - (i + 0.5) / n, amp = back * back;
        const w = L / n * (1 - 0.32 * amp * (0.5 + 0.5 * Math.sin(f.ph - back * 2)));
        px -= w; ctx.drawImage(im, i * sw, 0, sw, im.height, px, -h / 2 + amp * Math.sin(f.ph - back * 3) * L * 0.035, w + 0.4, h);
      }
      ctx.restore();
    };
    // Vật khác trong hồ (cây) được vẽ xen với cá theo độ sâu: 0 là sát kính, 1 là vách sau.
    if (o.vat) { ctx.globalAlpha = 1; o.duoi(ctx, W, H, clock, fish.map((f) => ({ x: f.x, dai: len(f), sau: 1 - f.z, a: f.a }))); }
    [...fish.map((f) => ({ sau: 1 - f.z, ve: () => veCa(f) })), ...(o.vat ? o.vat() : [])].sort((a, b) => b.sau - a.sau).forEach((v) => { ctx.globalAlpha = 1; v.ve(ctx, W, H, clock); });
    ctx.strokeStyle = '#eafffb'; ctx.lineWidth = 1.5;
    vong.forEach((v) => { for (const tre of [0, 0.25]) { const q = (v.t - tre) / 1.1; if (q <= 0 || q >= 1) continue; ctx.globalAlpha = 0.6 * (1 - q); ctx.beginPath(); ctx.ellipse(v.x, v.y, 8 + q * 60, (8 + q * 60) * 0.32, 0, 0, 7); ctx.stroke(); } });
    ctx.globalAlpha = 1; ctx.fillStyle = '#e8803a';
    food.forEach((p) => { ctx.beginPath(); ctx.arc(p.x, p.y, 2.6, 0, 7); ctx.fill(); });
  };
  const still = () => { if (!W) return; for (let i = 0; i < 160; i++) step(0.04); draw(); };
  const loop = (t) => { raf = 0; if (t - last < nhip) return go(); const dt = Math.min(0.04, (t - last) / 1000 || 0.016); last = t; step(dt); draw(); go(); };
  const go = () => { if (!raf && !dead && seen && !mq.matches) raf = requestAnimationFrame(loop); };
  const size = () => {
    const w = cv.clientWidth, h = cv.clientHeight; if (!w || !h) return;
    const d = Math.min(gon ? 1.5 : 2, window.devicePixelRatio || 1);
    if (W) fish.concat(food).forEach((f) => { f.x *= w / W; f.y *= h / H; });
    const first = !W; W = w; H = h; cv.width = w * d; cv.height = h * d; ctx.setTransform(d, 0, 0, d, 0, 0);
    if (first) {
      (o.bubbles || []).forEach((home) => { for (let i = 0; i < 7; i++) bub.push({ home, x: W * home + rnd(-14, 14), y: rnd(0, H * 1.3), r: rnd(1.4, 4.6), v: rnd(34, 70), s: rnd(0, 6) }); });
      for (let i = 0; i < (o.motes || 0); i++) mote.push({ x: rnd(0, W), y: rnd(0, H), r: rnd(0.6, 1.7), v: rnd(2, 9), s: rnd(0, 6) });
    }
    sync(false);
    if (mq.matches) draw(); 
  };
  const at = (e) => { const r = cv.getBoundingClientRect(); return { x: (e.clientX - r.left) * W / r.width, y: (e.clientY - r.top) * H / r.height }; };
  const move = (e) => { if (e.pointerType !== 'touch') { const p = at(e); mouse = p.y > H * box[3] ? null : p; } }, leave = () => { mouse = null; };
  const feed = (e) => { if (e.target.closest('a,button,input')) return; const p = at(e); if (!mq.matches) vong.push({ x: p.x, y: p.y, t: 0 }); for (let i = 0; i < 7; i++) food.push({ x: p.x + rnd(-26, 26), y: p.y + rnd(-12, 12), s: rnd(0, 6) }); if (mq.matches) draw(); };
  const flip = () => { if (mq.matches) { cancelAnimationFrame(raf); raf = 0; food = []; still(); } else go(); };
  host.addEventListener('pointermove', move); host.addEventListener('pointerleave', leave); host.addEventListener('click', feed); mq.addEventListener('change', flip);
  const ro = new ResizeObserver(size); ro.observe(cv);
  const io = new IntersectionObserver((es) => { seen = es[es.length - 1].isIntersecting; go(); }); io.observe(cv);
  size(); go();
  return { sync: (roi = true) => sync(roi), ve: () => { if (mq.matches && W) draw(); }, stop: () => { dead = true; cancelAnimationFrame(raf); ro.disconnect(); io.disconnect(); mq.removeEventListener('change', flip); host.removeEventListener('pointermove', move); host.removeEventListener('pointerleave', leave); host.removeEventListener('click', feed); } };
}
