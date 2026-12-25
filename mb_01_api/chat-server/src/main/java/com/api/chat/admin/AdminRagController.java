package com.api.chat.admin;

import com.api.chat.client.RagResponse;
import com.api.chat.client.dto.RagClient;
import com.api.chat.client.dto.RagRequest;
import com.api.contract.common.ApiResponse;
import com.api.contract.exception.AppException;
import com.api.contract.exception.ErrorCode;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClientException;

import java.util.List;

@RestController
@RequestMapping("/admin/rag")
@PreAuthorize("hasRole('ADMIN')")
@RequiredArgsConstructor
public class AdminRagController {
    private final RagClient ragClient;

    public record TestRequest(@NotBlank @Size(max = 1000) String question) {}

    @PostMapping("/test")
    public ApiResponse<RagResponse> test(@Valid @RequestBody TestRequest request) {
        try {
            var result = ragClient.answer(new RagRequest(
                    request.question().trim(), List.of(),
                    new RagRequest.User(null, List.of(), null)));
            return ApiResponse.<RagResponse>builder().results(result).build();
        } catch (RestClientException e) {
            throw new AppException(ErrorCode.AI_SERVICE_UNAVAILABLE);
        }
    }
}
