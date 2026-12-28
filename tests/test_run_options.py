"""Effort, run numbers, key names and site labels (arm B plan, step 1).

No API call: the client is made up, and so are the keys (demo-...).
"""
import hashlib
import json
from types import SimpleNamespace

import pytest

from src.arms import arm_a
from src.arms.labels import split_of
from src.baseline import run as baseline

ANSWER = '{"findings": []}'


class FakeMessage(SimpleNamespace):
    def model_dump(self, mode="json"):
        return {"content": [{"type": "text", "text": ANSWER}]}


class FakeStream:
    request_id = "demo-request"

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def get_final_message(self):
        return FakeMessage(content=[SimpleNamespace(type="text", text=ANSWER)], stop_reason="end_turn",
                           model=arm_a.MODEL, usage=SimpleNamespace(input_tokens=1000, output_tokens=500))


class FakeClient:
    """Keeps every request it is asked to send."""
    def __init__(self):
        self.requests = []
        self.messages = SimpleNamespace(stream=self._stream)

    def _stream(self, **request):
        self.requests.append(request)
        return FakeStream()


@pytest.fixture
def runs_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(arm_a, "RUNS_DIR", tmp_path)
    monkeypatch.setattr(arm_a, "load_bundle", lambda site: ('{"made": "up"}', b"made-up png", "0" * 64))
    return tmp_path


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- arm A's request

# Fingerprint of the request the code built before effort became an option
# (28 December 2026). The instructions are made up here, so that an approved
# new rubric does not break this test; the real files are checked below.
REQUEST_BEFORE = "db48c416b14324456228cd29bcd2c93aa4e48c41003c4d8ef873e0592a11f10a"


def fingerprint(request):
    return hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()


def test_default_request_is_the_same_as_before(runs_dir, monkeypatch):
    monkeypatch.setattr(arm_a, "system_prompt", lambda: "Made-up instructions.")
    client = FakeClient()
    arm_a.run_site(client, "dev-99")
    arm_a.run_site(client, "dev-99", run=1)  # a run number goes into the log, not to the model
    assert [fingerprint(r) for r in client.requests] == [REQUEST_BEFORE] * 2


def test_instructions_are_the_prompt_file_and_the_rubric_file(runs_dir):
    client = FakeClient()
    arm_a.run_site(client, "dev-99")
    assert client.requests[0]["system"] == (arm_a.PROMPT_FILE.read_text(encoding="utf-8") + "\n\n"
                                            + arm_a.RUBRIC_FILE.read_text(encoding="utf-8"))


def test_medium_effort_changes_only_the_effort(runs_dir):
    client = FakeClient()
    high = read(arm_a.run_site(client, "dev-98"))
    medium = read(arm_a.run_site(client, "dev-99", effort="medium"))
    assert (high["effort"], medium["effort"]) == ("high", "medium")
    first, second = client.requests
    assert second["output_config"].pop("effort") == "medium" and first["output_config"].pop("effort") == "high"
    assert first == second


# ---------------------------------------------------------------- run numbers

def test_run_number_is_in_the_log(runs_dir):
    assert read(arm_a.run_site(FakeClient(), "dev-98", run=2))["run_number"] == 2
    assert read(arm_a.run_site(FakeClient(), "dev-99"))["run_number"] is None


def save(runs_dir, site, n, **changes):
    """A made-up log of run 1 with today's settings, unless changed."""
    log = {"arm": "A", "site_id": site, "run_number": 1, "effort": "high", "model_requested": arm_a.MODEL,
           "prompt": {"sha256": arm_a._sha256(arm_a.PROMPT_FILE)},
           "rubric": {"sha256": arm_a._sha256(arm_a.RUBRIC_FILE)},
           "outcome": "ok", "usage": {"input_tokens": 1}, **changes}
    (runs_dir / site).mkdir(exist_ok=True)
    (runs_dir / site / f"2026-12-28T10000{n}Z.json").write_text(json.dumps(log), encoding="utf-8")


NO_ANSWER = {"outcome": "api_error", "usage": None}


def check(sites=("dev-98", "dev-99"), run=1, effort="high"):
    arm_a.check_numbered_run("A", list(sites), run, arm_a.run_settings(effort))


@pytest.mark.parametrize("changes", [
    {}, {"outcome": "schema_failure"}, {"outcome": "refusal"}, {"outcome": "truncated"},
    {"outcome": "harness_error"},  # an answer came back and was billed, so it is not repeated
], ids=lambda c: c.get("outcome", "ok"))
def test_a_run_with_an_answer_is_not_started_again(runs_dir, changes):
    save(runs_dir, "dev-99", 1, **changes)
    with pytest.raises(SystemExit, match="dev-99.*2026-12-28T100001Z.json"):
        check()


@pytest.mark.parametrize("changes", [
    {"run_number": 2}, {"run_number": None}, {"arm": "B"}, {"effort": "medium"}, {"model_requested": "other"},
    {"prompt": {"sha256": "x"}}, {"rubric": {"sha256": "x"}},
], ids=lambda c: next(iter(c)))
def test_other_runs_do_not_block(runs_dir, changes):
    save(runs_dir, "dev-99", 1, **changes)
    check()


def test_three_tries_without_an_answer_are_the_limit(runs_dir):
    save(runs_dir, "dev-99", 1, **NO_ANSWER)
    save(runs_dir, "dev-99", 2, **NO_ANSWER)
    check()  # the third try is allowed
    save(runs_dir, "dev-99", 3, **NO_ANSWER)
    with pytest.raises(SystemExit, match="dev-99.*3 tries"):
        check()


def test_a_site_named_twice_is_refused(runs_dir):
    with pytest.raises(SystemExit, match="dev-99"):
        check(["dev-99", "dev-99"])


def test_an_unreadable_log_stops_a_numbered_run(runs_dir):
    # It could be the completed run, so going on could pay twice.
    (runs_dir / "dev-99").mkdir()
    (runs_dir / "dev-99" / "2026-12-28T100001Z.json").write_text("{", encoding="utf-8")
    with pytest.raises(SystemExit, match="2026-12-28T100001Z.json"):
        check()


# ---------------------------------------------------------------- command line

@pytest.fixture
def client(runs_dir, monkeypatch):
    made = FakeClient()
    monkeypatch.setattr(arm_a, "make_client", lambda: made)
    monkeypatch.setattr(arm_a, "summarize", lambda path: None)
    return made


def test_command_line_passes_effort_and_run_number_on(client, runs_dir):
    assert arm_a.main(["dev-99", "--effort", "medium", "--run", "1"]) == 0
    log = read(next((runs_dir / "dev-99").glob("*.json")))
    assert (log["effort"], log["run_number"]) == ("medium", 1)


def test_command_line_defaults(client, runs_dir):
    assert arm_a.main(["dev-99"]) == 0
    log = read(next((runs_dir / "dev-99").glob("*.json")))
    assert (log["effort"], log["run_number"]) == ("high", None)


def test_nothing_is_sent_if_one_of_the_sites_is_complete(client, runs_dir):
    save(runs_dir, "dev-99", 1)
    with pytest.raises(SystemExit, match="dev-99"):
        arm_a.main(["dev-98", "dev-99", "--run", "1"])
    assert client.requests == [] and not (runs_dir / "dev-98").exists()


@pytest.mark.parametrize("words", [["--effort", "low"], ["--run", "0"], ["--run", "-1"], ["--run", "one"]],
                         ids=" ".join)
def test_other_values_are_refused(client, words):
    with pytest.raises(SystemExit):
        arm_a.main(["dev-99", *words])
    assert client.requests == []


# ---------------------------------------------------------------- key names

BOTH_KEYS = "ANTHROPIC_API_KEY=demo-first\nOPENAI_API_KEY=demo-second\n"


@pytest.fixture
def key_file(tmp_path, monkeypatch):
    def write(text):
        path = tmp_path / "demo-keys.env"
        path.write_text(text, encoding="utf-8")
        monkeypatch.setenv(arm_a.ENV_FILE_VAR, str(path))
    return write


def test_each_name_gets_its_own_key(key_file):
    key_file(BOTH_KEYS)
    assert arm_a.read_api_key() == "demo-first"
    assert arm_a.read_api_key("OPENAI_API_KEY") == "demo-second"


@pytest.mark.parametrize("text", ["ANTHROPIC_API_KEY=demo-first\n", "ANTHROPIC_API_KEY=demo-first\nOPENAI_API_KEY=\n"],
                         ids=["no line", "empty line"])
def test_the_other_key_never_stands_in(key_file, tmp_path, text):
    key_file(text)
    with pytest.raises(SystemExit) as stop:
        arm_a.read_api_key("OPENAI_API_KEY")
    message = str(stop.value.code)
    assert "OPENAI_API_KEY" in message and "demo-" not in message and str(tmp_path) not in message


# ---------------------------------------------------------------- site labels

@pytest.mark.parametrize("site, label", [
    ("dev-01", "dev"), ("pre-01", "pretest"), ("test-01", "test"),
    ("demo-01", "unknown"), ("pretest-01", "unknown"), ("dev01", "unknown"),
])
def test_label(site, label):
    assert split_of(site) == label


# No pretest or test site is used here: only the made-up name reaches the log.
@pytest.mark.parametrize("site, label", [("dev-99", "dev"), ("pre-99", "pretest"), ("test-99", "test")])
def test_both_logs_use_the_label(runs_dir, monkeypatch, site, label):
    assert read(arm_a.run_site(FakeClient(), site))["split"] == label
    monkeypatch.setattr(baseline, "RUNS_DIR", runs_dir / "baseline")
    monkeypatch.setattr(baseline, "BUNDLES_DIR", runs_dir / "no-bundles")  # no evidence, so the log ends as an error
    assert read(baseline.run_site(site))["split"] == label
