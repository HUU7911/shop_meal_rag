package com.api.chat.controller;

import com.api.contract.common.ApiResponse;
import com.api.contract.common.PageResponse;
import com.api.chat.dto.request.ConversationRequest;
import com.api.chat.dto.response.ChatMessageResponse;
import com.api.chat.dto.response.ConversationResponse;
import com.api.chat.service.ChatService;
import com.api.chat.service.ConversationService;
import jakarta.validation.Valid;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/conversations")
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
public class ConversationController {

    ConversationService conversationService;
    ChatService chatService;

    @PostMapping
    public ApiResponse<ConversationResponse> create(
            @Valid @RequestBody ConversationRequest request
    ) {
        return ApiResponse.<ConversationResponse>builder()
                .results(conversationService.create(request))
                .build();
    }

    @GetMapping
    public ApiResponse<PageResponse<ConversationResponse>> getMyConversations(
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size
    ) {
        return ApiResponse.<PageResponse<ConversationResponse>>builder()
                .results(conversationService.getMyConversations(page, size))
                .build();
    }

    @GetMapping("/{id}")
    public ApiResponse<ConversationResponse> getById(@PathVariable String id) {
        return ApiResponse.<ConversationResponse>builder()
                .results(conversationService.getById(id))
                .build();
    }

    @PatchMapping("/{id}")
    public ApiResponse<ConversationResponse> update(
            @PathVariable String id,
            @Valid @RequestBody ConversationRequest request
    ) {
        return ApiResponse.<ConversationResponse>builder()
                .results(conversationService.update(id, request))
                .build();
    }

    @DeleteMapping("/{id}")
    public ApiResponse<Void> delete(@PathVariable String id) {
        conversationService.delete(id);
        return ApiResponse.<Void>builder().build();
    }

    @GetMapping("/{id}/messages")
    public ApiResponse<PageResponse<ChatMessageResponse>> getMessages(
            @PathVariable String id,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "30") int size
    ) {
        return ApiResponse.<PageResponse<ChatMessageResponse>>builder()
                .results(chatService.getMessages(id, page, size))
                .build();
    }
}