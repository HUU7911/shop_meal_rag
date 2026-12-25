package com.api.chat.properties;

import org.springframework.boot.context.properties.ConfigurationProperties;

import java.time.Duration;

@ConfigurationProperties(prefix = "chatbot")
public record ChatbotProperties(
        String baseUrl,
        String internalKey,
        Duration connectTimeout,
        Duration readTimeout,
        int historyMaxTurns
) {
    public ChatbotProperties {
        if (internalKey == null || internalKey.isBlank()) {
            throw new IllegalStateException("chatbot.internal-key (CHATBOT_INTERNAL_KEY) chưa được cấu hình");
        }
        if (historyMaxTurns <= 0) {
            historyMaxTurns = 6;
        }
    }
}
