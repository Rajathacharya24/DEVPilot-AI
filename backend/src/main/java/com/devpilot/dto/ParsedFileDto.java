package com.devpilot.dto;

import java.util.List;

import com.fasterxml.jackson.annotation.JsonProperty;

public record ParsedFileDto(
        String filePath,
        String language,
        @JsonProperty("package") String packageName,
        String moduleName,
        List<String> imports,
        List<String> exports,
        List<CodeSymbolDto> symbols,
        String processingStatus,
        String contentHash,
        Long sizeBytes,
        Integer lineCount,
        String error,
        String content) {
}
