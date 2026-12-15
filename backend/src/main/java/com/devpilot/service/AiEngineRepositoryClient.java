package com.devpilot.service;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

import com.devpilot.config.AiEngineProperties;
import com.devpilot.dto.AiEngineErrorResponse;
import com.devpilot.dto.IngestAcceptedResponse;
import com.devpilot.dto.IngestionStatusResponse;
import com.devpilot.dto.ParsedFilesResponse;
import com.devpilot.dto.RepositoryFilesResponse;
import com.devpilot.dto.RepositoryIngestRequest;
import com.devpilot.exception.AiEngineException;
import com.fasterxml.jackson.databind.ObjectMapper;

@Service
public class AiEngineRepositoryClient {

    private static final Logger log = LoggerFactory.getLogger(AiEngineRepositoryClient.class);
    private static final String INTERNAL_API_KEY_HEADER = "X-Internal-Api-Key";

    private final RestClient aiEngineRestClient;
    private final AiEngineProperties properties;
    private final ObjectMapper objectMapper;

    public AiEngineRepositoryClient(
            RestClient aiEngineRestClient,
            AiEngineProperties properties,
            ObjectMapper objectMapper) {
        this.aiEngineRestClient = aiEngineRestClient;
        this.properties = properties;
        this.objectMapper = objectMapper;
    }

    public IngestAcceptedResponse ingest(String repositoryId, RepositoryIngestRequest request) {
        return execute(() -> aiEngineRestClient.post()
                .uri("/api/v1/repositories/{repositoryId}/ingest", repositoryId)
                .header(INTERNAL_API_KEY_HEADER, internalApiKey())
                .contentType(MediaType.APPLICATION_JSON)
                .body(request)
                .retrieve()
                .body(IngestAcceptedResponse.class));
    }

    public IngestionStatusResponse getIngestionStatus(String repositoryId) {
        return execute(() -> aiEngineRestClient.get()
                .uri("/api/v1/repositories/{repositoryId}/ingestion-status", repositoryId)
                .header(INTERNAL_API_KEY_HEADER, internalApiKey())
                .retrieve()
                .body(IngestionStatusResponse.class));
    }

    public RepositoryFilesResponse getFiles(String repositoryId) {
        return execute(() -> aiEngineRestClient.get()
                .uri("/api/v1/repositories/{repositoryId}/files", repositoryId)
                .header(INTERNAL_API_KEY_HEADER, internalApiKey())
                .retrieve()
                .body(RepositoryFilesResponse.class));
    }

    public ParsedFilesResponse getParsedFiles(String repositoryId) {
        return execute(() -> aiEngineRestClient.get()
                .uri("/api/v1/repositories/{repositoryId}/parsed-files", repositoryId)
                .header(INTERNAL_API_KEY_HEADER, internalApiKey())
                .retrieve()
                .body(ParsedFilesResponse.class));
    }

    private String internalApiKey() {
        String key = properties.internalApiKey();
        return key == null ? "" : key;
    }

    private <T> T execute(RestClientCall<T> call) {
        try {
            T response = call.execute();
            if (response == null) {
                throw new AiEngineException(
                        HttpStatus.BAD_GATEWAY,
                        "AI_ENGINE_EMPTY_RESPONSE",
                        "AI engine returned an empty response");
            }
            return response;
        } catch (RestClientResponseException exception) {
            throw mapRemoteError(exception);
        } catch (ResourceAccessException exception) {
            log.warn("AI engine repository call failed: unreachable or timed out");
            throw new AiEngineException(
                    HttpStatus.SERVICE_UNAVAILABLE,
                    "AI_ENGINE_UNAVAILABLE",
                    "AI engine is unreachable");
        } catch (RestClientException exception) {
            log.warn("AI engine repository call failed: {}", exception.getClass().getSimpleName());
            throw new AiEngineException(
                    HttpStatus.BAD_GATEWAY,
                    "AI_ENGINE_ERROR",
                    "AI engine request failed");
        }
    }

    private AiEngineException mapRemoteError(RestClientResponseException exception) {
        int statusCode = exception.getStatusCode().value();
        String code = "AI_ENGINE_ERROR";
        String message = "AI engine returned HTTP " + statusCode;

        try {
            AiEngineErrorResponse error = objectMapper.readValue(
                    exception.getResponseBodyAsString(), AiEngineErrorResponse.class);
            if (error != null) {
                if (error.error() != null && !error.error().isBlank()) {
                    code = error.error();
                }
                if (error.message() != null && !error.message().isBlank()) {
                    message = error.message();
                }
            }
        } catch (Exception ignored) {
            // Fall back to a safe generic message when the body is not parseable.
        }

        if (statusCode == 400 || statusCode == 404 || statusCode == 409
                || statusCode == 413 || statusCode == 422) {
            return new AiEngineException(HttpStatus.valueOf(statusCode), code, message);
        }
        if (statusCode == 401 || statusCode == 403) {
            return new AiEngineException(
                    HttpStatus.BAD_GATEWAY,
                    "AI_ENGINE_AUTH_ERROR",
                    "AI engine rejected internal authentication");
        }
        return new AiEngineException(
                HttpStatus.BAD_GATEWAY,
                "AI_ENGINE_ERROR",
                "AI engine returned HTTP " + statusCode);
    }

    @FunctionalInterface
    private interface RestClientCall<T> {
        T execute();
    }
}
