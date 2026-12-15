package com.devpilot.service;

import java.security.Principal;
import java.util.Optional;

import org.springframework.stereotype.Component;
import org.springframework.web.context.request.RequestAttributes;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;

import jakarta.servlet.http.HttpServletRequest;

/**
 * Resolves the authenticated user id from the current request.
 *
 * Existing or future authentication filters can either set the
 * {@value #AUTHENTICATED_USER_ID_ATTRIBUTE} request attribute or install a
 * standard {@link Principal}. When neither is present the request is treated
 * as unauthenticated (fail closed).
 */
@Component
public class CurrentUserProvider {

    public static final String AUTHENTICATED_USER_ID_ATTRIBUTE = "devpilot.userId";

    public Optional<String> currentUserId() {
        RequestAttributes attributes = RequestContextHolder.getRequestAttributes();
        if (!(attributes instanceof ServletRequestAttributes servletAttributes)) {
            return Optional.empty();
        }
        HttpServletRequest request = servletAttributes.getRequest();
        Object attribute = request.getAttribute(AUTHENTICATED_USER_ID_ATTRIBUTE);
        if (attribute instanceof String userId && !userId.isBlank()) {
            return Optional.of(userId);
        }
        Principal principal = request.getUserPrincipal();
        if (principal != null && principal.getName() != null && !principal.getName().isBlank()) {
            return Optional.of(principal.getName());
        }
        return Optional.empty();
    }
}
