# Shop Meal: nâng cấp đợt 2

Tiếp theo `README_NANG_CAP.md`.

## 1. Nhấn giữ micro để gửi

Giữ nút micro để nói, thả ra là tin nhắn tự gửi. Thay cho cách cũ (bấm, xem lại chữ, rồi bấm gửi).

- Kéo ngón tay lên rồi thả để huỷ.
- Chạm dưới 0,4 giây thì không gửi.
- Đang giữ mà ngừng nói, micro vẫn nghe tiếp và nối thêm chữ.
- Không nghe được gì, lỗi micro hoặc bot đang trả lời thì không gửi.
- Trên máy tính: giữ chuột, hoặc chọn nút rồi giữ phím Space hay Enter.

File: `chat-ui/src/hooks/useSpeechInput.ts`, `chat-ui/src/components/Composer.tsx`.

## 2. Ghép món theo tổng calo

Ví dụ: “Tôi là gymer, chọn cho tôi 5 món tổng tầm 500 calo”.

| Tình huống | Cách xử lý |
|---|---|
| Hỏi về gym, tăng cơ, đạm | Ưu tiên tổ hợp nhiều đạm nhất trong mức calo |
| “tầm” / “dưới” | Lệch tối đa 10% / không vượt |
| Không nói số món | Chọn 3 (câu cần có “tổng”, “combo”, “thực đơn” hoặc “bữa ăn”) |
| Không ghép được | Báo khoảng calo có thể đạt và đề xuất số món khác nếu có |
| “vậy 1000 calo thì sao”, “3 món thôi” | Giữ các điều kiện của yêu cầu trước |
| Chen câu khác chủ đề | Quên yêu cầu cũ |

Chỉ chọn món còn hàng, không lặp món, mỗi lần 1–8 món. Đồ uống và tráng miệng chỉ được tính khi khách nhắc tới. Dị ứng vẫn được kiểm tra trước.

File: `mb_02_embedding/app/rag/tools/meal_plan.py` (mới), `mb_02_embedding/app/rag/rag_engine.py`. Dữ liệu dinh dưỡng lấy từ `data/products/product_knowledge_clean.json`.

## 3. Gộp code với thành viên khác

**`query_processor.py`:**
- Nhận thêm “50k mua được gì”.
- Bỏ từ đệm trong “giá sao”, “những loại nào”.
- Đọc tên món từ danh sách đánh số ở nhiều định dạng hơn.

**`tools/product_search.py`:**
- “món cơm” được tìm như “cơm”.
- Không gợi ý món bất kỳ khi khách hỏi một món cụ thể mà không tìm thấy.
- “món ăn tối” không còn bị khớp nhầm với “tỏi”.
- “ăn gì” không còn trả về đồ uống.

## 4. Test

| File | Nội dung |
|---|---|
| `tests/unit/test_query_processor.py` | Bổ sung ngân sách, giá đọc bằng chữ, chọn món theo số |
| `tests/unit/test_meal_plan.py` (mới) | Đọc yêu cầu, ghép món, câu nối tiếp |

```bash
python -m pytest tests/unit
cd chat-ui && npm run typecheck && npm test
```

Kết quả trên máy local: **373 test qua, 13 bỏ qua, không test nào thất bại**. Lỗi `test_product_search_visibility.py` nêu trong README đợt 1 đã hết.

## 5. Đã và chưa kiểm tra

**Đã xác nhận trên trình duyệt:** câu gym 5 món 500 calo, và câu nối tiếp “vậy thì 1000 calo thì sao” (5 món, 1090 kcal).

**Chưa xác nhận:**
- Nhấn giữ micro bằng giọng nói thật, trên máy tính và điện thoại.
- “3 món thôi”, “món ăn tối” trên trình duyệt.
- Test giao diện sau khi chép file mới.

## 6. Giới hạn hiện tại

- Calo và đạm là số **ước tính**, chưa được bếp xác nhận. Không thay cho tư vấn chuyên môn.
- Chưa ghép theo tổng tiền hoặc lượng đạm mục tiêu.
- Câu nối tiếp chỉ hiểu dạng ngắn về số calo hoặc số món.