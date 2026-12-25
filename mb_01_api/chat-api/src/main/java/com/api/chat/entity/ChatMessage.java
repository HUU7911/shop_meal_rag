package com.api.chat.entity;

import com.api.contract.constant.MessageRole;
import com.api.contract.constant.MessageStatus;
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
@Table(name = "chat_message",
        indexes = @Index(name = "idx_chat_message_conv_created", columnList = "conversation_id, created_date"))
@FieldDefaults(level = AccessLevel.PRIVATE)
public class ChatMessage {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    @Column(length = 36)
    String id;

    @Column(name = "conversation_id", nullable = false, length = 36)
    String conversationId;

    // STRING: lưu tên enum, không lưu thứ tự (đổi/chèn enum sẽ không làm sai dữ liệu cũ)
    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 16)
    MessageRole role;

    // Mặc định JPA là VARCHAR(255): câu trả lời dài sẽ lỗi "Data too long"
    @Column(columnDefinition = "TEXT")
    String content;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 16)
    MessageStatus status;

    /** Intent do RAG phân loại (FAQ_POLICY, PRODUCT_SEARCH...), chỉ có ở tin nhắn của assistant. */
    @Column(length = 32)
    String intent;

    /** Nguồn trích dẫn (JSON mảng) để hiển thị lại và truy ngược khi có feedback. */
    @Column(columnDefinition = "TEXT")
    String sources;

    @Column(name = "created_date", nullable = false)
    Instant createdDate;

    @Column(length = 16_777_215)   // đủ lớn cho JSON trace
    String trace;

    @Column(length = 100)
    String model;

    @Column(name = "prompt_version", length = 64)
    String promptVersion;

    @Column(name = "retrieval_count")
    Integer retrievalCount;

    @Column(name = "fallback_reason", length = 255)
    String fallbackReason;

    @Column(name = "latency_ms")
    Long latencyMs;
}