package com.devpilot.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record RepositoryIngestRequest(
        @NotBlank(message = "repositoryUrl is required")
        @Size(max = 2048, message = "repositoryUrl is too long")
        String repositoryUrl,

        @Size(max = 200, message = "branch is too long")
        @Pattern(regexp = "^[A-Za-z0-9._/-]+$", message = "branch contains invalid characters")
        String branch) {

    public String resolvedBranch() {
        return branch == null || branch.isBlank() ? "main" : branch;
    }
}
