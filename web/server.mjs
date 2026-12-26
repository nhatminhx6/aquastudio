// Máy chủ cho Mac mini: đọc sẵn dist vào bộ nhớ, nén sẵn, nhận đơn hàng.
import http from 'node:http';
import { readFileSync, readdirSync, mkdirSync, existsSync } from 'node:fs';
import { appendFile } from 'node:fs/promises';
import { join, extname, dirname } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { createHash } from 'node:crypto';
import { brotliCompressSync, gzipSync, constants as z } from 'node:zlib';

const GOC = dirname(fileURLToPath(import.meta.url));
const LOAI = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8', '.xml': 'application/xml; charset=utf-8', '.txt': 'text/plain; charset=utf-8', '.webmanifest': 'application/manifest+json', '.svg': 'image/svg+xml', '.ico': 'image/x-icon', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.avif': 'image/avif', '.woff2': 'font/woff2' };
const NEN = new Set(['.html', '.js', '.css', '.json', '.xml', '.txt', '.webmanifest', '.svg', '.ico']);

function napTep(dist) {
  const kho = new Map();
  for (const t of readdirSync(dist, { recursive: true, withFileTypes: true })) {
    if (!t.isFile() || t.name.startsWith('.')) continue;
    const duong = join(t.parentPath, t.name), ext = extname(t.name), raw = readFileSync(duong);
    const url = duong.slice(dist.length).split('\\').join('/').replace(/index\.html$/, '');
    kho.set(url, {
      raw, loai: LOAI[ext] || 'application/octet-stream', etag: createHash('sha1').update(raw).digest('base64url').slice(0, 16),
      ...(NEN.has(ext) && { br: brotliCompressSync(raw, { params: { [z.BROTLI_PARAM_QUALITY]: 9 } }), gz: gzipSync(raw) }),
      cache: url.startsWith('/_astro/') ? 'public, max-age=31536000, immutable' : ext === '.html' ? 'public, max-age=0, must-revalidate' : 'public, max-age=86400',
    });
  }
  return kho;
}

const chuoi = (v, max) => (typeof v === 'string' ? v.trim().slice(0, max) : '');
export function kiemDon(d, gia) {
  const ten = chuoi(d?.ten, 80), diaChi = chuoi(d?.diaChi, 250), ghiChu = chuoi(d?.ghiChu, 500), sdt = chuoi(d?.sdt, 20).replace(/[ .\-]/g, '');
  if (!ten || !diaChi) return { loi: 'Bạn điền giúp tên và địa chỉ nhận.' };
  if (!/^\+?\d{9,12}$/.test(sdt)) return { loi: 'Số điện thoại chưa đúng, bạn xem lại giúp.' };
  const mon = (Array.isArray(d.mon) ? d.mon : []).filter((m) => m && Object.hasOwn(gia, m.id) && Number.isInteger(m.n) && m.n > 0 && m.n <= 99).map((m) => ({ id: m.id, ten: gia[m.id].ten, gia: gia[m.id].gia, n: m.n }));
  if (!mon.length || mon.length !== d.mon.length) return { loi: 'Có món vừa hết hàng hoặc đổi giá. Bạn tải lại trang rồi đặt lại nhé.' };
  return { don: { ten, sdt, diaChi, ghiChu, mon, tong: mon.reduce((t, m) => t + m.gia * m.n, 0) } };
}

export function taoMayChu({ dist = join(GOC, 'dist'), donHang = join(GOC, 'don-hang') } = {}) {
  const kho = napTep(dist), gia = JSON.parse(kho.get('/gia.json').raw);
  mkdirSync(donHang, { recursive: true });
  const json = (res, ma, o) => { res.writeHead(ma, { 'content-type': LOAI['.json'], 'cache-control': 'no-store' }); res.end(JSON.stringify(o)); };

  async function datHang(req, res) {
    if (req.method !== 'POST') return json(res, 405, { loi: 'Chỉ nhận POST.' });
    let than = '';
    for await (const c of req) { than += c; if (than.length > 20000) return json(res, 413, { loi: 'Đơn quá dài.' }); }
    let d; try { d = JSON.parse(than); } catch { return json(res, 400, { loi: 'Đơn không đọc được.' }); }
    const { don, loi } = kiemDon(d, gia);
    if (loi) return json(res, 400, { loi });
    const luc = new Date(), ma = 'TT' + luc.getTime().toString(36).slice(-6).toUpperCase();
    await appendFile(join(donHang, 'don-hang.jsonl'), JSON.stringify({ ma, luc: luc.toISOString(), ...don }) + '\n');
    console.log(`Đơn mới ${ma}: ${don.tong.toLocaleString('vi-VN')}đ`);
    json(res, 200, { ma, tong: don.tong });
  }

  return http.createServer((req, res) => {
    const [tho, hoi = ''] = req.url.split(/\?(.*)/s);
    if (tho === '/api/dat-hang') return void datHang(req, res).catch((e) => { console.error(e); if (!res.headersSent) json(res, 500, { loi: 'Chưa lưu được đơn. Bạn thử lại giúp.' }); });
    if (req.method !== 'GET' && req.method !== 'HEAD') { res.writeHead(405); return res.end(); }
    let p; try { p = decodeURIComponent(tho); } catch { p = tho; }
    const chuyen = (toi) => { res.writeHead(301, { location: toi + (hoi ? '?' + hoi : '') }); res.end(); };
    // Mỗi trang chỉ có một địa chỉ: bỏ www, bỏ index.html, luôn có dấu / ở cuối.
    const host = req.headers.host || '';
    if (/^www\./.test(host)) return chuyen(`https://${host.slice(4)}${tho}`);
    if (p.endsWith('/index.html')) return chuyen(tho.slice(0, -10));
    let t = kho.get(p), ma = 200;
    if (!t && !p.endsWith('/') && kho.has(p + '/')) return chuyen(tho + '/');
    if (!t || p === '/gia.json') { t = kho.get('/404.html'); ma = 404; }
    const nhan = req.headers['accept-encoding'] || '';
    const kieu = t.br && /\bbr\b/.test(nhan) ? 'br' : t.gz && /\bgzip\b/.test(nhan) ? 'gzip' : '';
    const than = kieu === 'br' ? t.br : kieu ? t.gz : t.raw, etag = `"${t.etag}${kieu && '-' + kieu}"`;
    const dau = { 'content-type': t.loai, 'cache-control': ma === 404 ? 'no-store' : t.cache, etag, vary: 'accept-encoding', 'x-content-type-options': 'nosniff', ...(kieu && { 'content-encoding': kieu }) };
    if (ma === 200 && req.headers['if-none-match'] === etag) { res.writeHead(304, dau); return res.end(); }
    res.writeHead(ma, { ...dau, 'content-length': than.length });
    res.end(req.method === 'HEAD' ? undefined : than);
  });
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  if (!existsSync(join(GOC, 'dist', 'gia.json'))) { console.error('Chưa có bản build. Chạy: npm run build'); process.exit(1); }
  const cong = Number(process.env.PORT) || 8090;
  taoMayChu().listen(cong, '0.0.0.0', () => console.log(`Thu Thủy đang chạy: http://localhost:${cong}`));
}
