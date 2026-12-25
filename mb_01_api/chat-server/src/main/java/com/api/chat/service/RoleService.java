package com.api.chat.service;

import com.api.chat.dto.request.RoleRequest;
import com.api.chat.dto.response.RoleResponse;
import com.api.contract.exception.AppException;
import com.api.contract.exception.ErrorCode;
import com.api.chat.mapper.RoleMapper;
import com.api.chat.repository.PermissionRepository;
import com.api.chat.repository.RoleRepository;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import org.springframework.stereotype.Service;

import java.util.HashSet;
import java.util.List;

@Service
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE,makeFinal = true)
public class RoleService {

    RoleRepository roleRepository;
    RoleMapper roleMapper;
    PermissionRepository permissionRepository;

    public RoleResponse createRole(RoleRequest request) {
        var role = roleMapper.toRole(request);

        var permission = request.getPermissions() == null
                ? List.<com.api.chat.entity.Permission>of()
                : permissionRepository.findAllById(request.getPermissions());
        role.setPermissions(new HashSet<>(permission));

        return roleMapper.toRoleResponse(roleRepository.save(role));
    }

    public List<RoleResponse> findAllRoles() {
        return roleRepository.findAll()
                .stream()
                .map(roleMapper::toRoleResponse)
                .toList();
    }

    public void deleteRoleById(String role) {
        if (role.equals("ADMIN") || role.equals("USER")) {
            throw new AppException(ErrorCode.CANNOT_MODIFY_SELF);
        }
        roleRepository.deleteById(role);
    }
}