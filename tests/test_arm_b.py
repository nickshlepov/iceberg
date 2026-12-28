"""Arm B, tested through the real OpenAI library with a made-up connection.

No API call and no network: every request ends in a function in this file.
Keys are made up (demo-...).
"""
import base64
import json
from types import SimpleNamespace

import httpx2
import openai
import pytest

from src.arms import arm_a, arm_b
from src.arms.openai_schema import OPENAI_SCHEMA
from src.scoring import score

FINDING = {"issue_type": "R6", "location": "consent_banner", "evidence": ["banner"],
           "statement_kind": "observation", "confidence": 0.9, "explanation": "Example."}
ANSWER = json.dumps({"findings": [FINDING]})
USAGE = {"input_tokens": 1000, "output_tokens": 500, "total_tokens": 1500,
         "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
         "output_tokens_details": {"reasoning_tokens": 300}}


def message(*parts, **changes):
    return {"type": "message", "id": "m", "role": "assistant", "status": "completed", "content": list(parts), **changes}


def text(value):
    return {"type": "output_text", "text": value, "annotations": []}


def response(*output, **changes):
    return {"id": "r", "object": "response", "created_at": 0, "model": "gpt-6.2-sol-served", "status": "completed",
            "output": list(output) or [message(text(ANSWER))], "usage": USAGE, "service_tier": "default",
            "parallel_tool_calls": True, "tool_choice": "auto", "tools": [], "error": None,
            "incomplete_details": None, **changes}


def events(*items):
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in items).encode()


def final(body):
    return {"type": f"response.{body['status']}", "sequence_number": 9, "response": body}


class Broken(httpx2.SyncByteStream):
    """A connection that drops in the middle of the answer."""
    def __iter__(self):
        yield events({"type": "response.created", "sequence_number": 0, "response": response(status="in_progress")})
        raise httpx2.ReadError("dropped")


@pytest.fixture
def runs_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(arm_a, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(arm_a, "load_bundle", lambda site: ('{"made": "up"}', b"made-up png", "0" * 64))
    monkeypatch.setattr(arm_a, "summarize", lambda path: None)
    for name in arm_b.REFUSED_VARIABLES:
        monkeypatch.delenv(name, raising=False)
    return tmp_path / "runs"


@pytest.fixture
def key_file(tmp_path, monkeypatch):
    path = tmp_path / "demo-keys.env"
    path.write_text("ANTHROPIC_API_KEY=demo-first\nOPENAI_API_KEY=demo-second\n", encoding="utf-8")
    monkeypatch.setenv(arm_a.ENV_FILE_VAR, str(path))
    return path


class Api:
    """The made-up OpenAI: keeps the requests, gives the prepared answers."""
    def __init__(self, *answers):
        self.answers, self.requests = list(answers), []

    def __call__(self, request):
        self.requests.append(request)
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, httpx2.Response):
            return answer
        content = {"stream": answer} if isinstance(answer, Broken) else {"content": answer}
        return httpx2.Response(200, headers={"content-type": "text/event-stream", "x-request-id": "demo-id"}, **content)

    def client(self, **options):
        return arm_b.make_client(http_client=httpx2.Client(transport=httpx2.MockTransport(self)), **options)


def run(answer, **options):
    api = Api(events(final(answer)) if isinstance(answer, dict) else answer)
    path = arm_b.run_site(api.client(), "dev-99", **options)
    return json.loads(path.read_text(encoding="utf-8")), api


@pytest.fixture(autouse=True)
def ready(runs_dir, key_file, monkeypatch):
    monkeypatch.setattr("time.sleep", lambda seconds: None)  # the SDK waits between its retries


# ---------------------------------------------------------------- the request

def sent(**options):
    return json.loads(run(response(), **options)[1].requests[0].content)


def arm_a_request():
    kept = {}

    def stream(**request):
        kept.update(request)
        raise FileNotFoundError("nothing is sent")
    arm_a.run_site(SimpleNamespace(messages=SimpleNamespace(stream=stream)), "dev-98")
    return kept


def test_same_instructions_and_evidence_as_arm_a():
    a, b = arm_a_request(), sent()
    assert b["instructions"] == a["system"]
    (turn_a,), (turn_b,) = a["messages"], b["input"]
    assert turn_a["role"] == turn_b["role"] == "user"
    image_a, text_a = turn_a["content"]
    image_b, text_b = turn_b["content"]
    assert (image_b["type"], text_b["type"]) == ("input_image", "input_text")
    assert text_b["text"] == text_a["text"]
    assert image_b["image_url"] == "data:image/png;base64," + image_a["source"]["data"]
    assert base64.b64decode(image_b["image_url"].split(",")[1]) == b"made-up png"


def test_every_setting():
    body = sent()
    del body["instructions"], body["input"]
    assert body.pop("text") == {"format": {"type": "json_schema", "name": "findings", "strict": True,
                                           "schema": OPENAI_SCHEMA}}
    assert body == {"model": "gpt-6.2-sol", "reasoning": {"effort": "high"}, "max_output_tokens": 64_000,
                    "store": False, "service_tier": "default", "prompt_cache_options": {"mode": "explicit"},
                    "stream": True}  # and nothing else: no tools, no fallback model
    assert arm_a_request()["max_tokens"] == 64_000


def test_image_detail_is_high():
    assert sent()["input"][0]["content"][0]["detail"] == "high"


def test_medium_effort_changes_only_the_effort():
    high, medium = sent(), sent(effort="medium")
    assert medium.pop("reasoning") == {"effort": "medium"} and high.pop("reasoning") == {"effort": "high"}
    assert high == medium


# ---------------------------------------------------------------- the log

def test_a_good_answer():
    log, _ = run(response(), run=2)
    assert (log["outcome"], log["findings"], log["error"]) == ("ok", [FINDING], None)
    assert (log["arm"], log["split"], log["run_number"], log["effort"]) == ("B", "dev", 2, "high")
    assert (log["model_requested"], log["model_served"]) == ("gpt-6.2-sol", "gpt-6.2-sol-served")
    assert (log["stop_reason"], log["request_id"], log["service_tier"]) == ("completed", "demo-id", "default")
    assert log["usage"] == {"input_tokens": 1000, "output_tokens": 500, "cache_creation_input_tokens": 0,
                            "cache_read_input_tokens": 0, "reasoning_tokens": 300}
    assert log["raw_response"]["output"][0]["content"][0]["text"] == ANSWER
    assert log["missing"] == [] and log["warnings"] == []


def test_same_fields_as_arm_a_plus_the_tier():
    assert set(run(response())[0]) == arm_a_log_fields() | {"service_tier"}


def arm_a_log_fields():
    def stream(**request):
        raise FileNotFoundError("nothing is sent")
    path = arm_a.run_site(SimpleNamespace(messages=SimpleNamespace(stream=stream)), "dev-98")
    return set(json.loads(path.read_text(encoding="utf-8")))


def test_the_log_names_arm_a_s_prompt_and_rubric():
    log, _ = run(response())
    assert log["prompt"] == {"version": arm_a.PROMPT_VERSION, "sha256": arm_a._sha256(arm_a.PROMPT_FILE)}
    assert log["rubric"]["sha256"] == arm_a._sha256(arm_a.RUBRIC_FILE)


def test_file_name_ends_in_b(runs_dir):
    run(response())
    assert [p.stem[-3:] for p in (runs_dir / "dev-99").iterdir()] == ["Z-B"]


def test_a_missing_detail_does_not_stop_a_run():
    log, _ = run(response(usage={"input_tokens": 1000, "output_tokens": 500, "total_tokens": 1500}))
    assert log["outcome"] == "ok" and "usage.reasoning_tokens" in log["missing"]
    assert log["cost"]["usd"] == pytest.approx(0.007) and log["cost"]["paid_usd"] is None


# ---------------------------------------------------------------- outcomes

BAD = '{"findings": [{"issue_type": "R9"}]}'


@pytest.mark.parametrize("answer, outcome, words", [
    (response(message({"type": "refusal", "refusal": "No."})), "refusal", "No."),
    (response(status="incomplete", incomplete_details={"reason": "content_filter"}), "refusal", "content filter"),
    (response(message(text('{"findings": [')), status="incomplete",
              incomplete_details={"reason": "max_output_tokens"}), "truncated", "64000"),
    # A complete-looking text does not rescue a cut-off answer.
    (response(status="incomplete", incomplete_details={"reason": "max_output_tokens"}), "truncated", "64000"),
    (response(message(text(BAD))), "schema_failure", "R9"),
    (response({"type": "reasoning", "id": "x", "summary": []}), "schema_failure", "JSON"),
    (response(status="incomplete", incomplete_details={"reason": "reasoning_deadline_exceeded"}), "harness_error",
     "reasoning_deadline_exceeded"),
    (response(status="failed", error={"code": "server_error", "message": "Sorry."}), "api_error", "Sorry."),
    (response(status="failed", error={"code": "bio_policy", "message": "Blocked."}), "refusal", "Blocked."),
], ids=["refusal", "content filter", "cut off", "cut off but complete text", "invalid", "no text", "unknown reason",
        "failed", "policy block"])
def test_outcome(answer, outcome, words):
    log, _ = run(answer)
    assert log["outcome"] == outcome and words in log["error"] and log["findings"] is None
    assert log["raw_response"]["status"] == answer["status"] and log["usage"]["output_tokens"] == 500
    assert log["cost"]["usd"] == pytest.approx(0.007)  # billed, so counted
    assert arm_a.has_answer(log)  # and never repeated


def test_a_failed_call_that_used_nothing_may_be_repeated():
    log, _ = run(response(status="failed", usage=None, error={"code": "server_error", "message": "Sorry."}))
    assert log["outcome"] == "api_error" and log["cost"] is None and not arm_a.has_answer(log)


@pytest.mark.parametrize("answer", [
    Broken(),
    events({"type": "error", "sequence_number": 1, "code": "server_error", "message": "Sorry.", "param": None}),
    events({"type": "response.created", "sequence_number": 0, "response": response(status="in_progress")}),
    httpx2.Response(400, json={"error": {"message": "Invalid schema", "type": "invalid_request_error"}}),
], ids=["dropped", "error event", "no end", "request refused"])
def test_no_answer_is_an_api_error(answer):
    log, api = run(answer)
    assert log["outcome"] == "api_error" and log["error"] and log["raw_response"] is None
    assert not arm_a.has_answer(log) and len(api.requests) == 1  # a started answer is not asked for twice


def test_a_changed_bundle_sends_nothing(monkeypatch):
    def changed(site):
        raise arm_a.BundleMismatch("rebuild")
    monkeypatch.setattr(arm_a, "load_bundle", changed)
    log, api = run(response())
    assert log["outcome"] == "bundle_error" and api.requests == []


def test_an_unexpected_error_is_logged(monkeypatch):
    def crash(stream):
        raise RuntimeError("bug")
    monkeypatch.setattr(arm_b, "_final_response", crash)
    assert run(response())[0]["outcome"] == "harness_error"


def test_the_answer_is_on_disk_before_it_is_read(runs_dir, monkeypatch):
    seen = []

    def crash(record, answer):
        seen.append(json.loads(next((runs_dir / "dev-99").iterdir()).read_text(encoding="utf-8")))
        raise RuntimeError("bug")
    monkeypatch.setattr(arm_b, "_read_answer", crash)
    log, _ = run(response())
    for saved in (seen[0], log):
        assert saved["raw_response"]["output"][0]["content"][0]["text"] == ANSWER
        assert saved["usage"]["output_tokens"] == 500
    assert log["outcome"] == "harness_error"


def test_only_the_final_text_is_read():
    answer = response(message(text("Working on it."), phase="commentary"), message(text(ANSWER)),
                      message(text("Done."), phase="commentary"))
    assert run(answer)[0]["outcome"] == "ok"


def test_an_answer_that_only_came_in_parts_is_put_together():
    body = response()
    body["output"] = None
    part = {"type": "response.output_item.done", "sequence_number": 1, "output_index": 0, "item": message(text(ANSWER))}
    log, _ = run(events(part, final(body)))
    assert log["outcome"] == "ok" and log["raw_response"]["output"][0]["content"][0]["text"] == ANSWER


# ---------------------------------------------------------------- cost

def usage(read, written):
    return {"input_tokens": 100_000, "output_tokens": 10_000, "cache_read_input_tokens": read,
            "cache_creation_input_tokens": written}


@pytest.mark.parametrize("read, written, paid", [
    (0, 0, 0.30), (100_000, 0, 0.11), (0, 100_000, 0.35), (50_000, 20_000, 0.215),
])
def test_cost(read, written, paid):
    result = arm_b.cost(usage(read, written))
    assert result["usd"] == pytest.approx(0.30) and result["paid_usd"] == pytest.approx(paid)


def test_equal_amounts_are_exactly_equal():
    # The scorer compares them, so rounding must not make them differ.
    for tokens in range(0, 40_000, 7):
        result = arm_b.cost(dict(usage(0, 0), input_tokens=tokens, output_tokens=3 * tokens))
        assert result["usd"] == result["paid_usd"]


def test_another_price_tier_is_noted():
    log, _ = run(response(service_tier="priority"))
    assert log["cost"]["paid_usd"] is None and "priority" in log["warnings"][0] and log["outcome"] == "ok"


@pytest.mark.parametrize("cost, words", [
    ({"usd": 0.3, "paid_usd": 0.35}, "was $0.3500"), ({"usd": 0.3, "paid_usd": None}, "is unknown"),
    ({"usd": 0.3, "paid_usd": 0.3}, None), ({"usd": 0.3}, None), (None, None),
])
def test_the_scorer_notes_a_difference(cost, words):
    notes = score._paid_note({"cost": cost})
    assert (words in notes[0]) if words else notes == []


# ---------------------------------------------------------------- key, address, retries

def test_only_the_openai_key_goes_to_openai_s_address(monkeypatch):
    monkeypatch.setenv("OPENAI_BASE_URL", "https://elsewhere.invalid/v1")
    monkeypatch.setenv("OPENAI_API_KEY", "demo-from-environment")
    monkeypatch.setenv("OPENAI_ADMIN_KEY", "demo-admin")
    request = run(response())[1].requests[0]
    assert str(request.url) == "https://api.openai.com/v1/responses"
    assert request.headers["authorization"] == "Bearer demo-second"
    everything = str(dict(request.headers)) + request.content.decode()
    for other in ("demo-first", "demo-from-environment", "demo-admin"):
        assert other not in everything


@pytest.mark.parametrize("name", ["OPENAI_CUSTOM_HEADERS", "OPENAI_ORG_ID", "OPENAI_PROJECT_ID"])
def test_variables_that_would_change_the_call_stop_it(monkeypatch, name):
    monkeypatch.setenv(name, "demo-value")
    with pytest.raises(SystemExit) as stop:
        arm_b.make_client()
    assert name in str(stop.value) and "demo-value" not in str(stop.value)


@pytest.mark.parametrize("line", ["", "OPENAI_API_KEY=\n"], ids=["no line", "empty line"])
def test_without_its_own_key_arm_b_stops(key_file, line):
    key_file.write_text("ANTHROPIC_API_KEY=demo-first\n" + line, encoding="utf-8")
    with pytest.raises(SystemExit) as stop:
        arm_b.make_client()
    assert "OPENAI_API_KEY" in str(stop.value)
    assert "demo-" not in str(stop.value) and str(key_file.parent) not in str(stop.value)


@pytest.mark.parametrize("status, message", [
    (401, "Incorrect API key provided: demo-se**ond."), (403, "The key sk-demo-second may not do this."),
])
def test_an_error_never_shows_the_key(runs_dir, status, message):
    log, _ = run(httpx2.Response(status, json={"error": {"message": message, "type": "x", "code": "invalid_api_key"}}))
    assert log["outcome"] == "api_error"
    on_disk = next((runs_dir / "dev-99").iterdir()).read_text(encoding="utf-8")
    assert "demo-se" not in on_disk


def test_the_library_tries_three_times_at_most():
    log, api = run(httpx2.Response(500, json={"error": {"message": "Sorry."}}))
    assert log["outcome"] == "api_error" and len(api.requests) == 3


def test_an_answer_after_a_retry_counts():
    api = Api(httpx2.Response(503, json={}), events(final(response())))
    path = arm_b.run_site(api.client(), "dev-99")
    assert json.loads(path.read_text(encoding="utf-8"))["outcome"] == "ok" and len(api.requests) == 2


def test_both_libraries_have_the_same_retries_and_time_limit():
    import anthropic
    a, b = anthropic.Anthropic(api_key="demo-first"), Api(b"").client()
    assert a.max_retries == b.max_retries == 2
    assert a.timeout == b.timeout == openai.DEFAULT_TIMEOUT


# ---------------------------------------------------------------- command line

@pytest.fixture
def api(monkeypatch):
    made = Api(events(final(response())))
    client = made.client()
    monkeypatch.setattr(arm_b, "make_client", lambda: client)
    return made


def test_command_line(api, runs_dir):
    assert arm_b.main(["dev-99", "--effort", "medium", "--run", "1"]) == 0
    log = json.loads(next((runs_dir / "dev-99").iterdir()).read_text(encoding="utf-8"))
    assert (log["effort"], log["run_number"]) == ("medium", 1)


def test_a_finished_numbered_run_is_not_sent_again(api, runs_dir):
    arm_b.main(["dev-99", "--run", "1"])
    with pytest.raises(SystemExit, match="dev-99: already complete"):
        arm_b.main(["dev-98", "dev-99", "--run", "1"])
    assert len(api.requests) == 1
    # Arm A's run 1 is a different run and is not blocked by arm B's.
    arm_a.check_numbered_run("A", ["dev-99"], 1, arm_a.run_settings("high"))


def test_the_scorer_reads_arm_b_s_logs(api, runs_dir, tmp_path):
    arm_b.main(["dev-99", "--run", "1"])
    keys = tmp_path / "keys"
    keys.mkdir()
    (keys / "dev-99.json").write_text(json.dumps({
        "site_id": "dev-99", "key_version": "made-up", "written": "x",
        "issues": [{"id": "P1", "issue_type": "R6", "location": "consent_banner"}]}), encoding="utf-8")
    result = score.run_numbered(keys, "B", [1], effort="high", runs_dir=runs_dir)
    assert result.mean_f1 == 1
    assert "amount paid" not in score.render_runs(result, keys)
