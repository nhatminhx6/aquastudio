// Ảnh 1200x630 hiện ra khi chia sẻ link lên Facebook, Zalo.
import type { APIRoute } from 'astro';
import { getCollection } from 'astro:content';
import sharp from 'sharp';
import { sanPham, tim } from '../../data/san-pham';

const tep: Record<string, string> = Object.fromEntries(sanPham.map((p) => [p.slug, p.slug]));
export const getStaticPaths = async () => [
  { params: { ten: 'trang-chu' }, props: { sp: ['ca-than-tien'] } },
  ...sanPham.map((p) => ({ params: { ten: p.slug }, props: { sp: [p.slug] } })),
  ...(await getCollection('camNang')).map((b) => ({ params: { ten: b.id }, props: { sp: b.data.sanPham.slice(0, 2) } })),
];
export const GET: APIRoute = async ({ props }) => {
  const goc = 'src/assets/', sp = props.sp as string[];
  const hinh = await Promise.all(sp.map(async (s, i) => {
    const input = await sharp(goc + tep[s] + '.png').resize({ width: sp.length > 1 ? 330 : 470, height: 430, fit: 'inside' }).toBuffer();
    const m = await sharp(input).metadata(), giua = sp.length > 1 ? 625 + i * 345 : 850;
    return { input, left: Math.round(giua - m.width! / 2), top: Math.round((tim(s).loai === 'ca' ? 315 : 350) - m.height! / 2) };
  }));
  const logo = await sharp({ create: { width: 400, height: 630, channels: 4, background: '#f6f3e9' } })
    .composite([{ input: await sharp(goc + 'logo-ngang.png').resize({ width: 330 }).toBuffer(), gravity: 'centre' }]).png().toBuffer();
  const anh = await sharp(goc + 'ho-thuy-sinh.png').resize(1200, 630, { fit: 'cover', position: 'right' }).composite([{ input: logo, left: 0, top: 0 }, ...hinh]).jpeg({ quality: 84, mozjpeg: true }).toBuffer();
  return new Response(new Uint8Array(anh));
};
