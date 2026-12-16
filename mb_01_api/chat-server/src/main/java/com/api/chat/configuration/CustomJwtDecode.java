package com.api.chat.configuration;

import com.api.chat.repository.InvalidateTokenRepository;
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

@Component
@RequiredArgsConstructor
public class CustomJwtDecode implements JwtDecoder {

    @Value("${jwt.signerKey}")
    private String signerKey;

    private final InvalidateTokenRepository invalidateTokenRepository;

    private NimbusJwtDecoder nimbusJwtDecoder;

    private synchronized NimbusJwtDecoder getDecoder() {
        if (nimbusJwtDecoder == null) {
            byte[] keyBytes = signerKey.getBytes(StandardCharsets.UTF_8);

            if (keyBytes.length < 32) {
                throw new IllegalStateException(
                        "JWT HS256 secret must contain at least 32 bytes"
                );
            }

            SecretKeySpec secretKey = new SecretKeySpec(
                    keyBytes,
                    "HmacSHA256"
            );

            nimbusJwtDecoder = NimbusJwtDecoder
                    .withSecretKey(secretKey)
                    .macAlgorithm(MacAlgorithm.HS256)
                    .build();

            nimbusJwtDecoder.setJwtValidator(
                    JwtValidators.createDefaultWithIssuer("huumod.com")
            );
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

        return jwt;
    }
}