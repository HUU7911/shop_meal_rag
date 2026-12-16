package com.api.chat.service;

import com.api.chat.constant.MessageRole;
import com.api.chat.constant.MessageStatus;
import com.api.chat.dto.PageResponse;
import com.api.chat.dto.request.ChatMessageRequest;
import com.api.chat.dto.response.ChatMessageResponse;
import com.api.chat.dto.response.ChatTurnResponse;
import com.api.chat.entity.ChatMessage;
import com.api.chat.exception.AppException;
import com.api.chat.exception.ErrorCode;
import com.api.chat.mapper.ChatMessageMapper;
import com.api.chat.repository.ChatMessageRepository;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.experimental.NonFinal;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;

import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

@Service
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
public class ChatbotClient {

    @NonFinal
    static String SYSTEM_PROMPT = """
            You are a helpful AI assistant.
            Answer clearly and accurately.
            Use the conversation history to understand the user's context.
            If you do not know an answer, state that you do not know.
            """;

    ChatClient chatClient;
    ConversationService conversationService;
    ChatMessageRepository chatMessageRepository;
    ChatMessageMapper chatMessageMapper;

    public ChatTurnResponse chat(ChatMessageRequest request) {
        var conversation = conversationService.getOwnedConversation(request.getConversationId());

        ChatMessage userMessage = ChatMessage.builder()
                .conversationId(conversation.getId())
                .role(MessageRole.USER)
                .content(request.getMessage().trim())
                .status(MessageStatus.COMPLETED)
                .createdDate(Instant.now())
                .build();

        userMessage = chatMessageRepository.save(userMessage);

        ChatMessage assistantMessage = ChatMessage.builder()
                .conversationId(conversation.getId())
                .role(MessageRole.ASSISTANT)
                .content("")
                .status(MessageStatus.PENDING)
                .createdDate(Instant.now())
                .build();

        assistantMessage = chatMessageRepository.save(assistantMessage);

        try {
            List<Message> messages = buildPromptMessages(conversation.getId());

            String answer = chatClient.prompt()
                    .messages(messages)
                    .call()
                    .content();

            if (answer == null || answer.isBlank()) {
                throw new IllegalStateException("Gemini returned an empty response");
            }

            assistantMessage.setContent(answer);
            assistantMessage.setStatus(MessageStatus.COMPLETED);
            assistantMessage = chatMessageRepository.save(assistantMessage);

            conversation.setModifiedDate(Instant.now());

            if ("New conversation".equals(conversation.getTitle())) {
                conversation.setTitle(generateTitle(request.getMessage()));
            }

            conversationService.saveConversation(conversation);

            return ChatTurnResponse.builder()
                    .conversationId(conversation.getId())
                    .userMessage(chatMessageMapper.toChatMessageResponse(userMessage))
                    .assistantMessage(chatMessageMapper.toChatMessageResponse(assistantMessage))
                    .build();

        } catch (Exception exception) {
            assistantMessage.setStatus(MessageStatus.FAILED);
            assistantMessage.setContent("");
            chatMessageRepository.save(assistantMessage);

            throw new AppException(ErrorCode.AI_SERVICE_UNAVAILABLE);
        }
    }

    public PageResponse<ChatMessageResponse> getMessages(String conversationId, int page, int size) {
        conversationService.getOwnedConversation(conversationId);

        if (page < 0 || size < 1 || size > 100) {
            throw new IllegalArgumentException("Invalid pagination parameters");
        }

        var messages = chatMessageRepository.findAllByConversationIdOrderByCreatedDateAsc(conversationId,
                PageRequest.of(page, size, Sort.by(Sort.Direction.ASC, "createdDate")));

        PageResponse<ChatMessageResponse> response = new PageResponse<>();
        response.setCurrentPage(messages.getNumber());
        response.setPageSize(messages.getSize());
        response.setTotalPage(messages.getTotalPages());
        response.setTotalElements(messages.getTotalElements());
        response.setData(chatMessageMapper.toChatMessageResponses(messages.getContent()));

        return response;
    }

    private List<Message> buildPromptMessages(String conversationId) {
        List<ChatMessage> history = chatMessageRepository
                .findTop20ByConversationIdAndStatusOrderByCreatedDateDesc(conversationId, MessageStatus.COMPLETED);

        Collections.reverse(history);

        List<Message> messages = new ArrayList<>();
        messages.add(new SystemMessage(SYSTEM_PROMPT));

        for (ChatMessage message : history) {
            if (message.getRole() == MessageRole.USER) {
                messages.add(new UserMessage(message.getContent()));
            } else if (message.getRole() == MessageRole.ASSISTANT) {
                messages.add(new AssistantMessage(message.getContent()));
            }
        }

        return messages;
    }

    private String generateTitle(String message) {
        String title = message.trim().replaceAll("\\s+", " ");
        return title.length() > 60 ? title.substring(0, 57) + "..." : title;
    }
}