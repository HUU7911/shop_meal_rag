# Intent V3

Sau khi chốt mô hình, chạy `python -m training.intent.v3.final_eval` để xuất trọng số
JSON nén cho FastAPI và kiểm tra lại điểm test trong reports/v3/final.json.
Không chọn lại tham số theo điểm test. Xem test.png và fresh.png cùng thư mục.
Docker cần build lại chatbot sau khi xuất. Đặt INTENT_ML_ENABLED=false để dùng luật.
Khi hỏi lại, API giữ nhãn mặc định FAQ_POLICY của hợp đồng cũ và trả fallback_reason
CLARIFY, dừng trước khi truy xuất hoặc gọi công cụ.

Chạy ở thư mục gốc sau khi tạo dữ liệu processed và mô hình cũ. Dùng Python với training/intent/requirements-training.txt. Chỉ mở tệp joblib tin cậy do dự án tạo.

~~~powershell
python -m training.intent.v3.dataset
python -m training.intent.v3.tune
python -m training.intent.v3.evaluate
python -m unittest training.intent.v3.test_v3
python -m training.intent.v3.route "đơn mình đâu rồi" "trận bóng tối nay mấy giờ"
~~~

[Mở báo cáo](../reports/v3/index.html). Chạy lại evaluate sau mỗi lần tune để cập nhật ngưỡng. Phiên bản cũ không bị ghi đè. Chỉ dùng question làm đặc trưng. Test chỉ tham gia kiểm tra trùng khóa, không dùng nhãn test hoặc chấm điểm test.

Dữ liệu mới nhắm vào lỗi tìm món theo ngân sách, loại trừ nguyên liệu, hỏi danh sách, giao hàng không có mã và câu ngoài phạm vi có từ ngữ giống mua đồ ăn. Dữ liệu tổng hợp vẫn có thể ghép từ thiếu tự nhiên. review.csv giữ các cờ EDA trên train và validation cũ, đưa các kết hợp bất thường lên đầu. Chưa đổi nhãn hàng loạt. Các câu dùng tên món cụ thể thường là PRODUCT_DETAIL, yêu cầu danh sách là PRODUCT_SEARCH. Tra tiến độ đơn cụ thể là ORDER_STATUS, hướng dẫn chung là FAQ_POLICY.

Hai cấu hình TF-IDF dùng từ đơn và cặp từ. original giữ dấu và dùng char_wb 3–5, min_df 2. folded bỏ dấu, dùng char_wb 2–5, min_df 3. Xem cv.json để đối chiếu các tham số. Chọn biến thể trước hiệu chỉnh bằng 5 fold theo mẫu trên train. Ngưỡng thấp nhất từ 50% tới 99% theo bước 1 điểm đạt accuracy tự xử lý 97% và độ phủ tối thiểu 50% trên validation được ưu tiên. Nếu không đạt thì tối đa hóa accuracy nhân coverage mũ 0,1. Đây là mục tiêu thử nghiệm. Validation đã được dùng để phân tích lỗi và chọn ngưỡng. Challenge chỉ đo hồi quy.

Router chạy độc lập. Khi action là clarify thì intent trống và cần hỏi lại. Khi action là route vẫn cần guardrails, kiểm tra quyền và lấy mã đơn từ câu gốc trước khi truy vấn dữ liệu. Confidence không bảo đảm câu ngoài miền sẽ luôn bị từ chối.
