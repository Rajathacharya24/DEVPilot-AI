package com.devpilot.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.content;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withStatus;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import java.io.IOException;
import java.time.Duration;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import com.devpilot.config.AiEngineProperties;
import com.devpilot.dto.IngestAcceptedResponse;
import com.devpilot.dto.IngestionStatusResponse;
import com.devpilot.dto.ParsedFilesResponse;
import com.devpilot.dto.RepositoryFilesResponse;
import com.devpilot.dto.RepositoryIngestRequest;
import com.devpilot.exception.AiEngineException;
import com.fasterxml.jackson.databind.ObjectMapper;

class AiEngineRepositoryClientTest {

    private MockRestServiceServer server;
    private AiEngineRepositoryClient client;

    @BeforeEach
    void setUp() {
        RestClient.Builder builder = RestClient.builder().baseUrl("http://localhost:8000");
        server = MockRestServiceServer.bindTo(builder).build();
        AiEngineProperties properties = new AiEngineProperties(
                "http://localhost:8000",
                Duration.ofSeconds(2),
                Duration.ofSeconds(15),
                "test-internal-key");
        client = new AiEngineRepositoryClient(builder.build(), properties, new ObjectMapper());
    }

    @Test
    void startsIngestionWithInternalApiKeyAndRepositoryPayload() {
        server.expect(requestTo("http://localhost:8000/api/v1/repositories/repo-1/ingest"))
                .andExpect(method(HttpMethod.POST))
                .andExpect(header("X-Internal-Api-Key", "test-internal-key"))
                .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
                .andExpect(content().json(
                        "{\"repositoryUrl\":\"https://github.com/acme/sample.git\",\"branch\":\"main\"}", true))
                .andRespond(withSuccess(
                        "{\"repositoryId\":\"repo-1\",\"status\":\"QUEUED\",\"message\":\"Ingestion queued\"}",
                        MediaType.APPLICATION_JSON));

        IngestAcceptedResponse response = client.ingest(
                "repo-1",
                new RepositoryIngestRequest("https://github.com/acme/sample.git", "main"));

        assertThat(response.repositoryId()).isEqualTo("repo-1");
        assertThat(response.status()).isEqualTo("QUEUED");
        assertThat(response.message()).isEqualTo("Ingestion queued");
        server.verify();
    }

    @Test
    void readsIngestionStatusWithStatsAndTimestamps() {
        server.expect(requestTo("http://localhost:8000/api/v1/repositories/repo-1/ingestion-status"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header("X-Internal-Api-Key", "test-internal-key"))
                .andRespond(withSuccess("""
                        {
                          "repositoryId": "repo-1",
                          "repositoryUrl": "https://github.com/acme/sample.git",
                          "branch": "main",
                          "commitSha": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                          "status": "COMPLETED",
                          "stage": "COMPLETED",
                          "progressPercent": 100,
                          "message": "Repository ingestion completed",
                          "error": null,
                          "createdAt": "2026-12-15T10:00:00Z",
                          "startedAt": "2026-12-15T10:00:01Z",
                          "completedAt": "2026-12-15T10:00:05Z",
                          "stats": {
                            "filesDiscovered": 7,
                            "filesParsed": 5,
                            "filesUnsupported": 2,
                            "filesFailed": 0,
                            "filesSkipped": 4,
                            "totalBytes": 1024
                          }
                        }
                        """, MediaType.APPLICATION_JSON));

        IngestionStatusResponse response = client.getIngestionStatus("repo-1");

        assertThat(response.status()).isEqualTo("COMPLETED");
        assertThat(response.progressPercent()).isEqualTo(100);
        assertThat(response.commitSha()).hasSize(40);
        assertThat(response.completedAt()).isNotNull();
        assertThat(response.stats().filesDiscovered()).isEqualTo(7);
        assertThat(response.stats().filesParsed()).isEqualTo(5);
        server.verify();
    }

    @Test
    void readsDiscoveredFiles() {
        server.expect(requestTo("http://localhost:8000/api/v1/repositories/repo-1/files"))
                .andRespond(withSuccess("""
                        {
                          "repositoryId": "repo-1",
                          "files": [
                            {
                              "filePath": "src/App.java",
                              "extension": ".java",
                              "language": "java",
                              "sizeBytes": 120,
                              "contentHash": "hash",
                              "processingStatus": "PARSED"
                            }
                          ]
                        }
                        """, MediaType.APPLICATION_JSON));

        RepositoryFilesResponse response = client.getFiles("repo-1");

        assertThat(response.files()).hasSize(1);
        assertThat(response.files().get(0).filePath()).isEqualTo("src/App.java");
        assertThat(response.files().get(0).language()).isEqualTo("java");
        server.verify();
    }

    @Test
    void readsParsedFilesAndMapsJavaReservedFieldNames() {
        server.expect(requestTo("http://localhost:8000/api/v1/repositories/repo-1/parsed-files"))
                .andRespond(withSuccess("""
                        {
                          "repositoryId": "repo-1",
                          "files": [
                            {
                              "filePath": "src/App.java",
                              "language": "java",
                              "package": "com.example",
                              "imports": ["java.util.List"],
                              "exports": [],
                              "symbols": [
                                {
                                  "name": "App",
                                  "type": "class",
                                  "startLine": 3,
                                  "endLine": 10,
                                  "parent": null,
                                  "extends": ["Base"],
                                  "implements": ["Service"],
                                  "modifiers": ["public"],
                                  "parameters": [],
                                  "methods": [],
                                  "constructors": [],
                                  "fields": [],
                                  "children": []
                                }
                              ],
                              "processingStatus": "PARSED",
                              "contentHash": "hash",
                              "sizeBytes": 120,
                              "lineCount": 10
                            }
                          ]
                        }
                        """, MediaType.APPLICATION_JSON));

        ParsedFilesResponse response = client.getParsedFiles("repo-1");

        assertThat(response.files()).hasSize(1);
        assertThat(response.files().get(0).packageName()).isEqualTo("com.example");
        assertThat(response.files().get(0).symbols().get(0).extendsTypes())
                .containsExactly("Base");
        assertThat(response.files().get(0).symbols().get(0).implementsTypes())
                .containsExactly("Service");
        server.verify();
    }

    @Test
    void mapsRemoteClientErrorsWithTheirStatusAndMessage() {
        server.expect(requestTo("http://localhost:8000/api/v1/repositories/repo-1/ingestion-status"))
                .andRespond(withStatus(HttpStatus.NOT_FOUND)
                        .contentType(MediaType.APPLICATION_JSON)
                        .body("""
                                {
                                  "error": "IngestionNotFoundError",
                                  "message": "No ingestion found for this repository",
                                  "path": "/api/v1/repositories/repo-1/ingestion-status"
                                }
                                """));

        assertThatThrownBy(() -> client.getIngestionStatus("repo-1"))
                .isInstanceOfSatisfying(AiEngineException.class, exception -> {
                    assertThat(exception.status()).isEqualTo(HttpStatus.NOT_FOUND);
                    assertThat(exception.code()).isEqualTo("IngestionNotFoundError");
                    assertThat(exception.getMessage()).isEqualTo("No ingestion found for this repository");
                });
        server.verify();
    }

    @Test
    void mapsRemoteAuthenticationFailureToBadGateway() {
        server.expect(requestTo("http://localhost:8000/api/v1/repositories/repo-1/files"))
                .andRespond(withStatus(HttpStatus.UNAUTHORIZED)
                        .contentType(MediaType.APPLICATION_JSON)
                        .body("{\"error\":\"UnauthorizedError\",\"message\":\"bad key\"}"));

        assertThatThrownBy(() -> client.getFiles("repo-1"))
                .isInstanceOfSatisfying(AiEngineException.class, exception -> {
                    assertThat(exception.status()).isEqualTo(HttpStatus.BAD_GATEWAY);
                    assertThat(exception.code()).isEqualTo("AI_ENGINE_AUTH_ERROR");
                });
    }

    @Test
    void mapsConnectionFailuresToServiceUnavailable() {
        server.expect(requestTo("http://localhost:8000/api/v1/repositories/repo-1/files"))
                .andRespond(request -> {
                    throw new IOException("connection refused");
                });

        assertThatThrownBy(() -> client.getFiles("repo-1"))
                .isInstanceOfSatisfying(AiEngineException.class, exception -> {
                    assertThat(exception.status()).isEqualTo(HttpStatus.SERVICE_UNAVAILABLE);
                    assertThat(exception.code()).isEqualTo("AI_ENGINE_UNAVAILABLE");
                });
    }
}
