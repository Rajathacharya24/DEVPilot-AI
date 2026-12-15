package com.devpilot.exception;

public class RepositoryAccessDeniedException extends RuntimeException {

    public RepositoryAccessDeniedException(String message) {
        super(message);
    }
}
