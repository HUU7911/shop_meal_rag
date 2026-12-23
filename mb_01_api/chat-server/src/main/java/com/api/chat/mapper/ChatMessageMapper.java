package com.api.chat.mapper;

import com.api.chat.dto.response.ChatMessageResponse;
import com.api.chat.dto.response.ChatMessageResponse.Source;
import com.api.chat.entity.ChatMessage;
import org.mapstruct.Mapper;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import java.util.ArrayList;
import java.util.List;

@Mapper(componentModel = "spring")
public interface ChatMessageMapper {

    ChatMessageResponse toChatMessageResponse(ChatMessage chatMessage);

    List<ChatMessageResponse> toChatMessageResponses(List<ChatMessage> chatMessages);

    // Old conversations may contain missing or damaged JSON. Keep the answer readable.
    default List<Source> parseSources(String raw) {
        if (raw == null || raw.isBlank()) return List.of();
        JsonNode data;
        try {
            data = JsonMapper.shared().readTree(raw);
        } catch (JacksonException invalidJson) {
            return List.of();
        }
        if (data == null || !data.isArray()) return List.of();
        List<Source> sources = new ArrayList<>();
        for (JsonNode item : data) {
            if (!item.isObject()) continue;
            String id = text(item, "id");
            String type = text(item, "type");
            if (id == null || type == null) continue;
            String title = text(item, "title");
            JsonNode score = item.path("score");
            sources.add(new Source(type, id, title == null ? id : title,
                    text(item, "snippet"), text(item, "url"), score.isNumber() ? score.doubleValue() : null));
        }
        return sources;
    }

    private static String text(JsonNode item, String key) {
        JsonNode value = item.path(key);
        return value.isString() && !value.stringValue().isBlank() ? value.stringValue().strip() : null;
    }
}
