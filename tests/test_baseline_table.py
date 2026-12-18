"""The rule table reader (src/baseline/table.py).

Reads the approved table itself (plan/tracker-table-v1.2.md); broken copies
are written to a temporary folder only. Nothing here looks at a dev site.
"""
import pytest

from src.baseline.table import TABLE_FILE, TableError, load_table

TEXT = TABLE_FILE.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def table():
    return load_table()


def _broken(tmp_path, old, new):
    assert old in TEXT, old  # the edit must apply, or the test proves nothing
    path = tmp_path / "table.md"
    path.write_text(TEXT.replace(old, new, 1), encoding="utf-8")
    return path


def test_real_table_has_26_vendors(table):
    assert [v.number for v in table.vendors] == list(range(1, 27))
    assert table.vendors[0].name == "Google Analytics"
    assert table.vendors[1].cookies == [] and table.vendors[25].cookies == []  # host-only rows
    assert "googletagmanager.com" in table.vendors[1].hosts


@pytest.mark.parametrize("name, number", [
    ("_ga", 1), ("_ga_X1", 1), ("_pk_id.1", 14), ("cto_bundle", 18), ("taboola_x", 19),
    ("_gax", None), ("_GA", None), ("_pk_id", None), ("cto_bundle2", None), ("sessionid", None),
])
def test_cookie_match_exact_or_trailing_star(table, name, number):
    vendor = table.vendor_of_cookie(name)
    assert (vendor.number if vendor else None) == number


@pytest.mark.parametrize("host, number", [
    ("google-analytics.com", 1), ("www.google-analytics.com", 1), ("x.googletagmanager.com", 2),
    ("static.criteo.net", 18), ("px.ads.linkedin.com", 5),
    ("notgoogle-analytics.com", None), ("google-analytics.com.example.org", None),
    ("ads.linkedin.com", None), ("www.openstreetmap.org", None),
])
def test_host_match_equal_or_dot_suffix(table, host, number):
    vendor = table.vendor_of_host(host)
    assert (vendor.number if vendor else None) == number


@pytest.mark.parametrize("old, new, message", [
    ("`_ga`, `_ga_*`", "`_ga`, `_g*a`", "only at the end"),
    ("| 5 | LinkedIn", "| 50 | LinkedIn", "numbered"),
    ("| `obuid` |", "| `obuid`, `_ga` |", "two vendors"),
    ("| `obuid` |", "| `_g*` |", "two vendors"),
    ("| `outbrain.com` |", "| `outbrain.com`, `www.google-analytics.com` |", "two vendors"),
    ("## The rows", "## Rows", "The rows"),
], ids=["star in the middle", "numbering gap", "same cookie twice", "prefix overlap", "host overlap", "no rows heading"])
def test_broken_table_is_refused(tmp_path, old, new, message):
    with pytest.raises(TableError, match=message):
        load_table(_broken(tmp_path, old, new))
