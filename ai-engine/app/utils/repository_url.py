"""Validation helpers for GitHub repository URLs and repository identifiers."""

import re
from urllib.parse import urlsplit

from app.core.exceptions import InvalidRepositoryIdError, InvalidRepositoryUrlError

_GITHUB_HOST = "github.com"
_OWNER_PATTERN = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
_REPO_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
_REPOSITORY_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,99}$")


def validate_github_repository_url(repository_url: str) -> str:
    """Validate a public GitHub repository URL and return a canonical clone URL.

    Only ``https://github.com/<owner>/<repository>`` (optionally ending in
    ``.git``) is accepted. This strict allowlist prevents SSRF against local or
    internal network resources, blocks non-HTTPS/SCP-style transports, and
    rejects userinfo, ports, query strings, fragments and extra path segments.
    """

    if not isinstance(repository_url, str):
        raise InvalidRepositoryUrlError("repositoryUrl must be a string")

    value = repository_url.strip()
    if not value or any(character.isspace() for character in value):
        raise InvalidRepositoryUrlError("repositoryUrl must not contain whitespace")

    if len(value) > 2048:
        raise InvalidRepositoryUrlError("repositoryUrl is too long")

    parsed = urlsplit(value)

    if parsed.scheme.lower() != "https":
        raise InvalidRepositoryUrlError("repositoryUrl must use https://github.com")

    if parsed.username is not None or parsed.password is not None:
        raise InvalidRepositoryUrlError("repositoryUrl must not contain credentials")

    if parsed.port is not None:
        raise InvalidRepositoryUrlError("repositoryUrl must not specify a port")

    if parsed.hostname is None or parsed.hostname.lower() != _GITHUB_HOST:
        raise InvalidRepositoryUrlError("repositoryUrl must point to github.com")

    if parsed.query or parsed.fragment:
        raise InvalidRepositoryUrlError("repositoryUrl must not contain query or fragment")

    path = parsed.path
    if not path.startswith("/"):
        raise InvalidRepositoryUrlError("repositoryUrl path is invalid")

    segments = [segment for segment in path.split("/") if segment]
    if len(segments) != 2:
        raise InvalidRepositoryUrlError(
            "repositoryUrl must contain exactly an owner and repository name"
        )

    owner, repository = segments
    if repository.lower().endswith(".git"):
        repository = repository[:-4]

    if not _OWNER_PATTERN.match(owner):
        raise InvalidRepositoryUrlError("repository owner is invalid")

    if (
        not repository
        or repository in {".", ".."}
        or not _REPO_PATTERN.match(repository)
    ):
        raise InvalidRepositoryUrlError("repository name is invalid")

    return f"https://github.com/{owner}/{repository}.git"


def validate_repository_id(repository_id: str) -> str:
    """Return a safe repository identifier or raise a validation error.

    Repository identifiers become directory names for persisted metadata, so
    only a conservative alphanumeric/underscore/hyphen alphabet is permitted.
    """

    if not isinstance(repository_id, str) or not _REPOSITORY_ID_PATTERN.match(
        repository_id
    ):
        raise InvalidRepositoryIdError(
            "repositoryId must contain only letters, digits, '-' and '_'"
        )
    return repository_id
