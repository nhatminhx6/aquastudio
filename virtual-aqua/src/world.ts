// centimetres, Y up. Reserve the front channel for swimming.
export const water = 42.75;
export const rocks = [
  [-27, 9, -6, 10, 15, 8],
  [-17, 6, -4, 7, 9, 7],
  [-37, 6, 0, 8, 7, 7],
  [-11, 4, 1, 4, 4, 4],
  [28, 7, -7, 10, 10, 8],
  [19, 5, -4, 6, 6, 5],
  [37, 6, -2, 7, 7, 7],
];
export const floor = (x: number, z: number) =>
  2.3 +
  (22.5 - z) * 0.09 +
  Math.abs(x) * 0.065 * (1 - z / 24) +
  0.42 * Math.sin(x * 0.25 + z * 0.32);
export function random(seed: number) {
  return () => (seed = (seed * 16807) % 2147483647) / 2147483647;
}
const rand = random(382);
export const fish = Array.from({ length: 28 }, (_, i) => ({
  big: i >= 25,
  x: i >= 25 ? (i - 26) * 25 : ((i % 9) - 4) * 5,
  y: i >= 25 ? 27 : 13 + Math.floor(i / 9) * 4,
  z: i >= 25 ? 15 : 9 + rand() * 6,
  vx: 1,
  vy: 0,
  vz: 0,
  phase: rand() * 6,
  yaw: 0,
  steering: 0,
  effort: 0.3,
  pitch: 0,
}));
export const food = Array.from({ length: 36 }, () => ({
  x: 0,
  y: 0,
  z: 0,
  active: false,
}));
let cursor = 0;
export function feed(x: number, z: number) {
  for (let i = 0; i < 12; i++)
    Object.assign(food[cursor++ % 36], {
      active: true,
      x: Math.max(-38, Math.min(38, x + rand() * 6 - 3)),
      y: water - 0.3,
      z: Math.max(10, Math.min(16, z + rand() * 4 - 2)),
    });
}
export let time = 0;
const clamp = (v: number, a: number, b: number) => Math.min(b, Math.max(a, v));
export function step(dt: number) {
  const t = (time += dt);
  const route =
    t * 0.255 + 0.34 * Math.sin(0.47 * t) + 0.18 * Math.sin(0.81 * t);
  const shoalX = 27 * Math.sin(route),
    shoalY = 19 + 4 * Math.cos(t * 0.35) + 1.6 * Math.sin(route * 2);

  for (const p of food)
    if (p.active) {
      p.y -= dt * 1.55;
      if (p.y < 7) p.active = false;
    }
  for (let i = 0; i < fish.length; i++) {
    const f = fish[i];
    const a = f.big,
      k = t * 0.23 + i * 2.4;
    let x =
        (a
          ? 32 * Math.sin(k * 0.6)
          : shoalX +
            (i % 8 === 0 ? 16 : 9) * Math.sin(k) +
            2 * Math.sin(t * 0.83 + i)) - f.x,
      y =
        (a
          ? 26 + 6 * Math.sin(k)
          : shoalY + 4 * Math.cos(k) + 1.4 * Math.sin(i + t * 0.73)) - f.y,
      z =
        (a
          ? 14.5 + 1.3 * Math.sin(k * 1.7)
          : 14.4 + 2.8 * Math.sin(k * 1.7) + 1.6 * Math.cos(route * 2)) - f.z;
    let near = 32;
    for (const p of food)
      if (p.active) {
        const d = Math.hypot(p.x - f.x, p.y - f.y, p.z - f.z);
        if (d < (a ? 7 : 2.1)) {
          p.active = false;
          continue;
        }
        if (d < near) {
          near = d;
          x = p.x - f.x;
          y = p.y - f.y;
          z = p.z - f.z;
        }
      }
    let sx = 0,
      sy = 0,
      sz = 0;
    for (const g of fish)
      if (g !== f) {
        const dx = f.x - g.x,
          dy = f.y - g.y,
          dz = f.z - g.z,
          d = Math.hypot(dx, dy, dz) || 0.001;
        const r = (a ? 5.6 : 1.85) + (g.big ? 5.6 : 1.85);
        if (d < r + 2) {
          const b = ((r + 2 - d) * 3) / d;
          sx += dx * b;
          sy += dy * b;
          sz += dz * b;
        } else if (!a && !g.big && d < 10 && near === 32 && i % 8) {
          x += g.vx * 0.18 - dx * 0.08;
          y += g.vy * 0.18 - dy * 0.08;
          z += g.vz * 0.18 - dz * 0.08;
        }
      }
    const speed =
      near < 32
        ? a
          ? 6
          : 11
        : a
        ? 2.2 + 1.9 * Math.cos(k)
        : 6 + 2 * Math.cos(k);
    const scale = speed / Math.max(3, Math.hypot(x, y, z)),
      l = 1 - Math.exp(-dt * (a ? 1.3 : 3));
    f.vx += (x * scale + sx - f.vx) * l;
    f.vy += (y * scale + sy - f.vy) * l;
    f.vz += (z * scale + sz - f.vz) * l;
    f.x += f.vx * dt;
    f.y += f.vy * dt;
    f.z += f.vz * dt;
    // Hold a heading at hover and let the tail trail a turn.
    const horizontal = Math.hypot(f.vx, f.vz);
    const turn = Math.atan2(-f.vz, f.vx) - f.yaw;
    const error = Math.atan2(Math.sin(turn), Math.cos(turn));
    const limit = a ? 1.65 : 4.5;
    const rate =
      clamp(error * (a ? 2.8 : 6), -limit, limit) *
      Math.min(1, horizontal / 0.55);
    f.yaw += dt * rate;
    const ease = 1 - Math.exp(-dt * (a ? 5 : 9));
    f.steering += (rate / limit - f.steering) * ease;
    f.pitch +=
      (clamp(Math.atan2(f.vy, horizontal + 1.4) * 0.65, -0.53, 0.53) -
        f.pitch) *
      ease;
    const effort = Math.min(1, Math.hypot(horizontal, f.vy) / (a ? 4 : 8));
    f.effort += (effort - f.effort) * ease;
    f.phase += dt * (a ? 2.3 + 5 * f.effort : 5 + 14 * f.effort);
  }
  for (let pass = 0; pass < 6; pass++) {
    for (let i = 0; i < fish.length; i++) {
      const f = fish[i],
        a = f.big;
      for (let j = 0; j < i; j++) {
        const g = fish[j],
          dx = f.x - g.x,
          dy = f.y - g.y,
          dz = f.z - g.z,
          d = Math.hypot(dx, dy, dz) || 0.001;
        const push =
          ((a ? 5.6 : 1.85) + (g.big ? 5.6 : 1.85) + 0.2 - d) / 2 / d;
        if (push > 0) {
          f.x += dx * push;
          f.y += dy * push;
          f.z += dz * push;
          g.x -= dx * push;
          g.y -= dy * push;
          g.z -= dz * push;
        }
      }
    }
    for (const f of fish) {
      const a = f.big;
      f.x = clamp(f.x, a ? -39 : -43, a ? 39 : 43);
      f.y = clamp(f.y, a ? 13 : 7, a ? 36 : 41);
      f.z = clamp(f.z, a ? 13 : 9.5, a ? 16 : 19.8);
    }
  }
}

// Start with an established school instead of the spawning grid.
for (let frame = 0; frame < 165; frame++) step(1 / 60);
