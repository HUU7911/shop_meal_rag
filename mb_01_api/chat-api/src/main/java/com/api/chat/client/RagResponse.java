package com.api.chat.client;

import tools.jackson.databind.JsonNode;

/** Kết quả từ FastAPI. Trường lạ được bỏ qua. */
public record RagResponse(String answer, String intent, JsonNode sources, Metadata metadata, JsonNode trace) {

    public record Metadata(String model, String promptVersion, Integer retrievalCount, String fallback) {}
}
