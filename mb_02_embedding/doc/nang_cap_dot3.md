# Shop Meal: nâng cấp đợt 3

Tiếp theo `README_NANG_CAP_2.md`.

## 1. Ghép bữa ăn theo tổng tiền

Ví dụ: “400k cho 4 người ăn tối”.

| Tình huống | Cách xử lý |
|---|---|
| Có số người | Mỗi người một món chính khác nhau, thêm tối đa 2 món kèm (1 người: tối đa 1) |
| “mỗi người 50k, nhóm 3 người” | Tổng ngân sách là 150.000đ |
| Có số món | Ghép đúng số món |
| Phí giao hàng | Chừa 10% ngân sách; quá sít mà không ghép được thì dùng hết |
| Ăn trưa, ăn tối | Không gợi ý món nhóm ăn sáng |
| Ăn sáng | Ưu tiên món ăn sáng; món chính còn lại lấy từ món nước, ăn nhanh |
| “vậy 300k thì sao”, “6 người thì sao”, “ăn sáng thì sao” | Giữ các điều kiện của yêu cầu trước |
| Ngân sách không đủ | Báo mức tối thiểu cần có |

Chỉ chọn món còn hàng, không lặp món, tối đa 8 người hoặc 8 món. Đồ uống và tráng miệng chỉ có khi khách nhắc tới. Câu như “cơm dưới 50k” vẫn đi luồng tìm món theo giá.

Khách cần nêu số người, hoặc “tổng”, “combo”, “thực đơn”, “mâm cơm”, hoặc “bữa” kèm số tiền từ 150.000đ.

Muốn đổi phần chừa phí giao hàng, sửa `RESERVE = 0.1` trong `budget_plan.py`.

## 2. File thay đổi

| File | Nội dung |
|---|---|
| `mb_02_embedding/app/rag/tools/budget_plan.py` (mới) | Đọc yêu cầu, ghép món theo ngân sách |
| `mb_02_embedding/app/rag/rag_engine.py` | Gọi công cụ ghép theo ngân sách |
| `tests/unit/test_budget_plan.py` (mới) | 25 test cho phần này |

## 3. Kiểm tra

```bash
python -m pytest tests/unit
```

Kết quả trên máy local: **416 test qua, 13 bỏ qua, không test nào thất bại**.

**Đã xác nhận trên trình duyệt:**
- “400k cho 4 người ăn tối” (tổng 360.000đ, còn dư 40.000đ).
- “200k cho 3 người ăn sáng” (tổng 180.000đ).
- Nhận diện giọng nói tiếng Việt trên máy tính, kể cả khi đang bật nhạc.

**Chưa xác nhận:**
- “ăn sáng thì sao” trên trình duyệt sau lần sửa cuối.
- Micro trên điện thoại.

## 4. Giới hạn hiện tại

- Món ăn kèm chưa phân theo bữa, nên bữa sáng vẫn có thể ra món như mực chiên giòn hoặc nem rán.
- Bot chọn tổ hợp sát mức ngân sách sau khi chừa phí giao hàng, nên có xu hướng chọn món giá cao. Chưa có chế độ tiết kiệm.
- 10% chỉ là khoản dự phòng, không phải phí giao hàng thực tế.
- Chưa ghép đồng thời theo cả tiền và calo.

## 5. Việc nên làm tiếp

- Thiết lập CI chạy `pytest` và `npm test` khi đẩy code.
- Gắn thông tin bữa phù hợp cho từng món.
- Xác nhận dữ liệu dinh dưỡng với bếp.