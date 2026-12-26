// Kiểm tra SEO và máy chủ trên bản build thật. Chạy sau npm run build.
import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { request } from 'node:http';
import { taoMayChu } from '../server.mjs';

const tam = mkdtempSync(join(tmpdir(), 'thuthuy-')), sv = taoMayChu({ donHang: tam });
let goc, trang = [];
const lay = (p, o) => fetch(goc + p, { redirect: 'manual', ...o });
const the = (h, re) => [...h.matchAll(re)].map((m) => m[1]);
before(async () => {
  await new Promise((r) => sv.listen(0, '127.0.0.1', r)); goc = 'http://127.0.0.1:' + sv.address().port;
  const sm = await (await lay('/sitemap.xml')).text();
  for (const u of the(sm, /<loc>([^<]+)/g)) { const p = new URL(u).pathname; trang.push({ u, p, h: await (await lay(p)).text() }); }
});
after(() => { sv.close(); sv.closeAllConnections(); rmSync(tam, { recursive: true }); });

test('mỗi trang trong sitemap đủ thẻ SEO, không trùng', async () => {
  assert.equal(trang.length, 16);
  const td = new Set(), mt = new Set();
  for (const { u, p, h } of trang) {
    const [title] = the(h, /<title>([^<]+)/g), [d] = the(h, /name="description" content="([^"]+)/g);
    assert.ok(title.length <= 66, `${p} title ${title.length}`); assert.ok(d.length >= 70 && d.length <= 165, `${p} mô tả ${d.length}`);
    assert.ok(!td.has(title) && !mt.has(d), p + ' trùng'); td.add(title); mt.add(d);
    assert.deepEqual(the(h, /rel="canonical" href="([^"]+)/g), [u], p);
    assert.equal(the(h, /<(h1)[ >]/g).length, 1, p + ' h1'); assert.match(h, /<html lang="vi"/); assert.match(h, /content="index, follow/);
    for (const i of the(h, /<img([^>]*)>/g)) { assert.match(i, / alt(=|\s|$)/, p); assert.match(i, / width=/, p + i); assert.match(i, / height=/, p + i); }
    const ld = JSON.parse(the(h, /application\/ld\+json">([\s\S]*?)<\/script>/g)[0]);
    assert.ok(ld['@graph'].length >= 2, p);
    const og = new URL(the(h, /og:image" content="([^"]+)/g)[0]).pathname;
    assert.equal((await lay(og)).headers.get('content-type'), 'image/jpeg', og);
  }
});
test('không có link hay tệp nào chết', async () => {
  const ds = new Set();
  for (const { h } of trang) {
    for (const l of the(h, /(?:href|src)="(\/[^"#?]*)/g)) ds.add(l);
    for (const s of the(h, /srcset="([^"]+)/g)) for (const x of s.split(',')) ds.add(x.trim().split(' ')[0]);
    for (const s of the(h, /data-ca="([^"]+)/g)) for (const x of Object.values(JSON.parse(s.replaceAll('&quot;', '"').replaceAll('&#34;', '"')))) ds.add(x);
  }
  for (const l of ds) assert.equal((await lay(l)).status, 200, l);
});
test('sản phẩm khai đủ giá cho Google', () => {
  for (const { p, h } of trang.filter((t) => /^\/(ca-canh|cay-thuy-sinh)\/./.test(t.p))) {
    const g = JSON.parse(the(h, /application\/ld\+json">([\s\S]*?)<\/script>/g)[0])['@graph'], sp = g.find((x) => /^Product/.test(x['@type']));
    for (const o of sp.hasVariant?.map((v) => v.offers) ?? [sp.offers]) { assert.ok(o.price > 0, p); assert.equal(o.priceCurrency, 'VND'); }
    assert.ok(g.some((x) => x['@type'] === 'FAQPage') && g.some((x) => x['@type'] === 'BreadcrumbList'), p);
  }
});
test('chuyển hướng, 404, nén, cache', async () => {
  const r = await lay('/ca-canh?x=1'); assert.equal(r.status, 301); assert.equal(r.headers.get('location'), '/ca-canh/?x=1');
  const w = await new Promise((ok) => request(goc + '/ca-canh/', { headers: { host: 'www.thuthuyaqua.vn' } }, ok).end());
  assert.equal(w.headers.location, 'https://thuthuyaqua.vn/ca-canh/'); w.resume();
  assert.equal((await lay('/khong-co/')).status, 404); assert.equal((await lay('/gia.json')).status, 404); assert.equal((await lay('/../server.mjs')).status, 404);
  const h = await lay('/', { headers: { 'accept-encoding': 'br' } }); assert.equal(h.headers.get('content-encoding'), 'br');
  assert.equal((await lay('/', { headers: { 'accept-encoding': 'br', 'if-none-match': h.headers.get('etag') } })).status, 304);
  assert.match(await (await lay('/tui-ca/')).text(), /noindex/);
  assert.match(await (await lay('/robots.txt')).text(), /Sitemap: https:/);
});
test('đặt hàng: máy chủ tự tính tiền, chặn đơn sai', async () => {
  const gui = (b) => lay('/api/dat-hang', { method: 'POST', body: JSON.stringify(b) });
  const don = { ten: 'Khách thử', sdt: '0900 000 000', diaChi: '1 Đường Thử', mon: [{ id: 'ca-than-tien@7cm', n: 2, gia: 1 }] };
  const r = await gui(don); assert.equal(r.status, 200); assert.equal((await r.json()).tong, 120000);
  for (const sai of [{ ...don, sdt: 'abc' }, { ...don, ten: ' ' }, { ...don, mon: [] }, { ...don, mon: [{ id: 'ca-map@1', n: 1 }] }, { ...don, mon: [{ id: 'ca-than-tien@7cm', n: -1 }] }, null]) assert.equal((await gui(sai)).status, 400);
  assert.equal(readFileSync(join(tam, 'don-hang.jsonl'), 'utf8').trim().split('\n').length, 1);
});
test('hồ ảo: link gửi đi mở ra đúng, link hỏng không làm sập, lời nhắc đúng', async () => {
  const { chuanHoa, maHoa, giaiMa, gom, loiNhac } = await import('../src/lib/ho-ao.ts');
  const h = await (await lay('/ho-ao/')).text(), hang = JSON.parse(the(h, /data-hang="([^"]+)/g)[0].replaceAll('&quot;', '"').replaceAll('&#34;', '"').replaceAll('&amp;', '&'));
  const neon = 'ca-neon-xanh@con', tt = 'ca-than-tien@7cm', cay = 'cay-anubias@khom';
  const ho = chuanHoa({ lit: 60, nen: 'rung', ca: { [neon]: 10 }, cay: [{ id: cay, x: 20.5, y: 9, s: 1.15, f: true }, { id: cay, x: 80, y: 3, s: 1, f: false }] }, hang);
  assert.deepEqual(giaiMa(maHoa(ho), hang), ho); assert.deepEqual(gom(ho), { [neon]: 10, [cay]: 2 });
  for (const s of ['', '%%%', btoa('null'), btoa('[1,2,3,4]')]) assert.equal(giaiMa(s, hang), null);
  assert.deepEqual(chuanHoa({ lit: 1e9, ca: { __proto__x: 5, [neon]: 1e6, [cay]: 3 }, cay: [{ id: 'la' }, { id: cay, x: 'a', y: 999 }] }, hang), { lit: 300, nen: 'cat', ca: { [neon]: 60 }, cay: [{ id: cay, x: 50, y: 34, s: 1, f: false }] });
  const nhac = (lit, ca) => loiNhac({ lit, nen: 'cat', ca, cay: [] }, hang);
  assert.ok(nhac(60, { [neon]: 10 }).tot); assert.ok(nhac(100, { [tt]: 2 }).tot);
  assert.match(nhac(60, { [neon]: 3 }).chu.join(), /từ 8 con/); assert.match(nhac(60, { [tt]: 1 }).chu.join(), /100 lít/);
  assert.match(nhac(300, { [neon]: 10, [tt]: 2 }).chu.join(), /không nên ở chung/);
});
