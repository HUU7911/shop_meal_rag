package com.api.chat.controller;

import jakarta.validation.Valid;
import com.api.contract.common.ApiResponse;
import com.api.chat.dto.request.UserCreationRequest;
import com.api.chat.dto.request.UserUpdateRequest;
import com.api.chat.dto.response.UserResponse;
import com.api.chat.service.UserService;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/users")
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
public class UserController {

    UserService userService;

    @PostMapping("/create")
    ApiResponse<UserResponse> createUser(@Valid @RequestBody UserCreationRequest request) {
        return ApiResponse.<UserResponse>builder()
                .results(userService.createUser(request))
                .build();
    }

    @GetMapping("/{Id}")
    ApiResponse<UserResponse> getUser(@PathVariable String Id) {
        return ApiResponse.<UserResponse>builder()
                .results(userService.getUserById(Id))
                .build();
    }

    @GetMapping
    ApiResponse<List<UserResponse>> getAllUsers() {
        return ApiResponse.<List<UserResponse>>builder()
                .results(userService.getAllUsers())
                .build();
    }

    @DeleteMapping("/delete/{Id}")
    ApiResponse<Void> deleteUser(@PathVariable String Id) {
        userService.deleteUserById(Id);

        return ApiResponse.<Void>builder()
                .message("User deleted successfully")
                .build();
    }

    @GetMapping("/myInfor")
    ApiResponse<UserResponse> getMyInFor() {
        return ApiResponse.<UserResponse>builder()
                .results(userService.getMyInfor())
                .build();
    }

    @PutMapping("/update")
    ApiResponse<UserResponse> updateUser(@RequestBody UserUpdateRequest request) {
        return ApiResponse.<UserResponse>builder()
                .results(userService.updateUser(request))
                .build();
    }
}