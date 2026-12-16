package com.api.chat.dto.response;

import com.api.chat.constant.MessageRole;
import com.api.chat.constant.MessageStatus;
import lombok.*;
import lombok.experimental.FieldDefaults;

import java.time.Instant;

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
}