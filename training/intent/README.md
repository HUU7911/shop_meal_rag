# Phân loại ý định Shop Meal

## Tiền xử lý và đánh giá chất lượng

Mở [báo cáo HTML](reports/index.html) bằng trình duyệt. Để tạo lại báo cáo và ba tệp trong
`processed/`, chạy các lệnh sau từ thư mục gốc dự án.

~~~sh
python -m pip install -r training/intent/requirements-eda.txt
python -m training.intent.build --check
python -m unittest training.intent.test_eda
python -m training.intent.eda
~~~

Lệnh EDA đọc cả ba tập gốc và đối chiếu với CSV. Nếu tạo lại bộ gốc, hãy chạy lại EDA.
Các tệp trong `processed/` có các trường `id`, `question` và `expected_intent`.
Chỉ đưa `question` vào mô hình. Chỉ học từ vựng và trọng số TF-IDF trên train.
Khi dự đoán, dùng cùng hàm `preprocess` trong `training.intent.preprocessing` cho nhánh
phân loại. Giữ câu gốc cho nhánh tra cứu mã đơn và giá.

- Chuẩn hóa NFC, khoảng trắng và chữ thường, mở rộng một số từ viết tắt, thay mã đơn dạng số từ 5 chữ số theo ngữ cảnh bằng `order_id`. Quy tắc viết tắt được chọn cho bộ tổng hợp này. Cần kiểm tra lại các chữ đơn như r, v, j khi dùng với khách thật.
- So trùng bằng khóa bỏ dấu và dấu câu. Văn bản học vẫn giữ dấu. Tách các nhóm xung đột nhãn và các mục khớp khóa ngoài bộ dữ liệu. Với bản trùng cùng nhãn, ưu tiên giữ test, kế tiếp validation rồi train và ID nhỏ nhất trong cùng tập. Không chuyển câu giữa các tập.
- [Các dòng đã tách](reports/excluded.csv) có lý do và ID tham chiếu. [Các cặp gần giống](reports/near.csv) chứa tối đa một câu train gần nhất cho mỗi câu validation hoặc test có RapidFuzz ratio từ 90 trở lên. Phép đo dựa trên ký tự, có thể bỏ sót câu diễn đạt khác nhưng cùng ý.
- [Danh sách duyệt](reports/review.csv) dùng quy tắc về nội dung hoặc mẫu câu. Các dòng này vẫn nằm trong bộ đã xử lý. Đọc cả câu trước khi xem xét đổi nhãn. Tránh điều chỉnh mô hình theo các ví dụ test.
- [Số liệu](reports/quality.json) và [từ phổ biến theo nhãn](reports/keywords.csv) phục vụ phân tích. Số liệu độ dài tính sau chuẩn hóa, tách theo khoảng trắng. Tần suất từ chỉ tính trên train.

## Dữ liệu nguồn

30.000 câu tổng hợp, mỗi câu một nhãn theo Intent của chatbot. Đây là dữ liệu theo mẫu, chưa qua duyệt thủ công toàn bộ. Tỷ lệ nhãn do người tạo chọn để phủ nghiệp vụ, không phải thống kê khách hàng.

| Nhãn | Train | Validation | Test | Ý nghĩa |
|---|---:|---:|---:|---|
| FAQ_POLICY | 5280 | 660 | 660 | Hướng dẫn, giao nhận, hủy, thanh toán và quyền riêng tư |
| PRODUCT_SEARCH | 4800 | 600 | 600 | Tìm, lọc, gợi ý nhiều món |
| PRODUCT_DETAIL | 4560 | 570 | 570 | Hỏi về một món cụ thể, kể cả món đang được nhắc đến |
| ORDER_STATUS | 3600 | 450 | 450 | Tra cứu diễn biến của đơn cụ thể |
| SMALLTALK | 2640 | 330 | 330 | Chào, cảm ơn, hỏi về trợ lý |
| OUT_OF_SCOPE | 3120 | 390 | 390 | Yêu cầu ngoài nghiệp vụ Shop Meal |

## Sử dụng

Đọc intent.csv bằng UTF-8 BOM hoặc dùng ba tệp JSONL riêng. Hai định dạng chứa cùng các câu. Chỉ đưa question vào mô hình, nhãn đích là expected_intent. Loại bỏ id, split, template và source khi tạo đặc trưng. Các câu hỏi về cách xem đơn thuộc FAQ_POLICY. Hỏi đơn cụ thể đang ở đâu thuộc ORDER_STATUS. Mã đơn được giả lập.

Chạy tại thư mục gốc bằng Python 3.12 trở lên.

~~~sh
python -m training.intent.build
python -m training.intent.build --check
python -m mb_02_embedding.eval.run_eval --mode intent --golden training/intent/test.jsonl
~~~

Lệnh đầu tạo lại và ghi đè các tệp đầu ra. Lệnh hai tái tạo trong bộ nhớ và kiểm tra các tệp đã lưu. Lệnh ba đánh giá router hiện tại trong môi trường có phụ thuộc dự án.

## Thiết kế và giới hạn

10.000 bản ghi synthetic-v1 giữ nguyên ID, nhãn và tập ban đầu. 20.000 bản ghi synthetic-v2 dùng extra_patterns.json và seed 3609. ID của phần bổ sung chạy từ intent-10001 đến intent-30000. Các mẫu mới còn được lọc trùng sau khi thay các cụm số bằng cùng một ký hiệu. Khi dùng CSV hãy xáo trộn tập train trước khi học theo lô.

Mẫu gốc trong patterns.json được chia theo nhãn trước khi điền tên món, loại món, mức giá, mã đơn và cách xưng hô. Tên món lấy từ data/products/food.json, bỏ mục HIDDEN và gộp các biến thể. Giữ seed 3608. Loại câu trùng sau khi bỏ dấu, dấu câu, khác biệt hoa thường và khoảng trắng, kể cả trùng với golden*.jsonl và ba tập truy xuất. Các câu gần nghĩa và thực thể vẫn có thể xuất hiện ở các tập khác nhau. Thay đổi nguồn có thể làm thay đổi đầu ra.

Dùng validation chọn siêu tham số và test để báo cáo macro-F1 cùng ma trận nhầm lẫn. Đánh giá riêng trên hội thoại thật đã ẩn danh trước khi triển khai. Câu chào có nhiều biến thể xưng hô, một số cách kết hợp có thể thiếu tự nhiên. Không dùng tập này để suy ra tỷ lệ ý định thực tế hay đánh giá độ an toàn của chatbot.
