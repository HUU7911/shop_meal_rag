package com.api.chat;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT, properties = {
		"spring.datasource.url=jdbc:h2:mem:chat;MODE=MySQL;NON_KEYWORDS=USER,ROLE;DB_CLOSE_DELAY=-1",
		"spring.datasource.username=sa",
		"spring.datasource.password=",
		"spring.datasource.driver-class-name=org.h2.Driver",
		"spring.jpa.hibernate.ddl-auto=create-drop",
		"jwt.signerKey=local-test-only-signing-key-for-spring-security-context-check-00000000000000000000",
		"chatbot.internal-key=local-test-only",
		"ADMIN_PASSWORD="
})
class ChatServerApplicationTests {

	@LocalServerPort
	int port;

	@Test
	void readinessIsPublicWhenDatabaseIsAvailable() throws Exception {
		var request = HttpRequest.newBuilder(
				URI.create("http://127.0.0.1:" + port + "/api/v1/chat/health/ready")).GET().build();
		var response = HttpClient.newHttpClient().send(request, HttpResponse.BodyHandlers.discarding());
		assertEquals(200, response.statusCode());
	}

}
