package com.devpilot.controller;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.devpilot.dto.IngestAcceptedResponse;
import com.devpilot.dto.IngestionStatusResponse;
import com.devpilot.dto.ParsedFilesResponse;
import com.devpilot.dto.RepositoryFilesResponse;
import com.devpilot.dto.RepositoryIngestRequest;
import com.devpilot.service.RepositoryIngestionService;

import jakarta.validation.Valid;

@RestController
@RequestMapping("/api/v1/repositories")
public class RepositoryController {

    private final RepositoryIngestionService repositoryIngestionService;

    public RepositoryController(RepositoryIngestionService repositoryIngestionService) {
        this.repositoryIngestionService = repositoryIngestionService;
    }

    @PostMapping("/{repositoryId}/ingest")
    public ResponseEntity<IngestAcceptedResponse> ingest(
            @PathVariable String repositoryId,
            @Valid @RequestBody RepositoryIngestRequest request) {
        IngestAcceptedResponse response = repositoryIngestionService.startIngestion(
                repositoryId, request);
        return ResponseEntity.status(HttpStatus.ACCEPTED).body(response);
    }

    @GetMapping("/{repositoryId}/ingestion-status")
    public IngestionStatusResponse ingestionStatus(@PathVariable String repositoryId) {
        return repositoryIngestionService.getIngestionStatus(repositoryId);
    }

    @GetMapping("/{repositoryId}/files")
    public RepositoryFilesResponse files(@PathVariable String repositoryId) {
        return repositoryIngestionService.getFiles(repositoryId);
    }

    @GetMapping("/{repositoryId}/parsed-files")
    public ParsedFilesResponse parsedFiles(@PathVariable String repositoryId) {
        return repositoryIngestionService.getParsedFiles(repositoryId);
    }
}
