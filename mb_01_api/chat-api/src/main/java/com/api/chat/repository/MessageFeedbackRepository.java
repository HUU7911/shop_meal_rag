package com.api.chat.repository;

import com.api.chat.entity.MessageFeedback;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.time.Instant;
import java.util.List;
import java.util.Optional;

@Repository
public interface MessageFeedbackRepository extends JpaRepository<MessageFeedback, String> {
    Optional<MessageFeedback> findByMessageIdAndUserId(String messageId, String userId);
    void deleteAllByConversationId(String conversationId);
    Page<MessageFeedback> findByRatingAndResolved(String rating, boolean resolved, Pageable pageable);
    List<MessageFeedback> findAllByUpdatedDateGreaterThanEqual(Instant from);
}
