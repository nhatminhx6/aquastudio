# AquaIntel cho iPhone

Xem và quản lí dữ liệu AquaIntel đang lưu trên Mac. Không có phần thu thập. Dữ liệu nằm trên Mac mini, iPhone gọi thẳng vào đó qua Internet và tự tải lại mỗi khi mở app.

- **Kho**: tổng số bài, dung lượng, biểu đồ 14 ngày, số liệu ngày mới nhất, từng ngày và từng lượt. Xóa một lượt, cả ngày, dữ liệu cũ, tin báo chuông hoặc tín hiệu khách.
- **Buôn bán**: Sổ thu chi (ghi, sửa, xóa đơn bán, hàng nhập, chi phí) và Kho cá (số còn, vốn, lãi, từng lô, hao hụt, cá có sẵn, ghép đơn bán chưa khớp kho). Sổ nằm trên Mac, iPhone dùng chung quy tắc tính với Mac.
- **Bài viết**: tìm, lọc theo loại tin, khu vực và sản phẩm ngay trên màn hình, theo nhóm và thời gian trong nút lọc. Xem giá, kích thước, khu vực, số điện thoại, món AI đọc được, nội dung và bình luận, thả tim, xóa. Bài trống hẳn bị ẩn.
- **Yêu thích**: các bài đã thả tim, dùng chung với app trên Mac.
- **Máy chủ**: địa chỉ Mac mini và kiểm tra kết nối.

Màu và các thành phần dùng chung nằm ở `AquaIntel/Look.swift`.

## Bật máy chủ trên Mac mini (một lần)

1. Cài [Tailscale](https://tailscale.com/download/mac) trên Mac mini rồi đăng nhập. iPhone không cần cài.
2. Lấy code mới về, mở `dashboard/macos/iphone_server.command`. Nếu Tailscale hiện một link thì mở link đó, đồng ý bật Funnel, rồi chạy lại file nếu nó báo chưa xong.
3. File này ghi `ios/Server.xcconfig`, gồm địa chỉ cố định và khóa truy cập. Nếu build app ở máy khác thì chép file sang thư mục `ios` bên đó bằng AirDrop.

Máy chủ chạy nền, tự bật khi đăng nhập Mac mini, tự chạy lại nếu lỗi và giữ máy không tự ngủ khi cắm điện. Không cần mở AquaIntel, trừ khi muốn quét. Sau khi cập nhật code, mở lại `iphone_server.command` để máy chủ dùng bản mới.

MacBook dùng chung máy chủ này, xem `../dashboard/docs/SYNC.md`.

## Cài lên iPhone

1. Kiểm tra đã có `ios/Server.xcconfig`.
2. Mở `AquaIntel.xcodeproj` bằng Xcode, chọn target AquaIntel → Signing & Capabilities → chọn Team.
3. Cắm iPhone, chọn máy rồi bấm Run. Cần iOS 17 trở lên. Mở lên là dùng, không phải ghép nối.

`project.yml` là nguồn của file dự án. Sửa nó xong thì chạy `xcodegen generate`, rồi chọn lại Team.

## Bảo mật

Máy chủ là `../dashboard/aquaintel/door.py`, chỉ nghe trên chính Mac mini ở cổng 8768. Tailscale Funnel đưa nó ra Internet bằng HTTPS. Ai cũng gọi tới địa chỉ được, nhưng phải có khóa mới xem, xóa được dữ liệu và ghi được sổ.

Khóa nằm trong app đã build, nên đừng gửi bản app hoặc `Server.xcconfig` cho người khác. Git đã bỏ qua file này. Trong Terminal, tại thư mục `dashboard`:

- Lộ khóa hoặc mất iPhone: `macos/iphone_server.command new-key`, rồi build lại app với `Server.xcconfig` mới. App cũ mất quyền ngay.
- Tắt hẳn: `macos/iphone_server.command remove`.
