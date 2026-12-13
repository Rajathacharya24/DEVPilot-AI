package com.devpilot.service;

import java.util.concurrent.TimeUnit;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

import com.devpilot.config.AiEngineProperties;
import com.devpilot.dto.AiEngineHealthResponse;
import com.devpilot.dto.HealthResponse;

@Service
public class AiEngineHealthService {

    private static final Logger log = LoggerFactory.getLogger(AiEngineHealthService.class);

    private final RestClient aiEngineRestClient;
    private final AiEngineProperties properties;

    public AiEngineHealthService(RestClient aiEngineRestClient, AiEngineProperties properties) {
        this.aiEngineRestClient = aiEngineRestClient;
        this.properties = properties;
    }

    public AiEngineHealthResponse checkHealth() {
        long startedAt = System.nanoTime();

        try {
            HealthResponse health = aiEngineRestClient.get()
                    .uri("/health")
                    .retrieve()
                    .body(HealthResponse.class);

            long latencyMs = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - startedAt);

            if (health == null) {
                return new AiEngineHealthResponse(
                        "DOWN", "devpilot-backend", properties.baseUrl(), latencyMs,
                        "AI engine returned an empty response");
            }

            boolean healthy = "UP".equalsIgnoreCase(health.status());
            return new AiEngineHealthResponse(
                    healthy ? "UP" : "DOWN",
                    "devpilot-backend",
                    properties.baseUrl(),
                    latencyMs,
                    healthy ? null : "AI engine reported status " + health.status());
        } catch (RuntimeException exception) {
            log.warn("AI engine health check failed: {}", exception.getMessage());
            return new AiEngineHealthResponse(
                    "DOWN", "devpilot-backend", properties.baseUrl(), null,
                    "AI engine is unreachable");
        }
    }
}
