package com.api.chat.admin;

import com.api.contract.common.ApiResponse;
import com.api.contract.exception.AppException;
import com.api.contract.exception.ErrorCode;
import com.api.chat.properties.ChatbotProperties;
import org.springframework.http.MediaType;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import tools.jackson.databind.JsonNode;

@RestController
@RequestMapping("/admin/faq")
@PreAuthorize("hasRole('ADMIN')")
public class AdminFaqController {

    private final RestClient rest;
    private final ChatbotProperties properties;

    public AdminFaqController(RestClient chatbotRestClient, ChatbotProperties properties) {
        this.rest = chatbotRestClient;
        this.properties = properties;
    }

    @GetMapping
    public ApiResponse<JsonNode> list() {
        return send(rest.get().uri("/admin/faq"));
    }

    @PostMapping
    public ApiResponse<JsonNode> create(@RequestBody JsonNode body) {
        return send(rest.post().uri("/admin/faq").contentType(MediaType.APPLICATION_JSON).body(body));
    }

    @PutMapping("/{id}")
    public ApiResponse<JsonNode> update(@PathVariable String id, @RequestBody JsonNode body) {
        return send(rest.put().uri("/admin/faq/{id}", id)
                .contentType(MediaType.APPLICATION_JSON).body(body));
    }

    @DeleteMapping("/{id}")
    public ApiResponse<JsonNode> delete(@PathVariable String id) {
        return send(rest.delete().uri("/admin/faq/{id}", id));
    }

    private ApiResponse<JsonNode> send(RestClient.RequestHeadersSpec<?> request) {
        try {
            var result = request.header("X-Internal-Key", properties.internalKey())
                    .retrieve().body(JsonNode.class);
            return ApiResponse.<JsonNode>builder().results(result).build();
        } catch (HttpClientErrorException.NotFound e) {
            throw new AppException(ErrorCode.FAQ_NOT_FOUND);
        } catch (HttpClientErrorException e) {
            throw new AppException(ErrorCode.INVALID_KEY);
        } catch (RestClientException e) {
            throw new AppException(ErrorCode.AI_SERVICE_UNAVAILABLE);
        }
    }
}