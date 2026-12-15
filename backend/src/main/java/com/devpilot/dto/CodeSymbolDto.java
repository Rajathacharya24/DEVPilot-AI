package com.devpilot.dto;

import java.util.List;

import com.fasterxml.jackson.annotation.JsonProperty;

public record CodeSymbolDto(
        String name,
        String type,
        Integer startLine,
        Integer endLine,
        String parent,
        @JsonProperty("extends") List<String> extendsTypes,
        @JsonProperty("implements") List<String> implementsTypes,
        List<String> modifiers,
        String returnType,
        List<String> parameters,
        List<CodeSymbolDto> methods,
        List<CodeSymbolDto> constructors,
        List<CodeSymbolDto> fields,
        List<CodeSymbolDto> children) {
}
