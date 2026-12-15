package com.devpilot.dto;

import java.time.Instant;

public record IngestionStatusResponse(
        String repositoryId,
        String repositoryUrl,
        String branch,
        String commitSha,
        String status,
        String stage,
        int progressPercent,
        String message,
        String error,
        Instant createdAt,
        Instant startedAt,
        Instant completedAt,
        IngestionStatsDto stats) {
}
