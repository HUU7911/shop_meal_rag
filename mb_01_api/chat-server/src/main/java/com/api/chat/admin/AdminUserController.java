package com.api.chat.admin;

import com.api.contract.constant.RoleDefine;
import com.api.contract.common.ApiResponse;
import com.api.contract.exception.AppException;
import com.api.contract.exception.ErrorCode;
import com.api.chat.repository.RoleRepository;
import com.api.chat.repository.UserRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

import java.util.HashSet;

@RestController
@RequestMapping("/admin/users")
@PreAuthorize("hasRole('ADMIN')")
@RequiredArgsConstructor
public class AdminUserController {

    private final UserRepository users;
    private final RoleRepository roles;

    public record AccessRequest(boolean admin, boolean locked) {}

    @PutMapping("/{id}/access")
    public ApiResponse<Void> update(@PathVariable String id, @RequestBody AccessRequest request,
                                    Authentication actor) {
        if (id.equals(actor.getName())) {
            throw new AppException(ErrorCode.CANNOT_MODIFY_SELF);
        }
        var user = users.findById(id)
                .orElseThrow(() -> new AppException(ErrorCode.USER_NOT_FOUND));
        var adminRole = roles.findById(RoleDefine.ADMIN.name())
                .orElseThrow(() -> new AppException(ErrorCode.ROLE_NOT_EXISTED));

        var updated = new HashSet<>(user.getRoles());
        updated.removeIf(r -> r.getName().equals(adminRole.getName()));
        if (request.admin()) {
            updated.add(adminRole);
        }
        user.setRoles(updated);
        user.setLocked(request.locked());
        users.save(user);
        return ApiResponse.<Void>builder().build();
    }
}
