package com.api.chat.service;

import com.api.chat.client.dto.RagClient;
import com.api.chat.client.dto.RagRequest;
import com.api.chat.client.RagResponse;
import com.api.contract.constant.MessageRole;
import com.api.contract.constant.MessageStatus;
import com.api.contract.common.PageResponse;
import com.api.chat.dto.request.ChatMessageRequest;
import com.api.chat.dto.response.ChatMessageResponse;
import com.api.chat.dto.response.ChatTurnResponse;
import com.api.chat.entity.ChatMessage;
import com.api.contract.exception.AppException;
import com.api.contract.exception.ErrorCode;
import com.api.chat.mapper.ChatMessageMapper;
import com.api.chat.properties.ChatbotProperties;
import com.api.chat.repository.ChatMessageRepository;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClientException;

import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/**
 * Điều phối một lượt chat. Spring sở hữu dữ liệu (conversation, message); FastAPI chỉ trả lời câu hỏi.
 *
 * Không giữ transaction DB trong lúc chờ RAG/LLM (có thể mất vài chục giây).
 */
@Slf4j
@Service
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
public class ChatService {

    static int MAX_HISTORY_FETCH = 20;   // khớp findTop20... trong ChatMessageRepository

    ConversationService conversationService;
    ChatMessageRepository chatMessageRepository;
    ChatMessageMapper chatMessageMapper;
    RagClient ragClient;
    ChatbotProperties properties;

    public ChatTurnResponse chat(ChatMessageRequest request) {
        var conversation = conversationService.getOwnedConversation(request.getConversationId());
        String question = request.getMessage().trim();

        ChatMessage userMessage = chatMessageRepository.save(ChatMessage.builder()
                .conversationId(conversation.getId())
                .role(MessageRole.USER)
                .content(question)
                .status(MessageStatus.COMPLETED)
                .createdDate(Instant.now())
                .build());

        ChatMessage assistantMessage = chatMessageRepository.save(ChatMessage.builder()
                .conversationId(conversation.getId())
                .role(MessageRole.ASSISTANT)
                .content("")
                .status(MessageStatus.PENDING)
                .createdDate(Instant.now())
                .build());

        long start = System.nanoTime();

        try {
            RagResponse rag = ragClient.answer(new RagRequest(
                    question, buildHistory(conversation.getId(), userMessage.getId()), currentUser()));

            if (rag == null || rag.answer() == null || rag.answer().isBlank()) {
                throw new IllegalStateException("RAG trả về câu trả lời rỗng");
            }

            assistantMessage.setContent(rag.answer());
            assistantMessage.setIntent(rag.intent());
            assistantMessage.setSources(rag.sources() == null ? null : rag.sources().toString());
            assistantMessage.setStatus(MessageStatus.COMPLETED);
            assistantMessage.setLatencyMs((System.nanoTime() - start) / 1_000_000);
            assistantMessage.setTrace(rag.trace() == null ? null : rag.trace().toString());
            if (rag.metadata() != null) {
                assistantMessage.setModel(rag.metadata().model());
                assistantMessage.setPromptVersion(rag.metadata().promptVersion());
                assistantMessage.setRetrievalCount(rag.metadata().retrievalCount());
                assistantMessage.setFallbackReason(rag.metadata().fallback());
            }
            assistantMessage = chatMessageRepository.save(assistantMessage);

            conversation.setModifiedDate(Instant.now());
            if (ConversationService.DEFAULT_TITLE.equals(conversation.getTitle())) {
                conversation.setTitle(generateTitle(question));
            }
            conversationService.saveConversation(conversation);

            return ChatTurnResponse.builder()
                    .conversationId(conversation.getId())
                    .userMessage(chatMessageMapper.toChatMessageResponse(userMessage))
                    .assistantMessage(chatMessageMapper.toChatMessageResponse(assistantMessage))
                    .build();

        } catch (RestClientException | IllegalStateException e) {
            log.warn("Gọi RAG thất bại (conversation={}): {}", conversation.getId(), e.toString());
            assistantMessage.setStatus(MessageStatus.FAILED);
            assistantMessage.setContent("");
            assistantMessage.setLatencyMs((System.nanoTime() - start) / 1_000_000);
            assistantMessage.setFallbackReason("RAG_UNAVAILABLE");
            chatMessageRepository.save(assistantMessage);
            throw new AppException(ErrorCode.AI_SERVICE_UNAVAILABLE);
        }
    }

    public PageResponse<ChatMessageResponse> getMessages(String conversationId, int page, int size) {
        conversationService.getOwnedConversation(conversationId);

        if (page < 0 || size < 1 || size > 100) {
            throw new AppException(ErrorCode.INVALID_PAGINATION);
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

    /** Lịch sử gần nhất (cũ -> mới), KHÔNG gồm câu hỏi hiện tại: FastAPI nhận câu hỏi riêng. */
    private List<RagRequest.Turn> buildHistory(String conversationId, String currentUserMessageId) {
        List<ChatMessage> recent = chatMessageRepository
                .findTop20ByConversationIdAndStatusOrderByCreatedDateDesc(conversationId, MessageStatus.COMPLETED);

        int max = Math.min(properties.historyMaxTurns() * 2, MAX_HISTORY_FETCH);
        List<ChatMessage> latest = new ArrayList<>(recent.stream()
                .filter(m -> !m.getId().equals(currentUserMessageId))
                .limit(max)
                .toList());
        Collections.reverse(latest);

        return latest.stream()
                .map(m -> new RagRequest.Turn(m.getRole() == MessageRole.USER ? "user" : "assistant", m.getContent()))
                .toList();
    }

    private RagRequest.User currentUser() {
        var authentication = SecurityContextHolder.getContext().getAuthentication();
        if (authentication == null || authentication.getName() == null) {
            throw new AppException(ErrorCode.UNAUTHENTICATED);
        }

        // JWT của chính người dùng, để FastAPI chuyển tiếp cho Order Service khi tra đơn hàng.
        String token = authentication.getPrincipal() instanceof Jwt jwt ? jwt.getTokenValue() : null;

        List<String> roles = authentication.getAuthorities().stream()
                .map(GrantedAuthority::getAuthority)
                .filter(a -> a.startsWith("ROLE_"))
                .toList();

        return new RagRequest.User(authentication.getName(), roles, token);
    }

    private String generateTitle(String message) {
        String title = message.replaceAll("\\s+", " ");
        return title.length() > 60 ? title.substring(0, 57) + "..." : title;
    }
}
