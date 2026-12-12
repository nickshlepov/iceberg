"""Shared fixtures. Each site is captured once per test session and the
record shared by all tests, since a capture takes about 15 seconds."""
import pytest

from src.capture.capture import capture_site

_captures = {}


@pytest.fixture(scope="session")
def captured():
    """captured("dev-01") -> the in-memory capture record of that site."""
    def get(site_id):
        if site_id not in _captures:
            _captures[site_id] = capture_site(site_id)
        return _captures[site_id]
    return get
