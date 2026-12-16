# AquaStudio · Moss Valley

Open AquaStudio.html in a WebGL 2 browser for the self-contained offline prototype. It bundles the shared React interface and Three.js scene with a direct render loop using React 18, Three r169 and Zustand 4. This snapshot is independent of Vite and does not include the Fiber postprocessing pass.

## Development

Use Node 22.13+ and pnpm 9.5. Run pnpm install, then pnpm dev. Run pnpm check for types and pnpm build followed by pnpm preview to inspect production. Node 24 can run node test.mjs directly. This checks a simulated minute including feeding, bounds and fish separation.

The Vite entry uses Fiber, Drei Stats during development and bloom on High. The offline entry shares src/tank.ts, src/world.ts, src/garden.ts, src/fish.ts and src/UI.tsx. Geometry uses centimetres with Y up. The rear hardscape is excluded from swimming via conservative depth bounds. Feed locations map into the front channel.

Drag to orbit, scroll to zoom, click a fish to follow. Feed tilts the view up for surface picking. Use Camera to reset. Click or press Escape to exit Relax.

## Verification remaining

Registry and local server access were unavailable during development. The offline entry passed strict compilation with cached dependencies and bundled successfully. The Vite dependency set, WebGL shaders, interaction flow, visual fidelity and GPU performance still need browser validation. See ASSETS.md for rendering limitations.
