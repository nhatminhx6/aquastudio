// Xem đơn hàng: npm run don-hang
import { readFileSync, existsSync } from 'node:fs';
const tep = new URL('../don-hang/don-hang.jsonl', import.meta.url);
if (!existsSync(tep)) console.log('Chưa có đơn nào.');
else for (const l of readFileSync(tep, 'utf8').split('\n').filter(Boolean)) {
  const d = JSON.parse(l);
  console.log(`\n${d.ma}  ${new Date(d.luc).toLocaleString('vi-VN')}  ${d.tong.toLocaleString('vi-VN')}đ\n  ${d.ten}, ${d.sdt}\n  ${d.diaChi}${d.ghiChu ? '\n  Ghi chú: ' + d.ghiChu : ''}`);
  for (const m of d.mon) console.log(`  ${m.n} x ${m.ten}`);
}
