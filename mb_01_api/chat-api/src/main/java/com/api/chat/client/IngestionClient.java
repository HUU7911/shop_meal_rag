package com.api.chat.client;

import com.api.contract.exception.AppException;
import com.api.contract.exception.ErrorCode;
import com.api.chat.properties.ChatbotProperties;
import org.springframework.stereotype.Component;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import tools.jackson.databind.JsonNode;

import java.util.function.Supplier;

@Component
public class IngestionClient {

    private final RestClient rest;
    private final ChatbotProperties properties;

    public IngestionClient(RestClient chatbotRestClient, ChatbotProperties properties) {
        this.rest = chatbotRestClient;
        this.properties = properties;
    }

    public JsonNode list() {
        return call(() -> rest.get().uri("/admin/ingestion/runs")
                .header("X-Internal-Key", properties.internalKey())
                .retrieve().body(JsonNode.class));
    }

    public JsonNode run(String mode) {
        return call(() -> rest.post().uri("/admin/ingestion/run?mode={mode}", mode)
                .header("X-Internal-Key", properties.internalKey())
                .retrieve().body(JsonNode.class));
    }

    private JsonNode call(Supplier<JsonNode> request) {
        try {
            return request.get();
        } catch (HttpClientErrorException.Conflict e) {
            throw new AppException(ErrorCode.INGESTION_RUNNING);
        } catch (RestClientException e) {
            throw new AppException(ErrorCode.AI_SERVICE_UNAVAILABLE);
        }
    }
}