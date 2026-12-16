package com.api.chat.mapper;

import com.api.chat.dto.response.ChatMessageResponse;
import com.api.chat.entity.ChatMessage;
import org.mapstruct.Mapper;

import java.util.List;

@Mapper(componentModel = "spring")
public interface ChatMessageMapper {

    ChatMessageResponse toChatMessageResponse(ChatMessage chatMessage);

    List<ChatMessageResponse> toChatMessageResponses(List<ChatMessage> chatMessages);
}