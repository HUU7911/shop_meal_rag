# Chat server Spring Boot

API tại `http://localhost:8888/api/v1/chat` xử lý đăng nhập, phân quyền và hội thoại.
React chạy ở `http://localhost:5173`. Spring gọi FastAPI qua mạng nội bộ.

## Chạy bằng Docker

Dùng Compose ở thư mục gốc để dựng cả hệ thống. Nếu build riêng, chạy
`docker build -f mb_01_api/chat-server/Dockerfile -t shop-meal-chat-server .` tại thư mục gốc. Image dùng JDK 25
để đóng gói và JRE 25 để chạy. Truyền cấu hình lúc chạy container.

## Chạy trực tiếp

Cần JDK 25 và MySQL 8.4. Dùng một schema riêng cho Spring vì Hibernate
tự cập nhật bảng. Tạo `shop_meal_chat_server` và cấp quyền trên schema đó
cho tài khoản ứng dụng. Không dùng schema Alembic của FastAPI.

| Biến | Giá trị |
|---|---|
| `MYSQL_URL` | Mặc định `jdbc:mysql://localhost:3308/shop_meal_chat_server?sslMode=REQUIRED`. Trong Compose thay `localhost:3308` bằng `chat-db:3306`. |
| `CHAT_MYSQL_USER`, `CHAT_MYSQL_PASSWORD` | Tài khoản và mật khẩu MySQL của Spring |
| `SIGNER_KEY` | Khóa ngẫu nhiên cho HS256, tối thiểu 32 byte |
| `CHATBOT_BASE_URL` | Mặc định `http://localhost:8000/api/v1/chatbot`. Trong Compose dùng `http://chatbot:8000/api/v1/chatbot`. |
| `CHATBOT_INTERNAL_KEY` | Phải khớp `INTERNAL_API_KEY` của FastAPI. Nếu bỏ trống cấu hình này bằng cách không khai báo, Spring đọc `INTERNAL_API_KEY`. |
| `ADMIN_PASSWORD` | Tùy chọn. Chỉ tạo tài khoản `admin` khi có mật khẩu và tài khoản chưa tồn tại. Biến này không đặt lại mật khẩu cũ. |
| `CLIENT_ID`, `CLIENT_SECRET`, `REDIRECT_URL` | Tùy chọn cho Google OAuth. Đăng ký đúng URI `http://localhost:5173/authenticate` cả trên Google Console và trong React. |

Khi chạy trực tiếp, đặt các biến trong môi trường tiến trình hoặc file
`.env` tại thư mục này. Nếu không có file tại đây, ứng dụng đọc `../../.env`.
Kiểm tra thông tin MySQL của Spring nếu file gốc dùng tài khoản riêng cho Python.
Để xác minh danh tính máy chủ MySQL ở production, cấu hình truststore và
`sslMode=VERIFY_IDENTITY`.

Tại thư mục gốc, đóng gói các module rồi chạy JAR bằng JDK 25.

```powershell
.\mb_01_api\chat-server\mvnw.cmd -f pom.xml -DskipTests package
java -jar mb_01_api/chat-server/target/chat-server.jar
```

Trên Linux, thay lệnh wrapper bằng `sh mb_01_api/chat-server/mvnw -f pom.xml -DskipTests package`.
Wrapper Windows ưu tiên `JAVA_25_HOME`, sau đó tìm
`%ProgramFiles%\Java\jdk-25` và cuối cùng dùng Java của môi trường hiện tại.
Lựa chọn này chỉ áp dụng trong tiến trình wrapper.

Gọi `GET /api/v1/chat/health/ready` để kiểm tra trạng thái phục vụ và quyền
đọc bảng người dùng. Kiểm tra FastAPI riêng qua `GET /api/v1/chatbot/health/ready`.
Lệnh `.\mb_01_api\chat-server\mvnw.cmd -f pom.xml test` tại thư mục gốc dùng H2 trong bộ nhớ và tự tạo schema kiểm thử.
