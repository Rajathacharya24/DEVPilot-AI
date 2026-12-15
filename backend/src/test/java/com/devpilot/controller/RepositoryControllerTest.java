package com.devpilot.controller;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.time.Instant;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import com.devpilot.dto.CodeSymbolDto;
import com.devpilot.dto.DiscoveredFileDto;
import com.devpilot.dto.IngestAcceptedResponse;
import com.devpilot.dto.IngestionStatsDto;
import com.devpilot.dto.IngestionStatusResponse;
import com.devpilot.dto.ParsedFileDto;
import com.devpilot.dto.ParsedFilesResponse;
import com.devpilot.dto.RepositoryFilesResponse;
import com.devpilot.exception.AiEngineException;
import com.devpilot.exception.RepositoryAccessDeniedException;
import com.devpilot.service.RepositoryIngestionService;

@WebMvcTest(RepositoryController.class)
class RepositoryControllerTest {

    @Autowired
    private MockMvc mockMvc;

    @MockitoBean
    private RepositoryIngestionService repositoryIngestionService;

    @Test
    void startsIngestionAndReturnsAccepted() throws Exception {
        given(repositoryIngestionService.startIngestion(eq("repo-1"), any()))
                .willReturn(new IngestAcceptedResponse("repo-1", "QUEUED", "Ingestion queued"));

        mockMvc.perform(post("/api/v1/repositories/repo-1/ingest")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "repositoryUrl": "https://github.com/acme/sample",
                                  "branch": "main"
                                }
                                """))
                .andExpect(status().isAccepted())
                .andExpect(jsonPath("$.repositoryId").value("repo-1"))
                .andExpect(jsonPath("$.status").value("QUEUED"))
                .andExpect(jsonPath("$.message").value("Ingestion queued"));
    }

    @Test
    void rejectsMissingRepositoryUrl() throws Exception {
        mockMvc.perform(post("/api/v1/repositories/repo-1/ingest")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"branch\":\"main\"}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("repositoryUrl: repositoryUrl is required"));
    }

    @Test
    void returnsIngestionStatus() throws Exception {
        given(repositoryIngestionService.getIngestionStatus("repo-1"))
                .willReturn(new IngestionStatusResponse(
                        "repo-1",
                        "https://github.com/acme/sample.git",
                        "main",
                        "a".repeat(40),
                        "COMPLETED",
                        "COMPLETED",
                        100,
                        "Repository ingestion completed",
                        null,
                        Instant.parse("2026-12-15T10:00:00Z"),
                        Instant.parse("2026-12-15T10:00:01Z"),
                        Instant.parse("2026-12-15T10:00:05Z"),
                        new IngestionStatsDto(7, 5, 2, 0, 4, 1024)));

        mockMvc.perform(get("/api/v1/repositories/repo-1/ingestion-status"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("COMPLETED"))
                .andExpect(jsonPath("$.progressPercent").value(100))
                .andExpect(jsonPath("$.stats.filesParsed").value(5));
    }

    @Test
    void returnsDiscoveredFiles() throws Exception {
        given(repositoryIngestionService.getFiles("repo-1"))
                .willReturn(new RepositoryFilesResponse("repo-1", List.of(
                        new DiscoveredFileDto(
                                "src/App.java", ".java", "java", 120L, "hash", "PARSED"))));

        mockMvc.perform(get("/api/v1/repositories/repo-1/files"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.repositoryId").value("repo-1"))
                .andExpect(jsonPath("$.files[0].filePath").value("src/App.java"))
                .andExpect(jsonPath("$.files[0].language").value("java"));
    }

    @Test
    void returnsParsedFiles() throws Exception {
        CodeSymbolDto symbol = new CodeSymbolDto(
                "App", "class", 3, 10, null, List.of("Base"), List.of("Service"),
                List.of("public"), null, List.of(), List.of(), List.of(), List.of(), List.of());
        given(repositoryIngestionService.getParsedFiles("repo-1"))
                .willReturn(new ParsedFilesResponse("repo-1", List.of(
                        new ParsedFileDto(
                                "src/App.java", "java", "com.example", null,
                                List.of("java.util.List"), List.of(), List.of(symbol),
                                "PARSED", "hash", 120L, 10, null, null))));

        mockMvc.perform(get("/api/v1/repositories/repo-1/parsed-files"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.files[0].package").value("com.example"))
                .andExpect(jsonPath("$.files[0].symbols[0].extends[0]").value("Base"))
                .andExpect(jsonPath("$.files[0].symbols[0].startLine").value(3));
    }

    @Test
    void mapsOwnershipFailureToForbidden() throws Exception {
        given(repositoryIngestionService.getFiles("repo-1"))
                .willThrow(new RepositoryAccessDeniedException(
                        "You do not have access to this repository"));

        mockMvc.perform(get("/api/v1/repositories/repo-1/files"))
                .andExpect(status().isForbidden())
                .andExpect(jsonPath("$.error").value("ACCESS_DENIED"))
                .andExpect(jsonPath("$.message").value("You do not have access to this repository"));
    }

    @Test
    void mapsAiEngineRemoteErrors() throws Exception {
        given(repositoryIngestionService.getIngestionStatus("repo-1"))
                .willThrow(new AiEngineException(
                        HttpStatus.NOT_FOUND,
                        "IngestionNotFoundError",
                        "No ingestion found for this repository"));

        mockMvc.perform(get("/api/v1/repositories/repo-1/ingestion-status"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.error").value("IngestionNotFoundError"))
                .andExpect(jsonPath("$.message").value("No ingestion found for this repository"));
    }
}
