# AquaIntel cho iPhone

Xem và quản lí dữ liệu AquaIntel đang lưu trên Mac. Không có phần thu thập. Dữ liệu nằm trên Mac, iPhone chỉ giữ mã ghép nối trong Keychain.

- **Kho**: tổng số bài, dung lượng, biểu đồ 14 ngày, số liệu ngày mới nhất, từng ngày và từng lượt. Xóa một lượt, cả ngày, dữ liệu cũ, tin báo chuông hoặc tín hiệu khách.
- **Buôn bán**: Sổ thu chi (ghi, sửa, xóa đơn bán, hàng nhập, chi phí) và Kho cá (số còn, vốn, lãi, từng lô, hao hụt, cá có sẵn, ghép đơn bán chưa khớp kho). Sổ nằm trên Mac, iPhone dùng chung quy tắc tính với Mac.
- **Bài viết**: tìm, lọc theo loại tin và sản phẩm ngay trên màn hình, theo nhóm và thời gian trong nút lọc. Xem giá, kích thước, khu vực, số điện thoại, món AI đọc được, nội dung và bình luận, thả tim, xóa. Bài trống hẳn bị ẩn.
- **Yêu thích**: các bài đã thả tim, dùng chung với app trên Mac.
- **Kết nối**: ghép nối, kiểm tra, ngắt.

Màu và các thành phần dùng chung nằm ở `AquaIntel/Look.swift`.

## Cài lên iPhone

1. Mở `AquaIntel.xcodeproj` bằng Xcode, chọn target AquaIntel → Signing & Capabilities → chọn Team.
2. Cắm iPhone, chọn máy rồi bấm Run. Cần iOS 17 trở lên.

`project.yml` là nguồn của file dự án. Sửa nó xong thì chạy `xcodegen generate`, rồi chọn lại Team.

## Ghép nối

1. Thoát rồi mở lại AquaIntel trên Mac, vào Hệ thống → Đồng bộ → iPhone → Bật kết nối iPhone.
2. Quét mã QR bằng Camera trên iPhone rồi bấm mở AquaIntel. Cho phép truy cập mạng nội bộ khi iOS hỏi.

iPhone và Mac cần cùng Wi-Fi hoặc cùng VPN như Tailscale, và AquaIntel trên Mac phải đang mở. Nếu macOS hỏi cho Python nhận kết nối thì chọn Cho phép.

## Bảo mật

Phần Mac nằm ở `../dashboard/aquaintel/phone.py`, cổng 8767, mặc định tắt. Kết nối dùng HTTPS và iPhone chỉ nhận đúng chứng chỉ có trong mã QR. Ai có mã QR sẽ xem, xóa được dữ liệu và ghi được sổ thu chi. Lộ mã thì bấm Đổi mã trên Mac, máy cũ mất quyền ngay.
