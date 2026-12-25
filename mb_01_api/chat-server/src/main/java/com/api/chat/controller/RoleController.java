package com.api.chat.controller;

import com.api.contract.common.ApiResponse;
import com.api.chat.dto.request.RoleRequest;
import com.api.chat.dto.response.RoleResponse;
import com.api.chat.service.RoleService;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/roles")
@PreAuthorize("hasRole('ADMIN')")
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
public class RoleController {

    RoleService roleService;

    @PostMapping("/create")
    ApiResponse<RoleResponse> createPermission(@RequestBody RoleRequest request) {
        return ApiResponse.<RoleResponse>builder()
                .results(roleService.createRole(request))
                .build();
    }

    @GetMapping
    ApiResponse<List<RoleResponse>> getAll() {
        return ApiResponse.<List<RoleResponse>>builder()
                .results(roleService.findAllRoles())
                .build();
    }

    @DeleteMapping("/delete/{permission}")
    ApiResponse<Void> deletePermission(@PathVariable String permission) {
        roleService.deleteRoleById(permission);

        return ApiResponse.<Void>builder()
                .message("Role deleted")
                .build();
    }
}