import type { APIRoute } from 'astro';
import { getCollection } from 'astro:content';
import { sanPham, duong } from '../data/san-pham';

const ngay = (d: string | Date) => new Date(d).toISOString().slice(0, 10);
export const GET: APIRoute = async ({ site }) => {
  const bai = await getCollection('camNang');
  const moiBai = ngay(new Date(Math.max(...bai.map((b) => +(b.data.capNhat ?? b.data.ngay)))));
  const moiSp = (l?: string) => sanPham.filter((p) => !l || p.loai === l).map((p) => p.capNhat).sort().at(-1)!;
  const trang: [string, string, string?][] = [
    ['/', moiSp(), 'trang-chu'], ['/cua-hang/', moiSp()], ['/ca-canh/', moiSp('ca')], ['/cay-thuy-sinh/', moiSp('cay')], ['/cam-nang/', moiBai], ['/ho-ao/', moiSp(), 'trang-chu'],
    ...sanPham.map((p): [string, string, string] => [duong(p), p.capNhat, p.slug]),
    ...bai.map((b): [string, string, string] => [`/cam-nang/${b.id}/`, ngay(b.data.capNhat ?? b.data.ngay), b.id]),
  ];
  const u = (p: string) => new URL(p, site).href;
  return new Response(`<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">
${trang.map(([p, d, a]) => `<url><loc>${u(p)}</loc><lastmod>${d}</lastmod>${a ? `<image:image><image:loc>${u(`/og/${a}.jpg`)}</image:loc></image:image>` : ''}</url>`).join('\n')}
</urlset>
`, { headers: { 'content-type': 'application/xml; charset=utf-8' } });
};
