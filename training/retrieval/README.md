# Dataset truy xuất Shop Meal v1

## Thực nghiệm MiniLM

Sau lần đo cosine, compare_hybrid.py kiểm tra ID token và lập hai chỉ mục Qdrant trong bộ nhớ. Phần này dùng nhãn ý định có sẵn để chọn nhóm tài liệu, lấy 20 kết quả của mỗi nhánh dense và sparse, rồi ghép theo RRF. Kết quả ghi vào hybrid.json. Bước này chưa đo router, thay đổi truy vấn theo ngữ cảnh, reranker hoặc chất lượng câu trả lời cuối.

Chạy `./training/retrieval/run_minilm.ps1` trong PowerShell với image ai3608qa-chatbot và cache MiniLM của dịch vụ đang chạy. Lệnh ghi lại kết quả vào runs/minilm-v1. Sao lưu thư mục này trước khi chạy lại nếu muốn giữ lần cũ. Xem index.html, history.json, metrics.json và các CSV trong đó. Thư mục shop-minilm là checkpoint đầy đủ dành cho SentenceTransformer. Chạy riêng `python -m training.retrieval.report` để kiểm tra lại các bảng mà không huấn luyện.

Mô hình gốc paraphrase-multilingual-MiniLM-L12-v2, 384 chiều. Giữ cố định các tầng dưới, tối ưu tầng cuối bằng softplus trên 20 lần hiệu cosine âm trừ cosine dương cộng biên 0,05 bên trong phép nhân. Chọn một trong ba epoch bằng NDCG@10 validation rồi nạp lại checkpoint để so với bản gốc. Mỗi truy vấn tìm trên toàn bộ 199 đoạn. Đánh giá theo chunk_id, không dùng lọc loại tài liệu hay reranker. Khi triển khai phải tạo lại chỉ mục riêng bằng cùng checkpoint cho cả ingestion và truy vấn. Script này không sửa Qdrant.

Dữ liệu tổng hợp tiếng Việt, phục vụ fine-tune bi-encoder và đánh giá truy xuất. Nguồn là data/products/food.json, data/faq và data/policies, qua hàm làm sạch và chia đoạn của mb_03_ingestion. Không dùng nhật ký khách hàng.

| Tệp JSONL | Số dòng | Mục đích |
| --- | ---: | --- |
| corpus | 199 | 149 sản phẩm, 36 FAQ, 14 đoạn chính sách |
| train | 1150 | Học truy xuất |
| validation | 84 | Chọn mô hình và ngưỡng |
| test | 101 | Đánh giá cuối |
| triplets | 2568 | Một câu hỏi, một đoạn đúng và một đoạn âm mỗi dòng |

## Dùng trong dự án

Chạy từ thư mục gốc với Python 3.12 trở lên.

~~~sh
python -m training.retrieval.build
python -m training.retrieval.validate
python -m training.retrieval.validate --live
python -m mb_02_embedding.eval.run_eval --mode retrieval --golden training/retrieval/test.jsonl --k 4
~~~

Hai lệnh đầu chạy ngoại tuyến. --live kiểm tra qua dịch vụ chatbot Docker Compose ai3608qa ở chế độ chỉ đọc. Lệnh cuối cần môi trường Python có các phụ thuộc của dự án và kết nối Qdrant. Collection đang chạy có thêm sản phẩm ẩn và metadata. Ghi rõ tập ứng viên khi so sánh kết quả.

## Nhãn và giới hạn

- Mỗi dòng truy vấn có question, expected_intent, expected_doc_ids và expected_chunk_ids. Với câu hỏi chung về món, chấp nhận mọi phiên bản hiển thị. Với câu hỏi cụ thể, chỉ nhận đúng phiên bản. Loại 11 món HIDDEN. Giữ 13 món OUT_OF_STOCK để tra thông tin. Giá và còn hàng cần kiểm tra ở dịch vụ sản phẩm.
- run_eval đo theo document_id. Để kiểm tra đúng mục chính sách, so chunk_id trong top K với expected_chunk_ids. Khi một câu có nhiều nguồn liên quan, nhãn FAQ/chính sách chỉ ghi nguồn chính. Ba đoạn giới thiệu chính sách chỉ nằm trong corpus.
- Chia theo họ món, mã FAQ và toàn bộ từng chính sách. Các tập dùng mẫu hỏi sản phẩm riêng. Câu FAQ và chính sách nằm trong prompts.txt. Loại câu trùng sau chuẩn hóa chữ thường, dấu và dấu câu với golden*.jsonl. Chủ đề và cách diễn đạt tương tự vẫn có thể trùng. Khi nguồn hoặc thứ tự món thay đổi, kiểm tra lại cách chia và nhãn mục trước khi so sánh các lần đo.
- Khi huấn luyện, chỉ lấy ba cột anchor, positive, negative theo thứ tự đó. Các ID còn lại dùng kiểm tra. Nội dung học là embed_text. Với FAQ, đây là câu hỏi và từ khóa. Mẫu âm lấy từ tập train theo độ giao từ vựng Jaccard trong cùng loại tài liệu, loại nhãn đúng. Đây là nhãn tự động, cần rà soát các câu gần nghĩa trước khi huấn luyện chính thức.
- Phần lớn truy vấn dựa trên tên món theo mẫu. Dữ liệu gốc có một số tên bất thường như đồ uống cay. Không suy rộng điểm trên tập này thành độ chính xác với khách thật. Nên bổ sung câu hỏi tự nhiên, lỗi gõ, truy vấn không có đáp án và đánh giá riêng từng nhóm.
