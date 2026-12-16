package com.api.chat.mapper;

import com.api.chat.dto.request.RoleRequest;
import com.api.chat.dto.request.RoleUpdateRequest;
import com.api.chat.dto.response.RoleResponse;
import com.api.chat.entity.Role;
import org.mapstruct.Mapper;
import org.mapstruct.Mapping;
import org.mapstruct.MappingTarget;

@Mapper(componentModel = "spring")
public interface RoleMapper {

    @Mapping(target = "permissions", ignore = true)
    Role toRole(RoleRequest request);

    RoleResponse toRoleResponse(Role role);

    @Mapping(target = "permissions", ignore = true)
    void updateRole(@MappingTarget Role role, RoleUpdateRequest request);
}
