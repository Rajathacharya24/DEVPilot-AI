package com.devpilot.dto;

import java.util.List;

public record RepositoryFilesResponse(
        String repositoryId,
        List<DiscoveredFileDto> files) {
}
