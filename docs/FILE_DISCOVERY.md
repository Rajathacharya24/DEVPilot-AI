# File Discovery

File discovery turns a cloned repository workspace into deterministic,
metadata-rich `DiscoveredFile` records. It lives in
`ai-engine/app/services/discovery.py` and is invoked after a successful clone.

## Pipeline position

```
Clone -> discover_repository_files(workspace, settings) -> parse_source(...)
```

## Supported files and languages

Initially supported extensions are configurable through
`SUPPORTED_EXTENSIONS`:

| Extension | Language |
|---|---|
| `.java` | `java` |
| `.py` | `python` |
| `.js`, `.jsx` | `javascript` |
| `.ts`, `.tsx` | `typescript` |
| `.sql` | `sql` |
| `.json` | `json` |
| `.yaml`, `.yml` | `yaml` |
| `.xml` | `xml` |
| `.md`, `.markdown` | `markdown` |

Extension matching is case-insensitive. Files with any other extension are
skipped (`filesSkipped`) and never returned as discovered files.

## Exclusion configuration

Discovery uses these comma-separated settings (see `app/core/config.py` and
`.env.example`):

- `SUPPORTED_EXTENSIONS`
- `EXCLUDED_DIRECTORIES` — default includes `node_modules`, `.git`, `target`,
  `dist`, `build`, `__pycache__`, `.venv`, `venv`, `env`, `virtualenv`,
  `.idea`, `.gradle`, `out`, `coverage`, `.next`, `.nuxt`, `vendor`, `bin`,
  `obj`.
- `EXCLUDED_FILE_NAMES` — default includes common lock files such as
  `package-lock.json`, `yarn.lock`, `pnpm-lock.yaml`, `poetry.lock`,
  `Pipfile.lock`, `composer.lock`, `Gemfile.lock`, `Cargo.lock`, `go.sum`.
- `EXCLUDED_GLOBS` — default includes minified/generated/binary patterns such
  as `*.min.js`, `*.min.css`, `*.map`, `*.generated.*`, `*_pb2.py`, class/jar
  archives, images, PDFs, archives, fonts, and native libraries.

Excluded directories are pruned before traversal. Excluded names/globs are
checked against the file name and relative path (case-insensitive).

## Additional filtering

A file is skipped when:

- it is a symlink (file or directory);
- its resolved path is outside the workspace root (path-traversal defense);
- it is not a regular file;
- its size exceeds `MAX_FILE_SIZE_BYTES` (default 1 MB);
- its content contains NUL bytes (binary detection);
- it is not valid UTF-8 text.

Directories are not followed across symlinks (`os.walk(..., followlinks=False)`)
and filenames/directories are sorted for deterministic output.

## Metadata collected

For every discovered file:

| Field | Description |
|---|---|
| `filePath` | Relative POSIX path inside the repository |
| `extension` | Lowercase file suffix (e.g. `.java`) |
| `language` | Detected language name |
| `sizeBytes` | UTF-8 content byte length |
| `contentHash` | SHA-256 hex digest of raw file bytes |
| `processingStatus` | Initially `PENDING`; updated to `PARSED`, `UNSUPPORTED`, or `FAILED` after parsing |

The parsed pipeline writes updated statuses back to the discovered-file
records, so `GET .../files` reflects the final processing outcome.

## Limits

- `MAX_REPOSITORY_SIZE_BYTES` (default 100 MB): total size of non-excluded
  candidate files; exceeding it raises `RepositoryLimitExceededError` (HTTP
  413 when surfaced synchronously). During background ingestion the job becomes
  `FAILED` with an actionable limit message.
- `MAX_FILES` (default 5000): maximum number of non-excluded file candidates;
  exceeding it raises the same limit error.
- `MAX_FILE_SIZE_BYTES` (default 1 MB): individual oversized files are counted
  as skipped rather than failing the whole repository.

Limits are enforced after clone in Part 1; pre-clone remote metadata checks can
be added later.

## Security notes

- No repository file content is executed or interpreted by discovery.
- Path traversal cannot escape the workspace: repository ids are validated,
  symlinks are never followed, and `resolved.is_relative_to(workspace_root)` is
  verified for every candidate.
- Binary detection uses a NUL-byte check on the first 8 KB plus a full UTF-8
  decode check before hashing.
- Excluded dependency/build directories are pruned early to avoid unnecessary
  I/O and to keep traversal bounded.
- Discovery is independent of parsing; unsupported extensions are skipped,
  while supported textual formats without AST parsers (SQL/JSON/YAML/XML/
  Markdown) are discovered and handled by the safe parsing fallback.
