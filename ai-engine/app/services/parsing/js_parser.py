"""Tree-sitter based JavaScript/TypeScript source parser."""

import re

from tree_sitter import Node

from app.schemas.repository import SymbolInfo
from app.services.parsing.common import (
    extract_modifiers,
    extract_parameter_container,
    extract_parameters,
    find_child,
    line_range,
    node_text,
    parse_tree,
)

_FUNCTION_NODE_TYPES = {"function_declaration", "generator_function_declaration"}
_CLASS_NODE_TYPES = {"class_declaration", "abstract_class_declaration"}
_DECLARATION_NODE_TYPES = {
    "function_declaration",
    "generator_function_declaration",
    "class_declaration",
    "abstract_class_declaration",
    "interface_declaration",
    "type_alias_declaration",
    "enum_declaration",
    "lexical_declaration",
    "variable_declaration",
}
_JS_PARAMETER_TYPES = (
    "formal_parameters",
    "required_parameter",
    "optional_parameter",
    "rest_pattern",
    "identifier",
)


def _js_name(node: Node | None, source: bytes) -> str | None:
    if node is None:
        return None
    if node.type in {
        "identifier",
        "type_identifier",
        "property_identifier",
        "private_property_identifier",
    }:
        return node_text(node, source)
    for child in node.named_children:
        if child.type in {
            "identifier",
            "type_identifier",
            "property_identifier",
            "private_property_identifier",
        }:
            return node_text(child, source)
    return None


def _js_parameters(function_node: Node, source: bytes) -> list[str]:
    container = extract_parameter_container(function_node)
    if container is None:
        return []
    parameters: list[str] = []
    for child in container.named_children:
        if child.type in _JS_PARAMETER_TYPES:
            value = " ".join(node_text(child, source).split())
            if value:
                parameters.append(value)
    return parameters


def _js_return_type(node: Node, source: bytes) -> str | None:
    annotation = find_child(node, "type_annotation")
    if annotation is None:
        return None
    value = node_text(annotation, source).strip()
    if value.startswith(":"):
        value = value[1:].strip()
    return value or None


def _js_function_symbol(
    node: Node,
    source: bytes,
    symbol_type: str = "function",
    parent: str | None = None,
    name_override: str | None = None,
    start_line_override: int | None = None,
) -> SymbolInfo:
    name = name_override or _js_name(node.child_by_field_name("name"), source)
    if name is None:
        name = _js_name(find_child(node, "identifier"), source) or "<anonymous>"
    start_line, end_line = line_range(node)
    if start_line_override is not None:
        start_line = min(start_line_override, start_line)

    return SymbolInfo(
        name=name,
        type=symbol_type,
        start_line=start_line,
        end_line=end_line,
        parent=parent,
        modifiers=extract_modifiers(node, source),
        return_type=_js_return_type(node, source),
        parameters=_js_parameters(node, source),
    )


def _parse_heritage(text: str) -> tuple[list[str], list[str]]:
    extends: list[str] = []
    implements: list[str] = []
    extends_match = re.search(r"\bextends\s+([^\s{]+)", text)
    if extends_match:
        extends.append(extends_match.group(1).split("<")[0])
    implements_match = re.search(r"\bimplements\s+([^{]+)", text)
    if implements_match:
        for item in implements_match.group(1).split(","):
            base = item.strip().split("<")[0]
            if base:
                implements.append(base)
    return extends, implements


def _js_class_symbol(
    node: Node,
    source: bytes,
    parent: str | None = None,
    modifier_override: list[str] | None = None,
) -> SymbolInfo:
    name = _js_name(node.child_by_field_name("name"), source)
    if name is None:
        name = _js_name(find_child(node, "type_identifier", "identifier"), source)
    name = name or "<anonymous>"

    start_line, end_line = line_range(node)
    modifiers = list(modifier_override or []) + extract_modifiers(node, source)
    symbol = SymbolInfo(
        name=name,
        type="class",
        start_line=start_line,
        end_line=end_line,
        parent=parent,
        modifiers=modifiers,
    )

    heritage = find_child(node, "class_heritage")
    if heritage is not None:
        extends, implements = _parse_heritage(node_text(heritage, source))
        symbol.extends.extend(extends)
        symbol.implements.extend(implements)

    body = node.child_by_field_name("body") or find_child(node, "class_body")
    if body is None:
        return symbol

    for child in body.named_children:
        if child.type == "method_definition":
            method_name = _js_name(child.child_by_field_name("name"), source)
            if method_name is None:
                method_name = _js_name(
                    find_child(
                        child,
                        "property_identifier",
                        "private_property_identifier",
                        "identifier",
                    ),
                    source,
                )
            method = _js_function_symbol(
                child,
                source,
                symbol_type="method",
                parent=name,
                name_override=method_name,
            )
            symbol.methods.append(method)
        elif child.type in _CLASS_NODE_TYPES:
            symbol.children.append(_js_class_symbol(child, source, parent=name))

    return symbol


def _js_variable_function_symbols(
    declaration: Node,
    source: bytes,
    exported: bool = False,
) -> list[SymbolInfo]:
    symbols: list[SymbolInfo] = []
    start_line, _ = line_range(declaration)

    for child in declaration.named_children:
        if child.type != "variable_declarator":
            continue
        value = child.child_by_field_name("value") or find_child(
            child, "arrow_function", "function_expression", "function"
        )
        if value is None or value.type not in {
            "arrow_function",
            "function_expression",
            "function",
        }:
            continue

        name_node = child.child_by_field_name("name") or find_child(
            child, "identifier"
        )
        name = _js_name(name_node, source)
        if not name:
            continue

        parameters_node = extract_parameter_container(value)
        parameters: list[str] = []
        if parameters_node is not None:
            for parameter in parameters_node.named_children:
                if parameter.type in _JS_PARAMETER_TYPES:
                    text = " ".join(node_text(parameter, source).split())
                    if text:
                        parameters.append(text)
        elif value.type == "arrow_function":
            single = value.child_by_field_name("parameter") or find_child(
                value, "identifier"
            )
            if single is not None:
                parameters.append(node_text(single, source))

        end_line = line_range(child)[1]
        modifiers = ["export"] if exported else []
        symbols.append(
            SymbolInfo(
                name=name,
                type="function",
                start_line=start_line,
                end_line=end_line,
                modifiers=modifiers,
                return_type=_js_return_type(value, source),
                parameters=parameters,
            )
        )
    return symbols


def _js_declaration_symbols(
    node: Node,
    source: bytes,
    exported: bool = False,
) -> list[SymbolInfo]:
    modifier_override = ["export"] if exported else []

    if node.type in _FUNCTION_NODE_TYPES:
        symbol = _js_function_symbol(node, source)
        symbol.modifiers = modifier_override + symbol.modifiers
        return [symbol]

    if node.type in _CLASS_NODE_TYPES:
        return [
            _js_class_symbol(node, source, modifier_override=modifier_override)
        ]

    if node.type == "interface_declaration":
        name = _js_name(node.child_by_field_name("name"), source) or "<anonymous>"
        start_line, end_line = line_range(node)
        symbol = SymbolInfo(
            name=name,
            type="interface",
            start_line=start_line,
            end_line=end_line,
            modifiers=modifier_override,
        )
        body = node.child_by_field_name("body") or find_child(node, "interface_body")
        if body is not None:
            for child in body.named_children:
                if child.type == "method_signature":
                    method_name = _js_name(child.child_by_field_name("name"), source)
                    if method_name:
                        parameters_node = extract_parameter_container(child)
                        parameters = [
                            " ".join(node_text(item, source).split())
                            for item in (
                                parameters_node.named_children
                                if parameters_node is not None
                                else []
                            )
                            if item.type in _JS_PARAMETER_TYPES
                        ]
                        start, end = line_range(child)
                        symbol.methods.append(
                            SymbolInfo(
                                name=method_name,
                                type="method",
                                start_line=start,
                                end_line=end,
                                parent=name,
                                return_type=_js_return_type(child, source),
                                parameters=parameters,
                            )
                        )
        return [symbol]

    if node.type == "type_alias_declaration":
        name = _js_name(node.child_by_field_name("name"), source) or "<anonymous>"
        start_line, end_line = line_range(node)
        return [
            SymbolInfo(
                name=name,
                type="type",
                start_line=start_line,
                end_line=end_line,
                modifiers=modifier_override,
            )
        ]

    if node.type == "enum_declaration":
        name = _js_name(node.child_by_field_name("name"), source) or "<anonymous>"
        start_line, end_line = line_range(node)
        return [
            SymbolInfo(
                name=name,
                type="enum",
                start_line=start_line,
                end_line=end_line,
                modifiers=modifier_override,
            )
        ]

    if node.type in {"lexical_declaration", "variable_declaration"}:
        return _js_variable_function_symbols(node, source, exported=exported)

    return []


def _export_names(node: Node, source: bytes) -> list[str]:
    names: list[str] = []
    clause = find_child(node, "export_clause")
    if clause is not None:
        for specifier in clause.named_children:
            if specifier.type != "export_specifier":
                continue
            alias = specifier.child_by_field_name("alias")
            name_node = specifier.child_by_field_name("name")
            target = alias or name_node
            if target is not None:
                names.append(node_text(target, source))
    if not names:
        identifier = find_child(node, "identifier")
        if identifier is not None:
            names.append(node_text(identifier, source))
    return names


def parse_javascript(
    source_text: str, extension: str
) -> tuple[list[str], list[str], list[SymbolInfo]]:
    source = source_text.encode("utf-8")
    language = "typescript" if extension.lower() in {".ts", ".tsx"} else "javascript"
    root = parse_tree(language, source_text, extension=extension)

    imports: list[str] = []
    exports: list[str] = []
    symbols: list[SymbolInfo] = []

    for child in root.named_children:
        if child.type == "import_statement":
            string_node = find_child(child, "string")
            if string_node is not None:
                raw = node_text(string_node, source).strip()
                if len(raw) >= 2 and raw[0] in {'"', "'"} and raw[-1] == raw[0]:
                    raw = raw[1:-1]
                if raw:
                    imports.append(raw)
        elif child.type == "export_statement":
            declaration = find_child(child, *_DECLARATION_NODE_TYPES)
            if declaration is not None:
                declaration_symbols = _js_declaration_symbols(
                    declaration, source, exported=True
                )
                symbols.extend(declaration_symbols)
                for symbol in declaration_symbols:
                    if symbol.name and symbol.name not in exports:
                        exports.append(symbol.name)
                if find_child(child, "default") is not None:
                    identifier = find_child(child, "identifier")
                    if identifier is not None:
                        default_name = node_text(identifier, source)
                        if default_name not in exports:
                            exports.append(default_name)
            else:
                for name in _export_names(child, source):
                    if name not in exports:
                        exports.append(name)
                string_node = find_child(child, "string")
                if string_node is not None:
                    raw = node_text(string_node, source).strip().strip("\"'")
                    if raw:
                        imports.append(raw)
        elif child.type in _DECLARATION_NODE_TYPES:
            symbols.extend(_js_declaration_symbols(child, source))

    return imports, exports, symbols
