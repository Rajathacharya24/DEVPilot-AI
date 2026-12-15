package com.devpilot.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import com.devpilot.dto.IngestAcceptedResponse;
import com.devpilot.dto.IngestionStatusResponse;
import com.devpilot.dto.RepositoryIngestRequest;
import com.devpilot.exception.InvalidIngestionRequestException;
import com.devpilot.exception.RepositoryAccessDeniedException;

class RepositoryIngestionServiceTest {

    private AiEngineRepositoryClient aiEngineClient;
    private RepositoryOwnershipService ownershipService;
    private RepositoryIngestionService service;

    @BeforeEach
    void setUp() {
        aiEngineClient = mock(AiEngineRepositoryClient.class);
        ownershipService = mock(RepositoryOwnershipService.class);
        service = new RepositoryIngestionService(aiEngineClient, ownershipService);
    }

    @Test
    void validatesOwnershipAndNormalizesRequestBeforeCallingAiEngine() {
        RepositoryIngestRequest request = new RepositoryIngestRequest(
                "https://github.com/acme/sample", null);
        given(aiEngineClient.ingest(eq("repo-1"), any()))
                .willReturn(new IngestAcceptedResponse("repo-1", "QUEUED", "Ingestion queued"));

        IngestAcceptedResponse response = service.startIngestion("repo-1", request);

        assertThat(response.status()).isEqualTo("QUEUED");
        then(ownershipService).should().validateOwnership("repo-1");
        ArgumentCaptor<RepositoryIngestRequest> captor = ArgumentCaptor.forClass(RepositoryIngestRequest.class);
        then(aiEngineClient).should().ingest(eq("repo-1"), captor.capture());
        assertThat(captor.getValue().repositoryUrl())
                .isEqualTo("https://github.com/acme/sample.git");
        assertThat(captor.getValue().branch()).isEqualTo("main");
    }

    @Test
    void rejectsInvalidRepositoryIdentifierBeforeOwnershipCheck() {
        assertThatThrownBy(() -> service.startIngestion(
                "../repo", new RepositoryIngestRequest("https://github.com/acme/sample", "main")))
                .isInstanceOf(InvalidIngestionRequestException.class);

        then(ownershipService).should(never()).validateOwnership(any());
        then(aiEngineClient).shouldHaveNoInteractions();
    }

    @Test
    void rejectsInvalidRepositoryUrlAndBranch() {
        assertThatThrownBy(() -> service.startIngestion(
                "repo-1", new RepositoryIngestRequest("http://127.0.0.1/acme/sample", "main")))
                .isInstanceOf(InvalidIngestionRequestException.class);

        assertThatThrownBy(() -> service.startIngestion(
                "repo-1", new RepositoryIngestRequest("https://github.com/acme/sample", "-c evil")))
                .isInstanceOf(InvalidIngestionRequestException.class);

        assertThatThrownBy(() -> service.startIngestion(
                "repo-1", new RepositoryIngestRequest("https://github.com/acme/sample", "feature..main")))
                .isInstanceOf(InvalidIngestionRequestException.class);

        then(aiEngineClient).shouldHaveNoInteractions();
    }

    @Test
    void blocksAiEngineCallWhenOwnershipCheckFails() {
        org.mockito.Mockito.doThrow(new RepositoryAccessDeniedException("no access"))
                .when(ownershipService).validateOwnership("repo-1");

        assertThatThrownBy(() -> service.startIngestion(
                "repo-1", new RepositoryIngestRequest("https://github.com/acme/sample", "main")))
                .isInstanceOf(RepositoryAccessDeniedException.class);

        then(aiEngineClient).shouldHaveNoInteractions();
    }

    @Test
    void validatesOwnershipForReadEndpoints() {
        given(aiEngineClient.getIngestionStatus("repo-1"))
                .willReturn(new IngestionStatusResponse(
                        "repo-1", "https://github.com/acme/sample.git", "main", null,
                        "COMPLETED", "COMPLETED", 100, "done", null,
                        null, null, null, null));

        IngestionStatusResponse response = service.getIngestionStatus("repo-1");

        assertThat(response.status()).isEqualTo("COMPLETED");
        then(ownershipService).should().validateOwnership("repo-1");
    }
}
