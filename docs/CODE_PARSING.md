# Code Parsing

Source code parsing converts discovered UTF-8 files into structured metadata
using AST-based parsers. It lives in `ai-engine/app/services/parsing/`.

## Parser choice

Tree-sitter is used for Java, Python, JavaScript, and TypeScript/TSX:

- `tree-sitter` runtime with `tree-sitter-java`, `tree-sitter-python`,
  `tree-sitter-javascript`, and `tree-sitter-typescript` grammars.
- Grammars are cached once per process; a fresh tree-sitter `Parser` is created
  per file so concurrent ingestion threads do not share mutable parser state.
- Parsing is purely syntactic and never executes repository code.
- `.ts` uses the TypeScript grammar, `.tsx` uses the TSX grammar, and
  `.js`/`.jsx` use the JavaScript grammar.

## Output model

`ParsedFile` (camelCase on the wire):

```json
{
  "filePath": "src/services/AppointmentService.java",
  "language": "java",
  "package": "com.example.appointment",
  "moduleName": null,
  "imports": ["java.util.List"],
  "exports": [],
  "symbols": [
    {
      "name": "AppointmentService",
      "type": "class",
      "startLine": 3,
      "endLine": 20,
      "parent": null,
      "extends": ["BaseService"],
      "implements": ["Auditable"],
      "modifiers": ["public"],
      "parameters": [],
      "returnType": null,
      "methods": [
        {
          "name": "createAppointment",
          "type": "method",
          "startLine": 12,
          "endLine": 16,
          "parent": "AppointmentService",
          "modifiers": ["public"],
          "returnType": "Appointment",
          "parameters": ["Appointment appointment"]
        }
      ],
      "constructors": [
        {
          "name": "AppointmentService",
          "type": "constructor",
          "startLine": 8,
          "endLine": 10,
          "parent": "AppointmentService",
          "parameters": ["AppointmentRepository repository"]
        }
      ],
      "fields": [
        {
          "name": "repository",
          "type": "field",
          "startLine": 4,
          "endLine": 4,
          "parent": "AppointmentService",
          "modifiers": ["private", "final"],
          "returnType": "AppointmentRepository"
        }
      ],
      "children": []
    }
  ],
  "processingStatus": "PARSED",
  "contentHash": "sha256...",
  "sizeBytes": 512,
  "lineCount": 20,
  "error": null,
  "content": null
}
```

Line numbers are 1-based and come directly from tree-sitter node start/end
positions (`start_point.row + 1`, `end_point.row + 1`), so closing braces and
decorators are represented accurately.

## Language coverage

### Java (`java_parser.py`)

Extracts:

- package declarations (`package`)
- imports (static imports include the `static` prefix)
- classes, interfaces, enums, records, annotation types
- methods (name, parameters, return type, modifiers, parent)
- constructors (name, parameters, modifiers, parent)
- fields (name, type, modifiers, parent)
- `extends` and `implements` relationships
- nested types under the enclosing type's `children`
- start/end line numbers

### Python (`python_parser.py`)

Extracts:

- derived module name (`moduleName`, e.g. `pkg.mod`, handling `__init__.py`)
- raw import statements (`import ...`, `from ... import ...`)
- classes with base classes in `extends`
- top-level functions, class methods, nested classes
- parent-child relationships (`parent` set to class name)
- decorated definitions start on the decorator line
- return type annotations and parameter strings
- start/end line numbers

### JavaScript and TypeScript (`js_parser.py`)

Extracts:

- imported module specifiers (`imports`)
- export names including declarations, default identifiers, and export clauses
- functions (`function` declarations and arrow/function-expression variables)
- classes, methods, constructor methods
- TypeScript interfaces (with method signatures), type aliases, enums
- `extends` / `implements` heritage where parseable
- return type annotations and parameters
- start/end line numbers

## Fallback for unsupported languages

Supported discovery formats without a dedicated AST parser (`sql`, `json`,
`yaml`, `xml`, `markdown`) and any unknown/text language use a safe fallback:

- `processingStatus: "UNSUPPORTED"`
- `language` set to the detected language (or `text`)
- `content` preserves the complete source text
- `contentHash`, `sizeBytes`, `lineCount` populated
- `symbols`, `imports`, `exports` empty

This preserves source content and basic metadata without attempting unsafe
interpretation.

## Failure handling

`parse_source` wraps each language parser in a safety boundary:

- Any parser exception is caught; the result is a `ParsedFile` with
  `processingStatus: "FAILED"`, an empty symbol list, and an error such as
  `Failed to parse java source (RuntimeError)`.
- Exception messages/source snippets are not returned in API responses; logs
  record only the file path and exception class.
- Pipeline file-read/decode failures produce `FAILED` records with a safe
  message. Parsing failures never crash background ingestion and are counted in
  `stats.filesFailed`.
- Tree-sitter syntax-error recovery may still yield partial symbols for files
  with minor syntax errors; parsing does not execute or validate code.

## APIs

Parsed output is available at:

- AI engine: `GET /api/v1/repositories/{repository_id}/parsed-files`
  (requires `X-Internal-Api-Key`)
- Spring Boot: `GET /api/v1/repositories/{repositoryId}/parsed-files`
  (ownership validated)

## Testing

`ai-engine/tests/test_parsing.py` validates:

- Java package/imports/class/method/constructor/field extraction and line numbers
- Python module/import/class/method/function/parent relationships and decorators
- TypeScript interface/type/class/method/function/arrow/export extraction and line numbers
- TSX and JavaScript parsing
- fallback content preservation for unsupported languages
- safe failure reporting when a parser raises
- line-number accuracy against the static fixture repository

Run:

```bash
cd ai-engine && source .venv/bin/activate && pytest
```
