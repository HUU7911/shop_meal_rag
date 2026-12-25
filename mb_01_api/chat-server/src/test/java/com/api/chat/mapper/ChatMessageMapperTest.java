package com.api.chat.mapper;

import com.api.contract.constant.MessageRole;
import com.api.contract.constant.MessageStatus;
import com.api.chat.dto.response.ChatMessageResponse.Source;
import com.api.chat.entity.ChatMessage;
import org.junit.jupiter.api.Test;
import org.mapstruct.factory.Mappers;
import tools.jackson.databind.json.JsonMapper;

import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class ChatMessageMapperTest {
    private final ChatMessageMapper mapper = Mappers.getMapper(ChatMessageMapper.class);

    private ChatMessage assistant(String raw) {
        return ChatMessage.builder().role(MessageRole.ASSISTANT).status(MessageStatus.COMPLETED)
                .content("Đã trả lời").sources(raw).build();
    }

    @Test
    void immediateTurnAndHistoryExposeTheSameStructuredSources() {
        var message = assistant("""
                [{"type":"POLICY","id":"cancel","title":"Hủy đơn","snippet":"Trước khi chế biến",
                  "url":"https://example.org/policy","score":0.75,"private":"must not escape"},
                 null, false, {}, {"id":"missing-type"}, {"type":"FAQ","id":"faq-1","snippet":{}}]
                """);
        var answer = mapper.toChatMessageResponse(message);
        var history = mapper.toChatMessageResponses(List.of(message));
        assertEquals(answer, history.getFirst());
        assertEquals(List.of(
                new Source("POLICY", "cancel", "Hủy đơn", "Trước khi chế biến", "https://example.org/policy", 0.75),
                new Source("FAQ", "faq-1", "faq-1", null, null, null)), answer.getSources());
        var json = JsonMapper.shared().valueToTree(answer);
        assertTrue(json.path("sources").isArray());
        assertFalse(json.path("sources").get(0).has("private"));
    }

    @Test
    void missingOrInvalidSourcesDoNotBreakReadingMessages() {
        for (String raw : new String[]{null, "", "   ", "[{", "null", "42", "{}", "[]", "[null]"}) {
            var response = mapper.toChatMessageResponse(assistant(raw));
            assertEquals("Đã trả lời", response.getContent());
            assertEquals(List.of(), response.getSources());
        }
    }
}
