# Web Thu Thủy

Web tĩnh dựng bằng Astro, chạy bằng một máy chủ Node nhỏ (`server.mjs`) trên Mac mini, cổng 8090.

## Chạy

```bash
npm install
npm run build
npm start
```

Mở http://localhost:8090. Máy khác cùng mạng mở `http://<IP của Mac mini>:8090`. Đổi cổng bằng `PORT=8091 npm start`.

Web tắt khi đóng cửa sổ Terminal đang chạy `npm start`.

## Sửa nội dung

| Muốn sửa | Tệp |
| --- | --- |
| Điện thoại, địa chỉ, giờ mở cửa | `src/data/cua-hang.ts` |
| Giá, còn hàng, thông số nuôi | `src/data/san-pham.ts` |
| Cỡ cây, đàn cá, loài kỵ nhau trong hồ ảo | `rong` và `nuoi` trong `src/data/san-pham.ts` |
| Hồ mẫu trong hồ ảo | `MAU` trong `src/pages/ho-ao.astro` |
| Ảnh nền hồ ảo | `scripts/ve-nen.py`, phối cảnh khớp với `src/lib/canh.ts` |
| Bài cẩm nang | `src/content/cam-nang/*.md` |

Sửa xong thì chạy `npm run build`, `npm test`, rồi tắt và mở lại `npm start`.

`npm run dev` để xem thay đổi ngay khi đang sửa. Đặt hàng chỉ chạy ở bản `npm start`.

## Đơn hàng

Đơn lưu ở `don-hang/don-hang.jsonl` và không đưa lên git. Xem bằng `npm run don-hang`. Chưa có thông báo khi có đơn mới.

## Đưa lên Google

Google không vào được localhost. Cần một tên miền công khai trỏ về Mac mini, ví dụ qua Cloudflare Tunnel tới `http://localhost:8090`.

Tên miền mặc định là `https://thuthuyaqua.vn`. Dùng tên khác thì build với tên đó:

```bash
SITE_URL=https://ten-mien-cua-anh.vn npm run build
```

Sau đó thêm tên miền vào Google Search Console và gửi `sitemap.xml`.
