# Đồng bộ AquaIntel qua Mac mini

## Cách nên dùng: Mac mini giữ dữ liệu, máy khác chỉ xem và sửa

MacBook và iPhone gọi thẳng Mac mini qua Internet. Không có kho thứ hai nên không cần đồng bộ, không có xung đột.

1. **Mac mini:** lấy code mới rồi mở `macos/setup_mini.command`. File này tự cài Tailscale (qua Homebrew, chạy nền, không cần mật khẩu máy), bật máy chủ và mở lại AquaIntel. Chỉ phải tự đăng nhập Tailscale và đồng ý bật Funnel ở hai link nó mở ra. Gỡ: `macos/setup_mini.command remove`.
2. **MacBook:** chép `ios/Server.xcconfig` từ Mac mini vào thư mục `ios` của dự án (AirDrop). MacBook không cần Tailscale.
3. **MacBook:** thoát AquaIntel, mở `macos/client.command`. File này gửi nốt phần chỉ có trên MacBook sang Mac mini rồi mới chuyển. Nếu không gọi được hoặc còn mục hai máy sửa khác nhau thì nó dừng và không đổi gì.
4. Mở lại AquaIntel trên MacBook. Tab Đồng bộ ghi "Đang dùng" kèm địa chỉ Mac mini.

- MacBook không quét Facebook. Mac mini quét khi AquaIntel bên đó đang mở, và MacBook bật, tắt, đổi lịch quét được. Khi app đó đóng, MacBook vẫn xem, tìm và ghi sổ được, nhưng Thu thập và Fanpage tạm nghỉ.
- Bật VPN vẫn dùng được: nếu macOS không phân giải được tên miền, AquaIntel tự hỏi thẳng máy chủ DNS.
- Mac mini tắt hoặc mất mạng thì MacBook và iPhone không xem được gì.
- Kho cũ trong `dashboard/data` trên MacBook được giữ nguyên nhưng app không đọc nữa. Quay lại dùng kho đó: `macos/client.command leave`.
- File video vẫn nằm trên máy dựng, Mac mini chỉ giữ thông số dự án.
- Khóa trong `Server.xcconfig` mở được mọi dữ liệu và lệnh nói trên, kể cả Fanpage. Lộ khóa thì chạy `macos/setup_mini.command new-key` trên Mac mini, chép file mới sang MacBook, mở lại `client.command`, và build lại app iPhone.

### Điều khiển cả máy Mac mini khi khác mạng

App AquaIntel không cần phần này. Nó dành cho lúc cần gõ lệnh, cập nhật code hoặc xem màn hình Mac mini từ nơi khác.

1. **MacBook:** mở `macos/remote_control.command`, đăng nhập đúng tài khoản Tailscale đang dùng trên Mac mini. Chỉ làm một lần. Tailscale chạy không cần quyền quản trị và không đổi mạng hay VPN của máy.
2. Gõ lệnh: `ssh mini`. Xem màn hình: `macos/remote_control.command screen`. Gỡ: `macos/remote_control.command remove`.

- SSH chỉ đi trong mạng Tailscale riêng, không mở ra Internet.
- Mac mini khởi động lại hoặc mất điện thì phải có người mở khóa đăng nhập tại chỗ, vì FileVault đang bật và Tailscale chỉ chạy sau khi đăng nhập.
- Tailscale bắt đăng nhập lại định kỳ. Muốn khỏi bị ngắt, vào https://login.tailscale.com/admin/machines, chọn máy aquaintel → Disable key expiry.

Phần dưới là cách cũ, mỗi máy một kho.

Mỗi máy dùng kho dữ liệu cục bộ. Mac mini nhận thay đổi từ từng máy con và trả về thay đổi của các máy khác. Máy A cần gửi thay đổi thành công trước khi máy B có thể nhận ở lần đồng bộ kế tiếp.

## Cài nhanh cho cặp máy đã chuẩn bị

Trên Mac mini, giải nén AquaIntel-Mac-mini.zip và mở AquaIntel-Mac-mini.command. File cài riêng cho cặp máy này chứa thông tin ghép nối của Mac mini. Không đưa file vào Git hoặc chia sẻ công khai. Không cần đưa hai máy về cùng mạng lúc cài. Máy con đã được đặt đồng bộ tự động 5 phút khi chạy phiên bản AquaIntel mới.

- Bộ cài tải Syncthing 2.2.0 cho macOS, kiểm tra SHA-256 và dùng Python sẵn có hoặc tải Python riêng. Chương trình cài vào ~/Library/Application Support/AquaIntelHub, đăng ký LaunchAgent com.aquastudio.aquaintel.hub và dùng kho dữ liệu dashboard đã tìm thấy. Nếu chưa có kho, vị trí mặc định là ~/Projects/personal/aquastudio/dashboard/data. Khi có nhiều kho phù hợp, bộ cài dừng để tránh ghép sai.
- Mac mini có thể cài trước khi máy con online. Khi đồng bộ, Mac mini cần đang đăng nhập, thức và máy con đang mở AquaIntel. Hai thiết bị tự tìm kết nối trong LAN hoặc qua Internet. Khi không kết nối trực tiếp được, Syncthing có thể dùng relay. Không cần đăng nhập SSH hoặc cấu hình IP. macOS có thể hiện hộp thoại cho phép mở ứng dụng hoặc dùng mạng.
- Chỉ thư mục trao đổi tạm được truyền giữa hai máy. Không chia sẻ nguyên thư mục data. Trạng thái đồng bộ và xung đột nằm trong tab Đồng bộ. Lần đầu mở app có thể phải đợi tìm máy. Nếu mất kết nối, app thử lại sau 5 phút. Không chạy bộ cài trung tâm trên máy con.
- Mã đóng gói nằm trong macos/package_mini.py và macos/mini_setup.sh. Mỗi lần chạy lại bộ cài cùng cặp giữ nguyên kho hiện có. Chế độ SSH bên dưới vẫn dùng được cho máy khác.
- Nếu hai máy đã có bản sao của cùng một sổ thu chi từ trước khi ghép, có thể phát sinh giao dịch trùng do mỗi máy gán mã riêng cho dữ liệu cũ.

## Chuẩn bị cho chế độ SSH thủ công

- Cài cùng phiên bản dự án và môi trường Python trong thư mục `.venv` trên từng Mac. Giữ riêng thư mục `data` của mỗi máy. Trước lần ghép nối đầu tiên, nên đóng app rồi sao lưu toàn bộ thư mục này.
- Nếu đã chép cùng một sổ thu chi cũ sang nhiều máy trước khi có tính năng này, hãy đối chiếu trước khi bật. Mỗi giao dịch cũ nhận một mã riêng tại từng máy. Hai bản sao cũ của cùng một giao dịch sẽ được tính hai lần. Không tự gộp giao dịch chỉ vì trùng ngày, mặt hàng và số tiền.
- Chỉ cấp SSH cho thiết bị và tài khoản tin cậy của anh. Quyền SSH của tài khoản macOS có thể rộng hơn quyền đọc dữ liệu AquaIntel. Dùng mạng riêng hoặc VPN. App không mở cổng SQLite hay đưa giao diện quản trị ra mạng.

## Mac mini

1. Mở AquaIntel → Đồng bộ → Trung tâm · Mac mini → Lưu cấu hình. Ghi lại đường dẫn tuyệt đối hiển thị trong app.
2. Bật Remote Login trong phần Sharing của macOS cho tài khoản phù hợp. Thiết lập SSH bằng khóa công khai cho từng máy con. Khóa riêng ở lại máy con.
3. Giữ máy thức, có mạng và cho phép tài khoản SSH đọc, ghi thư mục dự án. Sau khi cấu hình, app trên Mac mini có thể đóng khi chỉ nhận đồng bộ. Nếu thu thập Facebook định kỳ thì vẫn cần mở app.

## Mỗi máy con

1. Trong Terminal, kết nối bằng SSH tới tài khoản trên Mac mini. Ví dụ `ssh minh@mac-mini.local`. Thay địa chỉ bằng tên thực tế và kiểm tra dấu vân tay máy chủ với Mac mini trước khi tin cậy.
2. Kiểm tra đăng nhập bằng khóa với `ssh -o BatchMode=yes -o StrictHostKeyChecking=yes minh@mac-mini.local true`. Nếu dùng khóa riêng tùy chỉnh, có thể cấu hình bí danh trong cấu hình SSH của máy con. AquaIntel dùng OpenSSH của hệ thống, không nhập mật khẩu trong app.
3. Mở Đồng bộ → Máy con, điền địa chỉ SSH hoặc bí danh và **đường dẫn trên Mac mini**. Chọn 0 phút để chạy thủ công hoặc 1–1440 phút để chạy tự động. Lưu cấu hình, bấm Đồng bộ ngay và kiểm tra trạng thái.
4. Mở Dữ liệu tích lũy để xem bài chung. Mỗi mục “Đồng bộ” trong danh sách bản lưu là một lượt của máy khác. Số đã gửi và nhận đếm bản ghi đồng bộ, trong đó mỗi lượt thu thập được tính là một bản ghi.

Lịch đồng bộ chạy khi app máy con mở và máy thức. App kiểm tra mỗi 15 giây, tính thời gian chờ từ lần thử gần nhất. Nếu mất kết nối, tiếp tục dùng dữ liệu cục bộ rồi chạy lại hoặc đợi kỳ tiếp theo. Tắt đồng bộ giữ nguyên dữ liệu đã nhận. Sau khi ghép nối, app giữ nguyên vai trò và mã máy trung tâm. Không sao chép thư mục dữ liệu đã ghép để nhân bản máy.

## Dữ liệu và xung đột

| Dữ liệu | Cách xử lý |
| --- | --- |
| Bài và bình luận | Máy thu thập quản lý bản gốc. Máy khác xem bản sao chỉ đọc. Dữ liệu tích lũy gộp theo ID bài. Khi một lượt thay đổi, gửi lại cả lượt đó. |
| Bài đã xóa | Xóa ở tab Dữ liệu xóa hẳn trên máy đang dùng và các bản sao của nó. Lượt do máy khác quét thì bài chỉ bị ẩn, dữ liệu vẫn nằm trên máy đó. |
| Phân loại | Chia sẻ nhãn thủ công và AI theo ID bài và nội dung. Mỗi máy tự tính lại nhãn quy tắc. |
| Radar | Chia sẻ thông tin, ghi chú, trạng thái và thao tác xóa. Giữ cơ chế hết hạn hiện có. |
| Sổ thu chi | Dùng mã riêng cho từng giao dịch. Cập nhật làm tăng phiên bản cục bộ để chặn lưu từ màn hình đã cũ. Giao dịch xóa giữ dấu xóa. |
| Yêu thích, tên nhóm | Chia sẻ thả tim, bỏ tim theo ID bài và tên nhóm. |
| Chuông, Cần mua, Kèo | Chia sẻ mục đang nghe, món đang tìm và trạng thái đã đọc, đã hỏi, đã nhắn, bỏ qua. Mỗi máy tự tìm tin báo và kèo từ bài chung. Hai máy cùng đổi thì giữ trạng thái đi xa hơn. |
| Dự án video | Chia sẻ thông số và đường dẫn, không gửi file video. Hai máy cùng sửa thì giữ bản lưu sau. |
| Fanpage | Chia sẻ hàng, phí ship và địa chỉ. Kết nối Page và tin nhắn chỉ ở máy đang trả lời, để khách không nhận hai câu trả lời. |
| Riêng từng máy | Phiên Facebook, lượt và lịch thu thập đang chạy, kết nối Page, cấu hình kết nối, khóa API, khóa SSH và các tệp vận hành. |

Các mục từ Yêu thích đến Fanpage cần cả hai máy dùng bản app mới. Khi một máy còn bản cũ, phần còn lại vẫn đồng bộ như trước.

Khi cùng sửa khác nhau kể từ lần đồng bộ trước, máy con giữ bản hiện có và lưu bản trung tâm trong mục **Cần chọn phiên bản**. Chọn bản muốn giữ, sau đó bấm Đồng bộ ngay. Nếu dữ liệu lại thay đổi, kiểm tra phiên bản mới. Các máy khác tiếp tục nhận bản trên Mac mini cho đến khi lựa chọn được gửi thành công.

## Vận hành

- Máy con so sánh dấu vân tay từng bản ghi với lần đồng bộ trước, gửi bảng đối chiếu và các thay đổi qua SSH. Mac mini chạy module `aquaintel.sync --serve` theo yêu cầu. Không giữ khóa SQLite trong lúc chờ mạng. Mỗi phía ghi thay đổi bằng giao dịch SQLite riêng.
- Đồng bộ không thay thế sao lưu. Nếu app báo mất hoặc thay thế database, dừng đồng bộ và kiểm tra bản sao lưu của đúng máy. Khôi phục đồng bộ các file của cùng một thời điểm, gồm cả `sync.sqlite`, khi app đã đóng và không còn máy nào đang gửi dữ liệu.
- Khi thử nghiệm đã mô phỏng ba kho độc lập và chạy lệnh phục vụ bằng tiến trình cục bộ. Chưa xác minh mạng, khóa SSH hay quyền truy cập thư mục trên Mac mini thật.
