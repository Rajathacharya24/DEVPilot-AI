package com.devpilot.controller;

import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import com.devpilot.dto.AiEngineHealthResponse;
import com.devpilot.service.AiEngineHealthService;

@WebMvcTest(HealthController.class)
class HealthControllerTest {

    @Autowired
    private MockMvc mockMvc;

    @MockitoBean
    private AiEngineHealthService aiEngineHealthService;

    @Test
    void returnsBackendHealth() throws Exception {
        mockMvc.perform(get("/api/v1/health"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("UP"))
                .andExpect(jsonPath("$.service").value("devpilot-backend"));
    }

    @Test
    void returnsAiEngineHealthFromService() throws Exception {
        given(aiEngineHealthService.checkHealth()).willReturn(
                new AiEngineHealthResponse(
                        "UP", "devpilot-backend", "http://localhost:8000", 12L, null));

        mockMvc.perform(get("/api/v1/health/ai-engine"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("UP"))
                .andExpect(jsonPath("$.aiEngineUrl").value("http://localhost:8000"))
                .andExpect(jsonPath("$.latencyMs").value(12));
    }

    @Test
    void reportsDownAiEngineWithoutFailingTheRequest() throws Exception {
        given(aiEngineHealthService.checkHealth()).willReturn(
                new AiEngineHealthResponse(
                        "DOWN", "devpilot-backend", "http://localhost:8000", null,
                        "AI engine is unreachable"));

        mockMvc.perform(get("/api/v1/health/ai-engine"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("DOWN"))
                .andExpect(jsonPath("$.error").value("AI engine is unreachable"));
    }
}
