package com.devpilot.config;

import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.ai-engine")
public record AiEngineProperties(
        String baseUrl,
        Duration connectTimeout,
        Duration readTimeout,
        String internalApiKey) {
}
