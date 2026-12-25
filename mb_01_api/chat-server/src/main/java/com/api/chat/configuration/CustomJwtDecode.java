package com.api.chat.configuration;

import com.api.chat.repository.InvalidateTokenRepository;
import com.api.chat.repository.UserRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtException;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.stereotype.Component;

import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.util.List;

@Component
@RequiredArgsConstructor
public class CustomJwtDecode implements JwtDecoder {

    @Value("${jwt.signerKey}")
    private String signerKey;

    private final InvalidateTokenRepository invalidateTokenRepository;
    private final UserRepository userRepository;
    private NimbusJwtDecoder nimbusJwtDecoder;

    private synchronized NimbusJwtDecoder getDecoder() {
        if (nimbusJwtDecoder == null) {
            byte[] keyBytes = signerKey.getBytes(StandardCharsets.UTF_8);

            if (keyBytes.length < 32) {
                throw new IllegalStateException("JWT HS256 secret must contain at least 32 bytes");
            }

            SecretKeySpec secretKey = new SecretKeySpec(keyBytes, "HmacSHA256");

            nimbusJwtDecoder = NimbusJwtDecoder
                    .withSecretKey(secretKey)
                    .macAlgorithm(MacAlgorithm.HS256)
                    .build();

            nimbusJwtDecoder.setJwtValidator(JwtValidators.createDefaultWithIssuer("huumod.com"));
        }

        return nimbusJwtDecoder;
    }

    @Override
    public Jwt decode(String token) throws JwtException {
        Jwt jwt = getDecoder().decode(token);

        if (jwt.getId() == null || jwt.getId().isBlank()) {
            throw new JwtException("JWT ID is missing");
        }

        if (invalidateTokenRepository.existsById(jwt.getId())) {
            throw new JwtException("Token has been invalidated");
        }

        var user = userRepository.findById(jwt.getSubject())
                .orElseThrow(() -> new JwtException("User not found"));
        if (Boolean.TRUE.equals(user.getLocked())) {
            throw new JwtException("User is locked");
        }

        String scope = jwt.getClaimAsString("scope");
        boolean tokenIsAdmin = scope != null && List.of(scope.split(" ")).contains("ROLE_ADMIN");
        if (tokenIsAdmin && user.getRoles().stream().noneMatch(r -> r.getName().equals("ADMIN"))) {
            throw new JwtException("Role changed");
        }
        return jwt;
    }
}