package com.api.chat.client;

import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import tools.jackson.databind.ObjectMapper;

@Component
public class ChatbotClient {
    private final RestClient rest;
    private final WebClient web;
    private final ObjectMapper mapper;

    public ChatbotClient(RestClient chatbotRestClient, WebClient chatbotWebClient, ObjectMapper mapper) {
        this.rest = chatbotRestClient; this.web = chatbotWebClient; this.mapper = mapper;
    }

    public ChatResponse chat(String message, String conversationId, String bearerToken, String clientIp) {
        return rest.post().uri("/chat")
                .contentType(MediaType.APPLICATION_JSON)
                .headers(h -> addHeaders(h, bearerToken, clientIp))
                .body(new ChatRequest(conversationId, message))
                .retrieve()
                .onStatus(HttpStatusCode::isError, (req, res) -> {
                    throw toException(res.getStatusCode().value(), res.getHeaders().getFirst("Retry-After"),
                            res.getBody().readAllBytes());
                })
                .body(ChatResponse.class);
    }

    /** SSE: trả nguyên các sự kiện token / sources / done / error để chuyển tiếp cho frontend. */
    public Flux<ServerSentEvent<String>> chatStream(String message, String conversationId,
                                                    String bearerToken, String clientIp) {
        return web.post().uri("/chat/stream")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.TEXT_EVENT_STREAM)
                .headers(h -> addHeaders(h, bearerToken, clientIp))
                .bodyValue(new ChatRequest(conversationId, message))
                .retrieve()
                .onStatus(HttpStatusCode::isError, res -> res.bodyToMono(byte[].class).defaultIfEmpty(new byte[0])
                        .map(body -> toException(res.statusCode().value(), res.headers().asHttpHeaders().getFirst("Retry-After"), body)))
                .bodyToFlux(new ParameterizedTypeReference<ServerSentEvent<String>>() {});
    }

    private void addHeaders(HttpHeaders h, String bearerToken, String clientIp) {
        if (bearerToken != null && !bearerToken.isBlank()) h.setBearerAuth(bearerToken);
        if (clientIp != null) h.set("X-Forwarded-For", clientIp);          // xem mục 4 về rate limit
        String requestId = MDC.get("requestId");
        if (requestId != null) h.set("X-Request-ID", requestId);           // nối trace giữa hai service
    }

    private ChatbotException toException(int status, String retryAfter, byte[] body) {
        String code = "UPSTREAM_ERROR", message = "Chatbot trả lỗi " + status, requestId = null;
        try {
            JsonNode err = mapper.readTree(body).path("error");
            if (!err.isMissingNode()) {
                code = err.path("code").asText(code);
                message = err.path("message").asText(message);
                requestId = err.path("requestId").asText(null);
            }
        } catch (Exception ignored) { }
        Long wait = retryAfter != null && retryAfter.matches("\\d+") ? Long.parseLong(retryAfter) : null;
        return new ChatbotException(status, code, message, requestId, wait);
    }
}
