"""The synthetic mode stays as it was when the capture of real websites began.

One fingerprint per part. If this test fails, something in the synthetic mode
has changed: either undo it, or, if Nick approved the change, put the new
fingerprint here with his approval.
"""
import hashlib
import shutil
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]

# Taken on 31 December 2026, at commit 77d456a.
FINGERPRINTS = {
    "src/capture": "eba355c87f2963a7de21ef6021c2b6bf57932f8282013ab0484fce9930e0596b",
    "src/bundle": "9489483c15d2edaed17080dace72b9a7e10467f8fc09c74da1a20b87471ea5c7",
    "data/reference/reference.json": "8797eff4e855ee1ad0e032b13837e0db29afc7dbd2b3d6d862ef698d5ca7c6f1",
    "data/synthetic/clickpaths": "28a53f0a0c15d74e490db284dd4346b16fc0595c09240c1e94d71bd17a48328a",
    "data/synthetic/expected": "2735e8a47e62e93162e9c901ea1eff81f911cd509e24a2ae6370b1d2cfee5015",
    "data/synthetic/README.md": "9e1883920af5290af9427b02bb90b13144d314a8206fb7fe5a960fb57f0c89c7",
    "data/synthetic/sites": "cd682cf631ae00a7ac3d6522d71f30de7040a4567d846a34764130cefbd50482",
    "data/synthetic/specs": "50b9d4890208bedfc337ddbb8b619da5c916f491359a89fa8da3e336fde11ede",
    "data/synthetic/stubs": "113f780daa9538a3b41229fb966fa37464ba24019cb50d0d26e84954b721494e",
}


def fingerprint(path: Path) -> str:
    """Of a file, or of all files in a folder with their names. Line endings
    are evened out, because Git may store them differently on another computer."""
    files = [path] if path.is_file() else sorted(
        (p for p in path.rglob("*") if p.is_file() and "__pycache__" not in p.parts),
        key=lambda p: p.relative_to(path).as_posix())
    h = hashlib.sha256()
    for p in files:
        h.update(p.relative_to(path.parent).as_posix().encode() + b"\0")
        h.update(hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).digest())
    return h.hexdigest()


def current(repo: Path) -> dict[str, str]:
    parts = [repo / "src" / "capture", repo / "src" / "bundle",
             repo / "data" / "reference" / "reference.json",
             *sorted((repo / "data" / "synthetic").iterdir())]
    return {p.relative_to(repo).as_posix(): fingerprint(p) for p in parts}


def test_synthetic_mode_is_unchanged():
    now = current(REPO)
    changed = sorted(k for k in FINGERPRINTS.keys() | now.keys() if FINGERPRINTS.get(k) != now.get(k))
    assert not changed, f"changed since the real mode began: {changed}"


@pytest.mark.parametrize("change", ["edited", "added", "removed"])
def test_a_change_is_noticed(tmp_path, change):
    """Tried on a copy: the check above would see each kind of change."""
    folder = tmp_path / "capture"
    shutil.copytree(REPO / "src" / "capture", folder, ignore=shutil.ignore_patterns("__pycache__"))
    before = fingerprint(folder)
    assert before == FINGERPRINTS["src/capture"]
    file = folder / "capture.py"
    if change == "edited":
        file.write_bytes(file.read_bytes() + b" ")
    elif change == "added":
        (folder / "extra.py").write_bytes(b"")
    else:
        file.unlink()
    assert fingerprint(folder) != before
