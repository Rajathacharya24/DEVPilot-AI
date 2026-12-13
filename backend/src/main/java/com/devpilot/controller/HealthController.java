package com.devpilot.controller;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.devpilot.dto.AiEngineHealthResponse;
import com.devpilot.dto.HealthResponse;
import com.devpilot.service.AiEngineHealthService;

@RestController
@RequestMapping("/api/v1/health")
public class HealthController {

    private final AiEngineHealthService aiEngineHealthService;

    public HealthController(AiEngineHealthService aiEngineHealthService) {
        this.aiEngineHealthService = aiEngineHealthService;
    }

    @GetMapping
    public HealthResponse health() {
        return new HealthResponse("UP", "devpilot-backend");
    }

    @GetMapping("/ai-engine")
    public AiEngineHealthResponse aiEngineHealth() {
        return aiEngineHealthService.checkHealth();
    }
}
