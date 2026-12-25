package com.api.chat.entity;

import jakarta.persistence.*;
import lombok.*;

import java.time.Instant;

@Entity
@Getter
@Setter
@Builder
@NoArgsConstructor
@AllArgsConstructor
@Table(name = "message_feedback",
        uniqueConstraints = @UniqueConstraint(columnNames = {"message_id", "user_id"}))
public class MessageFeedback {
    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private String id;
    @Column(name = "message_id", nullable = false, length = 36)
    private String messageId;
    @Column(name = "conversation_id", nullable = false, length = 36)
    private String conversationId;
    @Column(name = "user_id", nullable = false, length = 36)
    private String userId;
    @Column(nullable = false, length = 16)
    private String rating;
    @Column(length = 1000)
    private String comment;
    private boolean resolved;
    private Instant updatedDate;
}
