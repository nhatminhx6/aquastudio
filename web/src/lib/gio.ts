// Giỏ hàng lưu trong trình duyệt của khách. Khóa có dạng "slug@cỡ".
export type Gio = Record<string, number>;
const KHOA = 'thuthuy-gio';

export function lay(): Gio {
  try {
    const g = JSON.parse(localStorage.getItem(KHOA) || '{}');
    return g && typeof g === 'object' ? g : {};
  } catch {
    return {};
  }
}
export function dat(id: string, n: number) {
  const g = lay();
  if (n > 0) g[id] = Math.min(99, n);
  else delete g[id];
  luu(g);
}
export const them = (id: string, n = 1) => dat(id, (lay()[id] || 0) + n);
export const xoaHet = () => luu({});
function luu(g: Gio) {
  try { localStorage.setItem(KHOA, JSON.stringify(g)); } catch { /* trình duyệt chặn lưu trữ */ }
  dispatchEvent(new CustomEvent('gio'));
}
export const vnd = (n: number) => n.toLocaleString('vi-VN') + '₫';
