package com.api.chat.repository;

import com.api.chat.constant.MessageStatus;
import com.api.chat.entity.ChatMessage;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.List;

@Repository
public interface ChatMessageRepository extends JpaRepository<ChatMessage, String> {

    List<ChatMessage> findTop20ByConversationIdAndStatusOrderByCreatedDateDesc(
            String conversationId,
            MessageStatus status
    );

    Page<ChatMessage> findAllByConversationIdOrderByCreatedDateAsc(
            String conversationId,
            Pageable pageable
    );

    void deleteAllByConversationId(String conversationId);
}