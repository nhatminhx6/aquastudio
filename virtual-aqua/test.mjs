import assert from "node:assert/strict";
import { fish, step, food, feed, floor, water } from "./src/world.ts";
assert.equal(fish.length, 28);
feed(0, 14);
let min = 100;
console.time("3600 steps");
for (let frame = 0; frame < 3600; frame++) {
  step(1 / 60);
  if (frame === 600) assert.ok(food.every((p) => !p.active));
  for (const f of fish) {
    const r = f.big ? 5.6 : 1.85;
    assert.ok(
      f.y - r > floor(f.x, f.z) &&
        f.y + r < water &&
        Math.abs(f.x) + r < 45 &&
        Math.abs(f.z) + r < 22.5,
    );
    for (const g of fish)
      if (g !== f)
        min = Math.min(
          min,
          Math.hypot(f.x - g.x, f.y - g.y, f.z - g.z) -
            r -
            (g.big ? 5.6 : 1.85),
        );
  }
}
console.timeEnd("3600 steps");
console.log("minimum clearance (cm)", min);
assert.ok(min>=0)
