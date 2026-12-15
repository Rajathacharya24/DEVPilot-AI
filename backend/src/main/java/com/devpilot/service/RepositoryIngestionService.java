package com.devpilot.service;

import org.springframework.stereotype.Service;

import com.devpilot.dto.IngestAcceptedResponse;
import com.devpilot.dto.IngestionStatusResponse;
import com.devpilot.dto.ParsedFilesResponse;
import com.devpilot.dto.RepositoryFilesResponse;
import com.devpilot.dto.RepositoryIngestRequest;

@Service
public class RepositoryIngestionService {

    private final AiEngineRepositoryClient aiEngineClient;
    private final RepositoryOwnershipService ownershipService;

    public RepositoryIngestionService(
            AiEngineRepositoryClient aiEngineClient,
            RepositoryOwnershipService ownershipService) {
        this.aiEngineClient = aiEngineClient;
        this.ownershipService = ownershipService;
    }

    public IngestAcceptedResponse startIngestion(
            String repositoryId, RepositoryIngestRequest request) {
        RepositoryInputValidator.validateRepositoryId(repositoryId);
        ownershipService.validateOwnership(repositoryId);

        String repositoryUrl = RepositoryInputValidator.validateRepositoryUrl(request.repositoryUrl());
        String branch = RepositoryInputValidator.validateBranch(request.resolvedBranch());

        return aiEngineClient.ingest(
                repositoryId, new RepositoryIngestRequest(repositoryUrl, branch));
    }

    public IngestionStatusResponse getIngestionStatus(String repositoryId) {
        RepositoryInputValidator.validateRepositoryId(repositoryId);
        ownershipService.validateOwnership(repositoryId);
        return aiEngineClient.getIngestionStatus(repositoryId);
    }

    public RepositoryFilesResponse getFiles(String repositoryId) {
        RepositoryInputValidator.validateRepositoryId(repositoryId);
        ownershipService.validateOwnership(repositoryId);
        return aiEngineClient.getFiles(repositoryId);
    }

    public ParsedFilesResponse getParsedFiles(String repositoryId) {
        RepositoryInputValidator.validateRepositoryId(repositoryId);
        ownershipService.validateOwnership(repositoryId);
        return aiEngineClient.getParsedFiles(repositoryId);
    }
}
