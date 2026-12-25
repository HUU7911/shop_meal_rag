package com.api.chat.controller;

import com.api.contract.common.ApiResponse;
import com.api.chat.dto.request.FeedbackRequest;
import com.api.chat.service.FeedbackService;
import jakarta.validation.Valid;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
public class FeedbackController {

    FeedbackService service;

    @PostMapping("/messages/{id}/feedback")
    public ApiResponse<Void> submit(@PathVariable String id, @Valid @RequestBody FeedbackRequest request) {
        service.submit(id, request);
        return ApiResponse.<Void>builder().build();
    }
}
