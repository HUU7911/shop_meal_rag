package com.api.chat.repository;

import com.api.contract.constant.MessageRole;
import com.api.contract.constant.MessageStatus;
import com.api.chat.entity.ChatMessage;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.time.Instant;
import java.util.List;
import java.util.Optional;

@Repository
public interface ChatMessageRepository extends JpaRepository<ChatMessage, String> {

    List<ChatMessage> findTop20ByConversationIdAndStatusOrderByCreatedDateDesc(String conversationId, MessageStatus status);

    Page<ChatMessage> findAllByConversationIdOrderByCreatedDateAsc(String conversationId, Pageable pageable);

    void deleteAllByConversationId(String conversationId);
    Optional<ChatMessage> findFirstByConversationIdAndRoleAndCreatedDateLessThanEqualOrderByCreatedDateDesc
            (String conversationId, MessageRole role, Instant createdDate);

    List<ChatMessage> findAllByRoleAndCreatedDateGreaterThanEqual(MessageRole role, Instant from);
}