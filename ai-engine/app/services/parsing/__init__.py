"""Language-aware source code parsing entry point."""

import hashlib
import logging
from pathlib import PurePosixPath

from app.schemas.repository import ParsedFile
from app.services.discovery import detect_language
from app.services.parsing.java_parser import parse_java
from app.services.parsing.js_parser import parse_javascript
from app.services.parsing.python_parser import parse_python

logger = logging.getLogger(__name__)

AST_SUPPORTED_LANGUAGES = frozenset(
    {"java", "python", "javascript", "typescript"}
)


def _line_count(content: str) -> int:
    if not content:
        return 0
    return len(content.splitlines())


def parse_source(
    file_path: str,
    language: str | None,
    content: str,
) -> ParsedFile:
    """Parse source text into structured metadata or a safe fallback record.

    Unsupported languages keep their source content and basic metadata with
    ``UNSUPPORTED`` status. Parser errors never propagate and are converted
    into a ``FAILED`` record with a safe, non-sensitive error message.
    """

    extension = PurePosixPath(file_path).suffix.lower()
    resolved_language = (language or detect_language(extension)).lower()

    encoded = content.encode("utf-8", errors="replace")
    content_hash = hashlib.sha256(encoded).hexdigest()
    size_bytes = len(encoded)
    line_count = _line_count(content)

    if resolved_language not in AST_SUPPORTED_LANGUAGES:
        fallback_language = (
            resolved_language if resolved_language != "unknown" else "text"
        )
        return ParsedFile(
            file_path=file_path,
            language=fallback_language,
            symbols=[],
            processing_status="UNSUPPORTED",
            content_hash=content_hash,
            size_bytes=size_bytes,
            line_count=line_count,
            content=content,
        )

    try:
        package: str | None = None
        module_name: str | None = None
        imports: list[str] = []
        exports: list[str] = []
        symbols = []

        if resolved_language == "java":
            package, imports, symbols = parse_java(content)
        elif resolved_language == "python":
            module_name, imports, symbols = parse_python(content, file_path)
        else:
            imports, exports, symbols = parse_javascript(content, extension)

        return ParsedFile(
            file_path=file_path,
            language=resolved_language,
            package=package,
            module_name=module_name,
            imports=imports,
            exports=exports,
            symbols=symbols,
            processing_status="PARSED",
            content_hash=content_hash,
            size_bytes=size_bytes,
            line_count=line_count,
        )
    except Exception as exception:  # noqa: BLE001 - parser safety boundary
        logger.warning(
            "Parsing failed for %s (%s)",
            file_path,
            type(exception).__name__,
        )
        return ParsedFile(
            file_path=file_path,
            language=resolved_language,
            processing_status="FAILED",
            content_hash=content_hash,
            size_bytes=size_bytes,
            line_count=line_count,
            error=f"Failed to parse {resolved_language} source ({type(exception).__name__})",
        )
