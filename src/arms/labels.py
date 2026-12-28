"""The kind of site, as written into every run log (plan v0.3, "Logging")."""

SPLITS = {"dev": "dev", "pre": "pretest", "test": "test"}


def split_of(site_id: str) -> str:
    """dev-01 -> dev, pre-01 -> pretest, test-01 -> test, anything else -> unknown."""
    prefix, dash, _ = site_id.partition("-")
    return SPLITS.get(prefix, "unknown") if dash else "unknown"
