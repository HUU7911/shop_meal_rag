package com.api.chat.client.dto;

import java.util.List;

/** Body gửi tới FastAPI POST /internal/rag/answer (camelCase, khớp docs/CONTRACTS.md). */
public record RagRequest(String question, List<Turn> history, User user) {

    /** role: "user" | "assistant" (chữ thường). */
    public record Turn(String role, String content) {}

    /** id = null nghĩa là khách. token chỉ để FastAPI chuyển tiếp cho Order Service khi tra đơn hàng. */
    public record User(String id, List<String> roles, String token) {}
}
