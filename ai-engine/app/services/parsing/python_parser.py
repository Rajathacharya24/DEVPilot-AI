"""Tree-sitter based Python source parser."""

from pathlib import PurePosixPath

from tree_sitter import Node

from app.schemas.repository import SymbolInfo
from app.services.parsing.common import (
    extract_parameters,
    find_child,
    line_range,
    node_text,
    parse_tree,
)


def derive_python_module_name(file_path: str) -> str:
    path = PurePosixPath(file_path)
    parts = list(path.parts)
    if parts and parts[0] in {"/", "."}:
        parts = parts[1:]
    if not parts:
        return ""
    filename = parts[-1]
    stem = filename[:-3] if filename.endswith(".py") else PurePosixPath(filename).stem
    module_parts = parts[:-1]
    if stem != "__init__":
        module_parts = [*module_parts, stem]
    return ".".join(module_parts)


def _python_parameters(node: Node, source: bytes) -> list[str]:
    container = node.child_by_field_name("parameters")
    if container is None:
        container = find_child(node, "parameters")
    if container is None:
        return []

    parameters: list[str] = []
    for child in container.named_children:
        if child.type in {
            "identifier",
            "default_parameter",
            "typed_parameter",
            "typed_default_parameter",
            "list_splat_pattern",
            "dictionary_splat_pattern",
        }:
            value = " ".join(node_text(child, source).split())
            if value:
                parameters.append(value)
    return parameters


def _python_base_classes(node: Node, source: bytes) -> list[str]:
    superclasses = node.child_by_field_name("superclasses")
    if superclasses is None:
        superclasses = find_child(node, "argument_list")
    if superclasses is None:
        return []
    bases: list[str] = []
    for child in superclasses.named_children:
        if child.type in {"identifier", "attribute", "keyword_argument"}:
            value = " ".join(node_text(child, source).split())
            if value and "=" not in value:
                bases.append(value)
    return bases


def _python_function_symbol(
    node: Node,
    source: bytes,
    parent: str | None,
    start_line_override: int | None = None,
    symbol_type: str = "function",
) -> SymbolInfo:
    name_node = node.child_by_field_name("name") or find_child(node, "identifier")
    name = node_text(name_node, source) if name_node is not None else "<anonymous>"
    start_line, end_line = line_range(node)
    if start_line_override is not None:
        start_line = min(start_line_override, start_line)

    return_type_node = node.child_by_field_name("return_type")
    return_type = (
        " ".join(node_text(return_type_node, source).split())
        if return_type_node is not None
        else None
    )

    return SymbolInfo(
        name=name,
        type=symbol_type,
        start_line=start_line,
        end_line=end_line,
        parent=parent,
        return_type=return_type,
        parameters=_python_parameters(node, source),
    )


def _python_class_symbol(
    node: Node,
    source: bytes,
    parent: str | None,
    start_line_override: int | None = None,
) -> SymbolInfo:
    name_node = node.child_by_field_name("name") or find_child(node, "identifier")
    name = node_text(name_node, source) if name_node is not None else "<anonymous>"
    start_line, end_line = line_range(node)
    if start_line_override is not None:
        start_line = min(start_line_override, start_line)

    symbol = SymbolInfo(
        name=name,
        type="class",
        start_line=start_line,
        end_line=end_line,
        parent=parent,
        extends=_python_base_classes(node, source),
    )

    body = node.child_by_field_name("body") or find_child(node, "block")
    if body is None:
        return symbol

    for child in body.named_children:
        if child.type == "function_definition":
            symbol.methods.append(
                _python_function_symbol(
                    child, source, parent=name, symbol_type="method"
                )
            )
        elif child.type == "decorated_definition":
            definition = find_child(child, "function_definition", "class_definition")
            if definition is None:
                continue
            decorator_start = line_range(child)[0]
            if definition.type == "function_definition":
                symbol.methods.append(
                    _python_function_symbol(
                        definition,
                        source,
                        parent=name,
                        start_line_override=decorator_start,
                        symbol_type="method",
                    )
                )
            elif definition.type == "class_definition":
                symbol.children.append(
                    _python_class_symbol(
                        definition,
                        source,
                        parent=name,
                        start_line_override=decorator_start,
                    )
                )
        elif child.type == "class_definition":
            symbol.children.append(_python_class_symbol(child, source, parent=name))

    return symbol


def parse_python(
    source_text: str, file_path: str
) -> tuple[str | None, list[str], list[SymbolInfo]]:
    source = source_text.encode("utf-8")
    root = parse_tree("python", source_text)

    imports: list[str] = []
    symbols: list[SymbolInfo] = []

    for child in root.named_children:
        if child.type in {"import_statement", "import_from_statement"}:
            statement = " ".join(node_text(child, source).split())
            if statement:
                imports.append(statement)
        elif child.type == "function_definition":
            symbols.append(_python_function_symbol(child, source, parent=None))
        elif child.type == "class_definition":
            symbols.append(_python_class_symbol(child, source, parent=None))
        elif child.type == "decorated_definition":
            definition = find_child(child, "function_definition", "class_definition")
            if definition is None:
                continue
            decorator_start = line_range(child)[0]
            if definition.type == "function_definition":
                symbols.append(
                    _python_function_symbol(
                        definition,
                        source,
                        parent=None,
                        start_line_override=decorator_start,
                    )
                )
            elif definition.type == "class_definition":
                symbols.append(
                    _python_class_symbol(
                        definition,
                        source,
                        parent=None,
                        start_line_override=decorator_start,
                    )
                )

    module_name = derive_python_module_name(file_path) or None
    return module_name, imports, symbols
