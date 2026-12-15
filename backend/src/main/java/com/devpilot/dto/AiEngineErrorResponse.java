package com.devpilot.dto;

public record AiEngineErrorResponse(
        String error,
        String message,
        String path) {
}
