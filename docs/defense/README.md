# Shop Meal AI • Hồ sơ thực nghiệm

Mở [slide](Slide-Shop-Meal.pdf), [báo cáo](Bao-cao-Shop-Meal.pdf) hoặc [bảng 60 lượt](index.html). Tệp PowerPoint có ghi chú. Tệp Word có phụ lục. Chưa điền thông tin cá nhân, trường và giảng viên.

## Trình diễn trong 8–10 phút

- Dành một phút cho slide 1–2. Mở đầu bằng ví dụ hai phần cơm gà có tình trạng khác nhau.
- Dành ba phút cho slide 3–8. Phân biệt Macro-F1, Recall@10 theo đoạn và Hit@4 theo tài liệu. MiniLM gốc và bản tinh chỉnh đều đạt 25/26 sau xếp hạng lại.
- Dành ba phút cho slide 9–13. Nêu số câu đạt, minh họa một câu có nguồn nhưng thiếu điều kiện và giải thích P95.
- Mở index.html, lọc q024, q028 và q033. Đây là bản ghi, dùng được khi không có mạng. Kết thúc ở slide 14 bằng cách hỏi lại phiên bản món.

## Kiểm chứng

Các lệnh dưới đây chạy ở thư mục gốc dự án. Lệnh đầu dùng các bản ghi đã chấm và không cần gọi mô hình.

~~~powershell
python training/system_eval/report.py
~~~

Lệnh này tạo lại summary.json, review.json và index.html. Thứ tự ba số trong ablation là số câu, số câu trúng tài liệu ở hạng 1 và số câu trúng trong 4 hạng đầu. File compare.json ghi danh sách mã tài liệu, có thể lặp nếu các đoạn thuộc cùng tài liệu. Dùng các câu FAQ_POLICY có expected_doc_ids. Kết quả routing dùng xử lý lịch sử theo luật. Trường False là chỉ dùng luật, True là bật ML.

Để thu lượt mới, cần Docker Compose ai3608qa đang chạy đúng phiên bản, Qdrant đã có dữ liệu, mô hình trong cache và checkpoint training/retrieval/runs/minilm-v1/shop-minilm. Lệnh đầu và cuối có gọi dịch vụ LLM đã cấu hình, có thể phát sinh chi phí. Chọn tên tệp mới cho mỗi lần chạy.

~~~powershell
python training/system_eval/guest.py docs/defense/.build/new-guest.jsonl
python training/system_eval/compare.py docs/defense/.build/new-compare.json
python training/system_eval/compare.py docs/defense/.build/new-paired.json --paired
~~~

Tạo thư mục .build nếu chạy từ bản sao mới. Không dùng nhãn nhận xét cũ cho câu trả lời mới. report.py kiểm tra mã băm để tránh chấm nhầm bản ghi. Đối chiếu lại điều kiện áp dụng, giá và mã sản phẩm. Bộ chấm nội dung do trợ lý AI thực hiện một lượt theo tiêu chí trong báo cáo. Chưa có chấm chéo của con người.

## Điều kiện thử

API nội bộ RAG chạy dưới quyền khách, nguồn sản phẩm file, MiniLM gốc và BGE reranker. Phép đo 60 lượt không qua client hay Spring. Lần so sánh dùng Qdrant trong bộ nhớ và 199 đoạn, loại món ẩn khỏi chỉ mục tạm. Reranker chấm tối đa 8 ứng viên, dùng lại điểm cho cùng câu và đoạn ở các cấu hình trong phép đo 26 câu. Thử nghiệm theo cặp chạy riêng 6 câu qua engine, không dùng thời gian này để tính P95. Thư viện phát cảnh báo biểu thức chính quy tokenizer khi nạp checkpoint cục bộ. Thử nghiệm hybrid trước đó có đối chiếu ID token trên 1.534 mẫu. Chưa xác minh mọi đầu vào tự nhiên. Các chỉ mục tạm không có điểm META, nên kiểm tra tên mô hình dựa vào mã khởi tạo. Không đổi checkpoint đang phục vụ.

## Câu hỏi thường gặp khi bảo vệ

**Vì sao bộ luật đạt 60/60 mà vẫn giữ ML?** Chỉ q051 thay đổi. Nhãn cũ coi câu hỏi về tổng thống là FAQ. ML từ chối ngoài phạm vi hợp lý. Cần tập độc lập với cách viết đa dạng hơn để đo lợi ích của ML.

**Vì sao chưa triển khai bản tinh chỉnh?** Recall@10 tăng khi chỉ dùng vector nhưng thứ hạng sau khi thêm từ khóa chưa tốt hơn. Hai lỗi chính vẫn xuất hiện trong lần thử theo cặp.

**85% có phải độ chính xác của LLM?** Đây là tỷ lệ đạt của cả hệ thống trên 60 tình huống có cả chào hỏi, chặn và yêu cầu xác thực. Mẫu có nguồn là 34 câu. Sáu trường hợp đáng rà soát trong nhóm này không đồng nghĩa với sáu câu bịa hoàn toàn.
