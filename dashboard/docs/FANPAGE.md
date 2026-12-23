# Trả lời khách trên Fanpage

Tab **Fanpage** trong AquaIntel.app đọc tin nhắn Messenger và bình luận dưới bài của Page qua API chính thức của Facebook. Bot không đăng bình luận trong nhóm và không dùng nick cá nhân.

## Kết nối Page

1. Vào [Meta for Developers](https://developers.facebook.com/apps/), tạo app và thêm Messenger.
2. Mở [Graph API Explorer](https://developers.facebook.com/tools/explorer/), chọn app vừa tạo và xin các quyền: `pages_show_list`, `pages_messaging`, `pages_manage_metadata`, `pages_read_engagement`, `pages_read_user_content`, `pages_manage_engagement`.
3. Bấm Generate Access Token và chọn đúng Page.
4. Trong AquaIntel, mở **Fanpage → Kết nối hoặc đổi Page**, dán token. Nhập thêm App ID và App Secret (App settings → Basic) để đổi sang token dùng lâu dài. Không có hai mục này, token từ Explorer có thể hết hạn nhanh.

Token lưu trong `data/fanpage.sqlite` trên máy này, chỉ tài khoản macOS hiện tại đọc được. File này không vào Git và không đồng bộ. App Secret không được lưu.

## Chạy thử

1. Tắt tin nhắn tự động có sẵn của Page trong Meta Business Suite. Nếu để bật, AquaIntel tưởng anh vừa trả lời và dừng bot với khách đó.
2. Nhập Bảng hàng đang bán và Thông tin shop.
3. Để **Soạn nháp**. Dùng một nick có vai trò trong app hoặc Page nhắn thử. Tin hiện sau khoảng 20 giây. Bot chỉ xử lý tin đến sau lúc kết nối.
4. Đánh dấu nick đó là **Người thử**, chọn **Tự trả lời**. Khách khác vẫn chỉ có bản nháp.
5. Khi ổn, bỏ chọn "Chỉ tự gửi cho khách được đánh dấu Người thử" rồi bấm **Bật cho mọi khách**.

## Bot trả lời gì

- **Tự gửi:** giá, còn hàng, danh sách hàng, ship, địa chỉ và lời chào, khi bảng hàng có đủ dữ liệu.
- **Để anh xem:** chốt đơn, số điện thoại, mặc cả, giá sỉ, khiếu nại, cá bệnh, câu hỏi kỹ thuật, ảnh, hàng chưa có giá và câu bot không hiểu.
- **Bình luận:** gửi một tin riêng, rồi trả lời ngắn dưới bình luận. Bình luận không có ý hỏi mua được bỏ qua.
- Anh nhắn tay cho khách nào thì bot dừng với khách đó. Bỏ chọn "Dừng bot với khách này" để chạy lại.
- Tin nhắn quá 24 giờ và bình luận quá 7 ngày không gửi được. Tối đa 40 tin mỗi giờ.
- "Chưa rõ đã gửi" nghĩa là mất mạng giữa lúc gửi. Bot không gửi lại. Kiểm tra trên Page trước khi nhắn tay.
- Lịch sử tin được xóa sau 30 ngày.

Giữ app mở và máy thức. Chỉ kết nối một Page trên một máy, tránh hai máy cùng trả lời.

## Đổi sang Page chính thức

Kết nối bằng token của Page mới. Bảng hàng và thông tin shop được giữ. Bot về Soạn nháp và chỉ gửi cho người thử, tin của Page cũ được tách riêng.

Với quyền mặc định (Standard Access), Facebook ghi rằng app chỉ đọc được hội thoại với người có vai trò trong app, Page hoặc doanh nghiệp. Trước khi phục vụ khách thật, app nhiều khả năng cần Advanced Access qua App Review.

## Mã nguồn

`aquaintel/fanpage.py` (API, luật trả lời, hàng đợi), `fanpage.js`, `fanpage.css`. Kiểm thử: `tests/test_fanpage.py`, `tests/fanpage.cjs`, dùng Facebook giả lập trong bộ nhớ.
