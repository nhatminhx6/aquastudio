// Dữ liệu của hồ ảo: kiểm tra, mã hóa thành link, và lời nhắc cho người nuôi.
export interface Mon { ten: string; tenNgan: string; gia: number; donVi: string; loai: 'ca' | 'cay'; slug: string; cm: number; con: boolean; anh: string; lit: number; nuoi?: { dan?: number; litMoiCon: number; ky: string[] } }
export type Hang = Record<string, Mon>;
/** x, y theo phần trăm mặt kính; y là khoảng cách từ đáy. s là độ to, f là lật ngang. */
export interface Cay { id: string; x: number; y: number; s: number; f: boolean }
/** Thứ tự này nằm trong link đã gửi đi, chỉ thêm vào cuối. */
export const NEN = ['cat', 'rung', 'dat'] as const;
export type Nen = (typeof NEN)[number];
export interface HoAo { lit: number; nen: Nen; ca: Record<string, number>; cay: Cay[] }

export const TOI_DA = { cay: 24, ca: 60, to: 12, y: 34, litTu: 40, litDen: 300 };
const kep = (v: unknown, a: number, b: number, md: number) => (typeof v === 'number' && Number.isFinite(v) ? Math.max(a, Math.min(b, v)) : md);
export const tran = (m: Mon) => (m.nuoi?.dan ? TOI_DA.ca : TOI_DA.to);
export const daiHo = (lit: number) => 60 * Math.cbrt(lit / 60); // cm
export const datCay = (id: string, x: number, y: number, s = 1, f = false): Cay => ({ id, x: kep(x, 3, 97, 50), y: kep(y, 0, TOI_DA.y, 8), s: kep(s, 0.6, 1.6, 1), f });

/** Link do người khác gửi có thể sai hoặc bị sửa, nên chỉ giữ phần hợp lệ. */
export function chuanHoa(d: any, hang: Hang): HoAo | null {
  if (!d || typeof d !== 'object') return null;
  const ca: Record<string, number> = {};
  for (const [id, n] of Object.entries(d.ca ?? {})) if (Object.hasOwn(hang, id) && hang[id].loai === 'ca') { const k = Math.round(kep(n, 0, tran(hang[id]), 0)); if (k) ca[id] = k; }
  const cay = (Array.isArray(d.cay) ? d.cay : []).filter((c: any) => c && Object.hasOwn(hang, c.id) && hang[c.id].loai === 'cay').slice(0, TOI_DA.cay).map((c: any) => datCay(c.id, c.x, c.y, c.s, c.f === true));
  return { lit: Math.round(kep(d.lit, TOI_DA.litTu, TOI_DA.litDen, 60) / 10) * 10, nen: NEN.includes(d.nen) ? d.nen : 'cat', ca, cay };
}
const gon = (n: number, k = 10) => Math.round(n * k) / k;
export const maHoa = (h: HoAo) => btoa(JSON.stringify([h.lit, NEN.indexOf(h.nen), Object.entries(h.ca), h.cay.map((c) => [c.id, gon(c.x), gon(c.y), gon(c.s, 100), c.f ? 1 : 0])])).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
export function giaiMa(s: string, hang: Hang): HoAo | null {
  try {
    const [lit, nen, ca, cay] = JSON.parse(atob(s.replace(/-/g, '+').replace(/_/g, '/')));
    return chuanHoa({ lit, nen: NEN[nen], ca: Object.fromEntries(ca), cay: cay.map(([id, x, y, s2, f]: any[]) => ({ id, x, y, s: s2, f: f === 1 })) }, hang);
  } catch { return null; }
}
/** Đếm món để cho vào túi. */
export function gom(h: HoAo) {
  const g: Record<string, number> = { ...h.ca };
  for (const c of h.cay) g[c.id] = (g[c.id] ?? 0) + 1;
  return g;
}
export function loiNhac(h: HoAo, hang: Hang): { tot: boolean; chu: string[]; can?: number } {
  const loai = new Map<string, { m: Mon; n: number }>();
  for (const [id, n] of Object.entries(h.ca)) { const m = hang[id], c = loai.get(m.slug); loai.set(m.slug, { m, n: n + (c?.n ?? 0) }); }
  const ds = [...loai.values()], chu: string[] = [];
  if (!ds.length) return { tot: true, chu: [h.cay.length ? 'Hồ chưa có cá. Nên để cây bén rễ vài tuần rồi mới thả cá.' : 'Hồ còn trống. Bạn trồng cây trước rồi thả cá sau.'] };
  ds.forEach((a, i) => ds.slice(i + 1).forEach((b) => { if (a.m.nuoi?.ky.includes(b.m.slug) || b.m.nuoi?.ky.includes(a.m.slug)) chu.push(`${a.m.tenNgan} và ${b.m.tenNgan.toLowerCase()} không nên ở chung một hồ.`); }));
  for (const { m, n } of ds) if (m.nuoi?.dan && n < m.nuoi.dan) chu.push(`${m.tenNgan} sống theo đàn, nên thả từ ${m.nuoi.dan} con.`);
  const can = Math.max(...ds.map(({ m }) => m.lit), ds.reduce((t, { m, n }) => t + n * (m.nuoi?.litMoiCon ?? 0), 0));
  const nen = Math.ceil(can / 10) * 10;
  if (can > h.lit) chu.push(`Chừng này cá cần hồ khoảng ${nen} lít.`);
  return chu.length ? { tot: false, chu, can: can > h.lit && nen <= TOI_DA.litDen ? nen : undefined } : { tot: true, chu: [`Hồ ${h.lit} lít vừa cho số cá này.`] };
}
