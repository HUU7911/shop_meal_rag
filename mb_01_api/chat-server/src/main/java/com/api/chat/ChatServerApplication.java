package com.api.chat;

import io.github.cdimascio.dotenv.Dotenv;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.openfeign.EnableFeignClients;

import java.nio.file.Files;
import java.nio.file.Path;

@EnableFeignClients
@SpringBootApplication
public class ChatServerApplication {

	public static void main(String[] args) {
		String envDir = Files.exists(Path.of(".env")) ? "."
				: Files.exists(Path.of("../../.env")) ? "../.." : ".";
		Dotenv dotenv = Dotenv.configure().directory(envDir).ignoreIfMissing().load();

		dotenv.entries().forEach(entry ->
				System.setProperty(entry.getKey(), entry.getValue())
		);
		SpringApplication.run(ChatServerApplication.class, args);
	}
}
