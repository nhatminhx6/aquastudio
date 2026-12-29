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

**Dữ liệu tích lũy:** Tổng quan, Bảng giá, Bài viết và Nhu cầu mặc định dùng tất cả bản lưu mà app nhận diện (các lượt UI, bản nhập và bản thu thập CLI chuẩn). Gộp theo ID bài, cập nhật chỉ số theo lần thu thập gần nhất có giá trị (không cộng dồn lượt tương tác), hợp nhất bình luận đã quan sát và giữ các dòng giá của nội dung không đổi. Nếu nội dung giá thay đổi, không hiển thị lại giá cũ như giá hiện tại. Mỗi lượt vẫn được lưu riêng và chọn được ở bộ lọc Bản dữ liệu. CSV/JSON ở chế độ tích lũy xuất bản đã gộp. Nút **Xóa** xóa vĩnh viễn bài khỏi mọi lượt quét trên máy, kể cả khi đang quét. Tick nhiều bài, hoặc bấm **Chọn cả … bài đang lọc**, để xóa một lần. App chỉ giữ lại ID của bài đã xóa để không lưu lại khi quét tiếp.

Trong Thu thập, tên cá là bộ lọc tùy chọn cho cả Giá cá và Nhu cầu. Để trống để tự nhận diện từ nội dung bài và bình luận (nếu bật); Giá cá vẫn chỉ lưu bài có giá rõ, kể cả giá chưa nhận diện được tên cá. Tên tự suy ra cần kiểm tra bằng chứng gốc. Để giới hạn dòng cá, nhập tên cách nhau bằng dấu phẩy, ví dụ `Congo, Hồng mi bóng đêm, Cá cầu vồng | Rainbowfish` (dấu `|` dành cho bí danh trong Nhu cầu). Chọn Khám phá để thu ứng viên mới và duyệt chúng trong Nhu cầu.

Trong Nhu cầu, nhập lại tên để quét cả bản lưu cũ, hoặc để trống để tự phân tích từ tên trong bảng giá và các lượt khảo sát. Chọn Tất cả nếu bản lưu thiếu ngày đăng. Các kỳ 7/30/90 ngày dùng ngày đăng theo giờ Việt Nam. Bấm tên cá để xem từng câu, size, giá và nguồn. Số lượt chưa khử trùng theo người. Các bài dài giống hệt sau chuẩn hóa được gộp theo nội dung, bình luận thiếu ID được gộp theo bài và câu. Giá trên tin tìm mua là ngân sách đề nghị. Không dùng tỷ lệ tín hiệu/bài chào làm ước lượng doanh số.


**Bảng giá:** đọc cả cách ghi né bộ lọc như `6.0.0`, `5OOk`, `3 xị`, `100xu`, `1đ1`, `một trăm ka`, `400/1` và số viết tắt như `11 thần tiên (150)`. Cột Giá mỗi con chỉ có số khi bài ghi rõ bán mấy con. Giá che số (`3xx`, `2@@`), khoảng giá (`3-5k`) và `4m` bị bỏ qua, không đoán. Tìm theo tên nhóm cũng ra tên gọi khác, ví dụ "hồng mi bóng đêm" ra cả fila.

## Sổ thu chi

Mở Nhập / Bán. Chọn Nhập hàng, Bán hàng hoặc Chi phí và ghi khoản đã thanh toán theo ngày, nhóm hàng, số lượng và đơn giá. Tiền trong sổ tính bằng nghìn đồng: gõ 120 là 120k, 2,5 là 2.500 đồng. Ghi phí riêng để tránh tính hai lần. Các thẻ tổng và biểu đồ dùng khoảng thời gian ở đầu trang. Lịch sử chia hai cột: nhập hàng và chi phí bên trái, bán hàng bên phải, mỗi cột có tổng riêng. Bộ lọc trong lịch sử chỉ đổi danh sách và tổng của hai cột. Sửa giao dịch để chỉnh hoặc xóa mềm. Tồn kho và lãi của cá xem trong Kho cá. Sổ không quản lý công nợ. Thoát app trước khi sao lưu riêng data/cashbook.sqlite. Chạy kiểm thử bằng `.venv/bin/python -m unittest discover -s tests` và `node --test tests/*.cjs`.

## Kho cá

Tab **Kho cá** tính số cá còn lại, vốn thật và lãi từ giao dịch nhóm Cá trong Nhập / Bán. Không cần nhập lại.

- Mỗi lần nhập là một lô. Bán ra trừ lô cũ nhất trước, chỉ trừ lô có ngày nhập không sau ngày bán. 1 cặp tính là 2 con.
- **Ghi hao hụt** trong từng lô. Vốn của con chết chia đều cho con còn sống: nhập 100 con giá 20k, chết 15 thì vốn thật là 23,5k/con. Lô chết hết tính thẳng vào lỗ.
- **Cá có sẵn** dành cho cá đã nuôi trước khi dùng app, không ghi vào tiền chi.
- Tên được khớp không phân biệt hoa thường và chữ "cá" ở đầu. Đơn bán không khớp nằm ở **Đơn bán chưa khớp kho**, tiền chưa tính vào lãi. Chọn dòng cá để trừ kho, tên cũ được giữ trong ghi chú của giao dịch.
- Lãi đã trừ vốn, cá chết và chi phí nhóm Cá. Chưa trừ thức ăn và phụ kiện.
- Hao hụt và cá có sẵn nằm trong data/cashbook.sqlite, đồng bộ cùng sổ. Cập nhật app trên cả Mac mini, vì bản cũ hiện các mục này thành dòng 0k trong lịch sử.

## Customer Intent Radar — Khách tiềm năng ngoài Facebook

Mở lại **AquaIntel.app → Khách tiềm năng**. Danh sách mặc định gồm Hồng mi bóng đêm/Fila, Congo và cá cầu vồng; sửa danh sách hoặc thêm bí danh bằng dấu `|`.

- **YouTube:** trong [Google Cloud Console](https://console.cloud.google.com/apis/library/youtube.googleapis.com), bật YouTube Data API v3 cho project, tạo API key và giới hạn key cho API này. Dán key vào Radar rồi bấm Quét YouTube. Key chỉ được gửi qua localhost tới adapter và không lưu trong database. Có thể dùng biến môi trường `YOUTUBE_API_KEY` khi chạy backend từ Terminal. Mỗi lượt lấy tối đa 5 dòng × 4 video (đăng trong 90 ngày gần nhất) × 50 bình luận cấp một/video, bỏ trùng video và ID bình luận. Không quét reply hoặc tất cả trang kết quả.
- **Google Alerts RSS:** vào [Google Alerts](https://www.google.com/alerts), tạo cảnh báo như `"hồng mi bóng đêm" "cần mua" -site:facebook.com`, chọn Deliver to: RSS feed, sao chép URL RSS và dán trong Radar. Tool đọc tối đa 100 mục Atom, lọc tiêu đề/trích đoạn; không quét trang đích. Không cần API key cho nguồn này. Chưa xác minh feed thật.
- **TikTok / Instagram / diễn đàn:** mở link tìm kiếm được tạo theo từ khóa hoặc tự tìm, sao chép URL và phần nội dung công khai vào form Thêm tín hiệu. Chưa có collector tự động cho nguồn này.
- Xem bằng chứng, điểm ưu tiên theo luật, gợi ý trả lời, link gốc, trạng thái Mới → Đã kiểm tra → Đã tiếp cận → Đã mua / Bỏ qua; ghi chú và xóa từng tín hiệu. Chỉ đánh dấu Đã mua khi đã xác nhận thật. Không gửi bình luận/tin nhắn tự động. Không thu tên hoặc hồ sơ người dùng từ API.
- Database riêng `data/radar.sqlite`. Kết quả tự quét hết hạn sau 28 ngày (dọn khi gọi Radar, làm mới khi nguồn được quét lại). Dữ liệu thủ công có thể xóa ngay trong danh sách. Không ảnh hưởng Facebook/archive/cashbook. Điểm là quy tắc thử nghiệm, không phải xác suất mua. Không sử dụng LLM trả phí; chưa đánh giá precision/recall trên mẫu thật.

Tài liệu adapter: [YouTube search.list](https://developers.google.com/youtube/v3/docs/search/list), [commentThreads.list](https://developers.google.com/youtube/v3/docs/commentThreads/list). Kiểm tra quota trên Google Cloud trước khi chạy; không có lịch chạy tự động.

## Tìm mối sỉ cá

Tìm trại cá, vựa cá ngoài nhóm Facebook. Mở tab **Mua bán → Nguồn sỉ**, dùng được từ cả MacBook, việc tìm chạy trên Mac mini.

- **Tìm mối mới** chạy nền vài phút, chuyển tab khác vẫn chạy, bấm Dừng lúc nào cũng được. Chưa có khóa tìm kiếm thì nút ghi **Đọc các mối đã biết**. Dán khóa ở **Khóa tìm kiếm**.
- Mỗi mối có số điện thoại, nút mở Zalo, giá niêm yết theo loại cá, tin hỏi giá soạn sẵn để anh chép và tự gửi. App không tự nhắn ai.
- Trạng thái: Chưa hỏi, Đã hỏi, Đang lấy hàng, Bỏ. Có ô ghi chú cho từng mối, ví dụ giá sỉ họ báo.
- **Tự tìm mỗi tuần:** mặc định 6 giờ sáng thứ hai, đổi hoặc tắt ngay trong tab. Máy chủ nền trên Mac mini chạy lịch, đóng app vẫn chạy. Mac mini tắt đúng giờ đó thì chạy bù khi bật lại.

Cũng chạy được bằng lệnh trong thư mục dashboard **trên Mac mini**:

```
.venv/bin/python -m aquaintel.suppliers key maps    # dán khóa Google Maps, làm một lần
.venv/bin/python -m aquaintel.suppliers key web     # dán khóa Brave Search, làm một lần
.venv/bin/python -m aquaintel.suppliers find        # tìm và lưu, thêm --fish "neon, pleco" để đổi loại cá
.venv/bin/python -m aquaintel.suppliers read        # đọc trang trong và Page của các mối đã lưu, mất vài phút
.venv/bin/python -m aquaintel.suppliers add LINK    # thêm web hoặc Page anh tự thấy, rồi chạy read
.venv/bin/python -m aquaintel.suppliers list        # xem lại
```

- **Khóa Google Maps:** tạo trong Google Cloud Console, bật Places API (New), giới hạn khóa cho API này. **Khóa Brave Search:** tạo ở api-dashboard.search.brave.com, cần thẻ. Khóa nằm ở `.aquaintel/suppliers.json`, ngoài Git. Chưa có khóa thì lệnh chỉ đọc lại các web đã biết.
- Mỗi lượt gọi tối đa 33 lần Google Maps và 10 lần Brave. Tool dừng ở 900 lần mỗi dịch vụ mỗi tháng, dưới mức miễn phí 1.000. Lượt chạy thử `--try` không được đếm.
- Chỉ ghi **Có bán sỉ** khi web của họ viết vậy, kèm câu gốc. Còn lại là **Cần hỏi có sỉ không**. Lệnh `find` chỉ đọc trang chủ, `read` mới đọc trang trong.
- **Trang trong:** `read` xem danh mục (sitemap) của web, chỉ mở trang có tên cá anh cần, tối đa 24 trang mỗi web, 6 món mỗi loại. Giá lấy từ dữ liệu web khai cho máy tìm kiếm, là **giá niêm yết, không phải giá sỉ**. Web hiện giá bằng JavaScript như HT Aquarium thì chưa đọc được.
- **Page Facebook:** đọc kiểu khách, không đăng nhập, tối đa 10 Page mỗi lần, cách nhau 10 giây. Lấy tên, số điện thoại và ngày bài gần nhất nhìn thấy, thường chỉ thấy một bài. Facebook đòi đăng nhập thì dừng. Facebook cấm thu thập tự động khi chưa được phép, nên chạy thưa. Cần Node.js và Google Chrome, hoặc Chromium của run.command.
- Google không cho lưu tên và địa chỉ lấy từ Maps. Nơi có web thì lưu thông tin đọc từ web. Nơi chỉ có trên Maps thì in ra lúc chạy, chỉ lưu mã địa điểm.
- **Gom mối trùng:** web và Page có chung số điện thoại hiện thành một mối. Nơi trên Google Maps trùng số với mối đã có thì không in lại. Số xuất hiện ở hơn 5 nơi không dùng để gom. Phần gom tính lúc xem, dữ liệu gốc giữ nguyên.
- **Ẩn mối không đáng gọi**, kèm lý do: không có số điện thoại, chỉ có Page mà không thấy bài mới hơn 6 tháng, hoặc không ghi bán sỉ và không thấy cá anh cần. Mối chưa đọc thì không ẩn. Xem đủ bằng `list --all`.
- "Hồng mi" không ghi rõ loại được đánh dấu chưa rõ, vì có trại gọi cá kiếm koi là hồng mi.
- Dữ liệu ở `data/suppliers.sqlite`, chưa đồng bộ sang máy khác. Chưa tự tìm Page mới trong Facebook, chỉ đọc Page có link trên web của họ hoặc anh thêm bằng `add`.

## Cần mua · tìm món anh muốn mua

Tab **Cần mua** tìm bài đang bán món anh cần trong 1 đến 30 ngày qua. Có sẵn món `dàn hồ 2 tầng, dàn hồ 3 tầng`, bấm **Thêm món** cho món khác.

- **Tìm** chỉ xem bài đã lưu trong máy. **Quét Facebook x ngày** đọc lùi từng nhóm tới đủ số ngày, tối đa 600 bài mỗi nhóm, không lấy bình luận. Lịch quét đang chạy tạm nghỉ rồi tự chạy lại. Bấm Dừng quét thì lịch cũ cũng chạy lại.
- Dàn hồ có luật riêng: hiểu `2 tần`, `3 tằng`, `kệ 2 lần`, bỏ khay, baki và bài của người đi mua. **Đúng món** là bài ghi đúng số tầng, **Cần hỏi số tầng** là dàn hồ không ghi, **Nhận đóng theo yêu cầu** là xưởng. Món khác khớp theo từ khóa như Thông báo.
- Chọn khu vực vẫn giữ bài không ghi khu vực. Trạng thái lưu ở `data/seek.sqlite`, có đồng bộ giữa các máy.

## Thông báo · nghe tin mua bán

Tab **Thông báo** (hình chuông) báo khi có tin khớp món anh đang theo dõi. Chỉ hiện số trên chuông trong app, không dùng thông báo macOS và không phát âm thanh.

- **Kèo:** khách đang tìm cá trong 7 ngày qua, ghép với Kho cá của anh trước, rồi tới bài người khác đang bán trong 14 ngày qua. So loài, size và khu vực; điều chưa chắc nằm ở dòng Cần kiểm lại. **Khớp tốt** là hàng trong kho, hoặc bài bán cùng khu vực chỉ còn tối đa một điều phải hỏi. Mỗi kèo có tin nhắn soạn sẵn để anh chép và tự gửi, app không tự nhắn ai. Kèo khớp tốt mới làm chuông hiện số một lần, trừ lần chạy đầu. Trạng thái lưu ở `data/leads.sqlite`, không đồng bộ.
- **Có người tìm mua:** cho hàng anh bán, ví dụ `hồng mi`. **Có người rao bán:** cho món anh cần mua, ví dụ `dàn hồ 2 tầng, dàn hồ 3 tầng`. Dấu phẩy ngăn các lựa chọn, khớp một là báo.
- Hiểu có dấu và không dấu, giàn / dàn / kệ, bể / hồ, `2-3 tầng`, gõ thiếu chữ như `2 tần`, và tên gọi khác của một số dòng cá (hồng mi = fila = hmbd). Phần Nhận cả liệt kê các tên được thêm.
- Ô tìm ở tab **Dữ liệu** cũng hiểu dấu phẩy, tên gọi khác và chữ sai như dưới đây.
- Nhận cả từ khóa lẫn bài viết sai chính tả: lẫn âm (hồng my, dàng hồ, tủ xắt), thiếu dấu, viết dính (hồngmi), sai tên nước ngoài (karishna, filla). Mỗi từ khóa chỉ cho sai một chữ, để hồ kính không thành hồ mình.
- Nguồn là bài và bình luận nhóm Facebook lúc quét, bản đồng bộ từ máy khác và tín hiệu trong Khách tiềm năng. Bài bị bộ lọc Giá cá hoặc Nhu cầu bỏ qua vẫn được nghe. Muốn nghe liên tục cần bật **Thu thập định kỳ** và mở app.
- Mở tab là thấy **Món đang theo dõi**: bài khớp xếp thành từng cụm theo món, tin mới lên đầu. Bấm tên món để chỉ xem món đó. **Thêm món** mở ô tìm và nút Báo chuông món này.
- **Mọi bài**: để trống ô tìm thì hiện hết bài đã lưu, mới nhất trước. Gõ tên món là lọc ngay, chọn thêm Có người tìm mua hoặc Có người rao bán nếu cần. Chỉ món đã bấm **Báo chuông món này** mới làm chuông hiện số.
- Bấm **Trong 30 phút**, **Trong 1 giờ**, **Trong 3 giờ**, **Trong 24 giờ** hoặc **Cũ hơn** để chỉ xem bài trong khoảng đó, bấm lần nữa để bỏ lọc. Chỉ dòng thời gian của mỗi bài có màu.
- Hiểu cách viết trong nhóm cá: “cần +” là mua, “cần -” và “em -4 con” là bán.
- Mở tab Thông báo khi có tin mới thì các tin đó nằm đầu mỗi cụm và số đỏ tự mất. Tin mới vẫn giữ chấm đỏ cho tới lần mở tab sau.
- Khi thêm hoặc sửa một mục, tin cũ khớp được liệt kê nhưng không tính vào số trên chuông. Bài đăng lại y nguyên chỉ báo một lần cho mỗi mục.
- Ý mua / bán được đoán bằng luật từ ngữ, có thể sai với câu mơ hồ. Facebook không cho biết ngày đăng nên bài cũ lần đầu quét tới vẫn báo là mới.
- Dữ liệu nằm trong `data/listener.sqlite`. Mục đang nghe và trạng thái đã đọc được đồng bộ, mỗi máy tự tìm tin báo từ bài chung.

## Trả lời khách trên Fanpage

Tab **Fanpage** soạn hoặc tự gửi câu trả lời cho tin nhắn và bình luận của Page, theo bảng hàng anh nhập. Xem [docs/FANPAGE.md](docs/FANPAGE.md) để kết nối, chạy thử và đổi Page.

## Phân loại thị trường

**Dữ liệu** có hàng nút đầu tiên để tách loại tin: **Tin rao bán** (bán, thanh lý, cho tặng, trao đổi, dịch vụ), **Cần mua**, **Hỏi đáp**, **Chuyện trò** và **Chưa rõ** (bài không có chữ hoặc máy chưa đủ chắc). Xếp sai thì bấm nhãn ngay dưới bài và chọn lại; nhãn sửa tay luôn được giữ. Bộ phân loại học từ bài thật, chạy trên máy, không gửi dữ liệu đi đâu. Cách dạy lại nằm ở [docs/CLASSIFICATION.md](docs/CLASSIFICATION.md#loại-tin-v30).

Xem [docs/CLASSIFICATION.md](docs/CLASSIFICATION.md): kiến trúc, taxonomy, quy tắc, thư viện, lưu kết quả, API, hướng dẫn duyệt nhãn và lộ trình huấn luyện. Tab Bài viết / Thu thập có nhóm sản phẩm, mục đích và sửa nhãn; Tổng quan có thống kê theo nhóm. Chọn Tất cả để lưu đầy đủ trước khi lọc. AI là lựa chọn chủ động từng bài.

Khi app đang quét, một thanh màu cam có biểu tượng xoay hiện trên cùng ở mọi tab. Giữa hai vòng, thanh chuyển xám và ghi giờ quét lại. Bấm vào thanh để mở Thu thập.

### Săn tin mới

Bật **Thu thập định kỳ**, chọn **Săn tin mới**. App mở nhóm theo thứ tự bài mới nhất và chỉ nhìn bài trên cùng, bài đó đã biết thì sang nhóm khác. Cứ 5 vòng, hoặc khi lượt trước bị dở, app đọc sâu hơn: tới 5 bài liên tiếp đã biết hoặc đăng quá 3 ngày. Nghỉ ít nhất 2 phút giữa các vòng, nên để 3 phút. Từ 0 đến 6 giờ sáng nghỉ ít nhất 30 phút.

Mỗi nhóm có một kho **Tin mới** riêng, bài mới được ghi thêm vào đó. Chế độ này không bấm mở thêm bình luận, chỉ đọc bình luận đang hiện. Muốn lấy đầy đủ bình luận hoặc bài cũ, dùng thu thập thường.

### Đổi tài khoản Facebook

Trong **Thu thập**, phần **Tài khoản Facebook để thu thập** liệt kê các tài khoản trên máy này. Bấm **Thêm tài khoản**, đặt tên rồi đăng nhập trong khung Facebook. Bấm **Dùng** để đổi.

- Mỗi tài khoản giữ phiên đăng nhập riêng nên đổi qua lại không phải đăng nhập lại, trừ khi Facebook hết phiên.
- Đổi được cả khi đang quét: nhóm đang dở được tải lại bằng tài khoản mới, bài đã lưu được giữ. Tài khoản mới cần tham gia nhóm kín thì mới đọc được. Nếu đăng nhập xong mà chưa về nhóm, bấm **Quay về nhóm**.
- **Xóa** chỉ xóa phiên trên máy này. Tài khoản đang dùng và tài khoản đầu tiên không xóa được. App không tự xoay vòng tài khoản và không đọc mật khẩu.

### Kho dữ liệu: xem và xóa

Tab **Kho dữ liệu** cho biết mỗi ngày lưu được bao nhiêu bài mới, thuộc nhóm hàng nào, bao nhiêu tin tìm mua, rao bán, có giá, và chiếm bao nhiêu dung lượng.

- Chọn cả ngày, từng lượt quét, lọc theo nhóm hoặc dùng **Chọn nhanh** (cũ hơn 3, 7, 30 ngày). Có thể xóa riêng tin báo chuông và tín hiệu Khách tiềm năng. Sổ thu chi, video và Fanpage chỉ xem dung lượng, quản lý trong tab của chúng.
- Hộp xác nhận ghi rõ bao nhiêu bài mất hẳn và bao nhiêu bài vẫn còn vì có trong lượt khác. Xóa ở đây là xóa file, **không hoàn tác được**. Khác với nút Xóa từng bài trong tab Dữ liệu, bài xóa theo lượt ở đây có thể được lưu lại.
- **Dọn bộ nhớ đệm** xóa ảnh, video và file trang web mà khung Facebook giữ lại của mọi tài khoản. Bài đã lưu và phiên đăng nhập vẫn còn.
- Không xóa được lượt đang quét. Bài đã xóa mà còn trên Facebook có thể được lưu lại khi quét lại nhóm.
- Nếu đã ghép nối Mac mini, bản sao trên máy kia cũng bị xóa ở lần đồng bộ sau.

### Khung Facebook

Khi quét, Facebook chạy phía sau giao diện nên không chiếm chỗ. Khung chỉ tự hiện khi cần đăng nhập hoặc xác minh, xong thì tự ẩn. Muốn xem quá trình quét, bấm Cmd+Shift+F hoặc menu **Hiển thị**. **Xem bài** mở bài trong một popup, dùng tài khoản Facebook đang chọn. Bấm **Mở bằng web** trên popup, hoặc giữ Cmd khi bấm **Xem bài**, để mở bằng trình duyệt mặc định. Link ngoài Facebook luôn mở bằng trình duyệt.

### Ngày giờ của bài

Mọi danh sách bài (Dữ liệu, Thông báo, Tổng quan, Nhu cầu, Bảng giá) đều hiện ngày giờ và xếp tin mới trước, trừ Tổng quan xếp bài tìm mua theo số bình luận. Thông báo lấy ngày của chính bình luận khi tin khớp là bình luận, và tự bổ sung giờ đăng nếu lượt quét sau đọc được.

Bảng **Dữ liệu** có cột **Thời gian** và **Giá**. Bấm tên cột để sắp xếp, dùng hai ô lọc để chọn khoảng thời gian hoặc chỉ xem bài có giá. ▲▼ so với bài trước đó cùng tên hàng, cùng size, cùng đơn vị. Bài không ghi giá hiện —.

Cột Thời gian ưu tiên giờ đăng. **Đăng** là giờ Facebook hiện trên bài; nếu Facebook chỉ ghi “2 giờ” hay “3 ngày” thì app tính ngược và ghi “khoảng”. **Thấy lúc** là lần đầu app quét thấy bài. Bài quét trước 23/12/2026 chưa có giờ đăng, sẽ được bổ sung nếu lượt quét sau gặp lại. Bản nhập cũ không có giờ quét chỉ ghi **Lưu ngày**.

### Thu thập định kỳ trên Mac

Trong **Thu thập**, chọn **Thu thập định kỳ**, dán 1–10 đường dẫn trang chính của nhóm Facebook, mỗi dòng một nhóm. Chọn thời gian chờ (1–10.080 phút, mặc định 60), mục tiêu, số bài tối đa **mỗi nhóm** và tùy chọn bình luận. Bấm **Bật lịch và chạy ngay**.

- AquaIntel chạy từng nhóm theo thứ tự. Khi một nhóm hết bài, đạt giới hạn hoặc báo lỗi kết thúc, ứng dụng ghi kết quả và chuyển nhóm. Nếu Facebook yêu cầu đăng nhập hoặc xác minh, hãy hoàn tất trong khung Facebook để tiếp tục.
- Sau nhóm cuối, ứng dụng chờ đủ số phút đã chọn rồi chạy lại từ đầu. Giữ máy thức và ứng dụng mở. Có thể chuyển sang tab khác hoặc làm việc ở ứng dụng khác che lên AquaIntel. Đừng thu nhỏ hoặc ẩn cửa sổ (Cmd+H), khi đó lượt quét tạm chờ đến lúc mở lại. Khi mở lại app, nhóm đang dở tiếp tục từ dữ liệu đã lưu. Lịch quá hạn chạy một vòng, bỏ qua các kỳ đã lỡ.
- Bài chép y hệt sang nhóm khác hoặc đăng lại trong 24 giờ chỉ lưu một lần và không báo chuông lại. App coi là trùng khi chữ giống nhau (bỏ qua hoa thường, dấu câu, emoji) và có ảnh chung, hoặc cả hai đều không có ảnh. Cùng chữ nhưng khác ảnh vẫn lưu đủ. Bảng tra nằm ở data/dupes.sqlite, xóa đi thì app tự dựng lại.
- Mỗi nhóm mỗi vòng có bản lưu riêng khi có bài. Mục Dữ liệu tích lũy gộp bài trùng ID. Số bài của mỗi nhóm có thể bao gồm bài đã gặp ở vòng trước.
- Chọn **Dừng và tắt lịch** hoặc **Tắt lịch** trước khi sửa lịch hay chạy thủ công. Bài đã lưu được giữ lại.

### Đồng bộ nhiều máy

Nên để Mac mini giữ toàn bộ dữ liệu, MacBook và iPhone chỉ gọi vào đó: mở `macos/iphone_server.command` trên Mac mini, rồi `macos/client.command` trên MacBook. Các bước nằm ở đầu [docs/SYNC.md](docs/SYNC.md). Cách cũ, mỗi máy một kho, vẫn dùng được:

Mở **Đồng bộ** để chọn Mac mini làm trung tâm và cấu hình từng máy con qua SSH. Xem [hướng dẫn cài đặt, xử lý trùng sổ cũ và xung đột](docs/SYNC.md) trước lần đầu ghép nối.

## Xử lý dữ liệu trước khi lưu

Mỗi bài quét về được làm sạch chữ rồi bóc sẵn giá, kích thước hồ, khu vực và số liên hệ trước khi lưu. App hiểu các cách viết như `2tr450k`, `7xị5`, `6oolua`, `3.0.0`, `=350`, hồ `644` là 60×40×40 cm. Giá bị giấu (`4xx`) được đánh dấu, không đoán. Mở một bài trong Dữ liệu để xem các thông tin này. File JSON / CSV có thêm cột `facts` và chữ gốc `raw_text`. Số điện thoại lấy từ nội dung bài nên cần giữ file xuất riêng tư.

Khu vực đọc từ chữ trong bài, gồm quận, phường và vài điểm quen (An Phú Đông là Quận 12, VSIP là Bình Dương). Địa danh giữ theo cách gọi trước sáp nhập 2025. Bấm tag hoặc chọn ô Mọi khu vực để lọc; chọn cả tỉnh thì gồm mọi quận. Tag viền `Nhóm TP.HCM` nghĩa là bài không ghi khu vực, chỉ biết nhóm ở đó. Thêm địa danh trong `AREAS` của `aquaintel/places.py`.

### AI đọc kỹ bài khó

Mở **Kho dữ liệu → Chạy AI** lúc không dùng máy. AI đọc những bài app chưa rõ loại hàng, hoặc tin rao có số mà chưa đọc được giá.

- Chạy bằng Ollama với mô hình `qwen3:14b` ngay trên máy, không gửi bài ra ngoài. Cần khoảng 10 GB RAM, trên Mac M1 mất khoảng 20–30 giây một bài.
- Bấm Dừng lúc nào cũng được. Bài đã đọc được lưu lại, lần sau chạy tiếp. App giữ máy không ngủ khi AI đang chạy, nhưng gập máy thì vẫn ngủ. Máy chuyển sang pin thì AI tự dừng.
- Món và giá chỉ được nhận khi chữ và số có thật trong bài. Giá do AI đọc ghi "AI đọc", loại hàng do AI đoán ghi "Cần duyệt". Nhãn anh sửa tay không bị đổi.
- Kết quả nằm trong `data/deep.sqlite` trên máy này, chưa đồng bộ sang máy khác. Xóa bài thì kết quả của bài đó cũng bị xóa.

### App tự học

Sau mỗi lượt AI và mỗi lần anh sửa nhãn, app rút ra luật mới: từ nào chỉ loại hàng nào, chữ nào viết thay cho nghìn đồng (ví dụ `200ca`). Bài mới có từ đó được xếp ngay, không cần AI đọc.

- Luật chỉ được dùng khi có ít nhất 3 bài khác nhau xác nhận, từ 90% trở lên cùng ý và không trái với bài app đã hiểu. Tên sản phẩm anh nhập khi sửa nhãn được tin ngay.
- Mỗi lượt AI đọc lại tối đa 20 bài đã xếp theo luật tự học. Luật sai sẽ tự bị bỏ. Anh cũng có thể bấm Bỏ trong danh sách **Đã tự học**.
- Bật **Tự chạy khi máy rảnh** thì AI bắt đầu sau 10 phút không chạm máy, đang cắm sạc và còn bài chờ. Chạm phím hoặc chuột là dừng. App phải đang mở. Ollama đang tắt thì app tự mở ngầm.
- Giá và loại hàng tự học ghi "App tự học" và "Cần duyệt". Luật nằm ở `data/learn.sqlite` trên Mac. iPhone chỉ hiện kết quả.

## Dựng video cá

Mở **Dựng video** trong AquaIntel.app. Bản web 8766 không dựng được video.

- **Clip:** chọn tối đa 40 video, kéo Bắt đầu / Kết thúc hoặc dừng ở khung cần cắt rồi bấm Cắt đầu / Cắt cuối tại đây. Đổi thứ tự bằng mũi tên, chỉnh tốc độ 0.5x–2x, tắt tiếng từng clip.
- **Khung hình:** 9:16, 1:1 hoặc 16:9; cắt đầy khung hoặc giữ nguyên hình trên nền mờ. Khung 9:16 chừa chỗ cho nút của TikTok / Reels.
- **Màu:** lưu riêng từng clip. Tám mẫu có ảnh xem trước từ chính clip, thanh Độ mạnh, chỉnh riêng đỏ / cam của cá, nền nước (đen ↔ xanh sâu), xanh của cây, và phần Chỉnh sâu. Tự cân bằng nước đo cả clip một lần nên màu không nhấp nháy. So sánh trước / sau chỉ hiện khi xem, không vào file xuất. Clip mới mặc định dùng mẫu Điện ảnh. Dự án cũ đã chỉnh màu được chuyển sang mẫu Cá rực.
- **Chữ:** tên cá gợi ý từ sổ Nhập / Bán và bài đã thu; giá do người bán tự nhập. Có ba kiểu chữ và logo.
- **Watermark:** dấu Thu Thủy bật sẵn ở góc phải, đối diện khung chữ; tắt trong tab Chữ. Đổi hình thì thay `macos/watermark.png` rồi chạy `macos/build.sh`.
- **Âm thanh:** nhạc nền tự lặp và nhỏ dần ở cuối.
- **Xuất MP4:** H.264, cạnh ngắn 1080, 30 hình/giây. Video HDR được chuyển về SDR. Hủy giữa chừng không để lại file; không ghi đè được lên file gốc.

Dự án tự lưu trong `data/video.sqlite`, chỉ gồm đường dẫn và thông số. Dự án được đồng bộ, file video và nhạc thì không. Nếu di chuyển video gốc, bấm Chọn lại file. Kiểm tra bộ dựng bằng `tests/video_engine.sh` (cần Swift).
