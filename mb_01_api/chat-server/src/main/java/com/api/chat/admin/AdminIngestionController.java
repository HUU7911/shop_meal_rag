package com.api.chat.admin;

import com.api.chat.client.IngestionClient;
import com.api.contract.common.ApiResponse;
import com.api.contract.exception.AppException;
import com.api.contract.exception.ErrorCode;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.JsonNode;

@RestController
@RequestMapping("/admin/ingestion")
@PreAuthorize("hasRole('ADMIN')")
@RequiredArgsConstructor
public class AdminIngestionController {

    private final IngestionClient client;

    @GetMapping("/runs")
    public ApiResponse<JsonNode> list() {
        return ApiResponse.<JsonNode>builder().results(client.list()).build();
    }

    @PostMapping("/run")
    public ApiResponse<JsonNode> run(@RequestParam(defaultValue = "incremental") String mode) {
        if (!mode.equals("full") && !mode.equals("incremental")) {
            throw new AppException(ErrorCode.INVALID_KEY);
        }
        return ApiResponse.<JsonNode>builder().results(client.run(mode)).build();
    }
}