package com.api.chat.dto.response;

import com.api.contract.constant.MessageRole;
import com.api.contract.constant.MessageStatus;
import lombok.*;
import lombok.experimental.FieldDefaults;

import java.time.Instant;
import java.util.List;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class ChatMessageResponse {

    String id;
    String conversationId;
    MessageRole role;
    String content;
    MessageStatus status;
    Instant createdDate;
    List<Source> sources;

    public record Source(String type, String id, String title, String snippet, String url, Double score) {}
}
