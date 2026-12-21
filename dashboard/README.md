# AquaIntel — Phase 1

**Bàn giao** — Đọc [PROGRESS.md](PROGRESS.md) trước khi làm tiếp. Cập nhật sau từng phần việc đã kiểm tra.

## Ứng dụng Mac

Giữ AquaIntel.app cạnh .venv, macos và aquaintel trong dashboard. Mở ứng dụng, chọn Thu thập → nhập link nhóm → Bắt đầu. WebKit hiển thị Facebook trong cùng cửa sổ và dùng kho dữ liệu mặc định của ứng dụng. Nếu cần, đăng nhập ở đó rồi bấm Quay về nhóm. Dừng và Tiếp tục áp dụng cho lượt gần nhất. Bài viết cho phép xem bản lưu, mở bài gốc khi không thu thập và tải CSV/JSON. Chỉ đọc tối đa 50 bình luận hiện trên bảng tin mỗi bài. Không bảo đảm Facebook hiển thị đầy đủ.

Để dựng lại trên Mac có Swift và Python 3.12, chạy `python3.12 -m venv .venv` rồi `./macos/build.sh`. Ứng dụng tự chạy Python trên cổng ngẫu nhiên ở loopback. Bản web 8766 chỉ xem dữ liệu. CLI dưới đây là công cụ riêng cho lập trình viên.

CLI Python 3.12+, SQLite tích hợp, Node.js 20+ chạy Playwright Core bất đồng bộ với Chromium riêng của Playwright trên macOS. Cần pnpm khi cài mới. Không có tác vụ tự chạy.

## Cài đặt từ thư mục dashboard

```sh
python3.12 -m venv .venv
source .venv/bin/activate
pnpm install
PLAYWRIGHT_BROWSERS_PATH="$PWD/.browsers" node node_modules/playwright-core/cli.js install chromium --no-shell
```

## Kiểm thử ngoại tuyến, không mở Chrome

```sh
python -m unittest discover -s tests
node --test tests/dom.cjs
```

## Chạy trên macOS

Từ Terminal trong dashboard, chạy `./run.command "FACEBOOK_GROUP_URL"` để cài Chromium nếu thiếu, mở nhóm trực tiếp bằng phiên khách tạm thời và thu thập nội dung công khai. Có thể nhấp đúp run.command rồi nhập URL. Bản Playwright này gọi gói Chromium là Chrome for Testing, nằm trong .browsers, không sử dụng Google Chrome hệ thống.

CLI tương đương là `python -m aquaintel collect --public --url "FACEBOOK_GROUP_URL" --comments`. Dữ liệu khách lưu riêng trong thư mục con public. Nếu Facebook yêu cầu đăng nhập trên trang nhóm, chương trình dừng.

## Chạy từng bước với tài khoản (tùy chọn)

Hai lệnh sau dùng Chromium riêng. Sandbox không có mạng nên CLI chặn khởi động ở đó. Chưa kiểm chứng trên Facebook.

```sh
python -m aquaintel login
python -m aquaintel collect --url "FACEBOOK_GROUP_URL" --limit 100 --comments --output ./data
```

Thay FACEBOOK_GROUP_URL bằng URL HTTPS trang chính của nhóm. Đăng nhập trong cửa sổ riêng và chờ CLI đóng sau khi nhận diện phiên. Hồ sơ .aquaintel/chromium-profile chứa cookie nhạy cảm. Không chia sẻ hoặc chạy đồng thời nhiều tiến trình. Khi phiên hết hạn, xác minh thủ công bằng login. Không nhập mật khẩu vào CLI.

Ctrl+C để dừng. Chạy lại cùng URL, thư mục và chế độ bình luận để quét lại từ đầu, bỏ qua ID đã lưu. Giới hạn tính trên tổng số bài của checkpoint. Dùng thư mục mới cho lần lấy độc lập. Không cập nhật bài đã lưu. Mỗi bài được commit trước khi in tiến độ.

Dữ liệu trong data/<nhóm>/comments hoặc data/<nhóm>/posts gồm checkpoint.sqlite, posts.json, posts.csv và stats.json. CSV mã hóa danh sách bằng JSON. Bảo vệ thư mục xuất tùy chỉnh ngoài Git. Không thu riêng tên người bình luận, nội dung tự do có thể chứa thông tin cá nhân.

## Giới hạn

- Chỉ đọc DOM tiếng Việt/Anh. Bỏ qua thẻ không xác định được ID bài. Có thể sót nội dung bị rút gọn, ảnh trong album, bình luận bị lọc và phản hồi sâu. URL ảnh có thể hết hạn.
- Mặc định tối đa 50 bình luận và phản hồi mỗi bài, chỉnh bằng --comment-limit. Tối đa 10 lần mở thêm luồng bình luận. Dừng sau 12 vòng không gặp ID mới hoặc 300 vòng.
- Thời gian lấy từ time, abbr hoặc ngày tiếng Anh trên đầu bài theo múi giờ máy. Phiên khách chỉ đọc bình luận trên bảng tin. Số rút gọn là xấp xỉ. null hoặc danh sách rỗng có thể do không đọc được. empty_or_unobserved đếm các trường trống, không đo độ chính xác.
- Để đánh giá thực tế, đối chiếu từng trường với bài gốc tại thời điểm thu thập. Báo cáo riêng tỷ lệ trường có dữ liệu và số giá trị đúng trên số giá trị kiểm tra. Chưa có mẫu thực tế.

## Nhập bản lưu từ trình duyệt tích hợp

Chạy ngoại tuyến từ dashboard, không cần Facebook hay Node cho bước này.

```sh
python -m aquaintel import-feed --input data/20261216/feed.json --url https://www.facebook.com/groups/924432469153681 --output ./data
```

Đầu vào là mảng JSON dạng ngắn với id, text, images, comments (chuỗi), r/c/s/u. Chọn đúng URL nhóm vì file gốc không chứa tên nhóm. Đầu ra nằm tại data/<nhóm>/imports/<SHA-256 của file>/ gồm checkpoint.sqlite, posts.json, posts.csv và stats.json. Cùng file sẽ dùng lại bản lưu. File khác dù chỉ đổi định dạng sẽ tạo bản riêng. Không cộng số bài giữa các bản nhập. truncated=true khi phát hiện dấu rút gọn, null khi chưa xác định.


## Khảo sát nhu cầu

Trong Thu thập, chọn Nhu cầu, nhập các dòng cá cách nhau bằng dấu phẩy. Ví dụ `Congo, Hồng mi bóng đêm, Cá cầu vồng | Rainbowfish`. Đánh dấu Lấy bình luận để đọc thêm tín hiệu. Chọn Khám phá để thu ứng viên mới và duyệt chúng trong Nhu cầu.

Trong Nhu cầu, nhập lại tên để quét cả bản lưu cũ, hoặc để trống để tự phân tích từ tên trong bảng giá và các lượt khảo sát. Chọn Tất cả nếu bản lưu thiếu ngày đăng. Các kỳ 7/30/90 ngày dùng ngày đăng theo giờ Việt Nam. Bấm tên cá để xem từng câu, size, giá và nguồn. Số lượt chưa khử trùng theo người. Các bài dài giống hệt sau chuẩn hóa được gộp theo nội dung, bình luận thiếu ID được gộp theo bài và câu. Giá trên tin tìm mua là ngân sách đề nghị. Không dùng tỷ lệ tín hiệu/bài chào làm ước lượng doanh số.

## Sổ thu chi

Mở Nhập / Bán. Chọn Nhập hàng, Bán hàng hoặc Chi phí và ghi khoản đã thanh toán theo ngày, nhóm hàng, số lượng và đơn giá VND. Ghi phí riêng để tránh tính hai lần. Các thẻ tổng và biểu đồ dùng khoảng thời gian ở đầu trang. Bộ lọc trong lịch sử chỉ đổi danh sách. Sửa giao dịch để chỉnh hoặc xóa mềm. Sổ không quản lý tồn kho, công nợ hay lợi nhuận. Thoát app trước khi sao lưu riêng data/cashbook.sqlite. Chạy kiểm thử bằng `.venv/bin/python -m unittest discover -s tests` và `node --test tests/*.cjs`.

## Customer Intent Radar — Khách tiềm năng ngoài Facebook

Mở lại **AquaIntel.app → Khách tiềm năng**. Danh sách mặc định gồm Hồng mi bóng đêm/Fila, Congo và cá cầu vồng; sửa danh sách hoặc thêm bí danh bằng dấu `|`.

- **YouTube:** trong [Google Cloud Console](https://console.cloud.google.com/apis/library/youtube.googleapis.com), bật YouTube Data API v3 cho project, tạo API key và giới hạn key cho API này. Dán key vào Radar rồi bấm Quét YouTube. Key chỉ được gửi qua localhost tới adapter và không lưu trong database. Có thể dùng biến môi trường `YOUTUBE_API_KEY` khi chạy backend từ Terminal. Mỗi lượt lấy tối đa 5 dòng × 4 video (đăng trong 90 ngày gần nhất) × 50 bình luận cấp một/video, bỏ trùng video và ID bình luận. Không quét reply hoặc tất cả trang kết quả.
- **Google Alerts RSS:** vào [Google Alerts](https://www.google.com/alerts), tạo cảnh báo như `"hồng mi bóng đêm" "cần mua" -site:facebook.com`, chọn Deliver to: RSS feed, sao chép URL RSS và dán trong Radar. Tool đọc tối đa 100 mục Atom, lọc tiêu đề/trích đoạn; không quét trang đích. Không cần API key cho nguồn này. Chưa xác minh feed thật.
- **TikTok / Instagram / diễn đàn:** mở link tìm kiếm được tạo theo từ khóa hoặc tự tìm, sao chép URL và phần nội dung công khai vào form Thêm tín hiệu. Chưa có collector tự động cho nguồn này.
- Xem bằng chứng, điểm ưu tiên theo luật, gợi ý trả lời, link gốc, trạng thái Mới → Đã kiểm tra → Đã tiếp cận → Đã mua / Bỏ qua; ghi chú và xóa từng tín hiệu. Chỉ đánh dấu Đã mua khi đã xác nhận thật. Không gửi bình luận/tin nhắn tự động. Không thu tên hoặc hồ sơ người dùng từ API.
- Database riêng `data/radar.sqlite`. Kết quả tự quét hết hạn sau 28 ngày (dọn khi gọi Radar, làm mới khi nguồn được quét lại). Dữ liệu thủ công có thể xóa ngay trong danh sách. Không ảnh hưởng Facebook/archive/cashbook. Điểm là quy tắc thử nghiệm, không phải xác suất mua. Không sử dụng LLM trả phí; chưa đánh giá precision/recall trên mẫu thật.

Tài liệu adapter: [YouTube search.list](https://developers.google.com/youtube/v3/docs/search/list), [commentThreads.list](https://developers.google.com/youtube/v3/docs/commentThreads/list). Kiểm tra quota trên Google Cloud trước khi chạy; không có lịch chạy tự động.
