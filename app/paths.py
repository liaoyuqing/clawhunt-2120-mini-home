"""Mini-program page whitelist for entry/banner target paths.

A `target_path` must point at a real mini-program page. Only these package
prefixes are allowed:

* `pages/`         - the main package
* `pkg-resource/`  - resource hall / publish / map pages
* `pkg-activity/`  - events pages
* `pkg-course/`    - academy course pages
* `pkg-member/`    - membership pages

The path is validated with an anchored regular expression that rejects every
scheme (`http`, `https`, `javascript`, `wx`), protocol-relative `//`
paths, parent traversal `..` and leading slashes.
"""
from __future__ import annotations

import re

# Package prefixes that may appear at the front of a target path.
PAGE_PREFIXES: tuple[str, ...] = (
    "pages/",
    "pkg-resource/",
    "pkg-activity/",
    "pkg-course/",
    "pkg-member/",
)

# One lowercase path segment: starts alphanumeric, then [a-z0-9_-].
_SEGMENT = r"[a-z0-9][a-z0-9_-]*"
# A query string is tolerated but restricted to harmless characters.
_QUERY = r"(?:\?[a-z0-9=&%_.-]+)?"

_TARGET_RE = re.compile(
    r"^(?:" + "|".join(re.escape(p.rstrip("/")) for p in PAGE_PREFIXES) + r")"
    r"(?:/" + _SEGMENT + r")+" + _QUERY + r"$"
)


def is_allowed_target_path(value: str) -> bool:
    """Return True when `value` is a whitelisted mini-program page path."""
    if not isinstance(value, str) or not value:
        return False
    # Explicit early rejects keep the intent readable even though the regex also
    # rejects them; these are the classic bypasses a reviewer looks for.
    lowered = value.lower()
    if ".." in value or "//" in value:
        return False
    if ":" in value:  # any scheme such as http:, javascript:, wx:
        return False
    if value.startswith("/"):
        return False
    return _TARGET_RE.match(value) is not None


def describe_whitelist() -> dict:
    """Machine-readable description of the whitelist used in README/docs."""
    return {
        "prefixes": list(PAGE_PREFIXES),
        "pattern": _TARGET_RE.pattern,
    }
