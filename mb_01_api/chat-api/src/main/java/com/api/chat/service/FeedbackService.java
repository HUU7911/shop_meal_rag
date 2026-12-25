package com.api.chat.service;

import com.api.contract.constant.MessageRole;
import com.api.chat.dto.request.FeedbackRequest;
import com.api.chat.entity.MessageFeedback;
import com.api.contract.exception.AppException;
import com.api.contract.exception.ErrorCode;
import com.api.chat.repository.ChatMessageRepository;
import com.api.chat.repository.MessageFeedbackRepository;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import org.springframework.stereotype.Service;

import java.time.Instant;

@Service
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
public class FeedbackService {

    ChatMessageRepository messages;
    MessageFeedbackRepository feedbacks;
    ConversationService conversations;

    public void submit(String messageId, FeedbackRequest request) {
        var message = messages.findById(messageId)
                .orElseThrow(() -> new AppException(ErrorCode.MESSAGE_NOT_FOUND));
        var conversation = conversations.getOwnedConversation(message.getConversationId());
        if (message.getRole() != MessageRole.ASSISTANT) {
            throw new AppException(ErrorCode.INVALID_KEY);
        }

        var feedback = feedbacks.findByMessageIdAndUserId(messageId, conversation.getUserId())
                .orElseGet(() -> MessageFeedback.builder()
                        .messageId(messageId)
                        .conversationId(conversation.getId())
                        .userId(conversation.getUserId())
                        .build());
        feedback.setRating(request.rating());
        feedback.setComment(request.comment());
        feedback.setResolved(false);
        feedback.setUpdatedDate(Instant.now());
        feedbacks.save(feedback);
    }
}
