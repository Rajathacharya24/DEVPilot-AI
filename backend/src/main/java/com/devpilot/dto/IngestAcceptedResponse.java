package com.devpilot.dto;

public record IngestAcceptedResponse(
        String repositoryId,
        String status,
        String message) {
}
