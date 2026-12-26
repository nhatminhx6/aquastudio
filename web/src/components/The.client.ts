import { moHo } from '../lib/ho';
document.querySelectorAll<HTMLCanvasElement>('canvas[data-canh^="the-"]').forEach((cv) => {
  const neon = cv.dataset.canh === 'the-neon';
  moHo(cv, neon
    ? { count: () => ({ neon: 16 }), size: (_: string, w: number) => Math.min(92, w * 0.16), area: [0.12, 0.2, 0.88, 0.75], bubbles: [0.2], motes: 20 }
    : { count: () => ({ angel: 3 }), size: (_: string, w: number) => Math.min(210, w * 0.34), area: [0.15, 0.2, 0.85, 0.8], greet: true, bubbles: [0.85], motes: 20 });
});
