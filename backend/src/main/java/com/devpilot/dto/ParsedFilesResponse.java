package com.devpilot.dto;

import java.util.List;

public record ParsedFilesResponse(
        String repositoryId,
        List<ParsedFileDto> files) {
}
