"""Scoring several numbered runs per site (arm B plan, step 2).

Made-up sites, keys and logs only. Each made-up site has planted problems on
the cookies p1, p2, ... and one decoy, the cookie "decoy".
"""
import json
from fractions import Fraction

import pytest

from src.scoring import score
from src.scoring.score import exact_f1, latest_log, render_runs, run, run_numbered

SETTINGS = {"arm": "A", "effort": "high", "model_requested": "m-1", "model_served": "m-1",
            "prompt": {"version": "p@1", "sha256": "p"}, "rubric": {"version": "r@1", "sha256": "r"},
            "bundle_sha256": "b", "cost": {"usd": 0.10}, "seconds": 1.0,
            "usage": {"input_tokens": 10, "output_tokens": 5}}
NO_ANSWER = {"outcome": "api_error", "findings": None, "usage": None, "cost": None, "model_served": None}


def cookies(*names):
    return [{"issue_type": "R4", "location": {"kind": "cookie", "name": n}} for n in names]


class World:
    """A folder with keys and a folder with run logs."""
    def __init__(self, folder):
        self.keys, self.runs, self.clock = folder / "keys", folder / "runs", 0
        self.keys.mkdir()

    def key(self, site, planted):
        issues = [{"id": f"P{n}", "issue_type": "R4", "location": {"kind": "cookie", "name": f"p{n}"}}
                  for n in range(1, planted + 1)]
        decoys = [{"id": "D1", "issue_types": ["R4"], "location": {"kind": "cookie", "name": "decoy"}}]
        (self.keys / f"{site}.json").write_text(json.dumps(
            {"site_id": site, "key_version": "k@1", "written": "x", "issues": issues, "decoys": decoys}), encoding="utf-8")

    def log(self, site, number, *found, **changes):
        self.clock += 1
        folder = self.runs / site
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"2026-12-28T10{self.clock:04}Z.json"
        path.write_text(json.dumps({**SETTINGS, "site_id": site, "run_number": number, "outcome": "ok",
                                    "findings": cookies(*found), **changes}), encoding="utf-8")
        return path.name

    def score(self, numbers=(1, 2), effort="high", **options):
        return run_numbered(self.keys, "A", list(numbers), effort=effort, runs_dir=self.runs, **options)

    def form(self, *args, **options):
        return render_runs(self.score(*args, **options), self.keys)


@pytest.fixture
def world(tmp_path):
    w = World(tmp_path)
    w.key("demo-01", 2)
    w.key("demo-02", 2)
    return w


def full_run(world, number):
    """A run that finds everything on both sites."""
    world.log("demo-01", number, "p1", "p2")
    world.log("demo-02", number, "p1", "p2")


# ---------------------------------------------------------------- the average

def test_f1_is_computed_per_run_then_averaged(world):
    full_run(world, 1)
    world.log("demo-01", 2, "p1")   # run 2: 1 hit, 1 false alarm on the decoy, 3 misses
    world.log("demo-02", 2, "decoy")
    result = world.score()
    assert [r.f1 for r in result.runs] == [1, Fraction(2, 6)]
    assert result.mean_f1 == Fraction(2, 3)  # not the pooled value over both runs, 10/14
    assert [r.false_signal_rate for r in result.runs] == [0, Fraction(1, 2)]
    assert result.mean_false_signal_rate == Fraction(1, 4)
    form = render_runs(result, world.keys)
    assert "Mean F1: 0.6667" in form and "0.3333" in form
    assert "Mean false-signal rate: 0.25" in form and "above the 20% limit" in form


@pytest.mark.parametrize("numbers", [(1,), (1, 2, 3, 4, 5)])
def test_any_number_of_runs(world, numbers):
    for n in numbers:
        full_run(world, n)
    result = world.score(numbers)
    assert result.mean_f1 == 1 and len(result.runs) == len(numbers)


def test_the_form_names_the_log_of_every_run(world):
    names = [world.log(site, n) for n in (1, 2) for site in ("demo-01", "demo-02")]
    form = world.form()
    for name in names:
        assert name in form


def test_cost_per_run_and_over_all_runs(world):
    full_run(world, 1)
    full_run(world, 2)
    form = world.form()
    assert "$0.2000" in form and "$0.4000" in form


def test_a_run_that_finds_nothing_counts_as_zero(world):
    full_run(world, 1)
    world.log("demo-01", 2)
    world.log("demo-02", 2)
    result = world.score()
    assert result.runs[1].f1 == 0 and result.mean_f1 == Fraction(1, 2)


def test_f1_without_planted_problems_is_not_a_number(world):
    assert exact_f1(0, 0, 0) is None and exact_f1(0, 3, 0) is None
    assert exact_f1(0, 0, 2) == 0


# ---------------------------------------------------------------- the 0.95 line

def one_run_with_f1(tmp_path, hits, planted):
    """No false alarms, so F1 = 2 * hits / (hits + planted)."""
    world = World(tmp_path)
    world.key("demo-01", planted)
    world.log("demo-01", 1, *[f"p{n}" for n in range(1, hits + 1)])
    return world.score((1,))


@pytest.mark.parametrize("hits, planted, mean, above", [
    (19, 21, Fraction(95, 100), False),        # exactly 0.95: not above
    (39, 43, Fraction(78, 82), True),          # 0.9512..., shown as 0.95 with two decimals
    (29, 32, Fraction(58, 61), True),          # 0.9508...
    (9, 10, Fraction(18, 19), False),          # 0.9474...
    (28, 31, Fraction(56, 59), False),         # 0.9492..., would round up to 0.95
])
def test_the_line_uses_the_unrounded_mean(tmp_path, hits, planted, mean, above):
    result = one_run_with_f1(tmp_path, hits, planted)
    assert result.mean_f1 == mean
    form = render_runs(result, tmp_path)
    assert ("above 0.95" in form) and (("not above 0.95" in form) is not above)


@pytest.mark.parametrize("mean, words", [
    (Fraction(951, 1000), "0.9510: above 0.95"),
    (Fraction(95, 100), "0.9500: not above 0.95"),
    (Fraction(95, 100) + Fraction(1, 10**9), "0.9500: above 0.95"),
    (Fraction(95, 100) - Fraction(1, 10**9), "0.9500: not above 0.95"),
])
def test_line_just_beside_the_limit(mean, words):
    assert words in score.f1_line(mean)


def test_the_mean_of_three_runs_of_exactly_0_95_is_not_above(tmp_path):
    # As ordinary computer numbers this kind of mean can end just beside 0.95.
    world = World(tmp_path)
    world.key("demo-01", 21)
    for n in (1, 2, 3):
        world.log("demo-01", n, *[f"p{i}" for i in range(1, 20)])
    assert "not above 0.95" in world.form((1, 2, 3))


def test_a_subset_of_types_gets_no_line(world):
    full_run(world, 1)
    form = world.form((1,), types=["R4"])
    assert "subset" in form and "0.95" not in form


# ---------------------------------------------------------------- failed and missing runs

@pytest.mark.parametrize("outcome", ["schema_failure", "refusal", "truncated", "harness_error"])
def test_a_failed_run_counts_as_misses_and_is_left_out_of_the_rate(world, outcome):
    world.log("demo-01", 1, outcome=outcome, findings=None)
    world.log("demo-02", 1, "p1", "p2", "decoy")
    result = world.score((1,))
    assert result.runs[0].f1 == Fraction(4, 7)  # TP 2, FP 1, FN 2
    assert result.runs[0].false_signal_rate == 1  # demo-02 alone
    assert result.failed == 1 and f"failed ({outcome})" in render_runs(result, world.keys)


def test_a_try_without_an_answer_then_an_answer(world):
    lost = world.log("demo-01", 1, **NO_ANSWER)
    kept = world.log("demo-01", 1, "p1", "p2")
    world.log("demo-02", 1, "p1", "p2")
    result = world.score((1,))
    assert result.mean_f1 == 1 and result.failed == 0
    form = render_runs(result, world.keys)
    row = next(line for line in form.splitlines() if kept in line)
    assert " 2 " in row and any(lost in line and "no answer" in line for line in form.splitlines())


def test_three_tries_without_an_answer_are_a_failed_run(world):
    for _ in range(3):
        world.log("demo-01", 1, **NO_ANSWER)
    world.log("demo-02", 1, "p1", "p2")
    result = world.score((1,))
    assert result.failed == 1 and result.mean_f1 == Fraction(4, 6)


def test_an_answer_after_three_lost_tries_does_not_count(world):
    for _ in range(3):
        world.log("demo-01", 1, **NO_ANSWER)
    late = world.log("demo-01", 1, "p1", "p2")
    world.log("demo-02", 1, "p1", "p2")
    result = world.score((1,))
    assert result.failed == 1 and result.mean_f1 == Fraction(4, 6)
    assert any(late in line and "not counted" in line for line in render_runs(result, world.keys).splitlines())


@pytest.mark.parametrize("tries", [0, 1, 2])
def test_no_mean_until_every_run_is_complete(world, tries):
    full_run(world, 1)
    world.log("demo-02", 2, "p1", "p2")
    for _ in range(tries):
        world.log("demo-01", 2, **NO_ANSWER)
    result = world.score()
    assert result.mean_f1 is None and result.mean_false_signal_rate is None
    form = render_runs(result, world.keys)
    assert "run 2: demo-01" in form and "0.95" not in form and "Mean F1: none" in form
    assert result.runs[0].f1 == 1 and result.runs[1].f1 is None


def test_a_named_site_without_a_key_gives_no_mean(world):
    full_run(world, 1)
    result = world.score((1,), sites=["demo-01", "demo-02", "demo-03"])
    assert result.mean_f1 is None and "demo-03" in render_runs(result, world.keys)


def five_sites(tmp_path, failed):
    """Five sites, two runs; `failed` lists the (run, site number) that failed."""
    world = World(tmp_path)
    for s in range(1, 6):
        world.key(f"demo-{s}", 1)
        for n in (1, 2):
            world.log(f"demo-{s}", n, "p1", **({"outcome": "refusal", "findings": None} if (n, s) in failed else {}))
    return world


def test_unreliable_is_counted_over_all_runs_together(tmp_path):
    # 1 of 5 failed in run 1 is 20% of that run, but 1 of 10 over the arm.
    result = five_sites(tmp_path, {(1, 1)}).score()
    assert (result.failed, result.total) == (1, 10) and not result.unreliable
    form = render_runs(result, tmp_path)
    assert "1 of 10" in form and "UNRELIABLE" not in form


def test_unreliable_from_exactly_20_percent(tmp_path):
    result = five_sites(tmp_path, {(1, 1), (1, 2)}).score()  # 2 of 10, both in run 1
    assert result.unreliable and "UNRELIABLE" in render_runs(result, tmp_path)


# ---------------------------------------------------------------- which logs count

def refused(world, *args, **options):
    with pytest.raises(SystemExit) as stop:
        world.score(*args, **options)
    return str(stop.value)


def test_two_complete_logs_with_one_number_are_refused(world):
    full_run(world, 1)
    second = world.log("demo-01", 1, "p1")
    message = refused(world, (1,))
    assert second in message and "2026-12-28T100001Z.json" in message


def test_older_logs_without_a_number_are_never_used(world):
    world.log("demo-01", None, "decoy")
    old = json.loads(json.dumps({**SETTINGS, "site_id": "demo-02", "outcome": "ok", "findings": []}))
    (world.runs / "demo-02").mkdir()
    (world.runs / "demo-02" / "2026-12-13T100000Z.json").write_text(json.dumps(old), encoding="utf-8")  # no such field
    assert world.score((1,)).mean_f1 is None  # they do not stand in for a missing run
    full_run(world, 1)
    result = world.score((1,))
    assert result.mean_f1 == 1 and "without a run number, not used: 2" in render_runs(result, world.keys)


def test_other_run_numbers_are_mentioned(world):
    for n in (1, 2, 3):
        full_run(world, n)
    assert "not scored here: 3" in world.form((1, 2))


def test_an_unreadable_log_is_refused(world):
    full_run(world, 1)
    (world.runs / "demo-01" / "2026-12-28T999999Z.json").write_text("{", encoding="utf-8")
    assert "2026-12-28T999999Z.json" in refused(world, (1,))


@pytest.mark.parametrize("field, changes", [
    ("model", {"model_requested": "m-2"}),  # the answering model is checked on its own, next line
    ("answering model", {"model_served": "m-1-new"}),
    ("prompt", {"prompt": {"version": "p@1", "sha256": "other"}}),
    ("rubric", {"rubric": {"version": "r@2", "sha256": "other"}}),
])
def test_runs_with_different_settings_are_refused(world, field, changes):
    full_run(world, 1)
    world.log("demo-01", 2, "p1", "p2")
    world.log("demo-02", 2, "p1", "p2", **changes)
    message = refused(world)
    assert f"differ in {field} (" in message and "demo-02" in message


def test_a_changed_bundle_is_refused_per_site(world):
    world.log("demo-01", 1, bundle_sha256="b1")
    world.log("demo-02", 1, bundle_sha256="b2")
    world.score((1,))  # two sites have two bundles: fine
    world.log("demo-01", 2, bundle_sha256="b1")
    world.log("demo-02", 2, bundle_sha256="b3")
    message = refused(world)
    assert "bundle" in message and "demo-02" in message


def test_the_other_arm_is_not_counted(world):
    full_run(world, 1)
    world.log("demo-01", 1, arm="B")
    assert world.score((1,)).mean_f1 == 1


@pytest.mark.parametrize("arguments, words", [
    (dict(arm="baseline", numbers=[1], types=["R4", "R5", "R6"]), "baseline"),
    (dict(arm="A", numbers=[1, 1]), "more than once"),
    (dict(arm="A", numbers=[1], sites=["demo-01", "demo-01"]), "more than once"),
])
def test_requests_that_make_no_sense_are_refused(world, arguments, words):
    with pytest.raises(SystemExit, match=words):
        run_numbered(world.keys, runs_dir=world.runs, **arguments)


# ---------------------------------------------------------------- effort

def two_efforts(world, number):
    for site in ("demo-01", "demo-02"):
        world.log(site, number, "p1", "p2")
        world.log(site, number, "p1", effort="medium")


def test_effort_picks_the_numbered_runs(world):
    two_efforts(world, 1)
    assert world.score((1,), effort="high").mean_f1 == 1
    assert world.score((1,), effort="medium").mean_f1 == Fraction(4, 6)


def test_numbered_runs_of_both_efforts_are_refused_without_a_choice(world):
    two_efforts(world, 1)
    message = refused(world, (1,), effort=None)
    assert "effort" in message and "high: demo-01, demo-02" in message and "medium: demo-01, demo-02" in message


def test_effort_picks_the_latest_log_without_run_numbers(world):
    two_efforts(world, None)
    high, _, _ = run(world.keys, "A", runs_dir=world.runs, effort="high")
    assert [len(s.hits) for s in high] == [2, 2]
    assert json.loads(latest_log("A", "demo-01", world.runs).read_text(encoding="utf-8"))["effort"] == "medium"


def test_mixed_effort_is_refused_without_run_numbers(world):
    world.log("demo-01", None, effort="high")
    world.log("demo-02", None, effort="medium")
    with pytest.raises(SystemExit, match="different effort.*high: demo-01; medium: demo-02"):
        run(world.keys, "A", runs_dir=world.runs)


def test_a_named_log_with_another_effort_is_refused(world):
    name = world.log("demo-01", None, effort="medium")
    with pytest.raises(SystemExit, match="medium"):
        run(world.keys, "A", run_files=[world.runs / "demo-01" / name], effort="high")


# ---------------------------------------------------------------- the form and the command line

def test_f1_has_four_decimals_in_the_form_for_one_run(world):
    world.log("demo-01", None, "p1")
    world.log("demo-02", None, "p1", "p2")
    scores, keys, notes = run(world.keys, "A", runs_dir=world.runs)
    assert "precision 1.00, recall 0.75, F1 0.8571 (pooled" in score.render("A", scores, keys, "keys/", notes)


def test_details_only_when_asked(world):
    full_run(world, 1)
    world.log("demo-01", 2, "p1")
    world.log("demo-02", 2, "p1", "p2")
    result = world.score()
    assert "missed P2" not in render_runs(result, world.keys)
    assert "missed P2" in render_runs(result, world.keys, details=True)


def test_command_line(world, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(score, "RUNS_DIR", world.runs)
    full_run(world, 1)
    full_run(world, 2)
    out = tmp_path / "form.md"
    base = ["--keys", str(world.keys), "--arm", "A", "--effort", "high", "--out", str(out)]
    score.main([*base, "--run-numbers", "1", "2"])
    assert "Mean F1: 1.0000" in capsys.readouterr().out and "Mean F1: 1.0000" in out.read_text(encoding="utf-8")
    score.main(base)  # without run numbers: the form for one run per site, as before
    assert "Totals: precision 1.00, recall 1.00, F1 1.0000" in capsys.readouterr().out


def test_run_numbers_and_named_logs_do_not_go_together(world):
    name = world.log("demo-01", 1)
    with pytest.raises(SystemExit):
        score.main(["--keys", str(world.keys), "--arm", "A", "--run-numbers", "1",
                    "--runs", str(world.runs / "demo-01" / name)])
