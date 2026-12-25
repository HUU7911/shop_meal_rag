package com.api.chat.controller;

import com.api.contract.common.ApiResponse;
import com.api.chat.dto.request.ChatMessageRequest;
import com.api.chat.dto.response.ChatTurnResponse;
import com.api.chat.service.ChatService;
import jakarta.validation.Valid;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/chat")
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
public class ChatController {

    ChatService chatService;

    @PostMapping
    public ApiResponse<ChatTurnResponse> chat(@Valid @RequestBody ChatMessageRequest request) {
        return ApiResponse.<ChatTurnResponse>builder()
                .results(chatService.chat(request))
                .build();
    }
}