package com.devpilot.exception;

public class InvalidIngestionRequestException extends RuntimeException {

    public InvalidIngestionRequestException(String message) {
        super(message);
    }
}
