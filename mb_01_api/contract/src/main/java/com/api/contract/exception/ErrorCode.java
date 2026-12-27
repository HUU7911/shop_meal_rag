package com.api.contract.exception;

import lombok.AccessLevel;
import lombok.AllArgsConstructor;
import lombok.Getter;
import lombok.experimental.FieldDefaults;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;

@Getter
@AllArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
public enum ErrorCode {

    UNCATEGORIZED(1001, "Uncategorized", HttpStatus.BAD_REQUEST),
    USER_NOT_FOUND(1002, "User not found", HttpStatus.NOT_FOUND),
    USER_NOT_EXIST(1003, "User not exist", HttpStatus.BAD_REQUEST),
    USER_EXIST(1004, "User already exists", HttpStatus.CONFLICT),
    UNAUTHORIZED(1005, "Unauthorized", HttpStatus.UNAUTHORIZED),
    UNAUTHENTICATED(1006, "Unauthenticated", HttpStatus.UNAUTHORIZED),
    ACCESS_DENIED(1007, "Access denied", HttpStatus.FORBIDDEN),
    INVALID_KEY(1008, "Invalid key", HttpStatus.BAD_REQUEST),
    USER_NOT_CREATED(1009, "User not created", HttpStatus.BAD_REQUEST),
    OTP_EXPIRED(10010, "OTP expired", HttpStatus.BAD_REQUEST),
    INVALID_OTP(10011, "Invalid OTP", HttpStatus.BAD_REQUEST),
    INVALID_RESET_TOKEN(10012, "Invalid reset token", HttpStatus.BAD_REQUEST),
    TOO_MANY_ATTEMPTS(429, "Too many attempts", HttpStatus.TOO_MANY_REQUESTS),
    USER_NOT_EXISTS(1011, "User not exists", HttpStatus.NOT_FOUND),          // trước đây trả 201 CREATED
    CONVERSATION_NOT_FOUND(1012, "Conversation not found", HttpStatus.NOT_FOUND),
    AI_SERVICE_UNAVAILABLE(1013, "AI service unavailable", HttpStatus.SERVICE_UNAVAILABLE),
    INVALID_PAGINATION(1014, "Invalid pagination parameters", HttpStatus.BAD_REQUEST),
    ROLE_NOT_EXISTED(1015, "Role does not exist", HttpStatus.NOT_FOUND),
    MESSAGE_NOT_FOUND(1016, "feedback not found", HttpStatus.NOT_FOUND),
    INGESTION_RUNNING(1017, "Ingestion is already running", HttpStatus.CONFLICT),
    FAQ_NOT_FOUND(1018, "FAQ not found", HttpStatus.NOT_FOUND),
    USER_LOCKED(1019, "Account is locked", HttpStatus.FORBIDDEN),
    CANNOT_MODIFY_SELF(1020, "Cannot do this to your own account or a system role", HttpStatus.BAD_REQUEST),
    REGISTRATION_VALIDATION_FAILED(1021, "Thông tin đăng ký không hợp lệ.", HttpStatus.BAD_REQUEST)
    ;

    int code;
    String message;
    HttpStatusCode httpStatusCode;
}
