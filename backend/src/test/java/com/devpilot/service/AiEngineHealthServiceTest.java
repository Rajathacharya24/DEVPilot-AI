package com.devpilot.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withStatus;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import java.time.Duration;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import com.devpilot.config.AiEngineProperties;
import com.devpilot.dto.AiEngineHealthResponse;

class AiEngineHealthServiceTest {

    private MockRestServiceServer server;
    private AiEngineHealthService service;

    @BeforeEach
    void setUp() {
        RestClient.Builder builder = RestClient.builder().baseUrl("http://localhost:8000");
        server = MockRestServiceServer.bindTo(builder).build();
        AiEngineProperties properties = new AiEngineProperties(
                "http://localhost:8000", Duration.ofSeconds(2), Duration.ofSeconds(5),
                "test-internal-key");
        service = new AiEngineHealthService(builder.build(), properties);
    }

    @Test
    void reportsAiEngineAsUp() {
        server.expect(requestTo("http://localhost:8000/health"))
                .andRespond(withSuccess(
                        "{\"status\":\"UP\",\"service\":\"devpilot-ai-engine\"}",
                        MediaType.APPLICATION_JSON));

        AiEngineHealthResponse response = service.checkHealth();

        assertThat(response.status()).isEqualTo("UP");
        assertThat(response.service()).isEqualTo("devpilot-backend");
        assertThat(response.aiEngineUrl()).isEqualTo("http://localhost:8000");
        assertThat(response.latencyMs()).isNotNull();
        assertThat(response.error()).isNull();
        server.verify();
    }

    @Test
    void reportsAiEngineAsDownWhenTheServiceFails() {
        server.expect(requestTo("http://localhost:8000/health"))
                .andRespond(withStatus(HttpStatus.SERVICE_UNAVAILABLE));

        AiEngineHealthResponse response = service.checkHealth();

        assertThat(response.status()).isEqualTo("DOWN");
        assertThat(response.error()).isEqualTo("AI engine is unreachable");
        assertThat(response.latencyMs()).isNull();
        server.verify();
    }

    @Test
    void reportsAiEngineAsDownWhenTheStatusIsNotUp() {
        server.expect(requestTo("http://localhost:8000/health"))
                .andRespond(withSuccess(
                        "{\"status\":\"DEGRADED\",\"service\":\"devpilot-ai-engine\"}",
                        MediaType.APPLICATION_JSON));

        AiEngineHealthResponse response = service.checkHealth();

        assertThat(response.status()).isEqualTo("DOWN");
        assertThat(response.error()).isEqualTo("AI engine reported status DEGRADED");
        server.verify();
    }
}
