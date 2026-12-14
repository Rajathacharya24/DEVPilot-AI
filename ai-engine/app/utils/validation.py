"""Small, dependency-free validators shared by schemas and services."""

import re

_BRANCH_PATTERN = re.compile(r"^[A-Za-z0-9._/-]{1,200}$")


def is_valid_branch_name(branch: str) -> bool:
    """Return True when a branch name is safe to pass to ``git`` as a value.

    The rules intentionally reject anything that could be parsed as a command
    line option, contain a path traversal segment, or use characters with
    special meaning to git.
    """

    if not branch or not _BRANCH_PATTERN.match(branch):
        return False
    if branch.startswith("-") or branch.startswith("/") or branch.endswith("/"):
        return False
    if ".." in branch or "//" in branch:
        return False
    # A ref may not end with a dot or the reserved ".lock" suffix.
    if branch.endswith(".") or branch.endswith(".lock"):
        return False
    return True


def validate_branch_name(branch: str) -> str:
    if not is_valid_branch_name(branch):
        raise ValueError("branch contains invalid characters")
    return branch
