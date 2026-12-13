package com.devpilot.dto;

public record AiEngineHealthResponse(
        String status,
        String service,
        String aiEngineUrl,
        Long latencyMs,
        String error) {
}
