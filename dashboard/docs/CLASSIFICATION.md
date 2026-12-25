# AquaIntel — Market Classification

## Mục tiêu

Phân biệt **loại sản phẩm**, **sản phẩm cụ thể** và **mục đích giao dịch**; không coi mọi bài có giá tiền là cá cảnh. Một bài có thể bán nhiều nhóm sản phẩm. Không xóa dữ liệu gốc hoặc thay đổi checkpoint của các lượt đã lưu.

## Luồng xử lý

1. Thu thập ở chế độ **Tất cả** để giữ mọi bài có ID hợp lệ, kể cả không có giá. Chế độ Giá cá/Nhu cầu/Khám phá là các lượt thu thập có bộ lọc riêng, không phải bản lưu đầy đủ; nếu muốn phân tích lại sau này, ưu tiên Tất cả.
2. Gộp bản lưu theo ID bài viết bằng cơ chế tích lũy hiện có.
3. Chuẩn hóa văn bản (Unicode NFKC, bỏ ký tự zero-width, bỏ dấu, viết thường).
4. Dò tên/bí danh theo biên từ, mã L-number / CW-number, rồi cân từng từ theo ngữ cảnh: hàng đang rao hay chỉ được nhắc tới (xem mục v2.0). Nhận diện mục đích riêng.
5. Nếu không nhận diện được, dò gần đúng các từ chuyên ngành đủ dài. Gắn nhãn cần duyệt hoặc chưa xác định thay vì khẳng định.
6. Lưu cache, hiển thị nhãn và bằng chứng. Người dùng duyệt/sửa hoặc chủ động yêu cầu AI cho một bài.
7. Tổng quan thống kê tất cả nhóm, nhưng số liệu mua/bán cá, bảng giá cá và Nhu cầu chỉ dùng nhóm cá. Giá phải có bằng chứng ở cấp dòng; không đưa giá hồ/phụ kiện vào giá cá.

## Taxonomy / kiến thức chuyên ngành

Tệp `aquaintel/classification/taxonomy.json` là nguồn từ điển có thể chỉnh trực tiếp. Mỗi nhóm có tên chuẩn và danh sách bí danh đã chuẩn hóa. Không dùng tên thương mại như định danh khoa học chắc chắn. Các nhóm:

| ID | Ý nghĩa |
|---|---|
| fish | Cá cảnh |
| plants | Cây thủy sinh |
| invertebrates | Tôm, tép, ốc |
| equipment | Thiết bị |
| tanks | Hồ cá, chân hồ/tủ |
| materials | Đá, lũa, nền, vật liệu lọc |
| consumables | Thức ăn, vi sinh, thuốc, phân nước |
| other | Khác (người dùng xác nhận) |
| unknown | Chưa đủ bằng chứng |

Mục đích độc lập: `sell`, `buy`, `exchange`, `clearance`, `ask`, `share`, `unknown`. Có thể chọn nhiều mục đích.

Ví dụ: "Cần đổi lọc bio sang đèn S3" => equipment / exchange; "Ranchu - Oranda 3k" => fish / sell; "Cao 50 ngang 50 sâu 25 ... 450k" => unknown / sell (kích thước đơn lẻ có thể là lũa hoặc đá); "Congo 100k + lọc bio 200k" => fish + equipment; chỉ dòng giá Congo đi vào bảng giá cá. Các nhãn tự động là giả định, chưa phải kết quả xác minh.

## Thành phần và công nghệ

| Thành phần | Trạng thái |
|---|---|
| `classification/__init__.py` | Phân loại local; regex câu/ngữ cảnh, từ điển, Unicode chuẩn hóa, fuzzy matching; lưu và đọc nhãn |
| `classification/context.py` | Cân ngữ cảnh, đối chiếu dấu tiếng Việt, nhận diện hồ/chân hồ |
| `classification/taxonomy.json` | Từ điển của ngành, có thể mở rộng |
| `classification/ai.py` | Adapter OpenAI Chat Completions Structured Outputs, chỉ chạy khi anh chủ động yêu cầu trên một bài |
| SQLite | `data/classification.sqlite`, cache và nhãn duyệt |
| Python stdlib | re, unicodedata, sqlite3, difflib, urllib, hashlib, json; baseline chạy ngay không cần mạng |
| RapidFuzz | Tùy chọn tăng tốc so khớp gần đúng; dùng difflib nếu không cài. `requirements-classification.txt` |
| spaCy / Pydantic | Chưa tích hợp: chưa cài được trong môi trường hiện tại, chưa cần thay regex/kiểm tra schema hiện có. Có thể bổ sung khi từ điển và dữ liệu lớn hơn |
| scikit-learn / Sentence Transformers | Chưa huấn luyện/tích hợp. Cần tập dữ liệu duyệt và kiểm tra độc lập trước khi dùng |

Cài RapidFuzz khi chạy từ Terminal có mạng:

```sh
cd /Users/minh.nn1/Projects/personal/aquastudio/dashboard
.venv/bin/python -m pip install -r requirements-classification.txt
```

Các thư viện ngoài chưa được cài trong phiên sandbox. Không cần cài để chạy baseline.

## Quy trình chỉnh nhãn

- Tab Bài viết hoặc Thu thập: chọn nhóm sản phẩm và mục đích; tìm theo nội dung, tên sản phẩm và bình luận.
- Bấm bài để xem chi tiết. Trong Phân loại & sửa nhãn chọn nhiều nhóm, mục đích, nhập tên sản phẩm cho từng nhóm. Lưu nhãn.
- Nhãn thủ công được ưu tiên cho đúng ID + hash nội dung. Nếu bài bị sửa chữ thì chạy phân loại theo nội dung mới; không áp nhãn cũ một cách mù quáng.
- Nếu bài khác có cùng toàn bộ nội dung với một kết quả thủ công nhất quán, gợi ý lại nhãn đã duyệt và đánh dấu cần kiểm tra (manual_reuse). Không tự học bí danh hoặc áp nhãn thủ công cho văn bản khác dựa trên một từ khóa.
- Đặt lại tự động xóa nhãn cache của phiên bản bài đang xem, chạy bộ phân loại local hoặc gợi ý từ nội dung giống hệt đã duyệt; dữ liệu gốc vẫn giữ.
- AI: nhập API key trong bài, bấm phân loại và xác nhận. Chỉ gửi chữ bài (tối đa 10.000 ký tự), cố gắng che số điện thoại/email/URL. Không gửi ảnh, bình luận hay thông tin lưu trữ khác. Che thông tin theo quy tắc không đảm bảo ẩn danh tuyệt đối. Key không lưu và API có thể phát sinh phí. Model mặc định gpt-4o-mini. Kết quả AI là gợi ý cần duyệt, không phải nhãn xác minh.

## Lưu trữ

`labels(post_id, content_hash, version, method, payload)`, khóa chính (post_id, content_hash), index hash/method. Version gắn với hash của taxonomy và hai tệp luật, nên sửa luật hay từ điển là nhãn máy tự tính lại; nhãn người dùng và AI giữ nguyên. Payload gồm categories, intents, entities (category/name/evidence/method), quality, method, version. quality là trạng thái review chứ không phải xác suất.

Ứng dụng tự bổ sung cache khi đọc các bản lưu và khi cập nhật lượt hiện tại; không viết lại posts.json hay DB thu thập. CSV/JSON tải từ dashboard bổ sung phân loại. File snapshot gốc vẫn giữ format cũ. Sao lưu `data/classification.sqlite` cùng thư mục data sau khi thoát app.

Phân loại lại tất cả dữ liệu tích lũy trên máy:

```sh
.venv/bin/python - <<'PY'
from aquaintel.ui import aggregate_rows, classify_rows
from collections import Counter
rows = classify_rows(aggregate_rows())
print(len(rows), Counter(c for r in rows for c in r['classification']['categories']))
PY
```

## API localhost

- GET /archive/rows/*: bản tích lũy có classification, classification_key, offer.category.
- GET /archive/rows/{key}, /state: cùng schema cho từng bản/lượt.
- POST /classification: {key, id, content_hash, action, classification? / api_key?}; action save/reset/ai. Tìm bài theo bản lưu được phép, kiểm tra hash nội dung, validate enum và giới hạn chiều dài.
- POST /demand: lọc nhóm fish trước khi phân tích; các dòng giá không phải cá không được dùng.
- CSV/JSON xuất từ UI có trường classification. Dữ liệu nguồn không thay đổi.

## Kiểm thử, đánh giá và kế hoạch tiếp

Chạy:

```sh
.venv/bin/python -m unittest discover -s tests
node --test tests/*.cjs
```

Hiện tại bộ phân loại rule-first chưa đo precision/recall trên tập nhãn chuẩn. Hãy duyệt ít nhất 100–300 bài đa nhóm, lấy thêm mẫu chưa xác định và bài hỗn hợp. Tách train/test theo ID và nhóm nội dung gần trùng để tránh leakage. Đo macro F1, precision/recall mỗi nhóm và tỷ lệ chưa xác định; ưu tiên precision cho fish để không làm sai dữ liệu giá. Sau đó mới cân nhắc scikit-learn với TF-IDF char n-gram + multi-label Logistic Regression, hoặc embeddings nếu dữ liệu lớn. Không gọi AI hàng loạt trước khi biết chi phí/độ chính xác.

Các hạn chế: không nhận diện hình ảnh ở bản này, tên lạ hoặc bài chỉ có ảnh vào Chưa xác định; các câu không có tên hoặc có tiếng lóng có thể nhầm. Bộ chiết xuất giá hiện tập trung cá có giá rõ và không suy đoán đơn vị; chưa xây dựng bảng giá riêng cho thiết bị/cây. Nhãn sáu nhóm khác chủ yếu dùng lọc/danh sách. API AI chưa được gọi thật trong sandbox.

## Workspace Dữ liệu (cập nhật giao diện)

Dữ liệu là mục đầu tiên trên menu và là màn khởi động mặc định. Tab Thu thập chỉ có cấu hình và tiến độ, liên kết sang Dữ liệu tích lũy. Bảng Dữ liệu chiếm chiều cao còn lại của cửa sổ, cuộn riêng với tiêu đề cột cố định, mặc định 30 bài/trang (có 15/50/100). Bộ lọc, bản lưu và xuất dữ liệu vẫn giữ nguyên. Nút Toàn màn hình ẩn sidebar trong cửa sổ app; bấm lại hoặc Esc để hiện sidebar. Đây là chế độ mở rộng nội dung trong app, không tự chuyển macOS sang full-screen; có thể dùng nút xanh của cửa sổ nếu muốn. Khi dữ liệu tự cập nhật trên cùng trang, giữ vị trí cuộn; khi đổi trang/lọc, cuộn về đầu.
- Lọc nhanh category: thanh nút nhóm sản phẩm ngay trên bảng Dữ liệu, có số bài theo bản lưu, tìm kiếm và mục đích hiện tại (không giới hạn theo category đang chọn); bài nhiều nhãn tính một lần trong mỗi nhóm. Bấm nhãn nhóm trên dòng bài để lọc trực tiếp, chọn Tất cả nhóm để bỏ lọc.

## Lọc Cá cảnh theo ngữ cảnh (v1.3)

- Dùng market_categories cho bộ lọc, số đếm, bảng giá và phân tích nhu cầu. Giữ classification.categories để sửa nhãn gốc. Nếu một bài có fish và nhóm khác, thay fish bằng mixed trong market_categories. Bài vẫn tìm thấy qua nhóm sản phẩm còn lại và “Cá & mặt hàng khác”. Dữ liệu gốc giữ nguyên.
- Phân biệt tư vấn/tứ vân, lúa/lũa và đèn/đen/đến. Kiểm tra cụm từ cạnh cầu vồng, neon, bút chì, thông tin kích thước và mô tả môi trường sống. Ưu tiên dòng giá gốc khi tên suy luận xung đột. Không coi lý do chuyển nhà là tiêu chí loại bài.
- Nhãn từ người dùng và AI đã lưu vẫn được giữ. Đổi tên một số dòng thương mại sang tên trung tính khi chưa đủ căn cứ định danh. Bài bán hỗn hợp không được cộng vào thống kê cá riêng, kể cả có giá cá ghi rõ. Đây là lựa chọn ưu tiên giảm nhiễu. Các quy tắc có thể còn bỏ sót hoặc nhận nhầm.

## Hàng rao và hàng nhắc tới (v2.0)

- Mỗi từ khớp có một mức: STRONG là hàng đang rao, WEAK là chỉ nhắc tới, DROP là không liên quan. WEAK chỉ được dùng khi cả bài không có STRONG. Ví dụ "đèn … luôn chân inox" chỉ là Thiết bị, "lũa hợp bể 1m2" chỉ là Vật liệu.
- Hồ cá phải có bằng chứng riêng: kích thước đi với hồ/bể, loại hồ, từ mua bán, hoặc kích thước đi với kính (8li, siêu trong, mvt). Kích thước đơn lẻ không đủ. "Cho / hợp / trang trí / nắp hồ" không tính là bán hồ. Hàm `tanks()` trong `context.py`.
- Từ có dấu phải đúng dấu (lũa khác lựa/lụa/lửa/lúa, tứ vân khác tư vấn/tự vận). Vài từ không dấu quá mơ hồ thì cần dấu hoặc từ đi kèm: `ACCENTS`, `NEEDS_ACCENT`, `CUE`.
- Bài bán nhiều món vẫn có mặt ở mọi nhóm của các món đó.
- Đã đọc 1.153 bài khác nội dung (1.517 bài lưu) để sửa luật. Đây cũng là tập dùng để viết luật nên không phải thước đo độ chính xác độc lập.
- Khi gặp bài sai: thêm câu thật vào `tests/test_classification.py` trước, rồi mới sửa luật hoặc từ điển.

## Loại tin (v3.0)

Mỗi bài thuộc đúng một loại: `offer` tin rao, `want` cần mua, `question` hỏi đáp, `talk` chuyện trò, hoặc `unsure` chưa rõ. Loại tin quyết định `intents`; luật từ khóa cũ chỉ còn dùng để tách bán thường / thanh lý / trao đổi.

- `purpose.py` đọc bài bằng mô hình tuyến tính (hồi quy logistic) trên cụm 1–3 từ và các dấu hiệu: giá, số điện thoại, kích thước, "cần +" / "cần -", câu hỏi, nhóm đăng, ý kiến của luật cũ. Chỉ dùng thư viện chuẩn, khoảng 0,2 ms mỗi bài.
- `purpose.json` là trọng số đã học. `purpose_labels.json` là nhãn đọc tay của 1.590 bài, chỉ gồm ID bài và loại (S rao, B mua, Q hỏi, C chuyện trò, U không đủ căn cứ).
- Dưới độ chắc 0,65 thì xếp vào Chưa rõ thay vì đoán.
- Thông báo, Kèo và Cần mua dùng chung loại tin này. Bình luận và bài chưa rõ vẫn theo luật cũ.

Kết quả chia 5 phần, bài gần giống nhau không nằm ở cả hai phía:

| | Luật cũ | Mô hình |
|---|---|---|
| Nhận ra tin rao | 43% | 92%, đọc ra đúng 98% |
| Nhận ra bài cần mua | 90%, đọc ra đúng 74% | 90%, đọc ra đúng 94% |
| Nhận ra câu hỏi | 2% | 81%, đọc ra đúng 79% |
| Nhận ra chuyện trò | 3% | 60%, đọc ra đúng 79% |

Tách tin mua bán với hỏi / chuyện trò đúng 97,5% trên 93% số bài xếp được. Nhãn do một người đọc nên bài mập mờ có thể gây tranh cãi. Đã thử Qwen3 8B chạy trên máy với 60 bài khó: 75% so với 77% của mô hình này, nên không dùng.

Dạy lại sau khi sửa nhiều nhãn trong app (cần scikit-learn, không cài vào môi trường của app):

```sh
python3.12 -m venv /tmp/ml && /tmp/ml/bin/pip install scikit-learn
/tmp/ml/bin/python -m aquaintel.classification.train --check   # chỉ đo
/tmp/ml/bin/python -m aquaintel.classification.train           # đo rồi ghi purpose.json
```
