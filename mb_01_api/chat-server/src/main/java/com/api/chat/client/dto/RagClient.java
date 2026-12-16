package com.api.chat.client.dto;

import com.api.chat.client.RagResponse;
import com.api.chat.properties.ChatbotProperties;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

/**
 * Gọi dịch vụ RAG (FastAPI). Chỉ dùng endpoint nội bộ, xác thực bằng X-Internal-Key:
 * người dùng đã được Spring xác thực nên FastAPI không cần (và không nên) thấy JWT để xác thực.
 */
@Component
public class RagClient {

    private final RestClient rest;
    private final ChatbotProperties properties;

    public RagClient(RestClient chatbotRestClient, ChatbotProperties properties) {
        this.rest = chatbotRestClient;
        this.properties = properties;
    }

    /** Ném RestClientException (4xx/5xx, timeout, không kết nối được); ChatService chuyển thành AI_SERVICE_UNAVAILABLE. */
    public RagResponse answer(RagRequest request) {
        return rest.post()
                .uri("/internal/rag/answer")
                .contentType(MediaType.APPLICATION_JSON)
                .header("X-Internal-Key", properties.internalKey())
                .body(request)
                .retrieve()
                .body(RagResponse.class);
    }
}
