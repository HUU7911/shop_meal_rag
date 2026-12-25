package com.api.chat.dto.response;

import java.time.Instant;

public record AdminFeedbackResponse(
        String id,
        String rating,
        String comment,
        boolean resolved,
        Instant updatedDate,
        String question,
        String answer,
        String intent,
        String sources,
        String trace,
        String model,
        String fallbackReason,
        Long latencyMs
) {}
