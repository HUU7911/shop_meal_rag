"""Thông điệp chuẩn khi không gọi LLM (fallback/canned). Giọng: lịch sự, ngắn gọn, tiếng Việt."""

from mb_02_embedding.app.rag.utils import strip_accents


def no_info(contact: str) -> str:
    return (
        "Xin lỗi, mình chưa có thông tin chính xác về nội dung này trong dữ liệu của Shop Meal. "
        "Bạn thử hỏi cụ thể hơn về món ăn, mức giá, chính sách giao/hủy đơn, "
        f"hoặc liên hệ {contact} để được hỗ trợ nhé."
    )


def upstream_down(contact: str) -> str:
    return (
        f"Hiện mình chưa kiểm tra được thông tin này (hệ thống đang bận). "
        f"Bạn thử lại sau ít phút hoặc liên hệ {contact} nhé."
    )


def llm_unavailable(contact: str) -> str:
    return (
        f"Hệ thống trả lời đang tạm thời không khả dụng. "
        f"Bạn vui lòng thử lại sau hoặc liên hệ {contact} nhé."
    )


def unsafe_output(contact: str) -> str:
    return (
        "Mình chưa có thông tin chắc chắn về nội dung này nên không muốn trả lời sai. "
        f"Để an toàn, bạn vui lòng hỏi trực tiếp {contact} nhé."
    )


def ingredient_unknown(contact: str) -> str:
    return (
        "Mình chưa có thông tin chi tiết về thành phần hoặc chất gây dị ứng của món ăn. "
        f"Để chắc chắn, bạn vui lòng hỏi trực tiếp {contact} nhé."
    )


def followup_note(previous_question: str) -> str:
    """Khi bot NỐI câu hỏi trước vào câu nối tiếp (chế độ không LLM, dùng luật): nói rõ để
    khách tự sửa nếu hiểu sai."""
    return (
        f"Mình hiểu bạn đang hỏi tiếp về “{previous_question}”. "
        "Nếu chưa đúng ý, bạn hãy hỏi lại đầy đủ hơn nhé.\n\n"
    )


LOGIN_REQUIRED = (
    "Để xem thông tin đơn hàng, bạn vui lòng đăng nhập "
    "tài khoản Shop Meal rồi hỏi lại giúp mình nhé."
)
OUT_OF_SCOPE = (
    "Mình là trợ lý riêng của Shop Meal nên chỉ hỗ trợ các nội dung liên quan đến món ăn, "
    "đặt hàng, thanh toán, giao hàng và chính sách của "
    "cửa hàng (không xử lý yêu cầu ngoài phạm vi này). "
    "Bạn cần mình gợi ý món hay kiểm tra thông tin gì ở Shop Meal không?"
)
BLOCKED = (
    "Mình không thể thực hiện yêu cầu này. Bạn cần hỗ "
    "trợ gì về món ăn hay đơn hàng của Shop Meal không?"
)
ALLERGY_NOTE = (
    "Lưu ý: thông tin về thành phần/dị ứng/dinh dưỡng chỉ mang tính tham khảo, "
    "bạn vui lòng kiểm tra lại với cửa hàng trước khi đặt."
)


def smalltalk(question: str) -> str:
    q = strip_accents(question)
    if any(w in q for w in ("cam on", "thanks", "thank")):
        return (
            "Rất vui được giúp bạn! Nếu cần xem thêm món ăn hay "
            "kiểm tra chính sách của Shop Meal cứ nhắn mình nhé."
        )
    if any(w in q for w in ("tam biet", "bye", "hen gap lai")):
        return "Cảm ơn bạn đã ghé Shop Meal, chúc bạn ngon miệng và hẹn gặp lại!"
    if any(w in q for w in ("tao la ai", "toi la ai", "minh la ai")):
        return (
            "Bạn đang trò chuyện với trợ lý ảo của Shop Meal "
            "(trong phạm vi hỗ trợ, mình không truy cập thông tin "
            "cá nhân ngoài phiên chat). Bạn muốn mình tìm món ăn hay kiểm tra đơn hàng giúp không?"
        )
    if any(
        w in q
        for w in (
            "ban la ai",
            "may la ai",
            "cau la ai",
            "bot la ai",
            "ten gi",
            "ten la gi",
            "lam duoc gi",
            "giup duoc gi",
            "ho tro",
            "chuc nang",
            "co the lam gi",
            "nguoi that hay bot",
        )
    ):
        return (
            "Mình là trợ lý ảo của **Shop Meal**. Trong phạm vi cửa hàng, mình hỗ trợ được:\n"
            "- Tìm món ăn theo tên hoặc ngân sách (vd: *“món dưới 50k”*)\n"
            "- Kiểm tra giá và tình trạng còn hàng trực tiếp\n"
            "- Giải đáp chính sách giao hàng, thanh toán, hủy đơn\n"
            "- Tra cứu trạng thái đơn hàng khi bạn đã đăng nhập\n\n"
            "*(Giới hạn: mình không trả lời chủ đề ngoài Shop "
            "Meal và chưa đặt đơn trực tiếp trong khung chat.)*"
        )
    if any(
        w in q
        for w in (
            "ok",
            "oke",
            "okie",
            "duoc roi",
            "tuyet voi",
            "hay qua",
            "gioi qua",
            "tot lam",
            "khoe khong",
        )
    ):
        return (
            "Rất sẵn lòng! Bạn muốn tìm món ăn gì hay cần hỗ trợ thông tin nào ở Shop Meal không?"
        )
    return (
        "Xin chào! Mình là trợ lý của Shop Meal. Bạn muốn "
        "hỏi về món ăn, đơn hàng hay chính sách của cửa hàng?"
    )
