package com.devpilot.service;

import static org.assertj.core.api.Assertions.assertThatCode;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;

import com.devpilot.exception.RepositoryAccessDeniedException;

class RepositoryOwnershipServiceTest {

    private RepositoryOwnershipRegistry registry;
    private RepositoryOwnershipService service;

    @BeforeEach
    void setUp() {
        registry = new RepositoryOwnershipRegistry();
        service = new RepositoryOwnershipService(registry, new CurrentUserProvider());
    }

    @AfterEach
    void tearDown() {
        RequestContextHolder.resetRequestAttributes();
    }

    private void authenticate(String userId) {
        MockHttpServletRequest request = new MockHttpServletRequest();
        request.setAttribute(CurrentUserProvider.AUTHENTICATED_USER_ID_ATTRIBUTE, userId);
        RequestContextHolder.setRequestAttributes(new ServletRequestAttributes(request));
    }

    @Test
    void rejectsRequestsWithoutAuthenticatedUser() {
        registry.registerRepository("repo-1", "user-1");

        assertThatThrownBy(() -> service.validateOwnership("repo-1"))
                .isInstanceOf(RepositoryAccessDeniedException.class)
                .hasMessageContaining("Authentication is required");
    }

    @Test
    void rejectsRepositoriesThatAreNotRegistered() {
        authenticate("user-1");

        assertThatThrownBy(() -> service.validateOwnership("repo-unknown"))
                .isInstanceOf(RepositoryAccessDeniedException.class)
                .hasMessageContaining("do not have access");
    }

    @Test
    void rejectsRepositoriesOwnedByAnotherUser() {
        registry.registerRepository("repo-1", "user-1");
        authenticate("user-2");

        assertThatThrownBy(() -> service.validateOwnership("repo-1"))
                .isInstanceOf(RepositoryAccessDeniedException.class)
                .hasMessageContaining("do not have access");
    }

    @Test
    void allowsRepositoryOwnedByCurrentUser() {
        registry.registerRepository("repo-1", "user-1");
        authenticate("user-1");

        assertThatCode(() -> service.validateOwnership("repo-1"))
                .doesNotThrowAnyException();
    }

    @Test
    void supportsPrincipalFallback() {
        registry.registerRepository("repo-1", "principal-user");
        MockHttpServletRequest request = new MockHttpServletRequest();
        request.setUserPrincipal(() -> "principal-user");
        RequestContextHolder.setRequestAttributes(new ServletRequestAttributes(request));

        assertThatCode(() -> service.validateOwnership("repo-1"))
                .doesNotThrowAnyException();
    }
}
