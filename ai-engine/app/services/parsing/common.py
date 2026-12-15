"""Shared tree-sitter helpers used by language-specific parsers."""

from functools import lru_cache

import tree_sitter_java
import tree_sitter_javascript
import tree_sitter_python
import tree_sitter_typescript
from tree_sitter import Language, Node, Parser


@lru_cache(maxsize=None)
def _java_language() -> Language:
    return Language(tree_sitter_java.language())


@lru_cache(maxsize=None)
def _python_language() -> Language:
    return Language(tree_sitter_python.language())


@lru_cache(maxsize=None)
def _javascript_language() -> Language:
    return Language(tree_sitter_javascript.language())


@lru_cache(maxsize=None)
def _typescript_language() -> Language:
    return Language(tree_sitter_typescript.language_typescript())


@lru_cache(maxsize=None)
def _tsx_language() -> Language:
    return Language(tree_sitter_typescript.language_tsx())


def get_tree_sitter_language(language: str, extension: str = "") -> Language:
    if language == "java":
        return _java_language()
    if language == "python":
        return _python_language()
    if language == "javascript":
        return _javascript_language()
    if language == "typescript":
        if extension.lower() == ".tsx":
            return _tsx_language()
        return _typescript_language()
    raise ValueError(f"Unsupported tree-sitter language: {language}")


def parse_tree(language: str, source: str, extension: str = "") -> Node:
    language_object = get_tree_sitter_language(language, extension)
    parser = Parser(language_object)
    tree = parser.parse(source.encode("utf-8"))
    if tree is None or tree.root_node is None:
        raise ValueError(f"Failed to parse {language} source")
    return tree.root_node


def node_text(node: Node, source_bytes: bytes) -> str:
    return source_bytes[node.start_byte : node.end_byte].decode(
        "utf-8", errors="replace"
    )


def line_range(node: Node) -> tuple[int, int]:
    start_line = node.start_point[0] + 1
    end_line = max(node.end_point[0] + 1, start_line)
    return start_line, end_line


def find_child(node: Node, *node_types: str) -> Node | None:
    for child in node.named_children:
        if child.type in node_types:
            return child
    return None


def find_children(node: Node, *node_types: str) -> list[Node]:
    return [child for child in node.named_children if child.type in node_types]


def find_descendants(node: Node, *node_types: str) -> list[Node]:
    results: list[Node] = []
    stack = list(node.named_children)
    while stack:
        current = stack.pop(0)
        if current.type in node_types:
            results.append(current)
        stack.extend(current.named_children)
    return results


def extract_modifiers(node: Node, source_bytes: bytes) -> list[str]:
    modifiers_node = find_child(node, "modifiers")
    if modifiers_node is None:
        return []
    text = node_text(modifiers_node, source_bytes).strip()
    return [token for token in text.split() if token]


def extract_parameters(
    node: Node, source_bytes: bytes, parameter_types: tuple[str, ...]
) -> list[str]:
    if node is None:
        return []
    parameters: list[str] = []
    for child in node.named_children:
        if child.type in parameter_types:
            value = " ".join(node_text(child, source_bytes).split())
            if value:
                parameters.append(value)
    return parameters


def extract_parameter_container(node: Node, field_name: str = "parameters") -> Node | None:
    container = node.child_by_field_name(field_name)
    if container is not None:
        return container
    return find_child(node, "formal_parameters", "parameters")
