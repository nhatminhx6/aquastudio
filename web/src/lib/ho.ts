// Chờ trang hiện xong rồi mới chạy hồ cá, để không làm chậm lần tải đầu.
import { makeTank } from './tank.js';

export function moHo(cv: HTMLCanvasElement, opt: Record<string, unknown>) {
  let tank: { sync(roi?: boolean): void; ve(): void; stop(): void } | undefined;
  const chay = () => { tank = makeTank(cv, { src: JSON.parse(cv.dataset.ca || '{}'), ...opt }); };
  const cho = () => ('requestIdleCallback' in window ? requestIdleCallback(chay, { timeout: 1200 }) : setTimeout(chay, 200));
  // Hồ nào sắp cuộn tới mới chạy hồ đó.
  const xem = () => {
    const io = new IntersectionObserver((e) => { if (e.some((x) => x.isIntersecting)) { io.disconnect(); cho(); } }, { rootMargin: '300px' });
    io.observe(cv);
  };
  if (document.readyState === 'complete') xem();
  else addEventListener('load', xem, { once: true });
  return { sync: (roi?: boolean) => tank?.sync(roi), ve: () => tank?.ve() };
}
