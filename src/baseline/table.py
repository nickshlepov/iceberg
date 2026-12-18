"""The rule table, read from the approved file itself (plan/tracker-table-v1.2.md).

One source: no copy of the rows lives in the code. The file's own rules
(section "How matching works"):
- cookie names are exact and case-sensitive; a trailing `*` means "starts with";
- a host matches if it equals the pattern or ends with "." + pattern.

The table is checked when read, and a problem stops the run rather than let
the baseline guess: rows numbered 1, 2, 3... with no gaps, at least one
pattern per row, `*` only at the end, and no name or host that two vendors
could both claim (one finding per vendor needs one vendor per item).
"""
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from src.capture.capture import REPO

TABLE_FILE = REPO / "plan" / "tracker-table-v1.2.md"
TABLE_VERSION = "tracker-table@v1.2"


class TableError(Exception):
    """The table file cannot be used; the message says why."""


@dataclass
class Vendor:
    number: int
    name: str
    cookies: list  # patterns, as written in the table
    hosts: list

    def has_cookie(self, name: str) -> bool:
        return any(_cookie_matches(p, name) for p in self.cookies)

    def has_host(self, host: str) -> bool:
        return any(host == p or host.endswith("." + p) for p in self.hosts)


@dataclass
class Table:
    vendors: list

    def vendor_of_cookie(self, name: str):
        return next((v for v in self.vendors if v.has_cookie(name)), None)

    def vendor_of_host(self, host: str):
        return next((v for v in self.vendors if v.has_host(host)), None)


def _cookie_matches(pattern: str, name: str) -> bool:
    if pattern.endswith("*"):
        return name.startswith(pattern[:-1])
    return name == pattern


def sha256_file(path: Path) -> str:
    """Hash of the file's bytes as on disk (the same method as Arm A's rubric hash)."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _patterns(cell: str, where: str) -> list:
    if cell.strip() == "none":
        return []
    found = re.findall(r"`([^`]+)`", cell)
    if not found:
        raise TableError(f"{where}: no `pattern` and not 'none': {cell.strip()!r}")
    return found


def load_table(path: Path = TABLE_FILE) -> Table:
    text = Path(path).read_text(encoding="utf-8")
    m = re.search(r"^## The rows\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    if not m:
        raise TableError(f"{Path(path).name}: no '## The rows' section")
    vendors = []
    for line in m.group(1).splitlines():
        if not re.match(r"\|\s*\d", line):
            continue  # header, separator or blank line
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 4:
            raise TableError(f"row {cells[0]}: {len(cells)} cells, expected 4 (number, vendor, cookies, hosts)")
        number, name, cookie_cell, host_cell = cells
        where = f"row {number}"
        vendor = Vendor(int(number), name, _patterns(cookie_cell, where), _patterns(host_cell, where))
        if not name or not (vendor.cookies or vendor.hosts):
            raise TableError(f"{where}: needs a vendor name and at least one pattern")
        for p in vendor.cookies + vendor.hosts:
            if "*" in p[:-1] or (p.endswith("*") and p in vendor.hosts):
                raise TableError(f"{where}: `{p}`: `*` is allowed only at the end of a cookie name")
        vendors.append(vendor)

    numbers = [v.number for v in vendors]
    if numbers != list(range(1, len(vendors) + 1)) or not vendors:
        raise TableError(f"rows must be numbered 1, 2, 3... with no gaps; found {numbers}")
    _check_no_overlap(vendors)
    return Table(vendors)


def _check_no_overlap(vendors: list) -> None:
    """No cookie name or host may be claimed by two vendors."""
    def cookies_overlap(a, b):
        pa, pb = a.rstrip("*"), b.rstrip("*")
        if a.endswith("*") and b.endswith("*"):
            return pa.startswith(pb) or pb.startswith(pa)
        if a.endswith("*"):
            return b.startswith(pa)
        if b.endswith("*"):
            return a.startswith(pb)
        return a == b

    def hosts_overlap(a, b):
        return a == b or a.endswith("." + b) or b.endswith("." + a)

    for i, v in enumerate(vendors):
        for w in vendors[i + 1:]:
            for a in v.cookies:
                for b in w.cookies:
                    if cookies_overlap(a, b):
                        raise TableError(f"`{a}` (row {v.number}) and `{b}` (row {w.number}): one cookie name could match two vendors")
            for a in v.hosts:
                for b in w.hosts:
                    if hosts_overlap(a, b):
                        raise TableError(f"`{a}` (row {v.number}) and `{b}` (row {w.number}): one host could match two vendors")
