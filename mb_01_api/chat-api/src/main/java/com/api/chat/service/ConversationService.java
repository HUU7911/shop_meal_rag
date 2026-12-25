package com.api.chat.service;

import com.api.contract.common.PageResponse;
import com.api.chat.dto.request.ConversationRequest;
import com.api.chat.dto.response.ConversationResponse;
import com.api.chat.entity.Conversation;
import com.api.contract.exception.AppException;
import com.api.contract.exception.ErrorCode;
import com.api.chat.mapper.ConversationMapper;
import com.api.chat.repository.ChatMessageRepository;
import com.api.chat.repository.ConversationRepository;
import jakarta.transaction.Transactional;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;

import java.time.Instant;

@Service
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
public class ConversationService {

    static final String DEFAULT_TITLE = "New conversation";
    static final String MODEL_LABEL = "shop-meal-rag";   // mô hình thật nằm trong metadata của từng câu trả lời

    ConversationMapper conversationMapper;
    ConversationRepository conversationRepository;
    ChatMessageRepository chatMessageRepository;

    public ConversationResponse create(ConversationRequest request) {
        Conversation conversation = Conversation.builder()
                .userId(getCurrentUserId())
                .title(StringUtils.hasText(request.getTitle()) ? request.getTitle().trim() : DEFAULT_TITLE)
                .model(MODEL_LABEL)
                .createdDate(Instant.now())
                .modifiedDate(Instant.now())
                .build();

        return conversationMapper.toConversationResponse(conversationRepository.save(conversation));
    }

    /** page tính từ 0 (cùng quy ước với /messages). */
    public PageResponse<ConversationResponse> getMyConversations(int page, int size) {
        validatePage(page, size);

        Pageable pageable = PageRequest.of(page, size, Sort.by("modifiedDate").descending());
        var conversations = conversationRepository.findAllByUserId(getCurrentUserId(), pageable);

        PageResponse<ConversationResponse> response = new PageResponse<>();
        response.setCurrentPage(conversations.getNumber());
        response.setPageSize(conversations.getSize());
        response.setTotalPage(conversations.getTotalPages());
        response.setTotalElements(conversations.getTotalElements());
        response.setData(conversationMapper.toConversationResponseList(conversations.getContent()));
        return response;
    }

    public ConversationResponse getById(String id) {
        return conversationMapper.toConversationResponse(getOwnedConversation(id));
    }

    public ConversationResponse update(String id, ConversationRequest request) {
        Conversation conversation = getOwnedConversation(id);

        if (!StringUtils.hasText(request.getTitle())) {
            throw new AppException(ErrorCode.INVALID_KEY);
        }

        conversation.setTitle(request.getTitle().trim());
        conversation.setModifiedDate(Instant.now());

        return conversationMapper.toConversationResponse(conversationRepository.save(conversation));
    }

    // @Transactional bắt buộc: deleteAllBy... (derived delete) không tự mở transaction,
    // và hai lệnh xóa phải cùng thành công hoặc cùng thất bại.
    @Transactional
    public void delete(String id) {
        Conversation conversation = getOwnedConversation(id);

        chatMessageRepository.deleteAllByConversationId(conversation.getId());
        conversationRepository.delete(conversation);
    }

    /** Chỉ trả về hội thoại của người đang đăng nhập (không lộ hội thoại của người khác: 404 như không tồn tại). */
    public Conversation getOwnedConversation(String id) {
        return conversationRepository.findByIdAndUserId(id, getCurrentUserId()).orElseThrow(
                () -> new AppException(ErrorCode.CONVERSATION_NOT_FOUND));
    }

    public void saveConversation(Conversation conversation) {
        conversationRepository.save(conversation);
    }

    private String getCurrentUserId() {
        var authentication = SecurityContextHolder.getContext().getAuthentication();

        if (authentication == null || !authentication.isAuthenticated() || authentication.getName() == null) {
            throw new AppException(ErrorCode.UNAUTHENTICATED);
        }
        return authentication.getName();
    }

    private void validatePage(int page, int size) {
        if (page < 0 || size < 1 || size > 100) {
            throw new AppException(ErrorCode.INVALID_PAGINATION);
        }
    }
}
