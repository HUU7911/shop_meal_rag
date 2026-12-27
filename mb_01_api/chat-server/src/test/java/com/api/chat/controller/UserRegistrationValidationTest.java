package com.api.chat.controller;

import com.api.chat.dto.request.UserCreationRequest;
import com.api.chat.dto.response.UserResponse;
import com.api.chat.exception.GlobalExceptionHandler;
import com.api.chat.service.UserService;
import com.api.contract.exception.ErrorCode;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class UserRegistrationValidationTest {
    private final UserService service = mock(UserService.class);
    private final MockMvc mvc = MockMvcBuilders.standaloneSetup(new UserController(service))
            .setControllerAdvice(new GlobalExceptionHandler())
            .build();

    @ParameterizedTest
    @CsvSource({
            "'', abc123, member@example.org, Vui lòng nhập tên đăng nhập.",
            "member, abc12, member@example.org, Mật khẩu cần có ít nhất 6 ký tự.",
            "member, '', member@example.org, Vui lòng nhập mật khẩu.",
            "member, abc123, invalid, Email không đúng định dạng.",
            "member, abc123, '', Vui lòng nhập email.",
            "'', '', invalid, Email không đúng định dạng. Vui lòng nhập mật khẩu. Vui lòng nhập tên đăng nhập."
    })
    void invalidRegistrationReturnsSpecificMessages(String username, String password, String email,
                                                    String expectedMessage) throws Exception {
        String body = """
                {"username":"%s","password":"%s","email":"%s"}
                """.formatted(username, password, email);

        mvc.perform(post("/users/create").contentType(MediaType.APPLICATION_JSON).content(body))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value(ErrorCode.REGISTRATION_VALIDATION_FAILED.getCode()))
                .andExpect(jsonPath("$.message").value(expectedMessage));

        verifyNoInteractions(service);
    }

    @Test
    void validRegistrationReachesTheService() throws Exception {
        when(service.createUser(any(UserCreationRequest.class)))
                .thenReturn(UserResponse.builder().username("member").build());

        mvc.perform(post("/users/create").contentType(MediaType.APPLICATION_JSON).content("""
                {"username":"member","password":"abc123","email":"member@example.org"}
                """))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.results.username").value("member"));
    }
}
