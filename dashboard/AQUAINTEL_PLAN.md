# AquaIntel — Kế hoạch triển khai và bàn giao cho AI

Ưu tiên hiện tại là AquaIntel.app dùng WebKit nhúng và backend Python cục bộ. Nút Bắt đầu phải tự thu bài trong một cửa sổ, không cần nhắn trợ lý. Nghiệm thu bằng nhóm thật sau kiểm thử ngoại tuyến.


## 21/12/2026 — Customer Intent Radar

Mục tiêu mới: tìm tín hiệu mua ngoài Facebook và theo dõi việc tiếp cận đến đơn hàng xác nhận. Bản đầu: adapter YouTube API, Google Alerts Atom, nhập bằng chứng nguồn khác, phân loại theo luật, điểm ưu tiên và hàng đợi xử lý riêng. Không tự gửi nội dung, không thu hồ sơ liên hệ. Chỉ kiểm thử ngoại tuyến, bước nghiệm thu tiếp theo là chạy nguồn thật và đối chiếu từng tín hiệu với URL gốc, đo tỷ lệ phù hợp. Chưa tích hợp mô hình AI, TikTok tự động, lịch quét và nguồn trả phí.

## 18/12/2026 — Nhánh khảo sát nhu cầu đã duyệt

Mục tiêu là chọn dòng cá và size đáng thử với vốn nhỏ. Giữ khảo sát giá hiện có. Thêm khảo sát nhu cầu theo tên cá và khám phá ngoài danh sách. Dùng trực tiếp trong AquaIntel, lưu bằng chứng tại máy. Các mốc dưới đây thuộc nhánh nhu cầu, không đổi số mốc dự án gốc.

1. Thu bài tìm mua, tin chào, bình luận muốn mua và câu hỏi kể cả khi thiếu giá. Không dùng tập chỉ lọc giá để suy rộng nhu cầu. Lưu nguồn, thời gian, nội dung và liên kết. Loại bài xóa, trùng ID và tin đăng lặp.
2. Chuẩn hóa tên, bí danh, size, số lượng, giá và ý định. Ưu tiên luật tiếng Việt, xem lại trường hợp mơ hồ. AI có cấu trúc là bước bổ sung khi có cấu hình và đánh giá trên mẫu gán nhãn. Tách ngân sách người mua khỏi giá chào. Điểm thử nghiệm tìm mua 10, chốt 9, tồn kho 7, ship 6, giá 5, xin thông tin 3, khen 1, cảm xúc 0. Hiệu chỉnh trước khi dùng xếp hạng.
3. Bảng nhu cầu theo dòng cá, bằng chứng từng tín hiệu, so sánh cung cầu, phân tích size và giá, xu hướng 7/30/90 ngày với kỳ trước. Tách lượt khỏi người duy nhất, nêu rõ thiếu dữ liệu, không coi tương tác là đơn. Khám phá tên ngoài danh sách cần xác nhận. Kiểm tra chéo nhiều nhóm và độ phủ thời gian trước khi khuyến nghị.
4. Theo dõi lại bài, tồn kho công khai, báo hết và nhập lại. Không suy diễn tốc độ bán từ bình luận. Chỉ gộp người khi có mã ổn định, giảm lưu thông tin cá nhân.
5. Điểm cơ hội dự kiến gồm nhu cầu 30%, thiếu cung 20%, lãi sau hao hụt và chi phí 20%, tăng trưởng 15%, tốc độ tiêu thụ 10%, phù hợp vốn và diện tích 5%. Thiếu mẫu hoặc giá vốn thì chưa xếp hạng. Truy ngược mọi kết luận về bài gốc.
Cập nhật 16/12/2026 · Thư mục làm việc `dashboard/` trong repo AquaStudio · Người dùng trao đổi bằng tiếng Việt.

## Lệnh giao việc cho AI tiếp theo

> Đọc PROGRESS.md, AQUAINTEL_PLAN.md và README.md, kiểm tra git status, chạy kiểm thử hiện có, rồi triển khai mốc M1 trực tiếp. Giữ nguyên dữ liệu, thay đổi chưa commit và giao diện CLI. Không mở Google Chrome hệ thống. Nếu chưa chạy được Facebook thật, hoàn thành phần kiểm thử và nhập dữ liệu ngoại tuyến có thể làm được, ghi rõ phần chưa xác minh. Cập nhật PROGRESS.md sau mỗi phần việc. Chỉ hỏi anh khi cần đăng nhập thủ công, URL nguồn mới hoặc quyết định kinh doanh chưa có dữ liệu.

Đây là lộ trình toàn dự án. M1 là phạm vi lập trình trước mắt. Không triển khai đồng loạt các mốc, không bật lịch chạy hay phát sinh chi phí API chỉ vì chúng nằm trong kế hoạch.

## 1. Quyết định kinh doanh cần hỗ trợ

Công cụ nội bộ cho một người kinh doanh cá cảnh tại Việt Nam, ưu tiên TP.HCM. Mục tiêu là tìm nguồn rẻ để cạnh tranh giá sau khi tính hao hụt. Bắt đầu với Hồng mi bóng đêm, Congo và cá cầu vồng. Danh mục, tên gọi khác và nguồn phải thêm được qua cấu hình hoặc giao diện.

Mỗi sáng, người dùng cần biết dòng nào đang được tìm, size nào, ở đâu, đối thủ chào bao nhiêu, nguồn nào còn hàng, giá nhập tối đa, lô thử bao nhiêu con và rủi ro tồn kho. Mỗi kết luận phải truy ngược được tới bài gốc, thời gian, số mẫu, phạm vi thu thập và giả định chi phí. Nếu thiếu căn cứ, ghi rõ cần xác minh gì.

## 2. Trạng thái đã kiểm tra

| Thành phần | Hiện có và giới hạn |
|---|---|
| `aquaintel/__main__.py` | Python 3.12+, argparse, gọi Node qua subprocess, nhận JSON từng dòng, lưu SQLite và xuất JSON/CSV. Checkpoint hiện bỏ qua ID cũ và dừng khi đủ tổng số bài. Chưa dùng được để cập nhật giá hằng ngày. |
| `aquaintel/browser.cjs`, `dom.cjs` | Node 20+, Playwright Core bất đồng bộ. Đọc nhóm, cuộn, mở nội dung, đọc bình luận và phản hồi. Chế độ khách chỉ đọc bảng tin. Chưa xác nhận CLI chạy xuyên suốt trên Facebook thật. |
| `run.command` | Launcher macOS đang truyền --public. Không dùng lệnh này để thử lưu phiên đăng nhập. |
| `tests/test_cli.py`, `tests/dom.cjs` | 3 test Python và 6 test Node đạt ngoại tuyến. Chưa chứng minh độ chính xác trên DOM thật. |
| `data/20261216/` | 100 ID bài và 148 bình luận có chữ lấy qua trình duyệt tích hợp đã đăng nhập, sắp xếp Phù hợp nhất. 7 bài rút gọn. Không phải mẫu ngẫu nhiên hay toàn bộ thị trường. |
| `data/verified/924432469153681/` | Mẫu phiên khách 6 bài, có thể trùng mẫu trên. Không cộng thẳng hai tập. |

Các thư mục data, .aquaintel và .browsers bị Git bỏ qua. Máy mới có thể thiếu toàn bộ mẫu. Không đưa dữ liệu cá nhân vào Git. Không chạy lại `data/20261216/report.py` trên dữ liệu mới vì script gắn nhãn theo vị trí dòng. `market.csv`, `prices.csv` là bản diễn giải thủ công cần kiểm chứng. Ưu tiên `feed.json` cho nhập liệu, đối chiếu `posts.json` để lấy link. Không khẳng định có 100 bài mới nhất hay doanh số từ các bài đó.

## 3. M1 — Thu thập độc lập, kiểm tra được

Giao diện nhập URL nhóm được đưa lên M1. Dùng AquaIntel.command để chạy thử. Quản lý danh sách nhiều nguồn vẫn thuộc M2.

### Thiết lập và kiểm thử

Chạy trong dashboard trên macOS Apple Silicon. Giữ cầu nối Node hiện tại để tránh viết lại trước khi có kiểm thử tương đương. Dùng pnpm, tạo và kiểm tra lockfile. Xem README.md khi cần cài mới.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
pnpm install
python -m unittest discover -s tests
node --test tests/dom.cjs
```

Thử thật khi máy có mạng và giao diện đồ họa. Dùng Chromium riêng do Playwright quản lý. Chrome hệ thống từng crash trong sandbox. Không tự động chuyển sang Chrome hệ thống khi thiếu binary. Nếu lỗi khởi động, dừng và ghi nguyên nhân.

```sh
export PLAYWRIGHT_BROWSERS_PATH="$PWD/.browsers"
node node_modules/playwright-core/cli.js install chromium --no-shell
export GROUP_URL='https://www.facebook.com/groups/924432469153681'
python -m aquaintel login
python -m aquaintel collect --url "$GROUP_URL" --limit 10 --comments --output ./data/pilot
python -m aquaintel collect --url "$GROUP_URL" --limit 100 --comments --output ./data/pilot
```

URL chỉ là đầu vào thử nghiệm. Thêm --public để chạy phiên khách. Phiên ChatGPT và hồ sơ Playwright tại .aquaintel/chromium-profile tách biệt. Ưu tiên tái dùng hồ sơ Playwright hợp lệ. Không xuất cookie, sao chép phiên ChatGPT, lưu mật khẩu hoặc tự vượt xác minh. Chỉ cần đăng nhập tay khi chưa có phiên hợp lệ. Khi bị hạn chế, lưu tiến độ, báo trạng thái và dừng.

### Thứ tự thực hiện

- [x] Tạo lệnh `python -m aquaintel import-feed --input <file> --url <group> --output <dir>` dùng chung bộ chuẩn hóa và lưu trữ. Đã kiểm thử ngoại tuyến. Đọc r/c/s thành lượt cảm xúc/bình luận/chia sẻ, u là số tài khoản quan sát được trong phần bình luận của từng bài. images có thể là link trang ảnh. Giữ trường thiếu là null. Không tự tạo ID Facebook, ngày đăng hay người bình luận.
- [ ] Thêm fixture giả lập đã ẩn danh cho HTML tiếng Việt và Anh. Bao phủ nhãn “13 cảm xúc”, “18 bình luận”, “1 lượt chia sẻ”, link bài trong comment, video pcb, ngày giờ, nút Xem thêm, bài chỉ có ảnh, nhiều sản phẩm và popup đăng nhập. Đối chiếu ID với đúng nhóm, tránh gán nhầm bài chia sẻ.
- [ ] Khi mở bài chi tiết, giữ dữ liệu bảng tin nếu tab lỗi. Gộp bình luận theo ID, giữ quan hệ trả lời. Tách số bình luận Facebook công bố, số đọc được, số tài khoản phân biệt quan sát được và mức độ tải đủ. Không cộng reaction với comment để suy ra số người. Không lưu tên tài khoản cá nhân nếu chỉ cần đếm.
- [ ] Phân biệt tiếp tục một lần quét bị ngắt với bắt đầu lần quét mới. Mỗi lần có run_id, source, mode, started_at, ended_at, status, counters, stop_reason. Lưu ngay từng bài. Lần mới cập nhật cả bài cũ, lưu thay đổi nội dung và chuỗi tương tác theo thời gian. Tách hash nội dung khỏi chỉ số tương tác. Chặn chạy song song cùng profile.
- [ ] Xuất posts.json, posts.csv, stats.json theo lần chạy. Ghi log JSON không chứa bí mật. Thống kê số bài mới, trùng, cập nhật, lỗi, rút gọn, trường trống và nguyên nhân dừng. Che số điện thoại trong bản phân tích và trước khi gửi AI.
- [ ] Kiểm tra thủ công 10 bài đầu rồi chạy đến 100 ID nếu có đủ. Ngắt giữa chừng, chạy lại, đóng mở lại trình duyệt để kiểm tra phiên. So sánh từng trường với Facebook, ghi số đúng/số đối chiếu và số lấy được/số có hiển thị. Không tính null là đúng khi chưa kiểm tra.

**Nghiệm thu M1:** Nhập mẫu hai lần vẫn có 100 ID, giữ được 148 bình luận có chữ nếu mẫu còn trên máy. CSV và JSON khớp. Test mất phiên, mất mạng, DOM đổi, ngắt và tiếp tục đều đạt. Có báo cáo riêng cho thử nghiệm thật. Nếu chưa thử thật, giữ mốc ở trạng thái chưa hoàn thành.

## 4. Các mốc tiếp theo

### M2 — Nhiều nguồn và lịch sử thị trường

- Python 3.12+, FastAPI, PostgreSQL, SQLAlchemy, Alembic, Docker Compose. Chạy trình duyệt có cửa sổ trên macOS. API và DB mặc định chỉ phục vụ nội bộ. Tách collector, adapter nguồn, storage, parser, analytics và API.
- Bảng chính gồm sources, runs, posts, post_snapshots, comments, products, aliases, offers, supplier_quotes, costs. Khóa bài theo nền tảng và ID, liên kết nhiều nguồn nếu cần. Lưu UTC, hiển thị Asia/Ho_Chi_Minh. Giá VND dùng số nguyên. Giữ dữ liệu quan sát riêng với kết quả suy luận.
- CRUD nguồn gồm URL, tên, loại, vai trò đối thủ/nhà cung cấp/cộng đồng, tần suất, bật tắt, lần thành công cuối. Mở rộng lần lượt từ Group sang Page, shop profile, search bằng adapter riêng. API chạy tay, xem log, xem lịch sử.
- Nghiệm thu bằng hai nguồn, hai lần quét có bài sửa giá, migration trên DB trống, import lại không nhân bản và phục hồi được từ backup.

### Yêu cầu bắt buộc xuyên suốt M1–M4 — Lưu bài làm bằng chứng cho từng giá

- Ngay khi thu thập, lưu bản nội dung bài tại thời điểm đọc, ID, URL cố định, nguồn, giờ thu thập, ngày đăng nếu có và trạng thái đầy đủ/rút gọn. Nếu giá nằm trong bình luận, lưu cả bình luận, ID và link bình luận khi có, cùng bản bài cha. Giá trong ảnh cần bản ảnh liên quan lưu cục bộ nếu được phép, không chỉ URL tạm.
- Mỗi giá phải tham chiếu đúng phiên bản bài và câu hoặc ảnh chứa giá. Nhiều giá trong một bài dùng chung bản lưu nhưng trỏ đúng từng dòng. Không đưa giá thiếu bằng chứng vào thống kê. Ghi giá mới bằng phiên bản mới, giữ bản cũ kể cả khi nguồn sửa, xóa hoặc mất quyền xem.
- Trên dashboard, bấm vào giá để xem bản lưu, tô sáng đoạn ghi giá và có nút mở bài gốc trên Facebook. Xuất CSV kèm link, nội dung đã lưu, bằng chứng và trạng thái rút gọn.
- Nghiệm thu bằng bài có hai giá, giá nằm trong bình luận và bài bị sửa rồi xóa. Khi ngoại tuyến vẫn xem được nội dung ứng với từng giá cũ.

### M3 — Chuẩn hóa tin tiếng Việt

- Một dòng cho từng sản phẩm, size và điều kiện bán trong bài hoặc bình luận. Lưu tên gốc, mã chuẩn, biến thể, giới tính, size min/max, đơn vị, số lượng, khu vực, giá gốc, giá lẻ/sỉ, MOQ, giá cả lô, quà tặng, ship, tình trạng hàng, trích đoạn, độ tin cậy và phiên bản parser.
- Phân loại selling, buying, wholesale, restock, price_inquiry, product_inquiry, discussion, review, other. Tách người tìm mua khỏi người trả lời chào bán. Dùng quy tắc trước, OpenAI Structured Outputs cho trường hợp khó khi đã có ngân sách. Cache theo nội dung, ngữ cảnh và phiên bản. Có hàng chờ sửa tay.
- Ví dụ kiểm thử: Fila 7–8 60k và Fila đã ra kỳ 10 120k phải tách thành hai giá. Không tự quy đổi 1xx, 80, 4m, 400 lúa khi thiếu xác nhận. Ba Tambra 400k chưa rõ bán lô hay lẻ. Không gộp cá khác phẩm hoặc gán giá bình luận sang bài tìm mua.
- Nghiệm thu bằng tập mẫu gắn nhãn theo ID, đo riêng độ chính xác tên, size, ý định và giá. Không có giá tự suy diễn trong tập kiểm tra.

### M4 — Công cụ quyết định nhập và bán

React, TypeScript, Vite, Tailwind, shadcn/ui, Recharts, pnpm. Giao diện tiếng Việt. Làm bảng quyết định trước biểu đồ.

1. Mỗi dòng hiển thị sản phẩm, size, khu vực, số tin tìm mua, số tin chào bán, giá lẻ trung vị, báo sỉ, giá nhập trần, biên dự kiến, độ phủ và link gốc. Lọc 7/30/90 ngày, nguồn và khu vực.
2. Giá gồm min, max, trung bình, trung vị và lịch sử theo đối thủ. Chỉ so sánh cùng biến thể, size, đơn vị bán và khu vực. Loại bài đăng lại cùng lô khỏi thống kê độc lập khi có căn cứ.
3. Nhu cầu gồm bài tìm mua, bình luận muốn mua, hỏi giá và hỏi ship riêng. Tỷ lệ cung/cầu = số tin bán / số tin tìm mua cùng phân khúc. Nếu mẫu số bằng 0, hiển thị chưa đủ dữ liệu. Không tính tương tác thành giao dịch.
4. Danh bạ nhà cung cấp, lịch sử báo giá, MOQ, ngày báo, tần suất về hàng, link và độ tin cậy. Phân biệt giá chào, giá chốt xác nhận và giá vốn thực.
5. Cho nhập giá bán P, tỷ lệ hao hụt h, phí mỗi con nhập F, chi phí mỗi con bán C và biên mục tiêu m. Giả định bán hết cá sống, giá nhập trần = (P × (1 − m) − C) × (1 − h) − F. Với P=50.000, h=10%, F=3.000, C=5.000, m=25% phải ra 26.250đ. Phân bổ phí lô đúng một lần. Thêm kịch bản bán chậm, cá tồn và giảm giá. Thiếu đầu vào thì không đề xuất nhập.
6. Chỉ đề xuất số lượng khi có vốn khả dụng, sức chứa, MOQ, tồn hiện tại và tốc độ bán thực tế. Nếu thiếu, xếp vào danh sách cần khảo sát.

Nghiệm thu bằng cách chọn một dòng Fila, xem bài gốc, đổi hao hụt và xác nhận giá trần thay đổi đúng. Hiển thị rõ dữ liệu mẫu, thiếu và cũ.

### M5 — Tự động hóa trên Mac mini

APScheduler, một worker trình duyệt cho mỗi profile, lịch theo nguồn, chống trùng job, khôi phục sau reboot, retry có giới hạn cho lỗi tạm thời. Cảnh báo phiên hết hạn, nguồn mất dữ liệu, giá giảm, báo sỉ mới, nhu cầu cao và nguồn cung thấp. Ngưỡng, độ mới và số mẫu tối thiểu có thể cấu hình. Kiểm thử lịch, múi giờ, mất mạng, chống spam. Chỉ bật chạy định kỳ và gửi thông báo ngoài ứng dụng khi anh yêu cầu.

### M6 — Khi bắt đầu bán

Theo dõi lô nhập, chi phí thực, số chết, tồn, đơn bán, giảm giá, lợi nhuận và ngày thu hồi vốn. Phân biệt thời gian tin đăng đến khi người bán báo hết với tốc độ bán thực tế của cửa hàng. Bài bị xóa không chứng minh đã bán.

## 5. Nhật ký bàn giao

Xem [PROGRESS.md](PROGRESS.md). Cập nhật file này sau từng phần việc, kèm kết quả kiểm tra và việc tiếp theo.
