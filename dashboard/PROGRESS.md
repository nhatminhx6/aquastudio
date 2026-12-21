# AquaIntel — Báo cáo tiến độ

Đọc file này trước mỗi phiên, sau đó xem AQUAINTEL_PLAN.md để biết tiêu chí nghiệm thu. Sau mỗi phần việc hoàn tất, cập nhật trạng thái và thêm mục theo ngày với kết quả kiểm tra, giới hạn và bước tiếp. Giữ lịch sử cũ. Không ghi thông tin đăng nhập hoặc dữ liệu cá nhân.

## Trạng thái hiện tại

21/12/2026 — Thêm Customer Intent Radar (#radar) vào AquaIntel.app. Quét YouTube Data API theo dòng cá (cần key), đọc Google Alerts RSS (cần link feed), mở link tìm kiếm TikTok/Google/YouTube và nhập tín hiệu thủ công từ nguồn khác. Phân loại tiếng Việt, chấm điểm theo luật và gợi ý phản hồi, dedup theo nguồn/nội dung hoặc ID bình luận, quản lý trạng thái/ghi chú, lọc nguồn, mở URL nguyên gốc bằng trình duyệt mặc định, lưu riêng data/radar.sqlite. 27 test Python ngoại tuyến + 15 Node đạt; 2 HTTP test hiện hữu bị sandbox từ chối socket bind. Build Mac và kiểm chữ ký đạt. Chưa thử giao diện WKWebView hoặc nguồn thật do mạng/cổng localhost bị chặn và chưa có key/feed. Không có dữ liệu khách giả, chưa chạy LLM, chưa quét TikTok tự động hoặc gửi phản hồi tự động. Mở lại AquaIntel.app sau cập nhật; bước tiếp theo cấu hình key/feed và kiểm chứng trên mẫu công khai thật.

18/12/2026 — Đồng bộ 6 tab bằng workspace.css. Menu trái trên desktop, thanh ngang khi thu nhỏ. Thu thập có bốn nút mục tiêu và thẻ tiến độ riêng, hiển thị theo trạng thái. Kiểm tra 23 test Python và 14 Node, gồm API CSS, điều hướng và ánh xạ 4 chế độ. Chưa kiểm tra trực quan trong WKWebView. Thoát và mở lại app để máy chủ nhận đường dẫn CSS mới.

18/12/2026 — Thiết kế lại hộp giao dịch. Chọn nhóm bằng nút, đặt ngày ở tiêu đề, số lượng × đơn giá có tổng trực tiếp, thu gọn ghi chú và ẩn số lượng khi thêm chi phí. Đã kiểm tra logic bằng DOM mô phỏng, chưa kiểm tra trực quan trên WebKit. Không sửa dữ liệu thật.

18/12/2026 — Tab Nhập / Bán (#cash) dùng data/cashbook.sqlite riêng. Ghi tiền thực thu/chi theo ngày thanh toán, nhóm hàng, chi phí, sửa và xóa mềm. Biểu đồ, tổng theo kỳ và lịch sử 8 dòng/trang. Không tính công nợ, tồn kho hay lãi. 23 test Python và 11 Node đạt gồm HTTP và số liệu giao diện trên dữ liệu thử tách riêng. Chưa kiểm tra trực quan trên WebKit. Cần mở lại app để nạp backend.

18/12/2026 — Tab Nhu cầu mở thẳng kết luận khảo sát từ tên trong bảng giá và tín hiệu đã lưu. Chỉ hiện dòng có tín hiệu mua, bấm để xem bằng chứng. Bộ lọc và gợi ý cần duyệt nằm trong phần mở rộng. Kiểm tra HTTP không nhập tên trên 201 bài thiếu ngày đăng, Fila 6 bài tìm mua + 1 bình luận, Tambra 1 bài tìm mua. 20 test Python và 10 Node đạt. Chưa kiểm tra giao diện trực tiếp trong ứng dụng Mac.

18/12/2026 — Đã thêm nhánh nhu cầu vào AQUAINTEL_PLAN.md. App Mac có hai chế độ khảo sát và khám phá. Tách tín hiệu bằng luật tiếng Việt, giữ bằng chứng, hỗ trợ tên gọi khác, size, giá, gộp bản lưu và so sánh kỳ có ngày đăng. 19 test Python và 10 Node. Kiểm tra HTTP /demand trên ba bản lưu, 300 bản ghi còn 201 ID, không có ngày đăng bài. Fila có 6 bài tìm mua, 1 bình luận muốn mua, 3 lượt hỏi giá, 2 bài chào theo luật. Chưa kiểm chứng trực tiếp giao diện Mac hoặc thu lượt mới. Chưa đếm người duy nhất, chưa tích hợp AI, theo dõi tồn kho hay chấm điểm nhập. Tiếp theo ưu tiên độ phủ ngày đăng và đánh giá sai số trên mẫu gán nhãn.

17/12/2026 — Chỉ lấy giá cá trên app Mac. Lọc theo tên hoặc biệt danh nhập trong Thu thập, không phân biệt dấu, yêu cầu giá rõ. Lưu offers và bằng chứng theo bài hoặc bình luận vào Bảng giá và JSON/CSV. Dừng sau khoảng 500 bài bị loại, nhớ ID khi tiếp tục. 14 test Python, 10 Node đạt. Đã chạy bộ lọc trên 3 bản lưu, chưa thử thu trực tiếp bằng WebKit với bản này.

17/12/2026 — Xóa mềm theo bản lưu. Chọn từng bài, chọn trang, giữ lựa chọn khi phân trang, xác nhận xóa đơn hoặc nhiều bài. SQLite giữ bản gốc, loại ID khỏi thống kê và CSV/JSON, bỏ qua khi tiếp tục cùng lượt. 11 test Python và 10 test Node đạt. Chưa kiểm tra giao diện trực tiếp. Cần mở lại app để nạp backend.

17/12/2026 — Bảng bài viết một dòng, phân trang 8/15/30 bài, chọn trang, tiêu đề cố định, mở nội dung và bình luận trong hộp thoại. Đã chạy 10 test Python. Chưa kiểm tra trực quan trên máy đang chạy.

17/12/2026 — Sửa khung xác minh trống. Cho phép iframe HTTPS và about:blank, about:srcdoc trong WebKit Facebook, giữ giới hạn trang chính. Thêm Tải lại. Build và kiểm tra chữ ký thành công, 20 test ngoại tuyến đạt. Cần thoát và mở lại AquaIntel để kiểm tra Arkose thật, xác minh thủ công.

M1 đang triển khai. Chưa nghiệm thu CLI với Facebook thật.

## 17/12/2026 — Ứng dụng Mac độc lập

Thay luồng nhắn trợ lý bằng AquaIntel.app. Python nhận lệnh trực tiếp từ dashboard và lưu SQLite, JSON, CSV. Swift điều khiển WebKit ngay trong cửa sổ. Đã bỏ đường nhập thủ công và khởi động lại bản xem 8766. Giữ nguyên dữ liệu lịch sử.

Đã biên dịch, kiểm tra chữ ký ad hoc, 10 test Python gồm HTTP start/stop/resume/native/export và 10 test Node trên dữ liệu thử. Chưa mở app hoặc kiểm chứng WebKit với Facebook thật. Tiếp theo cần kiểm tra đăng nhập lại sau khởi động, nhóm thật, ID, độ đầy đủ giá và tương tác. Chỉ đọc bình luận hiện trên feed. Không mở Chrome hệ thống. Hướng dẫn cũ bên dưới chỉ là lịch sử.

## 16/12/2026 — Dữ liệu ban đầu

- Phiên trình duyệt tích hợp thu được 100 ID bài và 148 bình luận có chữ. Dữ liệu gốc nằm trong data/20261216/feed.json, được Git bỏ qua.
- price_evidence.csv chứa 16 dòng giá từ 9 bài, trong đó 6 dòng thuộc bài có dấu rút gọn. Đây là kết quả rà soát thủ công. Không chạy report.py với tập bài khác.
- 3 test Python và 6 test Node đã đạt. Chrome hệ thống từng crash trong sandbox. Dùng Chromium riêng khi kiểm thử thật.

## 16/12/2026 — Nhập dữ liệu ngoại tuyến

- Thêm import-feed trong aquaintel/__main__.py và aquaintel/importer.py. Dùng SHA-256 của file theo nhóm để tách các bản nhập. Không chạm checkpoint của trình duyệt.
- Chạy hai lần lệnh trong README với feed.json thật. Cả hai lần đều có 100 ID, 148 bình luận có chữ, 7 bài có dấu rút gọn. Không có thời gian đăng hoặc thu thập trong mẫu. 4 bài không có chữ.

## 16/12/2026 — Kiểm tra chống trùng và đối chiếu giá

- tests/test_import.py kiểm tra chạy lại, hai giá ở hai phiên bản, giữ số 0, trường thiếu, CSV và đầu vào lỗi. Chạy python -m unittest discover -s tests (5/5) và node --test tests/dom.cjs (6/6).
- Đối chiếu ID và bình luận JSON/CSV của 100 bài. Cả 16 dòng bằng chứng trong price_evidence.csv khớp nội dung bài hoặc bình luận đã nhập. Chưa tự động bóc giá.
- Phạm vi giữ lịch sử hiện tại chỉ áp dụng cho import-feed. Collector trực tiếp vẫn bỏ qua ID cũ.

## 16/12/2026 — M1, điều khiển collector qua localhost

- Thêm aquaintel/ui.py và AquaIntel.command. API nội bộ gọi CLI bằng danh sách tham số, tách thư mục mỗi lượt trong data/ui. Đã kiểm tra cú pháp Python và zsh. Tiếp theo là giao diện và kiểm thử các thao tác.

## 16/12/2026 — Giao diện nhập link nhóm trong M1

- aquaintel/ui.html, aquaintel/ui.py, AquaIntel.command, tests/test_ui.py và README.md. Form nhập link nhóm, số bài, bình luận, chế độ đăng nhập, bắt đầu/dừng/tiếp tục, tiến độ, bảng và tải CSV/JSON. Dùng HTML và Python tiêu chuẩn cho M1.
- 7/7 test Python và 6/6 Node đạt. Đã kiểm tra GET / và /state trên localhost:8766, URL sai trả 400. Test điều khiển dùng tiến trình giả lập. Đã tắt máy chủ thử.
- Chưa kiểm thử Safari và Chromium với Facebook thật. Chỉ tiếp tục lượt gần nhất trong cùng phiên máy chủ. Phiên trình duyệt tích hợp không chuyển sang Chromium. Tiếp theo thử 10 bài từ giao diện trên Mac có mạng và đối chiếu DOM tiếng Việt.

## 16/12/2026 — M1, nhãn tương tác và bình luận

- aquaintel/dom.cjs nhận nhãn Việt/Anh và ID media pcb, bỏ thẻ có nhiều ID mâu thuẫn. aquaintel/browser.cjs giữ bình luận bảng tin khi chi tiết rỗng, gộp theo ID. Số tài khoản quan sát là mức tối thiểu, không lưu tên.
- node --test tests/dom.cjs đạt 9/9 trên dữ liệu mô phỏng. Cần đối chiếu Facebook thật, nhất là bình luận thiếu ID và bài được chia sẻ.

## 16/12/2026 — Kiểm thử trực tiếp giao diện và bản lưu

- aquaintel/ui.py, ui.html, tests/test_ui.py, README.md và AquaIntel.command. Xem các lượt cũ, lọc nội dung, mở bình luận, đối chiếu câu ghi giá đã rà soát thủ công theo đúng bản nhập. Không tự động trích giá mới.
- Trình duyệt tích hợp tại 8766 hiển thị 100 bài, 16 dòng giá. Lọc 60k trả đúng một bài. Đã đối chiếu 100 ID trong hai bản tải CSV và JSON. Launcher độc lập dùng 8767 tránh đụng cổng xem thử.
- Thử Bắt đầu 10 bài bị chặn trước khi mở Chromium do sandbox không có mạng. Không có bài mới. Chưa nghiệm thu luồng thu trực tiếp.

## 16/12/2026 — Nguồn dữ liệu tổng quan

- ui.py sắp bản lưu mới nhất theo thời điểm xuất và ghép nhãn thị trường, giá gốc theo mã bản nhập và URL. Kiểm tra trên bản nhập 100 bài, 14 bài tìm mua và 16 dòng giá. Chỉ dùng nhãn đã có, không tự suy diễn cho lượt mới.

## 16/12/2026 — Tách dashboard khỏi màn hình thu thập

- ui.html mở Tổng quan mặc định, nhớ bản dữ liệu theo trình duyệt, chuyển giữa Bảng giá, Bài viết và Thu thập qua thanh điều hướng.
- Đã thử trực tiếp tại cổng 8766. Tổng quan hiển thị 100 bài, 14 tin tìm mua, 31 tin có dấu hiệu bán và 16 dòng giá. Bảng giá → Fila 60k mở đúng một bài. Thu thập → Tổng quan giữ bản nhập. 8 test Python đạt.
- Giá và nhãn đến từ CSV thủ công của bản nhập. Chưa xác minh thu thập mới qua Chromium.

## 17/12/2026 — Chạy lại web

Đã khởi động lại cổng 8766 và kiểm tra trang chủ cùng API bản lưu (100 bài, 16 dòng giá). Chạy theo phiên, chưa cấu hình tự khởi động.

## 17/12/2026 — Tách trạng thái xem và thu thập

- ui.py trả preview theo môi trường. ui.html khóa nút Bắt đầu khi bị chặn mạng, hiển thị hướng dẫn trước khi chạy và cho chuyển cấu hình sang 8767. AquaIntel.command mở thẳng #collect.
- 8 test Python đạt, đã kiểm tra trạng thái 8766. 8767 chưa chạy, chưa thu được bài từ nhóm mới. Cần mở launcher từ Mac để chạy Chromium riêng.

## 17/12/2026 — Một giao diện 8766

- Người dùng chỉ muốn thao tác trong AquaIntel đang mở. Không mở thêm ứng dụng hoặc tab. Thêm AssistedJob lưu yêu cầu trên đĩa, nhận kết quả qua UI và xuất về kho cũ. Đây là luồng có ChatGPT hỗ trợ, không tự gọi ChatGPT khi nhấn nút.

## 17/12/2026 — Kiểm tra tại 8766

- Dùng đúng hai tab đã có. Lưu yêu cầu nhóm 1564613673853194, thu qua tab Facebook rồi nhập bằng mục Nhận kết quả từ ChatGPT trên UI. 100 ID khác nhau, 99 bài có chữ, 17 bình luận có chữ hiển thị. Đã xác minh 100 liên kết trên UI và đối chiếu CSV/JSON khi khởi tạo lại AssistedJob.
- Lượt mới chưa có phân loại mua bán hoặc bảng giá. Bản cũ còn nguyên. UI không tự kích hoạt trình duyệt. Sau khi lưu yêu cầu, người dùng nhắn trong chat để xử lý. Hướng dẫn dùng 8767 trước đây đã bỏ.

## 17/12/2026 — Thay luồng trợ lý bằng bộ thu thập độc lập

- Yêu cầu mới thay thế luồng nhắn ChatGPT. Loại bỏ AssistedJob, /deliver và ô nhập JSON. Thêm EmbeddedJob, lưu tiến độ vào SQLite, tách bản lưu theo lần chạy và chặn lô dữ liệu đến muộn sau khi dừng.
- Đã kiểm tra cú pháp Python, tiếp tục kiểm thử kết nối WebKit.
