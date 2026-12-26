// Bảng giá cho máy chủ tính lại tiền khi nhận đơn.
import type { APIRoute } from 'astro';
import { sanPham } from '../data/san-pham';
export const GET: APIRoute = () => new Response(JSON.stringify(Object.fromEntries(sanPham.filter((p) => p.conHang).flatMap((p) => p.co.map((k) => [`${p.slug}@${k.id}`, { ten: `${p.ten} ${k.ten}`, gia: k.gia }])))));
