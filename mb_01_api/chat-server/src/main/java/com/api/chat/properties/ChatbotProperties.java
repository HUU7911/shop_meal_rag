package com.api.chat.properties;

import org.springframework.boot.context.properties.ConfigurationProperties;

import java.time.Duration;

@ConfigurationProperties(prefix = "chatbot")
public record ChatbotProperties(
        String baseUrl,
        Duration connectTimeout,
        Duration readTimeout
) {}
