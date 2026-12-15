import hashlib
from pathlib import Path

from app.services.parsing import parse_source

FIXTURE_REPO = Path(__file__).parent / "fixtures" / "sample_repo"


def _line_of(content: str, needle: str) -> int:
    for index, line in enumerate(content.splitlines(), start=1):
        if needle in line:
            return index
    raise AssertionError(f"Needle not found: {needle}")


def test_parses_java_symbols_and_line_numbers():
    path = "src/main/java/com/example/appointment/AppointmentService.java"
    content = (FIXTURE_REPO / path).read_text(encoding="utf-8")

    parsed = parse_source(path, "java", content)

    assert parsed.processing_status == "PARSED"
    assert parsed.package == "com.example.appointment"
    assert parsed.imports == [
        "java.util.List",
        "com.example.appointment.repository.AppointmentRepository",
    ]
    assert parsed.line_count == len(content.splitlines())
    assert parsed.content is None

    assert len(parsed.symbols) == 1
    service = parsed.symbols[0]
    assert service.name == "AppointmentService"
    assert service.type == "class"
    assert service.start_line == _line_of(content, "public class AppointmentService")
    assert service.end_line == len(content.splitlines())
    assert service.extends == ["BaseService"]
    assert service.implements == ["AppointmentOperations", "Auditable"]
    assert service.modifiers == ["public"]

    method_names = [method.name for method in service.methods]
    assert method_names == [
        "createAppointment",
        "findByPatient",
        "validate",
    ]
    create_method = service.methods[0]
    assert create_method.type == "method"
    assert create_method.return_type == "Appointment"
    assert create_method.parameters == ["Appointment appointment"]
    assert create_method.parent == "AppointmentService"
    assert create_method.start_line == _line_of(content, "public Appointment createAppointment")
    assert create_method.end_line == create_method.start_line + 3

    assert len(service.constructors) == 1
    constructor = service.constructors[0]
    assert constructor.name == "AppointmentService"
    assert constructor.type == "constructor"
    assert constructor.start_line == _line_of(content, "public AppointmentService(")
    assert constructor.parameters == ["AppointmentRepository repository"]

    field_names = [field.name for field in service.fields]
    assert field_names == ["repository", "counter"]
    assert service.fields[0].type == "field"
    assert service.fields[0].return_type == "AppointmentRepository"
    assert service.fields[0].start_line == _line_of(content, "private final AppointmentRepository")
    assert service.fields[1].modifiers == ["private", "static"]


def test_parses_python_modules_classes_functions_and_relationships():
    path = "src/services/appointment_service.py"
    content = (FIXTURE_REPO / path).read_text(encoding="utf-8")

    parsed = parse_source(path, "python", content)

    assert parsed.processing_status == "PARSED"
    assert parsed.module_name == "src.services.appointment_service"
    assert parsed.imports == [
        "import datetime",
        "from typing import List, Optional",
        "from .models import Appointment, AppointmentRepository",
    ]

    symbols = {symbol.name: symbol for symbol in parsed.symbols}
    assert set(symbols) == {"AppointmentService", "build_default_service"}

    service = symbols["AppointmentService"]
    assert service.type == "class"
    assert service.start_line == _line_of(content, "class AppointmentService")
    assert service.extends == ["BaseService"]
    assert [method.name for method in service.methods] == [
        "__init__",
        "create_appointment",
        "format_title",
    ]
    assert service.methods[1].parent == "AppointmentService"
    assert service.methods[1].return_type == "Appointment"
    assert service.methods[1].start_line == _line_of(
        content, "def create_appointment"
    )
    # Decorated method starts on the decorator line.
    assert service.methods[2].start_line == _line_of(content, "@staticmethod")

    function = symbols["build_default_service"]
    assert function.type == "function"
    assert function.parent is None
    assert function.start_line == _line_of(
        content, "def build_default_service"
    )
    assert function.end_line == function.start_line + 1


def test_parses_typescript_classes_interfaces_types_functions_and_exports():
    path = "src/web/service.ts"
    content = (FIXTURE_REPO / path).read_text(encoding="utf-8")

    parsed = parse_source(path, "typescript", content)

    assert parsed.processing_status == "PARSED"
    assert parsed.imports == ["./repository"]
    assert parsed.exports == [
        "Appointment",
        "AppointmentId",
        "AppointmentService",
        "formatAppointment",
        "toAppointmentId",
    ]

    symbols = {symbol.name: symbol for symbol in parsed.symbols}
    assert symbols["Appointment"].type == "interface"
    assert symbols["AppointmentId"].type == "type"

    service = symbols["AppointmentService"]
    assert service.type == "class"
    assert service.extends == ["BaseService"]
    assert service.implements == ["AppointmentOperations"]
    assert service.start_line == _line_of(content, "export class AppointmentService")
    assert [method.name for method in service.methods] == [
        "constructor",
        "createAppointment",
        "findById",
    ]
    create = service.methods[1]
    assert create.type == "method"
    assert create.parent == "AppointmentService"
    assert create.return_type == "Promise<Appointment>"
    assert create.start_line == _line_of(content, "async createAppointment")
    assert create.end_line == create.start_line + 2

    format_function = symbols["formatAppointment"]
    assert format_function.type == "function"
    assert format_function.return_type == "string"
    assert format_function.start_line == _line_of(content, "export function formatAppointment")

    arrow = symbols["toAppointmentId"]
    assert arrow.type == "function"
    assert arrow.parameters == ["value: string"]
    assert arrow.start_line == _line_of(content, "export const toAppointmentId")


def test_parses_tsx_and_javascript():
    tsx_path = "src/web/component.tsx"
    tsx_content = (FIXTURE_REPO / tsx_path).read_text(encoding="utf-8")
    tsx = parse_source(tsx_path, "typescript", tsx_content)
    assert tsx.processing_status == "PARSED"
    assert [symbol.name for symbol in tsx.symbols] == [
        "AppointmentCardProps",
        "AppointmentCard",
    ]
    assert tsx.symbols[1].type == "function"

    js_path = "src/web/util.js"
    js_content = (FIXTURE_REPO / js_path).read_text(encoding="utf-8")
    js = parse_source(js_path, "javascript", js_content)
    assert js.processing_status == "PARSED"
    assert js.imports == ["./service"]
    assert [symbol.name for symbol in js.symbols] == ["logAppointment", "trimText"]


def test_unsupported_language_fallback_preserves_content_and_metadata():
    content = "# Heading\n\nSome markdown.\n"
    parsed = parse_source("README.md", "markdown", content)

    assert parsed.processing_status == "UNSUPPORTED"
    assert parsed.language == "markdown"
    assert parsed.content == content
    assert parsed.symbols == []
    assert parsed.imports == []
    assert parsed.line_count == 3
    assert parsed.size_bytes == len(content.encode("utf-8"))
    assert parsed.content_hash == hashlib.sha256(content.encode("utf-8")).hexdigest()


def test_parsing_failure_is_reported_safely(monkeypatch):
    def explode(_content: str):
        raise RuntimeError("parser exploded with source snippet")

    monkeypatch.setattr("app.services.parsing.parse_java", explode)

    parsed = parse_source("Broken.java", "java", "class Broken {}")

    assert parsed.processing_status == "FAILED"
    assert parsed.symbols == []
    assert parsed.error is not None
    assert "Broken.java" not in parsed.error
    assert "source snippet" not in parsed.error
    assert "RuntimeError" in parsed.error
