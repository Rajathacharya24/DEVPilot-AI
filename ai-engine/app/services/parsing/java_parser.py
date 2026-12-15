"""Tree-sitter based Java source parser."""

from tree_sitter import Node

from app.schemas.repository import SymbolInfo
from app.services.parsing.common import (
    extract_modifiers,
    extract_parameter_container,
    extract_parameters,
    find_child,
    find_descendants,
    line_range,
    node_text,
    parse_tree,
)

_JAVA_TYPE_NODE_TYPES = {
    "class_declaration": "class",
    "interface_declaration": "interface",
    "enum_declaration": "enum",
    "record_declaration": "record",
    "annotation_type_declaration": "annotation",
}

_JAVA_BODY_TYPES = (
    "class_body",
    "interface_body",
    "enum_body",
    "record_body",
    "annotation_type_body",
)


def _identifier_text(node: Node | None, source: bytes) -> str | None:
    if node is None:
        return None
    if node.type in {"identifier", "type_identifier"}:
        return node_text(node, source)
    identifier = find_child(node, "identifier", "type_identifier")
    return node_text(identifier, source) if identifier is not None else None


def _type_names(node: Node | None, source: bytes) -> list[str]:
    if node is None:
        return []
    names: list[str] = []
    for descendant in find_descendants(node, "type_identifier"):
        name = node_text(descendant, source)
        if name and name not in names:
            names.append(name)
    if not names:
        direct = find_child(node, "type_identifier")
        if direct is not None:
            names.append(node_text(direct, source))
    return names


def _java_method(
    node: Node, source: bytes, parent: str
) -> SymbolInfo:
    name = _identifier_text(node.child_by_field_name("name"), source)
    if name is None:
        name = _identifier_text(find_child(node, "identifier"), source) or "<anonymous>"

    return_type_node = node.child_by_field_name("type") or find_child(node, "type")
    return_type = (
        node_text(return_type_node, source).strip()
        if return_type_node is not None
        else None
    )

    parameters_node = extract_parameter_container(node)
    parameters = extract_parameters(
        parameters_node,
        source,
        (
            "formal_parameter",
            "spread_parameter",
            "receiver_parameter",
        ),
    )

    start_line, end_line = line_range(node)
    return SymbolInfo(
        name=name,
        type="method",
        start_line=start_line,
        end_line=end_line,
        parent=parent,
        modifiers=extract_modifiers(node, source),
        return_type=return_type,
        parameters=parameters,
    )


def _java_constructor(node: Node, source: bytes, parent: str) -> SymbolInfo:
    name = _identifier_text(node.child_by_field_name("name"), source)
    if name is None:
        name = _identifier_text(find_child(node, "identifier"), source) or parent

    parameters_node = extract_parameter_container(node)
    parameters = extract_parameters(
        parameters_node,
        source,
        ("formal_parameter", "spread_parameter", "receiver_parameter"),
    )
    start_line, end_line = line_range(node)
    return SymbolInfo(
        name=name,
        type="constructor",
        start_line=start_line,
        end_line=end_line,
        parent=parent,
        modifiers=extract_modifiers(node, source),
        parameters=parameters,
    )


def _java_fields(
    node: Node, source: bytes, parent: str
) -> list[SymbolInfo]:
    type_node = node.child_by_field_name("type") or find_child(node, "type")
    return_type = (
        node_text(type_node, source).strip() if type_node is not None else None
    )
    modifiers = extract_modifiers(node, source)

    declarators = [
        child
        for child in node.named_children
        if child.type == "variable_declarator"
    ]
    field_declarator = node.child_by_field_name("declarator")
    if (
        field_declarator is not None
        and field_declarator.type == "variable_declarator"
        and field_declarator not in declarators
    ):
        declarators.append(field_declarator)

    fields: list[SymbolInfo] = []
    for declarator in declarators:
        name_node = declarator.child_by_field_name("name") or find_child(
            declarator, "identifier"
        )
        name = _identifier_text(name_node, source)
        if not name:
            continue
        start_line, end_line = line_range(declarator)
        fields.append(
            SymbolInfo(
                name=name,
                type="field",
                start_line=start_line,
                end_line=end_line,
                parent=parent,
                modifiers=list(modifiers),
                return_type=return_type,
            )
        )
    return fields


def _java_type_symbol(
    node: Node, source: bytes, parent: str | None
) -> SymbolInfo:
    symbol_type = _JAVA_TYPE_NODE_TYPES[node.type]
    name = _identifier_text(node.child_by_field_name("name"), source)
    if name is None:
        name = _identifier_text(find_child(node, "identifier", "type_identifier"), source)
    name = name or "<anonymous>"

    start_line, end_line = line_range(node)
    symbol = SymbolInfo(
        name=name,
        type=symbol_type,
        start_line=start_line,
        end_line=end_line,
        parent=parent,
        modifiers=extract_modifiers(node, source),
    )

    superclass_node = find_child(node, "superclass")
    if superclass_node is not None:
        symbol.extends.extend(_type_names(superclass_node, source))

    extends_interfaces = find_child(node, "extends_interfaces")
    if extends_interfaces is not None:
        for name_value in _type_names(extends_interfaces, source):
            if name_value not in symbol.extends:
                symbol.extends.append(name_value)

    super_interfaces = find_child(node, "super_interfaces")
    if super_interfaces is not None:
        for name_value in _type_names(super_interfaces, source):
            if name_value not in symbol.implements:
                symbol.implements.append(name_value)

    body = node.child_by_field_name("body") or find_child(node, *_JAVA_BODY_TYPES)
    if body is None:
        return symbol

    for child in body.named_children:
        if child.type in _JAVA_TYPE_NODE_TYPES:
            symbol.children.append(_java_type_symbol(child, source, parent=name))
        elif child.type == "method_declaration":
            symbol.methods.append(_java_method(child, source, parent=name))
        elif child.type == "constructor_declaration":
            symbol.constructors.append(_java_constructor(child, source, parent=name))
        elif child.type in {"field_declaration", "constant_declaration"}:
            symbol.fields.extend(_java_fields(child, source, parent=name))

    return symbol


def parse_java(source_text: str) -> tuple[str | None, list[str], list[SymbolInfo]]:
    source = source_text.encode("utf-8")
    root = parse_tree("java", source_text)

    package_name: str | None = None
    imports: list[str] = []
    symbols: list[SymbolInfo] = []

    for child in root.named_children:
        if child.type == "package_declaration":
            for descendant in find_descendants(child, "scoped_identifier", "identifier"):
                package_name = node_text(descendant, source)
                break
        elif child.type == "import_declaration":
            raw = node_text(child, source).strip()
            body = raw
            if body.startswith("import"):
                body = body[len("import") :].strip()
            body = body.rstrip(";").strip()
            if body:
                imports.append(" ".join(body.split()))
        elif child.type in _JAVA_TYPE_NODE_TYPES:
            symbols.append(_java_type_symbol(child, source, parent=None))

    return package_name, imports, symbols
