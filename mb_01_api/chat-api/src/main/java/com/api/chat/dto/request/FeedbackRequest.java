package com.api.chat.dto.request;

import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record FeedbackRequest(
        @NotNull @Pattern(regexp = "POSITIVE|NEGATIVE") String rating,
        @Size(max = 1000) String comment) {}
