"""target_path whitelist: accepts valid pages, rejects bypasses."""
from __future__ import annotations

import pytest

from app.paths import is_allowed_target_path


@pytest.mark.parametrize("path", [
    "pages/index/index",
    "pkg-resource/hall/index",
    "pkg-resource/publish/index",
    "pkg-activity/list/index",
    "pkg-course/detail/index",
    "pkg-member/profile/index",
    "pkg-resource/hall/index?tab=hot",
])
def test_allowed(path):
    assert is_allowed_target_path(path) is True


@pytest.mark.parametrize("path", [
    "http://evil.example/x",
    "https://evil.example/x",
    "javascript:alert(1)",
    "//evil.example/x",
    "pages/../etc/passwd",
    "Pkg-Resource/Hall/Index",
    "wx:foo",
    "/pages/index/index",
    "unknownpkg/index/index",
    "",
])
def test_rejected(path):
    assert is_allowed_target_path(path) is False
