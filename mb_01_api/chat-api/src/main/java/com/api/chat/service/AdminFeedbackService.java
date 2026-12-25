package com.api.chat.service;

import com.api.contract.constant.MessageRole;
import com.api.contract.common.PageResponse;
import com.api.chat.dto.response.AdminFeedbackResponse;
import com.api.chat.entity.ChatMessage;
import com.api.chat.entity.MessageFeedback;
import com.api.contract.exception.AppException;
import com.api.contract.exception.ErrorCode;
import com.api.chat.repository.ChatMessageRepository;
import com.api.chat.repository.MessageFeedbackRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;

@Service
@RequiredArgsConstructor
public class AdminFeedbackService {

    private final MessageFeedbackRepository feedbacks;
    private final ChatMessageRepository messages;

    public PageResponse<AdminFeedbackResponse> list(String rating, boolean resolved, int page, int size) {
        if (page < 0 || size < 1 || size > 100) {
            throw new AppException(ErrorCode.INVALID_PAGINATION);
        }
        var result = feedbacks.findByRatingAndResolved(rating, resolved,
                PageRequest.of(page, size, Sort.by("updatedDate").descending()));

        var response = new PageResponse<AdminFeedbackResponse>();
        response.setCurrentPage(result.getNumber());
        response.setPageSize(result.getSize());
        response.setTotalPage(result.getTotalPages());
        response.setTotalElements(result.getTotalElements());
        response.setData(result.getContent().stream().map(this::toResponse).toList());
        return response;
    }

    public void resolve(String id) {
        var feedback = feedbacks.findById(id).orElseThrow(() -> new AppException(ErrorCode.MESSAGE_NOT_FOUND));
        feedback.setResolved(true);
        feedbacks.save(feedback);
    }

    private AdminFeedbackResponse toResponse(MessageFeedback f) {
        var answer = messages.findById(f.getMessageId())
                .orElseThrow(() -> new AppException(ErrorCode.MESSAGE_NOT_FOUND));
        var question = messages
                .findFirstByConversationIdAndRoleAndCreatedDateLessThanEqualOrderByCreatedDateDesc(
                        answer.getConversationId(), MessageRole.USER, answer.getCreatedDate())
                .map(ChatMessage::getContent)
                .orElse("");
        return new AdminFeedbackResponse(f.getId(), f.getRating(), f.getComment(), f.isResolved(),
                f.getUpdatedDate(), question, answer.getContent(), answer.getIntent(),
                answer.getSources(), answer.getTrace(), answer.getModel(),
                answer.getFallbackReason(), answer.getLatencyMs());
    }
}
