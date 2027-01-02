"""The counts for the research report (src/real/report.py), on made-up folders."""
import json

import pytest

from src.real import capture as capture_module
from src.real import report as report_module
from src.real.capture import NotReady, write_json
from src.real.report import gate_verdict, line_of, main, names, report
from tests.test_real_attempts import blocked, capture, look, lost

GOOD = {"passes": True, "silent_failure": False, "by_explanation": False}


@pytest.fixture(autouse=True)
def on_that_day(monkeypatch):
    monkeypatch.setattr(capture_module, "_today", lambda: "2027-01-09")


def site(folder, looks=(), captures=(), sheet=None, complete=(True, True), redos=0, missing=None):
    write_json(folder / "looks.json", {"looks": list(looks)})
    for i, record in enumerate(captures):
        write_json(folder / "captures" / f"{i}.json", record)
    own = folder / "browser" / "2027-01-04"
    if sheet:
        write_json(own / "gate.json", {**sheet, "answers": {"second_text": ["SECRET-TOWN"]}, "result": {"pair": {"complete": list(complete)}}})
    for n in range(redos):
        write_json(own / f"seen-{n + 1}.json", {})
    if missing:
        write_json(folder / "missing.json", {"reason": missing, "note": "SECRET-TOWN"})
    return line_of("gate-01", folder)


PAIR = [capture("2027-01-04"), capture("2027-01-04", hour=12)]
DAY = [look("2027-01-04")]


def test_what_one_site_says(tmp_path):
    line = site(tmp_path / "a", [lost("2027-01-02"), lost("2027-01-03", "sleep"), *DAY], PAIR, GOOD, redos=2)
    assert (line["result"], line["attempts"], line["contact_days"], line["own_failures"], line["redos"]) == ("passes", 2, 3, ["sleep"], 2)
    assert site(tmp_path / "b", DAY, PAIR, {**GOOD, "passes": False})["result"] == "does not pass"
    assert site(tmp_path / "c", DAY, PAIR, {**GOOD, "passes": False, "silent_failure": True})["result"] == "SILENT FAILURE"
    assert site(tmp_path / "d", DAY, PAIR)["result"] == "open"
    assert site(tmp_path / "e")["result"] == "open"
    assert site(tmp_path / "f", DAY, PAIR, {**GOOD, "by_explanation": True})["explained"] is True
    # A sheet on an incomplete pair does not end the attempts; without a pair after them the site is missing.
    early = {**GOOD, "passes": False}
    assert site(tmp_path / "g", DAY, [capture("2027-01-04", blocked)], early, (False, True))["result"] == "open"
    used = [lost(f"2027-01-0{n}") for n in (1, 2, 3)]
    line = site(tmp_path / "h", used)  # not recorded yet, but it is so
    assert (line["result"], line["reason"], line["attempts"]) == ("missing", "attempts-used-up", 3)


def lines(passing, *others, explained=0):
    plain = {"result": "passes", "reason": None, "explained": False, "redos": 0, "attempts": 1, "contact_days": 1, "own_failures": [], "success": True}
    found = [{**plain, "explained": i < explained} for i in range(passing)] + [{**plain, **o} for o in others]
    return [{**x, "site": f"gate-{i:02d}"} for i, x in enumerate(found, 1)]


FAIL, SILENT = {"result": "does not pass"}, {"result": "SILENT FAILURE"}


def gone(reason):
    return {"result": "missing", "reason": reason}


@pytest.mark.parametrize("found, verdict", [
    (lines(10), "The gate passes"), (lines(9, FAIL), "The gate passes"), (lines(8, FAIL, FAIL), "The gate does not pass"),
    (lines(9, SILENT), "The gate does not pass"),
    (lines(9, gone("attempts-used-up")), "The gate passes"),  # it counts among the 10, as a failure
    (lines(8, FAIL, gone("attempts-used-up")), "The gate does not pass"), (lines(8, FAIL, gone("banner-alternates")), "The gate does not pass"),
    (lines(8, FAIL, gone("robots")), "The gate does not pass"),
    (lines(9, FAIL, gone("cannot-open")), "The gate passes"), (lines(9, FAIL, gone("no-website")), "The gate passes"),  # replaced
    (lines(9, gone("cannot-open")), "No verdict yet (9 sites count, not 10)"), (lines(9), "No verdict yet"), (lines(11), "No verdict yet"),
    (lines(9, {"result": "open"}), "No verdict yet (still open: gate-10)"),
])
def test_when_the_gate_passes(found, verdict):
    assert verdict in " ".join(gate_verdict(found))


@pytest.mark.parametrize("explained, without", [(0, "passes: 10"), (1, "passes: 9"), (2, "does not pass: 8")])
def test_the_gate_without_the_explained_differences(explained, without):
    told = gate_verdict(lines(10, explained=explained))
    assert "The gate passes" in told[1] and told[2] == f"Without the explained differences ({explained} site(s)) the gate {without} of 10."


def test_the_report_counts_and_names_nobody(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(report_module, "folder_of", lambda name: tmp_path / name)
    site(tmp_path / "gate-01", DAY, PAIR, GOOD, redos=1)
    site(tmp_path / "gate-02", [lost("2027-01-01", "browser")], missing="robots")
    site(tmp_path / "gate-03", [lost("2027-01-01", "browser")], missing="banner-alternates")
    (tmp_path / "gate-01" / "address.txt").write_text("https://secret-town.ca", encoding="utf-8")
    assert main(["gate-01", "gate-03"]) == 0
    text = (tmp_path / "reports" / "gate-01-to-gate-03.md").read_text(encoding="utf-8")
    assert text in capsys.readouterr().out and "secret-town" not in text.lower()
    for words in ("redone 1 time", "| gate-01 | passes | 1 | 1 | 0 | no | 1 |", "| gate-02 | missing: robots.txt forbids it | 0 | 1 | 1 | no | 0 |",
                  "## Missing sites: 2", "- banner alternates: 1", "- attempts used up: 0", "did not count as attempts: 2", "- Chrome crashed: 2"):
        assert words in text, words


def test_a_report_on_the_sample_has_no_gate():
    text = report([{**x, "site": x["site"].replace("gate", "sample")} for x in lines(2, gone("no-website"))])
    assert "gate" not in text.lower() and "| sample-01 | captured | 1 |" in text and "- no website of its own: 1" in text


def test_names_from_the_first_to_the_last():
    assert names("gate-09", "gate-11") == ["gate-09", "gate-10", "gate-11"] and len(names("sample-01", "sample-80")) == 80
    for wrong in (("gate-02", "gate-01"), ("gate-01", "sample-02"), ("test-01", "test-02"), ("x", "gate-01")):
        with pytest.raises(NotReady):
            names(*wrong)
    assert main(["gate-02", "gate-01"]) == 1


def test_json_of_a_gate_sheet_from_the_gate_itself_is_understood(tmp_path):
    """The fields this report reads are those the gate sheet writes."""
    from tests import test_real_gate as g
    found, own = None, None
    with pytest.MonkeyPatch.context() as m:
        for module in (g.capture_module, g.gate):
            m.setattr(module, "_today", lambda: g.DAY)
        found, own = g.result(tmp_path)
        assert g.save_result("gate-01", tmp_path, own, g.form(g.GOOD, version=g.version_of(found)))[0]
    assert json.loads((own / "gate.json").read_text(encoding="utf-8"))["by_explanation"] is False
    line = line_of("gate-01", tmp_path)
    assert line["result"] == "passes" and line["attempts"] == 1
