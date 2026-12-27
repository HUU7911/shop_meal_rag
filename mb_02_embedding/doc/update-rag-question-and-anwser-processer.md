# Shop Meal: nâng cấp giọng nói và xử lý câu hỏi

## 1. Chọn món bằng giọng nói tiếng Việt

Bấm nút micro cạnh ô chat, nói, xem lại chữ rồi bấm gửi. Tính năng dùng Web Speech API (`vi-VN`) của trình duyệt, không cần API key.

- Giá đọc bằng chữ được đổi sang số: “năm mươi nghìn” → “50 nghìn”. Tên món như “cơm ba chỉ” được giữ nguyên.
- Nút micro tự ẩn nếu trình duyệt không hỗ trợ.
- Cần HTTPS hoặc `localhost` và quyền dùng micro.
- Âm thanh có thể được gửi tới dịch vụ của hãng trình duyệt. Nên bổ sung điều này vào `data/policies/privacy_policy.md`.

## 2. Cải thiện xử lý câu hỏi

| Vấn đề | Sau khi sửa |
|---|---|
| “cháo gà” bị hiểu là lời chào | Được hiểu là món ăn |
| “khoảng 50 nghìn” không lọc giá | Lọc tối đa 50.000đ |
| Giá viết bằng chữ khi gõ tay không được hiểu | Backend tự đổi sang số |
| “cơm dưới 50 nghìn” chỉ ra một món | Liệt kê trực tiếp tối đa 5 món còn hàng |
| “dưới 50.000” (không đơn vị) trả lời mâu thuẫn | Được hiểu là ngân sách |
| “với mức giá dưới 50.000đ” báo không có thông tin | Liệt kê món phù hợp |
| Có khoảng giá và tên món vẫn bị hỏi lại | Tìm món luôn |
| Giới hạn độ dài giữa các tầng không khớp | Giao diện và Spring dùng 1.000 ký tự như FastAPI |

## 3. File thay đổi

| File | Nội dung |
|---|---|
| `chat-ui/src/lib/speechText.ts` (mới) | Đổi giá đọc bằng chữ sang số |
| `chat-ui/src/hooks/useSpeechInput.ts` (mới) | Nhận diện giọng nói, báo lỗi micro |
| `chat-ui/src/components/Composer.tsx` | Nút micro, giới hạn 1.000 ký tự |
| `chat-ui/tests/speech.test.mjs`, `chat-ui/package.json` | Test phần đổi số |
| `mb_02_embedding/app/rag/spoken_numbers.py` (mới) | Đổi giá bằng chữ ở backend |
| `mb_02_embedding/app/rag/query_processor.py` | Nhận thêm các cách nói ngân sách |
| `mb_02_embedding/app/rag/intent_router.py` | Phân biệt “cháo”/“chào”, ưu tiên tìm món khi có giá |
| `mb_02_embedding/app/rag/rag_engine.py` | Hiển thị “dưới 50.000đ” thay vì “49.999đ” |
| `mb_01_api/chat-api/.../ChatMessageRequest.java` | `@Size(max = 1000)` |
| `tests/unit/test_voice_input.py` (mới) | Test định tuyến và đọc giá |

Quy tắc đổi số có ở cả `speechText.ts` và `spoken_numbers.py`. Khi sửa một file, hãy sửa cả file còn lại.

## 4. Chạy trên máy

Backend FastAPI, chạy từ thư mục gốc trong `.venv` (Spring và các dịch vụ phụ thuộc chạy như thường lệ):

```bash
python -m uvicorn mb_01_api.app.main:app --reload --port 8000
```

Giao diện:

```bash
cd chat-ui
npm run dev
```

## 5. Test trên điện thoại (tùy chọn)

- **Android:** bật gỡ lỗi USB, mở `chrome://inspect/#devices` trên máy tính, chuyển tiếp cổng `5173` và `8888`, rồi mở `http://localhost:5173` trên điện thoại.
- **iPhone:** cần HTTPS và nên dùng Safari. Có thể dùng `cloudflared tunnel`, kèm proxy `/api/v1/chat` trong `vite.config.ts`, `allowedHosts: ['.trycloudflare.com']` và `VITE_API_URL=/api/v1/chat` trong `chat-ui/.env.local`. Ai có link cũng truy cập được, nên tắt đường hầm khi test xong.

## 6. Kiểm tra

```bash
python -m pytest tests/unit
cd chat-ui && npm run typecheck && npm test
```

**Đã xác nhận trên máy local bằng cách gõ:** “cháo gà”, “chào shop”, “khoảng 50 nghìn ăn gì”, “cơm tấm từ 30 đến 50 nghìn”, “cơm dưới năm mươi nghìn”, “dưới 50.000”, “với mức giá dưới 50.000đ”.

**Chưa xác nhận:**

- Nói qua micro từ đầu đến cuối, trên máy tính và điện thoại.
- Build Java sau khi đổi giới hạn độ dài. `Dockerfile` của `chat-server` chỉ copy thư mục `chat-server`, trong khi file sửa nằm ở `chat-api`, nên cần kiểm tra nếu build bằng Docker.

**Lỗi đã biết, có từ trước:**

- Một test trong `test_product_search_visibility.py` thất bại.
- `npm run lint` báo import thừa trong `UsersPage.tsx`.