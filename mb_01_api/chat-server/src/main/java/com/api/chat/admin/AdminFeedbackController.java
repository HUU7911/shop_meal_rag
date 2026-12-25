package com.api.chat.admin;

import com.api.contract.common.ApiResponse;
import com.api.contract.common.PageResponse;
import com.api.chat.dto.response.AdminFeedbackResponse;
import com.api.chat.service.AdminFeedbackService;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/admin/feedback")
@PreAuthorize("hasRole('ADMIN')")
@RequiredArgsConstructor
public class AdminFeedbackController {

    private final AdminFeedbackService service;

    @GetMapping
    public ApiResponse<PageResponse<AdminFeedbackResponse>> list(
            @RequestParam(defaultValue = "NEGATIVE") String rating,
            @RequestParam(defaultValue = "false") boolean resolved,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size) {
        return ApiResponse.<PageResponse<AdminFeedbackResponse>>builder()
                .results(service.list(rating, resolved, page, size))
                .build();
    }

    @PatchMapping("/{id}/resolve")
    public ApiResponse<Void> resolve(@PathVariable String id) {
        service.resolve(id);
        return ApiResponse.<Void>builder().build();
    }
}
