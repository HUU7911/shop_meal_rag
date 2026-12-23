# ingestion/

Nạp tri thức vào Qdrant. Chạy bằng CLI (`python -m mb_03_ingestion.app.ingestion.cli full|incremental|verify`) hoặc cron;
Kafka (`events.py`) để giai đoạn sau.

| File | Việc |
|---|---|
| `loaders/` | `faq_loader` (JSON), `policy_loader` (Markdown + front-matter), `product_loader` (qua `integrations`), `document_loader` |
| `cleaner.py` | Làm sạch, chuẩn hóa, bỏ trùng/rỗng |
| `chunking.py` | Chunk theo loại (xem docstring) |
| `payload.py` | **Hợp đồng payload** + `point_id` (uuid5) + `content_hash` + danh sách field cần index |
| `indexing.py` | Collection versioned + alias, payload index, upsert, xóa |
| `registry.py` | Incremental: ADD/UPDATE/SKIP/DELETE dựa trên hash |
| `pipeline.py` | load → clean → plan → chunk → embed → upsert → run log |

Nếu nguồn không đọc được hoặc bản ghi không hợp lệ, đợt nạp dừng trước khi thay đổi
kho tri thức. Bản ghi hợp lệ có enabled=false hoặc ID đã xóa khỏi nguồn sẽ bị loại
ở lần nạp thành công tiếp theo.

Khi có thay đổi, incremental tạo collection mới, sao chép các vector không đổi
và chỉ nhúng các tài liệu mới hoặc sửa. Sau khi kiểm tra số điểm gồm cả META,
pipeline chuyển alias sang collection mới. Nếu không có thay đổi thì giữ nguyên
phiên bản. Các phiên bản cũ và collection dở dang được giữ lại. Khi cần thu hồi
dung lượng, kiểm tra alias đang dùng và giữ bản dự phòng trước khi dọn thủ công.
