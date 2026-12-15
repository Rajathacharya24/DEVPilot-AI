package com.devpilot.service;

import org.springframework.stereotype.Service;

import com.devpilot.exception.RepositoryAccessDeniedException;

@Service
public class RepositoryOwnershipService {

    private final RepositoryOwnershipRegistry registry;
    private final CurrentUserProvider currentUserProvider;

    public RepositoryOwnershipService(
            RepositoryOwnershipRegistry registry,
            CurrentUserProvider currentUserProvider) {
        this.registry = registry;
        this.currentUserProvider = currentUserProvider;
    }

    public void validateOwnership(String repositoryId) {
        String userId = currentUserProvider.currentUserId()
                .orElseThrow(() -> new RepositoryAccessDeniedException(
                        "Authentication is required to access this repository"));

        String ownerId = registry.findOwner(repositoryId)
                .orElseThrow(() -> new RepositoryAccessDeniedException(
                        "You do not have access to this repository"));

        if (!ownerId.equals(userId)) {
            throw new RepositoryAccessDeniedException(
                    "You do not have access to this repository");
        }
    }
}
