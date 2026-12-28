"""Arm B: one OpenAI agent doing exactly arm A's job (plan: "The three arms").

Usage, from the repository root:
    python -m src.arms.arm_b dev-01 dev-02 [--effort medium|high] [--run N]

The model is meant to be the one difference between the arms. The prompt, the
rubric, the evidence, the checks, the key file and the log format are arm A's
own functions, imported and never copied; the answer format is arm A's schema
in the form OpenAI accepts (openai_schema.py).

Every run is logged to runs/arms/<site>/<UTC time>-B.json, with arm A's
outcome names. As in arm A, nothing is repaired or repeated here except by the
SDK's own retries, and no other model steps in.

The API key (OPENAI_API_KEY) is read from the key file named by the
environment variable ICEBERG_ENV_FILE and never printed or logged.
"""
import argparse
import json
import os
import re
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from src.arms import arm_a
from src.arms.arm_a import EFFORT, EFFORTS, MAX_TOKENS, PROMPT_FILE, PROMPT_VERSION, _optional, _sha256, _write
from src.arms.findings import SCHEMA_VERSION, SchemaFailure, validate
from src.arms.labels import split_of
from src.arms.openai_schema import OPENAI_SCHEMA
from src.rubric import RUBRIC_FILE, RUBRIC_VERSION

ARM = "B"
MODEL = "gpt-6.2-sol"  # OpenAI lists no fixed version, so the log records which model answered
BASE_URL = "https://api.openai.com/v1"  # fixed, so no environment variable can send the key elsewhere
IMAGE_DETAIL = "high"  # the banner screenshots are small enough to be sent whole
SERVICE_TIER = "default"  # standard price; "auto" would follow a setting in the account

PRICING = {
    "input_usd_per_mtok": 2.0,
    "output_usd_per_mtok": 10.0,
    "cached_input_usd_per_mtok": 0.10,
    "cache_write_usd_per_mtok": 2.50,
    "source": "https://developers.openai.com/api/docs/pricing",
    "accessed": "2026-12-28",
}

# The SDK would silently use these to change where the call goes or what is sent.
REFUSED_VARIABLES = ["OPENAI_CUSTOM_HEADERS", "OPENAI_ORG_ID", "OPENAI_PROJECT_ID"]

# A failed response with one of these codes is a block by policy: a refusal, not a technical error.
POLICY_CODES = {"bio_policy", "misalignment_policy_violation", "image_content_policy_violation"}


class NoFinalAnswer(Exception):
    """The stream reported an error or ended without a final response."""


def cost(usage: dict) -> dict | None:
    """usd: everything at plain list price, comparable with arm A. paid_usd:
    our calculation with the reported cache tokens, which OpenAI includes in
    input_tokens. The two are equal as long as caching is off."""
    tokens_in, tokens_out = usage["input_tokens"], usage["output_tokens"]
    if tokens_in is None or tokens_out is None:
        return None
    price = lambda name: PRICING[f"{name}_usd_per_mtok"] / 1e6
    read, written = usage["cache_read_input_tokens"], usage["cache_creation_input_tokens"]
    paid = None
    if read is not None and written is not None:
        paid = round((tokens_in - read - written) * price("input") + read * price("cached_input")
                     + written * price("cache_write") + tokens_out * price("output"), 6)
    return {"usd": round(tokens_in * price("input") + tokens_out * price("output"), 6), "paid_usd": paid, **PRICING}


def user_content(bundle_text: str, png: bytes) -> list[dict]:
    """Arm A's content, same order and same words, in OpenAI's block names."""
    image, text = arm_a.user_content(bundle_text, png)
    source = image["source"]
    return [
        {"type": "input_image", "image_url": f"data:{source['media_type']};base64,{source['data']}",
         "detail": IMAGE_DETAIL},
        {"type": "input_text", "text": text["text"]},
    ]


def request(bundle_text: str, png: bytes, effort: str) -> dict:
    return dict(
        model=MODEL,
        instructions=arm_a.system_prompt(),
        input=[{"role": "user", "content": user_content(bundle_text, png)}],
        reasoning={"effort": effort},
        max_output_tokens=MAX_TOKENS,  # thinking counts toward it, as in arm A
        text={"format": {"type": "json_schema", "name": "findings", "schema": OPENAI_SCHEMA, "strict": True}},
        store=False,
        service_tier=SERVICE_TIER,
        # "explicit" without marked places means no caching, which matches arm A.
        prompt_cache_options={"mode": "explicit"},
        stream=True,
    )


def _final_response(stream):
    """The final response, whatever its status. The SDK's ready-made function
    raises an error for a cut-off answer, which would then be lost."""
    done = {}
    for event in stream:
        if event.type == "response.output_item.done":
            done[event.output_index] = event.item
        elif event.type in ("response.completed", "response.incomplete", "response.failed"):
            response = event.response
            if not response.output and done:
                response.output = [done[i] for i in sorted(done)]
            return response
        elif event.type == "error":
            raise NoFinalAnswer(f"{event.code}: {event.message}")
    raise NoFinalAnswer("the stream ended without a final response")


def _error_text(e: Exception) -> str:
    """The error for the log. OpenAI's message about a wrong key quotes part of
    the key, so that message is never used; key-like words are always cut."""
    if getattr(e, "status_code", None) == 401:
        return f"{type(e).__name__}: the API did not accept the key"
    return f"{type(e).__name__}: " + re.sub(r"\bsk-\S+", "[removed]", getattr(e, "message", None) or str(e))


def run_site(client, site_id: str, effort: str = EFFORT, run: int | None = None) -> Path:
    """One Arm B call for one site; writes and returns the log file."""
    import openai  # here, so importing this module never touches the SDK client

    started = datetime.now(timezone.utc)
    record = {
        "run_id": f"{started.strftime('%Y-%m-%dT%H%MZ')}-{uuid.uuid4().hex[:4]}",
        "timestamp": started.isoformat(timespec="seconds"),
        "arm": ARM,
        "site_id": site_id,
        "dataset": "synthetic",
        "split": split_of(site_id),
        "run_number": run,  # None: not one of the numbered runs
        "model_requested": MODEL,
        "model_served": None,
        "effort": effort,
        "thinking": "provider default",
        "max_tokens": MAX_TOKENS,
        "prompt": {"version": PROMPT_VERSION, "sha256": _sha256(PROMPT_FILE)},
        "rubric": {"version": RUBRIC_VERSION, "sha256": _sha256(RUBRIC_FILE)},
        "schema_version": SCHEMA_VERSION,
        "bundle_sha256": None,
        "outcome": None,  # ok | schema_failure | refusal | truncated | api_error | bundle_error | harness_error
        "findings": None,
        "warnings": [],
        "error": None,
        "stop_reason": None,
        "request_id": None,
        "service_tier": None,
        "missing": [],  # optional details the API or SDK did not provide
        "usage": None,
        "cost": None,
        "seconds": None,
        "raw_response": None,  # the API's answer as received, saved before parsing
    }
    # "-B": arm A could start on the same site in the same second.
    path = arm_a.RUNS_DIR / site_id / f"{started.strftime('%Y-%m-%dT%H%M%SZ')}-{ARM}.json"

    t0 = time.monotonic()
    try:
        bundle_text, png, digest = arm_a.load_bundle(site_id)
        record["bundle_sha256"] = digest
        with client.responses.create(**request(bundle_text, png, effort)) as stream:
            record["request_id"] = _optional(record, "request_id", lambda: stream.response.headers["x-request-id"])
            response = _final_response(stream)
    except (arm_a.BundleMismatch, FileNotFoundError) as e:
        record.update(outcome="bundle_error", error=str(e))
        return _write(record, path, t0)
    except (openai.APIError, NoFinalAnswer) as e:
        record.update(outcome="api_error", error=_error_text(e))
        if record["request_id"] is None and getattr(e, "request_id", None):
            record["request_id"] = e.request_id
        return _write(record, path, t0)
    except Exception as e:  # noqa: BLE001 - recorded, not swallowed
        record.update(outcome="harness_error", error=_error_text(e))
        return _write(record, path, t0)

    # Save first: the call is billed, so the raw answer and the token usage go
    # to disk before anything that could fail.
    record["raw_response"] = _optional(record, "raw_response", lambda: response.model_dump(mode="json", warnings=False))
    record["usage"] = _usage(record, response)
    _write(record, path, t0)

    try:
        _read_answer(record, response)
    except Exception as e:  # noqa: BLE001 - recorded, not swallowed
        record.update(outcome="harness_error", error=_error_text(e))
    return _write(record, path, t0)


def _usage(record: dict, response) -> dict | None:
    """Token counts under arm A's names, plus the thinking tokens (part of
    output_tokens). None if the call failed and used nothing: such a try gave
    no answer and may be repeated."""
    u = getattr(response, "usage", None)
    if response.status == "failed" and not getattr(u, "total_tokens", None):
        return None
    get = lambda name, read: _optional(record, f"usage.{name}", read)
    return {
        "input_tokens": get("input_tokens", lambda: u.input_tokens),
        "output_tokens": get("output_tokens", lambda: u.output_tokens),
        "cache_creation_input_tokens": get("cache_creation_input_tokens", lambda: u.input_tokens_details.cache_write_tokens),
        "cache_read_input_tokens": get("cache_read_input_tokens", lambda: u.input_tokens_details.cached_tokens),
        "reasoning_tokens": get("reasoning_tokens", lambda: u.output_tokens_details.reasoning_tokens),
    }


def _read_answer(record: dict, response) -> None:
    """Fill the record from the saved answer: cost, and the findings."""
    record["model_served"] = _optional(record, "model_served", lambda: response.model)
    record["service_tier"] = _optional(record, "service_tier", lambda: response.service_tier)
    if record["usage"] is not None:
        record["cost"] = cost(record["usage"])
        if record["cost"] and record["service_tier"] not in (None, SERVICE_TIER):
            record["cost"]["paid_usd"] = None  # another tier has other prices
            record["warnings"].append(f"answered in service tier {record['service_tier']!r}, not the standard one")

    status = response.status
    reason = getattr(response.incomplete_details, "reason", None)
    record["stop_reason"] = f"{status}: {reason}" if reason else status

    # Messages marked "commentary" are remarks on the way, not the answer.
    parts = [part for item in response.output or [] if item.type == "message"
             and getattr(item, "phase", None) != "commentary" for part in item.content]
    refusals = [p.refusal for p in parts if p.type == "refusal"]
    texts = [p.text for p in parts if p.type == "output_text"]

    if status == "failed":
        code = getattr(response.error, "code", None)
        message = re.sub(r"\bsk-\S+", "[removed]", getattr(response.error, "message", None) or "no message")
        record.update(outcome="refusal" if code in POLICY_CODES else "api_error", error=f"failed: {code}: {message}")
    elif refusals:
        record.update(outcome="refusal", error=f"refusal: {refusals[-1]}")
    elif status == "incomplete" and reason == "content_filter":
        record.update(outcome="refusal", error="stopped by the content filter")
    elif status == "incomplete" and reason == "max_output_tokens":
        record.update(outcome="truncated", error=f"answer cut off at max_output_tokens={MAX_TOKENS}")
    elif status != "completed":
        record.update(outcome="harness_error", error=f"unexpected status {record['stop_reason']!r}")
    else:
        try:
            findings, warnings = validate(texts[-1] if texts else "")
            record.update(outcome="ok", findings=findings, warnings=record["warnings"] + warnings)
        except SchemaFailure as e:
            record.update(outcome="schema_failure", error=str(e))


def make_client(**options):
    """An API client using arm B's key from the key file (never printed)."""
    import openai

    found = [name for name in REFUSED_VARIABLES if name in os.environ]
    if found:
        sys.exit(f"Remove these environment variables first; they would change arm B's calls: {', '.join(found)}")
    return openai.OpenAI(api_key=arm_a.read_api_key("OPENAI_API_KEY"), base_url=BASE_URL, max_retries=2, **options)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Run Arm B on evidence bundles.")
    parser.add_argument("sites", nargs="+", help="site ids, e.g. dev-01 dev-02")
    parser.add_argument("--effort", choices=EFFORTS, default=EFFORT, help=f"default {EFFORT}")
    parser.add_argument("--run", type=arm_a.run_number, metavar="N", help="number of a run set in advance by the plan")
    args = parser.parse_args(argv)
    if args.run is not None:
        arm_a.check_numbered_run(ARM, args.sites, args.run, arm_a.run_settings(args.effort, MODEL))
    client = make_client()
    exit_code = 0
    for site in args.sites:
        out = run_site(client, site, effort=args.effort, run=args.run)
        arm_a.summarize(out)
        if json.loads(out.read_text(encoding="utf-8"))["outcome"] != "ok":
            exit_code = 1
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
