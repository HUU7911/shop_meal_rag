# Nhận diện dị ứng trong hội thoại Shop Meal

Chạy python -m training.allergy.train ở thư mục gốc với scikit-learn.
Script tạo 576 câu tổng hợp từ mẫu và tên thực phẩm, huấn luyện Logistic
Regression với đặc trưng từ đơn và cặp từ, rồi xuất trọng số JSON vào
mb_02_embedding/app/rag/allergy_v1.json. Chỉ cần thư viện chuẩn Python
để dự đoán. Khởi động lại tiến trình sau khi cập nhật trọng số.

20 câu kiểm tra viết riêng không trùng chuỗi sau chuẩn hóa. Đây là phép
kiểm tra nhỏ cho bộ phân loại nhị phân. Nó không đo độ chính xác nhận
diện từng nguyên liệu hay độ an toàn của một món.

Các câu khai báo rõ ràng dùng quy tắc. Điểm mô hình hỗ trợ nhận diện
cách diễn đạt gián tiếp như “gà làm mình nổi mẩn”. Tên thực phẩm lấy từ
từ điển. Lịch sử được giới hạn ở các lượt của khách còn trong yêu cầu.
Không có hồ sơ dị ứng lưu riêng. Chạy python -m pytest tests/unit/test_allergy.py
để kiểm tra phản hồi, hội thoại nhiều lượt và luồng phát trực tiếp.

Mô tả thực đơn chưa xác minh được thành phần và nguy cơ nhiễm chéo.
Vì vậy chatbot hướng dẫn khách hỏi bếp, không chứng nhận món thay thế.
