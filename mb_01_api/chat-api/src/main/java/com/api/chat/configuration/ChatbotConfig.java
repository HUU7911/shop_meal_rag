package com.api.chat.configuration;

import com.api.chat.properties.ChatbotProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;
import org.springframework.web.reactive.function.client.WebClient;

import java.net.http.HttpClient;

@Configuration
@EnableConfigurationProperties(ChatbotProperties.class)
public class ChatbotConfig {

    @Bean
    RestClient chatbotRestClient(ChatbotProperties p) {
        var http = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(p.connectTimeout())
                .build();
        var factory = new JdkClientHttpRequestFactory(http);
        factory.setReadTimeout(p.readTimeout());
        return RestClient.builder().baseUrl(p.baseUrl()).requestFactory(factory).build();
    }

    @Bean
    WebClient chatbotWebClient(ChatbotProperties p) {
        return WebClient.builder().baseUrl(p.baseUrl()).build();   // streaming: không đặt timeout đọc ngắn
    }
}
