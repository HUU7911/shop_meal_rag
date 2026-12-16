package com.api.chat.mapper;

import com.api.chat.dto.request.PermissionRequest;
import com.api.chat.dto.response.PermissionResponse;
import com.api.chat.entity.Permission;
import org.mapstruct.Mapper;

@Mapper(componentModel = "spring")
public interface PermissionMapper {
    Permission toPermission(PermissionRequest request);
    PermissionResponse toPermissionResponse(Permission permission);
}
