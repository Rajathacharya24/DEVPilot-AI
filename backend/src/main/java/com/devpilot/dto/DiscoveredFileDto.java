package com.devpilot.dto;

public record DiscoveredFileDto(
        String filePath,
        String extension,
        String language,
        long sizeBytes,
        String contentHash,
        String processingStatus) {
}
