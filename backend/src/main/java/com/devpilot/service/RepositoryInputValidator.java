package com.devpilot.service;

import java.net.URI;
import java.net.URISyntaxException;
import java.util.regex.Pattern;

import com.devpilot.exception.InvalidIngestionRequestException;

public final class RepositoryInputValidator {

    private static final Pattern REPOSITORY_ID_PATTERN = Pattern.compile("^[A-Za-z0-9][A-Za-z0-9_-]{0,99}$");
    private static final Pattern OWNER_PATTERN = Pattern.compile("^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$");
    private static final Pattern REPOSITORY_PATTERN = Pattern.compile("^[A-Za-z0-9._-]{1,100}$");
    private static final Pattern BRANCH_PATTERN = Pattern.compile("^[A-Za-z0-9._/-]{1,200}$");

    private RepositoryInputValidator() {
    }

    public static String validateRepositoryId(String repositoryId) {
        if (repositoryId == null || !REPOSITORY_ID_PATTERN.matcher(repositoryId).matches()) {
            throw new InvalidIngestionRequestException(
                    "repositoryId must contain only letters, digits, '-' and '_'");
        }
        return repositoryId;
    }

    public static String validateRepositoryUrl(String repositoryUrl) {
        if (repositoryUrl == null || repositoryUrl.isEmpty() || repositoryUrl.length() > 2048) {
            throw new InvalidIngestionRequestException("repositoryUrl is invalid");
        }
        if (repositoryUrl.chars().anyMatch(Character::isWhitespace)) {
            throw new InvalidIngestionRequestException("repositoryUrl must not contain whitespace");
        }

        URI uri;
        try {
            uri = new URI(repositoryUrl);
        } catch (URISyntaxException exception) {
            throw new InvalidIngestionRequestException("repositoryUrl is invalid");
        }

        if (uri.getScheme() == null || !"https".equalsIgnoreCase(uri.getScheme())) {
            throw new InvalidIngestionRequestException("repositoryUrl must use https://github.com");
        }
        if (uri.getRawUserInfo() != null) {
            throw new InvalidIngestionRequestException("repositoryUrl must not contain credentials");
        }
        if (uri.getPort() != -1) {
            throw new InvalidIngestionRequestException("repositoryUrl must not specify a port");
        }
        if (uri.getHost() == null || !"github.com".equalsIgnoreCase(uri.getHost())) {
            throw new InvalidIngestionRequestException("repositoryUrl must point to github.com");
        }
        if (uri.getRawQuery() != null || uri.getRawFragment() != null) {
            throw new InvalidIngestionRequestException(
                    "repositoryUrl must not contain query or fragment");
        }

        String path = uri.getRawPath();
        if (path == null || !path.startsWith("/")) {
            throw new InvalidIngestionRequestException("repositoryUrl path is invalid");
        }
        String[] rawSegments = path.split("/");
        java.util.List<String> segments = new java.util.ArrayList<>();
        for (String segment : rawSegments) {
            if (!segment.isEmpty()) {
                segments.add(segment);
            }
        }
        if (segments.size() != 2) {
            throw new InvalidIngestionRequestException(
                    "repositoryUrl must contain exactly an owner and repository name");
        }

        String owner = segments.get(0);
        String repository = segments.get(1);
        if (repository.toLowerCase().endsWith(".git")) {
            repository = repository.substring(0, repository.length() - 4);
        }

        if (!OWNER_PATTERN.matcher(owner).matches()) {
            throw new InvalidIngestionRequestException("repository owner is invalid");
        }
        if (repository.isEmpty() || ".".equals(repository) || "..".equals(repository)
                || !REPOSITORY_PATTERN.matcher(repository).matches()) {
            throw new InvalidIngestionRequestException("repository name is invalid");
        }

        return "https://github.com/" + owner + "/" + repository + ".git";
    }

    public static String validateBranch(String branch) {
        if (branch == null
                || !BRANCH_PATTERN.matcher(branch).matches()
                || branch.startsWith("-")
                || branch.startsWith("/")
                || branch.endsWith("/")
                || branch.contains("..")
                || branch.contains("//")
                || branch.endsWith(".")
                || branch.endsWith(".lock")) {
            throw new InvalidIngestionRequestException("branch contains invalid characters");
        }
        return branch;
    }
}
