# Huumod AI Chatbot UI

Frontend React + TypeScript cho `chat-server` Spring Boot được cung cấp.

## Công nghệ
- React 19, TypeScript, Vite
- MUI 7 (light theme), React Router 7
- Axios (JWT interceptor + refresh queue), TanStack Query
- React Hook Form + Zod, React Markdown + GFM

## Yêu cầu
- Node.js 20.19+ hoặc 22.12+
- Backend chạy tại `http://localhost:8888/api/v1/chat`

## Cài đặt
```bash
cp .env.example .env
npm install
npm run dev
```
Mở `http://localhost:5173`.

## Cấu hình Google OAuth
1. Tạo OAuth 2.0 Client ID dạng Web application trong Google Cloud Console.
2. Authorized JavaScript origin: `http://localhost:5173`.
3. Authorized redirect URI: `http://localhost:5173/auth/google/callback`.
4. Điền `VITE_GOOGLE_CLIENT_ID` và `VITE_GOOGLE_REDIRECT_URI` trong `.env`.
5. Backend phải cấu hình đúng `CLIENT_ID`, `CLIENT_SECRET`, `REDIRECT_URL` (redirect URL phải trùng chính xác).

Frontend dùng Authorization Code Flow: redirect Google lấy `code`, kiểm tra `state`, gửi code tới `POST /auth/outbound/identity?code=...`. Client secret chỉ nằm ở backend.

## API mapping theo chat-server
| Chức năng | Method | Endpoint |
|---|---|---|
| Login | POST | `/auth/login` |
| Register | POST | `/users/create` |
| Logout | POST | `/auth/logout` |
| Refresh | POST | `/auth/refresh` |
| Introspect | POST | `/auth/introspect` |
| Google exchange | POST | `/auth/outbound/identity?code=` |
| Current user | GET | `/users/myInfor` |
| Create conversation | POST | `/conversations` |
| List conversations | GET | `/conversations` |
| Get conversation messages | GET | `/conversations/{id}/messages` |
| Send message | POST | `/chat` |
| Rename conversation | PATCH | `/conversations/{id}` |
| Delete conversation | DELETE | `/conversations/{id}` |

## Authentication flow
- JWT được lưu trong `sessionStorage`, tự xóa khi đóng session/tab trình duyệt.
- Khi khởi động app: gọi `/auth/introspect`; nếu access token hết hạn nhưng còn trong refresh window, gọi `/auth/refresh`, sau đó lấy profile `/users/myInfor`.
- Mỗi request API có JWT Bearer.
- Khi API trả 401: một request thực hiện refresh; các request 401 khác xếp hàng và dùng token mới sau khi refresh thành công.
- Refresh gửi `{ token }` tới `/auth/refresh`, lưu JWT mới và retry request ban đầu.
- Refresh thất bại: xóa token, phát sự kiện hết phiên và chuyển người dùng về đăng nhập.
- Logout gửi `{ token }` tới backend để đưa JWT vào danh sách invalidated, sau đó xóa token phía client.

**Lưu ý bảo mật backend:** backend hiện cấp cùng một JWT cho access/refresh; thời hạn refresh được tính từ `issueTime + refreshable-duration`. Đây là hành vi đã được frontend triển khai theo. Nếu cần refresh-token rotation độc lập, nên sửa backend để trả access token và refresh token riêng, refresh token lưu HttpOnly Secure SameSite cookie.

## Architecture
```text
src/
├── app/                 # App composition và route guards
├── components/          # Layout và component dùng chung
├── features/
│   ├── auth/             # Login, register, Google OAuth, auth state
│   └── chat/             # Conversation, messages, chat API
├── lib/                  # Axios client, token storage, error handling
├── theme/                # MUI theme
├── types/                # API contracts dùng chung
├── main.tsx
└── styles.css
```

## Build
```bash
npm run build
npm run lint
```

## Backend notes
- Backend CORS hiện cho phép `http://localhost:5173`, phù hợp dev server.
- Backend context path là `/api/v1/chat`, port `8888`.
- `/auth/refresh` và `/auth/logout` nhận `token` trong JSON body.
- Register đang gọi `/users/create` với `username`, `password`, `firstName`, `lastName`, `email`, `roles`.
- Google OAuth callback URI cần khớp tuyệt đối ở frontend, Google Console và biến `REDIRECT_URL` backend.
- Backend chat hiện trả kết quả hoàn chỉnh qua REST; frontend chưa giả định SSE/streaming vì controller được cung cấp dùng `POST /chat` trả `ChatTurnResponse`.
