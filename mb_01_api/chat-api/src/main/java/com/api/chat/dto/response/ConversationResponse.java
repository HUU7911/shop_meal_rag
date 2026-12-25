package com.api.chat.dto.response;

import lombok.*;
import lombok.experimental.FieldDefaults;

import java.time.Instant;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class ConversationResponse {

    String id;
    String userId;
    String title;
    String model;
    Instant createdDate;
    Instant modifiedDate;
}