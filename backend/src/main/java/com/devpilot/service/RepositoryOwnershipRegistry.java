package com.devpilot.service;

import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

import org.springframework.stereotype.Component;

/**
 * In-memory ownership records for repositories connected to DevPilot AI.
 *
 * The future repository-connection workflow is expected to populate this
 * registry (or replace it with a JPA-backed implementation). Repository
 * requests are denied by default when no ownership record exists.
 */
@Component
public class RepositoryOwnershipRegistry {

    private final ConcurrentMap<String, String> owners = new ConcurrentHashMap<>();

    public void registerRepository(String repositoryId, String ownerId) {
        owners.put(repositoryId, ownerId);
    }

    public Optional<String> findOwner(String repositoryId) {
        return Optional.ofNullable(owners.get(repositoryId));
    }

    public void removeRepository(String repositoryId) {
        owners.remove(repositoryId);
    }
}
