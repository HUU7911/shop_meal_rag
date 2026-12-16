package com.api.chat.entity;

import jakarta.persistence.*;
import lombok.*;
import lombok.experimental.FieldDefaults;

import java.time.Instant;

@Entity
@Getter
@Setter
@Builder
@NoArgsConstructor
@AllArgsConstructor
@Table(name = "conversation",
        indexes = @Index(name = "idx_conversation_user_modified", columnList = "user_id, modified_date"))
@FieldDefaults(level = AccessLevel.PRIVATE)
public class Conversation {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    @Column(length = 36)
    String id;

    @Column(name = "user_id", nullable = false, length = 36)
    String userId;

    @Column(length = 255)
    String title;

    @Column(length = 100)
    String model;

    @Column(name = "created_date", nullable = false)
    Instant createdDate;

    @Column(name = "modified_date", nullable = false)
    Instant modifiedDate;
}
