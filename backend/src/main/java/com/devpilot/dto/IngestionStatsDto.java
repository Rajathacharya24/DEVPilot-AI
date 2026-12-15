package com.devpilot.dto;

public record IngestionStatsDto(
        int filesDiscovered,
        int filesParsed,
        int filesUnsupported,
        int filesFailed,
        int filesSkipped,
        long totalBytes) {
}
