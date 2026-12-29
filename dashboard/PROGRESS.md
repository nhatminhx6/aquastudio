# AquaIntel — Báo cáo tiến độ

Đọc file này trước mỗi phiên, sau đó xem AQUAINTEL_PLAN.md để biết tiêu chí nghiệm thu. Sau mỗi phần việc hoàn tất, cập nhật trạng thái và thêm mục theo ngày với kết quả kiểm tra, giới hạn và bước tiếp. Giữ lịch sử cũ. Không ghi thông tin đăng nhập hoặc dữ liệu cá nhân.

## Trạng thái hiện tại

29/12/2026 — Bước 6 của Nguồn sỉ: lịch tìm hằng tuần trong máy chủ nền (door.py gọi supply.watch), chọn ngày giờ trong tab, chạy bù khi máy tắt, chạy lại một lần nếu bị ngắt. Đã chạy thử trên Mac mini trong thư mục tạm: lịch tự kích hoạt, đọc 5 web và 2 Page trong 64 giây (giới hạn 6 trang mỗi web), không lỗi. Mac mini có Node 18 ở /usr/local nên code tự chọn bản từ 20 trở lên. Chưa cài vào app thật bên đó.

29/12/2026 — Bước 5 của Nguồn sỉ: tab Mua bán → Nguồn sỉ (supply.py, supply.js, supply.css), tìm chạy nền, trạng thái và ghi chú từng mối. Đã bấm thử trên trình duyệt với kho tạm và web thật, chưa chạy trong AquaIntel.app và Mac mini. Bước tiếp: lịch hằng tuần.

29/12/2026 — Bước 4 của Nguồn sỉ: aquaintel/merging.py gom web và Page chung số điện thoại thành một mối, ẩn mối không đáng gọi kèm lý do. Tính lúc xem, không sửa dữ liệu gốc. Đã thử với hai web thật của Thiên Đức. Bước tiếp: tab Nguồn sỉ, lịch hằng tuần.

29/12/2026 — Bước 3 của Nguồn sỉ: aquaintel/catalog.py đọc trang trong của web (sitemap, giá niêm yết, còn hàng), page.cjs đọc Page Facebook kiểu khách. Đã chạy thật với 5 web và 2 Page. HT Aquarium chưa đọc được vì hiện giá bằng JavaScript. Bước tiếp: gom mối trùng, tab Nguồn sỉ, lịch hằng tuần.

29/12/2026 — Bước 2 của Nguồn sỉ: aquaintel/suppliers.py tìm trại cá qua Google Places API và Brave Search, rồi đọc trang chủ của từng web. Đã chạy thật với 5 web có sẵn, 3 nơi ghi có bán sỉ. Hai API mới thử bằng dữ liệu giả vì chưa có khóa. Bước tiếp: đọc trang trong và Page, gom mối trùng, tab Nguồn sỉ, lịch hằng tuần.

28/12/2026 — Mac mini là nơi giữ dữ liệu duy nhất, MacBook thành client như iPhone. door.py phục vụ thêm toàn bộ giao diện dưới /mac/ (chuyển tới app đang mở qua data/ui/app.port, app đóng thì dùng bản không quét được) và /sync cho lần bàn giao cuối. aquaintel/remote.py thay ui.py trên MacBook khi có .aquaintel/mini.json: chuyển tiếp mọi yêu cầu kèm khóa, không quét, không đọc kho cục bộ. Cài bằng macos/client.command. Đã thử hai tiến trình thật trên một máy với bản sao dữ liệu thật. Chưa thử qua Funnel thật, Mac mini thật và trong cửa sổ app Mac.

27/12/2026 — iPhone gọi thẳng vào Mac mini qua Internet, bỏ ghép nối. aquaintel/door.py là máy chủ chạy nền bằng LaunchAgent, không cần mở AquaIntel, chỉ nghe ở 127.0.0.1:8768 và ra ngoài qua Tailscale Funnel. Bộ cài: macos/iphone_server.command, ghi ios/Server.xcconfig (ngoài Git) chứa địa chỉ và khóa để build vào app. App tự tải lại khi mở lại từ nền, mỗi tab có giờ cập nhật. Phần lệnh trong phone.py tách thành lớp Desk dùng chung. Đã thử trên Simulator với máy chủ thật và dữ liệu giả, và chạy bộ cài với Tailscale giả lập. Chưa thử Funnel thật, Mac mini thật và iPhone thật. Cổng 8767 và mã QR trong tab Đồng bộ chỉ còn cho app iPhone bản cũ, gỡ sau khi bản mới chạy ổn.

27/12/2026 — Tag khu vực cạnh từng bài và ô lọc Mọi khu vực trong tab Dữ liệu (aquaintel/places.py, facts.areas dạng Tỉnh/Quận). Tách TP.HCM khỏi Bình Dương, Đồng Nai, Long An. Trên 3.826 bài: 1.571 bài có ghi khu vực. Bài không ghi mà nằm trong nhóm có tên tỉnh thì hiện tag viền `Nhóm TP.HCM`, lọc riêng. Bài cũ tự có tag, không cần quét lại. iPhone có tag khu vực ở từng bài và nút Mọi khu vực đầu hàng sản phẩm (phone.py nhận `area`, trả `areas`), đã thử trên Simulator, chưa chạy trên máy thật. Tìm tin (Cần mua) và Kèo vẫn dùng vùng rộng cũ. Cần mở lại app Mac và cập nhật Mac mini.

27/12/2026 — Chặn tin trùng khác ID khi quét, ở mọi nhóm (aquaintel/dupes.py). Trùng là cùng chữ, đăng cách nhau tối đa 24 giờ, có ảnh chung hoặc cả hai không ảnh. Bảng tra data/dupes.sqlite chỉ đọc lại bản lưu có thay đổi. Không áp dụng cho import-feed. Hai máy quét cùng lúc, chưa kịp đồng bộ, vẫn có thể lưu mỗi máy một bản. Test Python và Node đạt, chưa quét Facebook thật. Cần mở lại app Mac và cập nhật Mac mini. Đã xóa 330 bài trùng cũ (4.156 còn 3.826), giữ bài đăng sớm nhất. Bản sao lưu: data/sao-luu-truoc-khi-xoa-trung-20261227-1813.tar.gz.

26/12/2026 — iPhone có tab Buôn bán (đợt 1 của việc đưa đủ tính năng Mac lên iPhone, trừ quét và phân tích): ghi, sửa, xóa giao dịch; Kho cá với vốn, lãi, từng lô, hao hụt, cá có sẵn, ghép đơn chưa khớp. Lệnh `/cash` và `/stock` trong phone.py gọi thẳng ledger.py và stock.py, thay cho `/cash` chỉ đọc trước đây. Lệnh ghi không bao giờ tự gửi lại khi mất kết nối. Đã bấm thử từng thao tác trên Simulator với sổ giả, chưa ghi thử vào sổ thật, chưa chạy trên iPhone thật. Cần mở lại app Mac. Còn lại: đợt 2 Tin cần để ý, đợt 3 Khách hàng, đợt 4 Thị trường và Hệ thống.

26/12/2026 — Tab Bài viết trên iPhone có hàng lọc sản phẩm (Cá cảnh, Hồ cá, Thiết bị…) ngay dưới thanh loại tin, kết hợp được với loại tin. phone.py gửi thêm `categories`: số bài từng sản phẩm theo các bộ lọc còn lại. App Mac bản cũ vẫn lọc được nhưng không có số.

26/12/2026 — iPhone xem được Sổ thu chi (Kho → Dữ liệu khác → Sổ thu chi): còn lại, thu, chi, nhập, phí theo tháng hoặc tất cả, lọc Thu/Chi, từng giao dịch theo ngày. Chỉ xem: lệnh `/cash` trong phone.py luôn chỉ đọc, có test. Cần mở lại app Mac để có lệnh này. Đã xem trên Simulator với sổ giả.

26/12/2026 — App iPhone nhận thêm giá, giấu giá, kích thước, khu vực, số điện thoại và các món AI đọc được (phone.py gửi, app cũ và mới đều đọc được). Bài không có chữ, ảnh và bình luận bị ẩn trên iPhone trừ khi đã thả tim, số bài ẩn ghi ở cuối danh sách. "Chưa rõ" đổi thành "Chưa phân loại". Câu trả lời mới của AI hiện ngay ở lần tải sau. Test Python cần Python 3.12, bản 3.10 hỏng 3 test vì không đọc được giờ có đuôi Z. Đã xem trên Simulator với dữ liệu giả, chưa thử với kết quả AI thật.

26/12/2026 — Thiết kế lại toàn bộ giao diện app iPhone (../ios), thêm tab Yêu thích. Phần Mac và cách kết nối giữ nguyên. Đã thử trên Simulator iPhone 16 Pro với dữ liệu giả: ghép nối, xem kho, xóa một ngày, tìm, từng bộ lọc, thả tim, bỏ tim, xóa bài, nền tối. Chưa chạy trên iPhone thật, chưa quét QR thật.

25/12/2026 — Thêm app iPhone ở ../ios (SwiftUI) để xem và quản lí dữ liệu, không thu thập. aquaintel/phone.py mở cổng HTTPS 8767, mặc định tắt, bật ở Đồng bộ → iPhone, ghép nối bằng QR chứa mã và dấu vân tay chứng chỉ. Chỉ có lệnh xem kho, xem bài, thả tim và xóa. Phần kết nối của app đã chạy với máy chủ thật trên dữ liệu giả. App build được cho máy thật và Simulator. Đã xem các màn hình và thử tìm, thả tim, xóa trên Simulator iPhone 16 Pro với dữ liệu giả. Chưa chạy trên iPhone thật, chưa quét QR thật.

25/12/2026 — Mở rộng đồng bộ (aquaintel/shared.py): yêu thích, tên nhóm, mục đang nghe và trạng thái đã đọc, món cần mua, trạng thái Kèo, dự án video (không gồm file), hàng và thông tin shop Fanpage. Thay cho các ghi chú cũ nói những mục này riêng từng máy. Kết nối Page, tin nhắn Fanpage, phiên Facebook và lịch quét vẫn riêng từng máy. Máy chạy bản cũ vẫn đồng bộ các phần cũ. Đổi otool -tV thành -tv trong tests/async_frames.py vì Xcode 16.2 bị treo. Chưa kiểm chứng giữa hai máy thật.

25/12/2026 — Thêm nút tim cho từng bài trong Dữ liệu thị trường và trong hộp chi tiết, cùng tab Yêu thích cạnh Tất cả nhóm. ID bài lưu ở data/favorites.json, riêng từng máy, không đồng bộ. Xóa bài hoặc xóa lượt quét trong Kho dữ liệu vẫn xóa cả bài yêu thích. Trang Thông báo (Kèo, Món đang theo dõi, Mọi bài) cũng có nút tim và dùng chung tab này. Bài từ Khách tiềm năng không có tim vì không nằm trong Dữ liệu. Chưa xem trong WKWebView.

25/12/2026 — Danh sách nhóm hiện theo tên thay cho ID ở Cần mua, Thu thập (kể cả tiến độ từng nhóm) và Kho dữ liệu. Tên lấy từ tiêu đề trang mỗi lần quét, lưu ở data/group_names.json. Thêm nhóm bằng cách dán link, bỏ từng nhóm bằng nút. Chưa kiểm chứng việc tự lấy tên trong lượt quét WebKit thật.

25/12/2026 — Gom menu trái từ 14 mục phẳng thành Dữ liệu, Thông báo và 4 nhóm bấm để mở: Mua bán, Thị trường, Cửa hàng, Hệ thống. Mỗi lúc mở một nhóm, vào trang nào thì nhóm đó tự mở. Nhãn nhỏ trên tiêu đề trang lấy theo tên nhóm. Đường dẫn các trang giữ nguyên. 40 test Node đạt, đã xem trên trình duyệt với bản thử không dữ liệu, chưa xem trong WKWebView.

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

### 2026-12-21 — Phân loại thị trường (classification v1)
- Thêm taxonomy ngành thủy sinh, classifier local đa nhóm + mục đích và nhận diện bí danh, fuzzy matching stdlib / RapidFuzz tùy chọn.
- Cache SQLite riêng theo ID + hash nội dung, lưu nhãn sửa tay, gợi ý nhãn từ văn bản giống hệt đã duyệt; không đổi snapshot cũ.
- Tổng quan có số bài theo từng nhóm; Thu thập/Bài viết có bộ lọc và nhãn, chi tiết bài hỗ trợ sửa/đặt lại/AI có xác nhận. Bảng giá và Nhu cầu lọc cá cảnh. CSV/JSON UI có nhãn.
- Phân loại lại 202 bài tích lũy: 60 bài gắn cá cảnh, 55 chưa xác định tại thời điểm triển khai. Các nhóm có thể chồng lấp; số liệu chưa được xác minh thủ công.
- API AI tùy chọn đã có adapter, chưa gọi thật. RapidFuzz chưa cài trong sandbox; spaCy/Pydantic/ML đưa vào lộ trình. Tài liệu đầy đủ: docs/CLASSIFICATION.md.
- Kiểm thử: 36 Python (bỏ 2 test HTTP do sandbox không bind socket) và 17 Node đạt.
- Cập nhật workspace Dữ liệu: đưa lên mục đầu tiên và làm màn mặc định, tách bảng khỏi Thu thập, bảng cuộn độc lập toàn chiều cao, mặc định 30 bài/trang, mở rộng ẩn sidebar bằng nút Toàn màn hình / Esc.
- Classification v1.3 — rà 60 bài từng gắn nhãn cá, tách bài hỗn hợp, sửa các từ đồng dạng sau khi bỏ dấu, ưu tiên bằng chứng gốc. Đợt kiểm tra 202 bài có 52 bài riêng về cá và 2 bài hỗn hợp. Xem docs/CLASSIFICATION.md.

### 2026-12-22 · Thu thập định kỳ

- POST /schedule kiểm tra 1–10 nhóm và thời gian chờ. EmbeddedJob lưu thứ tự, kết quả và giờ chạy kế tiếp trong data/ui/embedded.json. Vòng lặp /native của app Mac kích hoạt kỳ mới. Mỗi nhóm dùng token và thư mục riêng. /stop hủy cả lịch.
- Tab Thu thập hiển thị tiến độ nhóm, thông báo kết thúc, giờ chạy lại. Hướng dẫn và giới hạn vận hành trong README.md.
- Kiểm thử bằng dữ liệu giả lập trong test_schedule.py, HTTP trong test_native.py và giao diện trong workspace.cjs. Chưa chạy 10 nhóm Facebook thật.

### 2026-12-22 · Đồng bộ qua Mac mini

- Thêm tab Đồng bộ, API cục bộ /db-sync và module aquaintel.sync. Mặc định tắt. Hỗ trợ chạy tay và theo chu kỳ, so sánh thay đổi hai chiều qua SSH và giải quyết xung đột ở máy con.
- Chia sẻ bản lưu, bài ẩn, phân loại thủ công và AI, Radar, sổ thu chi. Mã thiết bị và mã giao dịch độc lập. Kiểm tra chủ sở hữu các file SQLite trước khi ghi. Hướng dẫn trong docs/SYNC.md.
- Đã qua 53 kiểm thử Python và 22 kiểm thử Node. Dùng thư mục tạm và tiến trình cục bộ để kiểm tra giao thức. Chưa cấu hình hoặc thử SSH tới Mac mini thật.

### 2026-12-22 · Ghép máy từ xa

Thêm đường truyền tự động Syncthing cho LAN và Internet, giữ SSH thủ công. Đóng gói AquaIntel-Mac-mini.command trong ZIP riêng của cặp máy, ngoài Git. Máy con được cấu hình chu kỳ 5 phút. Kiểm thử 54 Python và 22 Node thành công, bao gồm hai tiến trình trao đổi qua loopback trên một Mac. Đã thử giải nén, cài vào kho tạm hai lần và kiểm tra plist. Chưa chạy LaunchAgent trên Mac mini thật hoặc kiểm tra qua hai mạng Internet.

### 2026-12-22 · Dựng video

- Tab #video: macos/VideoEngine.swift (ghép, màu, chữ, nhạc, xuất bằng AVFoundation + Core Image), macos/VideoEditor.swift (cầu nối WKWebView, khung xem trước native đặt trên #videoStage), aquaintel/video.js, video.css, video.py (data/video.sqlite). Xem trước và xuất dùng chung FrameCompositor.
- build.sh tạo file chạy mới rồi mới thay file cũ, tránh ghi đè lên ứng dụng đang mở.
- Kiểm thử: tests/video_engine.sh trên video tạo sẵn (ngang, dọc kiểu iPhone, HDR HLG), test_video.py, video.cjs. Đã chạy app trên bản sao với dữ liệu riêng: thêm clip, cắt, màu, khung, nhạc, lưu, xuất, xóa. Phần bấm chọn trong hộp Mở / Lưu của macOS chưa kiểm tra tự động. Chưa thử với video cá quay thật.

### 2026-12-22 · Màu video

- macos/VideoColor.swift thay bộ màu cũ (phủ một màu lên cả khung). Mỗi clip được đo một lần: trừ lớp mờ của nước theo từng kênh, cân bằng trắng theo vùng nhạt màu, bù đỏ khi đèn gần như không có đỏ. Sau đó chỉnh trong OKLab theo nhóm màu và nén vào một bảng tra 33³.
- HDR: AVFoundation chuyển HDR sang SDR khác nhau khi phát, trích ảnh và xuất. FootageColor gắn lại nhãn BT.709 trong composition để nhận khung hình gốc, FrameCompositor tự chuyển một lần cho mọi đường. tests/video_engine.swift so từng đường, gồm cả SDR trộn HDR.
- Thanh phát nằm dưới hình, không dùng điều khiển của AVPlayerView vì lớp phủ làm tối hình khi rê chuột.
- Swift 6.4 với -O từng cấp thiếu 12 byte cho hàm async VideoTimeline.init, làm hỏng bộ nhớ và app có thể văng. Đã tách phần đọc file sang Footage. macos/build.sh và tests/video_engine.sh chạy tests/async_frames.py, build dừng nếu lỗi này lặp lại.
- Màu cá (fish) kéo hồng do đèn tím về đỏ cam và làm đậm như phẩm màu; cá vốn đã đỏ rực không bị tối đi. Điện ảnh là mẫu mặc định cho clip mới, theo lựa chọn của chủ app.
- Mẫu màu được căn trên một clip HDR iPhone quay hồ đèn xanh tím. Chưa căn trên hồ thủy sinh, hồ biển hoặc nước vàng.
- look chuyển từ dự án sang từng clip; video.js upgrade() đọc dự án cũ.

### 2026-12-23 · Fanpage

- Tab #fanpage: aquaintel/fanpage.py, fanpage.js, fanpage.css, dữ liệu riêng data/fanpage.sqlite. Đọc Messenger và bình luận Page qua Graph API v27.0 mỗi 20 giây khi mở app Mac. Soạn theo luật và bảng hàng, chưa dùng LLM. Mặc định Soạn nháp, tự gửi bắt đầu với người thử.
- Không tự bình luận trong nhóm: Groups API đã ngừng, tự động hóa nick cá nhân dễ bị khóa.
- Kiểm thử bằng Facebook giả lập và xem giao diện trên trình duyệt. Chưa gọi API thật, chưa thử trong WKWebView. Cần xác minh với Page thật: trường link/from của hội thoại, tin nhắn riêng theo comment_id, mã tin gửi trùng mã tin đọc, quyền Standard Access.
- Tiếp theo: kết nối Page tập, sau đó xin Advanced Access cho Page chính thức. Hướng dẫn trong docs/FANPAGE.md.

### 2026-12-23 · Thông báo

- Tab #listener (chuông): aquaintel/listener.py, listener.js, listener.css, dữ liệu riêng data/listener.sqlite. API POST /listener, số chưa xem nằm trong /state. Không dùng thông báo macOS theo yêu cầu chủ app.
- EmbeddedJob.on_rows chuyển mọi bài vừa quét cho bộ nghe trước khi lọc giá / nhu cầu. Watcher 15 giây kiểm tra bản đồng bộ và Radar.
- So từ khóa có xét dấu khi người viết có gõ dấu (2 tầng khác 2 tặng). Đoán ý mua / bán theo dòng, dòng trống ý lấy theo tiêu đề phía trên.
- Kiểm thử: test_listener.py, thử giao diện trên trình duyệt với bản sao dữ liệu và lượt quét giả lập. Chưa thử với lượt quét Facebook thật hoặc trong WKWebView. Dữ liệu hiện có chưa có tin rao dàn hồ nào để đối chiếu.

### 2026-12-23 · Ngày giờ của bài

- dom.cjs đọc giờ đăng từ link trên bài: nhãn ẩn aria-labelledby, aria-label và chữ. published_precision = minute / hour / day / week khi chỉ ước lượng được. ui.py thêm seen_at (lần thấy đầu tiên), không sửa bản lưu gốc.
- 216 bài lưu trước đó đều thiếu giờ đăng.

### 2026-12-23 · Quét khi cửa sổ bị che

- Lượt 6 nhóm chỉ nhận 10, 0, 1, 1, 1, 1 bài vì WebKit ngừng vẽ trang khi cửa sổ bị che, Facebook không tải thêm. App.swift tắt việc này cho khung Facebook bằng SPI _setWindowOcclusionDetectionEnabled, có kiểm tra trước khi gọi.
- Thu nhỏ hoặc ẩn app vẫn làm trang ngủ. scan.js trả paused, lượt quét chờ thay vì kết thúc.
- Đối chiếu trên cùng nhóm thật, hai bản app riêng nằm ngoài màn hình: bản cũ 0 bài, bản mới đủ 30 bài.

### 2026-12-23 · Khung Facebook chạy phía sau

- Dashboard phủ lên khung Facebook. Khung giữ nguyên kích thước và không bị ẩn khi quét, vì view bị ẩn làm trang ngủ.
- scan.js chỉ coi hộp thoại có ô mật khẩu, iframe hoặc chữ xác minh là yêu cầu đăng nhập. Trước đó mọi hộp thoại đều làm lượt quét đứng chờ.
- Lịch thật chạy lại sau khi sửa lỗi cửa sổ bị che: hai nhóm đầu đủ 100/100 bài và đều có giờ đăng.

### 2026-12-23 · Săn tin mới

- native.py: options.hunt, kho ui/hunt/<nhóm>, đếm bài mới theo từng lượt, dừng sau 5 bài cũ liên tiếp. Bài đã biết được cập nhật chữ và bình luận, giữ giờ đăng đọc lần đầu.
- Đo thật 3 nhóm lúc 14:14: 17, 14 và 45 giây, đúng thứ tự mới đến cũ. Bài đăng 14:13 được đọc lúc 14:14.

### 2026-12-23 · Thông báo hiện mọi bài

- listener.py: lệnh feed, loại `any`. Trống từ khóa là mọi bài, bài đăng lại y nguyên gộp làm một, bài chưa rõ giờ đăng xếp cuối.
- listener.js: lọc khi gõ, hai danh sách Mọi bài và Tin báo chuông, màu theo giờ đăng.
- Thu thập: nút Chuyển sang Săn tin mới khi lịch thường đang chạy.

### 2026-12-23 · Không sót bài vừa đăng

- Facebook không đặt link cho bài chưa có bình luận tới khi con trỏ chạm vào giờ đăng. Trước đây các bài này bị bỏ qua ở mọi kiểu quét. scan.js giờ gửi sự kiện con trỏ để lấy link, thử tối đa 6 lần mỗi bài. Lần thử đầu trên 3 nhóm lấy thêm 33 bài bị sót.
- Săn tin mới dừng ngay khi bài trên cùng đã biết, đọc khi trang còn đang tải, nhịp 0,5 giây. Đo thật 6 nhóm: vòng xem nhanh khoảng 1,6 đến 2,8 giây mỗi nhóm.
- Trang gộp facebook.com/groups/feed không dùng được: chỉ ra nhóm xe, không xếp theo giờ.
- Thông báo: nút khoảng thời gian bấm lọc được, bài nền trắng.

### 2026-12-23 · Nhiều tài khoản Facebook

- macos/Accounts.swift giữ danh sách trong UserDefaults, mỗi tài khoản một WKWebsiteDataStore riêng. Tài khoản đầu là kho mặc định nên phiên cũ vẫn còn. aquaintel/accounts.js hiện danh sách trong tab Thu thập.
- WKWebView không đổi được kho cookie, nên App.swift mountSource() tạo khung mới khi đổi tài khoản.
- Giữ các kho mở suốt thời gian chạy: WebKit bỏ cookie chưa kịp ghi nếu kho đóng sớm.
- Kiểm thử: tests/accounts.sh (kho WebKit thật, cookie giả), tests/accounts.cjs. Phiên còn sau khi mở lại tiến trình đã đo bằng server cục bộ. Chưa thử đăng nhập Facebook thật với tài khoản thứ hai, chưa bấm thử trong app.

### 2026-12-23 · Kho dữ liệu

- Tab #storage: aquaintel/storage.py, storage.js, storage.css. POST /storage với list, check, delete. Đơn vị xóa là một bản lưu trong một ngày, vì kho Săn tin mới kéo dài nhiều ngày.
- Máy đã ghép nối giữ lại bản lưu rỗng thay vì xóa thư mục: đồng bộ coi thư mục mất là hỏng dữ liệu. /archives bỏ qua bản rỗng.
- Tin báo chuông đã xóa giữ dòng trống (payload NULL) để không báo lại từ bài đã lưu.
- Kiểm thử: test_storage.py, xóa thử trên bản sao dữ liệu thật qua trình duyệt. Chưa thử với Mac mini thật.

### 2026-12-24 · Kho cá

- Tab #stock: aquaintel/stock.py, stock.js, stock.css. POST /stock với list, loss, have, assign, remove. Kho không có bảng riêng, mọi con số tính lại từ sổ.
- Thêm hai loại dòng trong entries: loss (cá chết) và have (cá có sẵn), total luôn bằng 0. Lệnh list của ledger chỉ trả in / out / fee. Giữ nguyên định dạng đồng bộ để không phải nâng VERSION.
- Hao hụt trỏ tới lô bằng uid trong sync_ids, ghi ở đầu ghi chú dạng [lô …], vì id khác nhau giữa các máy.
- Kiểm thử: test_stock.py, bấm thử trên trình duyệt với bản sao sổ thật. Chưa thử trong WKWebView và với Mac mini thật.

### 2026-12-24 · Phân nhóm dữ liệu v2.0

- Lỗi gốc: chỉ cần thấy từ khóa là gắn nhóm, nên bài đèn có "chân inox" hoặc bài nhắc tới hồ đều vào tab Hồ cá. Thêm classification/context.py để tách hàng đang rao với hàng chỉ nhắc tới và đối chiếu dấu tiếng Việt.
- Trên 1.517 bài: 602 bài đổi nhóm, 42 bài rời Hồ cá, 161 bài bán hồ thật được thêm vào, Chưa xác định giảm từ 837 xuống 444.
- Bài chỉ có kích thước hoặc chỉ có ảnh vẫn ở Chưa xác định. Chưa đo trên bài mới ngoài tập này.
- Kiểm thử: test_classification.py thêm ca từ bài thật, xem lại tab Hồ cá trên bản sao dữ liệu. Chưa thử trong AquaIntel.app.

### 2026-12-24 · Bóc giá cá

- Thêm aquaintel/fishprices.py cho bài thuộc nhóm cá, nối vào ui.classify_rows và lượt quét Giá cá trong native.py. prices.quotes giữ nguyên cho Nhu cầu và làm dự phòng. Mỗi dòng giá thêm Nhóm, Giá số, Số lượng, Đơn vị, Đơn giá.
- Gắn nhãn tay 79 giá từ bài cá đã lưu: bản cũ đúng 15, bản mới đúng 77. Bộ này dùng để sửa luật nên con số lạc quan. Trên price_evidence.csv chưa dùng khi viết luật, lần chạy đầu đúng 7/12 giá rõ và gán sai cá 1 dòng; đã sửa các lỗi đó. Cần đo lại trên bài mới quét.
- Bảng giá từ 20 lên 87 dòng, gồm cả bài bán cá lẫn thiết bị. Vẫn ít vì đa số bài không ghi giá. Xem 18 ảnh của bài bán cá không giá: không ảnh nào ghi giá cá, nên chưa cần đọc chữ trong ảnh.
- taxonomy.json: thêm tên gọi còn thiếu, chuyển "lk beo" (lau kính da beo) từ Tai tượng sang Pleco. Không bài nào đổi nhóm lớn.
- Kiểm thử: test_fishprices.py, test_fishprices_ui.py, xem Bảng giá trên trình duyệt với bản sao dữ liệu. Chưa thử trong AquaIntel.app.

### 2026-12-25 · Kèo: ghép khách tìm mua với hàng đang có

- Thêm aquaintel/leads.py, deals.js, POST /deals và mục Kèo trong tab Thông báo. Ghép theo loài, size, khu vực với Kho cá trước, rồi bài bán của người khác. Chỉ soạn tin nhắn, không tự gửi.
- Nhận khách tìm mua trên 52 bài gắn nhãn tay: phân loại cũ đúng 12, bộ của Thông báo đúng 45 nhưng thừa 21, bản mới đúng 50 và thừa 4. Bộ này dùng để sửa luật nên con số lạc quan. Ý mua mới cũng áp vào tab Dữ liệu.
- Trên bản sao dữ liệu: 38 khách tìm cá trong 7 ngày, 32 có hàng để ghép, 14 khớp tốt (7 nhờ cá trong kho). Chưa liên hệ khách hay người bán nào nên chưa biết kèo nào chốt được.
- Kho không ghi size và phẩm cá nên tin nhắn luôn nói sẽ xem lại. Chưa tính lời vì đa số bài không ghi giá.
- Kiểm thử: test_leads.py, toàn bộ test Python và Node, bấm thử trên trình duyệt với bản sao dữ liệu. Chưa thử trong AquaIntel.app và với bài quét mới.

### 2026-12-25 · Cần mua: tìm hàng theo số ngày

- Thêm aquaintel/seek.py, seek.js, tab #seek, POST /seek (list, save, delete, mark, scan). EmbeddedJob.sweep trong native.py đọc lùi 1 đến 30 ngày một lần, gác lịch đang chạy rồi trả lại.
- Trên bản sao dữ liệu, 7 ngày: 12 bài cho dàn hồ 2, 3 tầng, gồm 4 đúng món, 2 cần hỏi số tầng, 6 nhận đóng. Luật viết từ chính các bài này nên bài mới có thể sót.
- Kiểm thử: test_seek.py, toàn bộ test Python và Node, bấm thử trên trình duyệt. Quét theo ngày mới thử bằng dữ liệu giả, chưa chạy với Facebook thật.

### 2026-12-25 · Tách tin rao, cần mua, hỏi đáp, chuyện trò

- Đọc và gán nhãn tay 1.590 bài khác nhau. Luật cũ chỉ nhận ra 43% tin rao và 2/100 câu hỏi; hơn nửa số bài là "Chưa xác định".
- Thay bằng mô hình học từ các nhãn đó. Trên 379 bài giữ riêng: tách mua bán với hỏi / chuyện trò đúng 95,8% (luật cũ 62%). Chia 5 phần: 97,5% trên 93% bài đủ chắc, phần còn lại vào Chưa rõ.
- Dữ liệu có hàng nút loại tin và nhãn bấm sửa được ngay dưới bài. Bỏ ba nút lọc cũ bị trùng.
- Thông báo, Kèo, Cần mua dùng chung loại tin. Bài nhận nhầm là người mua giảm từ 48 còn 14 trên tập nhãn (chia 5 phần).
- Còn yếu: Chuyện trò chỉ nhận ra 60%, nhiều bài khoe cá ngắn nằm ở Chưa rõ hoặc lẫn vào Tin rao. App chưa đọc ảnh nên bài không chữ luôn là Chưa rõ.
- Chưa kiểm tra trong AquaIntel.app đang chạy; đã thử giao diện trên bản sao dữ liệu.

### 2026-12-26 · Xem bài trong popup

- Thêm macos/PostWindow.swift. Link nhóm và bài Facebook trong giao diện mở ở popup nổi trên cửa sổ chính, dùng phiên đăng nhập đang chọn. Nút Mở bằng web hoặc Cmd+bấm mở trình duyệt mặc định.
- Kiểm thử: tests/post_window.sh, mở thử một bài công khai khi chưa đăng nhập. Chưa bấm thử trong AquaIntel.app.

### 2026-12-26 · Xử lý sâu trước khi lưu

- Thêm aquaintel/refine.py. Store.add, Store.refresh và EmbeddedJob.batch đều chạy bước này, nên app Mac, CLI và import-feed lưu cùng một dạng. Bài cũ được xử lý khi đọc, không ghi đè file.
- Làm sạch: ký tự ẩn, chữ kiểu lạ, "Ẩn bớt", khoảng trắng. Chữ gốc nằm ở raw_text nếu có thay đổi. Nhãn sửa tay gắn với chữ gốc vẫn được dùng.
- Trường facts: loại tin và độ chắc, giá quy ra đồng, kích thước hồ (cm), độ dày kính, vùng, quận / tỉnh, số điện thoại, issues (no_text, thin, cut, no_price, hidden_price). Sửa luật thì VERSION đổi và facts được đọc lại.
- Trên bản sao 2.709 bài: tin rao đọc được giá tăng từ 416 lên khoảng 580 trên 1.888. Phần còn lại đa số không ghi giá. 372 bài có kích thước, 807 bài có khu vực, 275 bài có số điện thoại.
- Đọc mắt bốn mẫu bài, luật được sửa sau mỗi mẫu. Mẫu cuối 80 bài có 2 bài đọc sai giá (số nhà 58/33c, giá che 1tr3xx), đã sửa; chưa đo lại trên mẫu mới. Chưa có bộ nhãn tay cho giá đồ và hồ.
- Kiểm thử: test_refine.py, toàn bộ test Python và Node, xem trên trình duyệt với bản sao dữ liệu. Chưa quét Facebook thật.

### 2026-12-26 · AI đọc kỹ bài khó

- Thêm aquaintel/deep.py, deep.js, nút Chạy AI trong Kho dữ liệu, POST /deep với action state, count, start, stop. Mô hình qwen3:14b qua Ollama tại 127.0.0.1:11434.
- Chỉ đọc bài luật chưa hiểu: chưa rõ loại hàng, hoặc tin rao có số mà chưa có giá. Bài trùng chữ đọc một lần. Trên bản sao có 892 bài, khoảng 20–30 giây một bài.
- data/deep.sqlite giữ câu trả lời gốc theo hash chữ. checked() lọc lại mỗi lần đọc: tên phải có trong bài, giá phải khớp với chữ ghi giá trong bài. Đổi checked() không cần chạy lại AI.
- AI chỉ điền chỗ trống: loại hàng khi luật để unknown, giá khi chưa có giá nào. Không dùng kind của AI vì đoán mục đích bài kém hơn luật.
- Ollama đang tắt thì ready() tự mở bằng open -g -a Ollama, đợi tối đa khoảng 30 giây rồi chạy tiếp.
- caffeinate giữ máy thức, deep.lock chặn hai cửa sổ cùng chạy, tự dừng khi dùng pin hoặc Ollama lỗi 3 lần liền, trả RAM khi xong.
- Đã đọc tay khoảng 40 bài AI trả lời: 8 bài được thêm giá, đều đúng. Mẫu nhỏ, chưa chạy hết một đêm và chưa thử trong AquaIntel.app.

### 2026-12-26 · Vòng tự học

- Thêm aquaintel/learn.py: study() tính lại toàn bộ luật từ câu trả lời của AI và nhãn sửa tay, rồi lọc bằng VOTES 3, AGREE 0.9, KNOWN 0.7. Lưu lessons, banned, progress trong data/learn.sqlite.
- Thứ tự xếp loại: nhãn tay, luật có sẵn, AI đọc bài đó, luật tự học. Luật tự học chỉ điền chỗ trống.
- Nhãn sửa tay cũng được đưa vào câu hỏi cho AI làm ví dụ (tối đa 8 bài, đã che số điện thoại).
- Tự chạy khi máy rảnh: Runner.watch đọc HIDIdleTime mỗi 5 giây, cờ data/deep_auto, mặc định tắt.
- Chấm thử trên bản sao: giấu một phần tên hàng khỏi luật, thầy dạy sai 10% thì luật học được đúng 98%, phủ 20% bài bị giấu; thầy sai 25% thì đúng 97%, phủ 6%. Đây là mô phỏng, chưa phải kết quả từ một đêm AI thật.
- Chưa học: ý mua / bán từ nhãn anh sửa. Phần đó vẫn là mô hình purpose.json.
