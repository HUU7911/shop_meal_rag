# Shop Meal Assistant

Giao diện cho Spring Boot chat-server, dùng React 19, TypeScript, Vite, HeroUI, Tailwind CSS, React Router 7, Fetch API và React Markdown.

## Chạy cục bộ

Dùng Node.js 22.13 trở lên, khuyến nghị Node.js 24. Khởi động Spring Boot tại `http://localhost:8888/api/v1/chat`. Trong thư mục `chat-ui`, chạy các lệnh sau bằng PowerShell.

```powershell
Copy-Item .env.example .env
npm ci
npm run dev
```

Mở `http://localhost:5173`. Vite dừng nếu cổng 5173 đang bận để tránh sai origin.

## Google OAuth (tùy chọn)

1. Tạo OAuth Client loại Web application trong Google Cloud Console. Thêm origin `http://localhost:5173` và redirect URI `http://localhost:5173/authenticate`.
2. Trong `chat-ui/.env`, đặt `VITE_GOOGLE_CLIENT_ID` theo ID ứng dụng Google và `VITE_GOOGLE_REDIRECT_URI=http://localhost:5173/authenticate`. Khởi động lại Vite. Nút Google chỉ hiện khi ID đúng định dạng và callback khớp origin hiện tại.
3. Cấu hình cùng ID trong `CLIENT_ID` của Spring Boot, thêm `CLIENT_SECRET` và đặt `REDIRECT_URL` trùng tuyệt đối với redirect URI. Chỉ lưu secret ở backend.

Trình duyệt lưu giá trị `state` một lần trong `sessionStorage` của tab hiện tại và kiểm tra nó trước khi gửi mã xác thực cho Spring Boot.

## Docker

Build từ thư mục `chat-ui`. Nginx phục vụ SPA trên cổng 80 trong container, ánh xạ sang cổng 5173 của máy chủ. Trình duyệt gọi Spring Boot qua `VITE_API_URL`, mặc định là `http://localhost:8888/api/v1/chat`. Đổi giá trị này nếu người dùng truy cập từ máy khác. Truyền `VITE_API_URL`, `VITE_GOOGLE_CLIENT_ID` và `VITE_GOOGLE_REDIRECT_URI` qua build args khi cần rồi build lại image sau mỗi lần thay đổi. Biến `VITE_*` xuất hiện trong bundle công khai.

## API mapping theo chat-server
| Chức năng | Method | Endpoint |
|---|---|---|
| Login | POST | `/auth/login` |
| Register | POST | `/users/create` |
| Logout | POST | `/auth/logout` |
| Refresh | POST | `/auth/refresh` |
| Google exchange | POST | `/auth/outbound/identity?code=` |
| Current user | GET | `/users/myInfor` |
| Create conversation | POST | `/conversations` |
| List conversations | GET | `/conversations` |
| Get conversation messages | GET | `/conversations/{id}/messages` |
| Send message | POST | `/chat` |
| Rename conversation | PATCH | `/conversations/{id}` |
| Delete conversation | DELETE | `/conversations/{id}` |

## Phiên đăng nhập

- JWT nằm trong `localStorage` với khóa `chatbot-ai.token` và được giữ khi đóng tab. Đăng xuất để xóa token trên máy dùng chung.
- Khi khởi động, giao diện gọi `/users/myInfor` nếu có JWT. Khi token hết hạn, các request cần xác thực dùng chung một lần gọi `/auth/refresh` rồi thử lại với token mới.
- Khi đăng xuất, giao diện gửi token cho backend qua `/auth/logout` và xóa token cục bộ kể cả khi máy chủ không phản hồi.

## Kiểm tra

```bash
npm run lint
npm test
npm run build
```

ESLint kiểm tra mã TypeScript, bộ test kiểm tra cấu hình OAuth và giá trị state, lệnh build chạy TypeScript và Vite.
