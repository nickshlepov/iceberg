"""The one rubric every arm and the baseline read (Nick, 22 Dec 2026: writers,
keys, arms and readers all use the same rubric version; research log, 17 Dec:
v0.2 from the pilot). Change the file name here, and only here.

The version label is read from the file's own first line ("# Rubric v0.2"
gives "rubric@v0.2"), so the label in a run log can never name a different
file from the one that was read.
"""
import re
from pathlib import Path

RUBRIC_FILE = Path(__file__).resolve().parents[1] / "prompts" / "rubric_v0.2.md"


def version_of(path: Path) -> str:
    first = Path(path).read_text(encoding="utf-8").splitlines()[0].strip()
    m = re.fullmatch(r"# Rubric (v\d+\.\d+)", first)
    if not m:
        raise ValueError(f"{path}: first line {first!r} is not '# Rubric vX.Y'")
    return f"rubric@{m.group(1)}"


RUBRIC_VERSION = version_of(RUBRIC_FILE)
