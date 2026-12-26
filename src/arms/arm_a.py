"""Arm A: one Anthropic agent (plan: "The three arms").

Usage, from the repository root:
    python -m src.arms.arm_a dev-01 dev-02

One model call per site: the system prompt (goal, reasons, completion
criteria) plus the rubric, and the site's evidence bundle with its banner
screenshot. Findings come back in the finding schema, enforced as structured
output and checked again by src/arms/findings.py.

Every run is logged to runs/arms/<site>/<UTC time>.json, whatever happens.
Nothing is retried or repaired here: an invalid answer is a schema failure, a
refusal or a cut-off answer is recorded as such (the SDK's own retries on
network errors are the only retries). No refusal fallback to another model:
that would mix model versions within an arm.

The API key (ANTHROPIC_API_KEY) is read from the key file named by the
environment variable ICEBERG_ENV_FILE, outside the project folder, and never
printed or logged.
"""
import argparse
import base64
import hashlib
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from src.arms.findings import SCHEMA, SCHEMA_VERSION, SchemaFailure, validate
from src.bundle.bundle import BUNDLES_DIR
from src.capture.capture import REPO
from src.rubric import RUBRIC_FILE, RUBRIC_VERSION  # the one rubric all arms read

ARM = "A"
MODEL = "claude-sonnet-5-6"  # one fixed version, chosen 26 December (plan: "Models chosen")
EFFORT = "high"  # set explicitly; recorded in every log
MAX_TOKENS = 64_000  # thinking counts toward it; the prompt states this limit
PROMPT_FILE = REPO / "prompts" / "arm_a_v0.1.md"
PROMPT_VERSION = "arm_a@v0.1"
RUNS_DIR = REPO / "runs" / "arms"

PRICING = {
    "input_usd_per_mtok": 2.0,
    "output_usd_per_mtok": 10.0,
    "source": "https://platform.claude.com/docs/en/about-claude/pricing",
    "accessed": "2026-12-26",
}


class BundleMismatch(Exception):
    """The bundle on disk does not match its recorded fingerprint."""


def cost_usd(input_tokens: int, output_tokens: int) -> float:
    """Cost of one call at list price. Thinking tokens are billed as output
    and are already included in output_tokens."""
    return round(
        input_tokens * PRICING["input_usd_per_mtok"] / 1e6
        + output_tokens * PRICING["output_usd_per_mtok"] / 1e6,
        6,
    )


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_bundle(site_id: str) -> tuple[str, bytes, str]:
    """The bundle text, its banner screenshot and its fingerprint, checked
    against bundle.sha256 so the run is tied to exactly this evidence."""
    folder = BUNDLES_DIR / site_id
    data = (folder / "bundle.json").read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    recorded = (folder / "bundle.sha256").read_text(encoding="utf-8").split()[0]
    if digest != recorded:
        raise BundleMismatch(f"{site_id}: bundle.json does not match bundle.sha256; rebuild the bundle")
    return data.decode("utf-8"), (folder / "banner.png").read_bytes(), digest


def system_prompt() -> str:
    return PROMPT_FILE.read_text(encoding="utf-8") + "\n\n" + RUBRIC_FILE.read_text(encoding="utf-8")


def user_content(bundle_text: str, png: bytes) -> list[dict]:
    return [
        {
            "type": "image",
            "source": {"type": "base64", "media_type": "image/png", "data": base64.standard_b64encode(png).decode("ascii")},
        },
        {
            "type": "text",
            "text": "The image above is the bundle's banner screenshot (banner.png). "
            "The evidence bundle (bundle.json):\n\n" + bundle_text,
        },
    ]


def run_site(client, site_id: str) -> Path:
    """One Arm A call for one site; writes and returns the log file."""
    import anthropic  # here, so importing this module never touches the SDK client

    started = datetime.now(timezone.utc)
    record = {
        "run_id": f"{started.strftime('%Y-%m-%dT%H%MZ')}-{uuid.uuid4().hex[:4]}",
        "timestamp": started.isoformat(timespec="seconds"),
        "arm": ARM,
        "site_id": site_id,
        "dataset": "synthetic",
        "split": "dev" if site_id.startswith("dev-") else "unknown",
        "model_requested": MODEL,
        "model_served": None,
        "effort": EFFORT,
        "thinking": "adaptive",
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
        "missing": [],  # optional details the API or SDK did not provide
        "usage": None,
        "cost": None,
        "seconds": None,
        "raw_response": None,  # the API's answer as received, saved before parsing
    }
    path = RUNS_DIR / site_id / f"{started.strftime('%Y-%m-%dT%H%M%SZ')}.json"

    t0 = time.monotonic()
    try:
        bundle_text, png, digest = load_bundle(site_id)
        record["bundle_sha256"] = digest
        with client.messages.stream(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            system=system_prompt(),
            thinking={"type": "adaptive"},
            output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": SCHEMA}},
            messages=[{"role": "user", "content": user_content(bundle_text, png)}],
        ) as stream:
            message = stream.get_final_message()
            record["request_id"] = _optional(record, "request_id", lambda: stream.request_id)
    except (BundleMismatch, FileNotFoundError) as e:
        record.update(outcome="bundle_error", error=str(e))
        return _write(record, path, t0)
    except anthropic.APIError as e:
        record.update(
            outcome="api_error",
            error=f"{type(e).__name__}: {getattr(e, 'message', str(e))}",
            request_id=_optional(record, "request_id", lambda: e.request_id),
        )
        return _write(record, path, t0)

    # Save first: the call is billed, so the raw answer and the token usage go
    # to disk before anything that could fail.
    record["raw_response"] = _optional(record, "raw_response", lambda: message.model_dump(mode="json"))
    record["usage"] = _usage(record, message)
    _write(record, path, t0)

    # Parse second. Any unexpected error is recorded as a harness error; the
    # saved answer stays in the log either way.
    try:
        _read_answer(record, message)
    except Exception as e:  # noqa: BLE001 - recorded, not swallowed
        record.update(outcome="harness_error", error=f"{type(e).__name__}: {e}")
    return _write(record, path, t0)


def _optional(record: dict, name: str, get):
    """An optional detail: its value, or None with its name listed under
    "missing". Never raises, so a missing detail cannot crash a run."""
    try:
        value = get()
    except Exception:  # noqa: BLE001 - absence is the recorded outcome
        value = None
    if value is None:
        record["missing"].append(name)
    return value


def _usage(record: dict, message) -> dict:
    u = _optional(record, "usage", lambda: message.usage)
    return {
        k: _optional(record, f"usage.{k}", lambda k=k: getattr(u, k))
        for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
    }


def _read_answer(record: dict, message) -> None:
    """Fill the record from the saved answer: cost, and the findings."""
    usage = record["usage"]
    if usage["input_tokens"] is not None and usage["output_tokens"] is not None:
        record["cost"] = {"usd": cost_usd(usage["input_tokens"], usage["output_tokens"]), **PRICING}
    record["model_served"] = _optional(record, "model_served", lambda: message.model)
    record["stop_reason"] = message.stop_reason
    # The last text block only: from Sonnet 5.6 on, an earlier one can hold
    # unfinished JSON (Anthropic's migration guide, read 26 December).
    texts = [b.text for b in message.content if b.type == "text"]
    raw = texts[-1] if texts else ""

    if message.stop_reason == "refusal":
        category = _optional(record, "stop_details.category", lambda: message.stop_details.category)
        record.update(outcome="refusal", error=f"refusal: {category}")
    elif message.stop_reason == "max_tokens":
        record.update(outcome="truncated", error=f"answer cut off at max_tokens={MAX_TOKENS}")
    elif message.stop_reason == "schema_enforcement_failed":
        # New with Sonnet 5.6. Never parsed: the text could look complete and
        # pass, although the API itself says it does not match the schema.
        record.update(outcome="schema_failure", error="the API reports schema_enforcement_failed")
    else:
        try:
            findings, warnings = validate(raw)
            record.update(outcome="ok", findings=findings, warnings=warnings)
        except SchemaFailure as e:
            record.update(outcome="schema_failure", error=str(e))


def _write(record: dict, path: Path, t0: float) -> Path:
    """Write (or overwrite) this run's log file."""
    record["seconds"] = round(time.monotonic() - t0, 1)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return path


ENV_FILE_VAR = "ICEBERG_ENV_FILE"


def read_api_key() -> str:
    """ANTHROPIC_API_KEY from the key file named by ICEBERG_ENV_FILE, kept outside
    the project folder. No fallback to a .env anywhere, and the process
    environment is neither read for the key nor written to, so the key in use
    is always the one in that file. Messages name the variable only: never a
    path or a value."""
    from dotenv import dotenv_values

    where = os.environ.get(ENV_FILE_VAR)
    if not where:
        sys.exit(f"{ENV_FILE_VAR} is not set. Set it to the full path of the key file (README, Setup).")
    path = Path(where)
    if not path.is_absolute():
        # A relative path would resolve from the working folder, usually the project.
        sys.exit(f"{ENV_FILE_VAR} must be a full path to the key file.")
    # Case-blind: Windows treats C:\Iceberg and c:\iceberg as the same folder.
    if path.resolve().as_posix().casefold().startswith(REPO.resolve().as_posix().casefold().rstrip("/") + "/"):
        sys.exit(f"{ENV_FILE_VAR} points inside the project folder. Keep the key file outside it.")
    if not path.is_file():
        sys.exit(f"{ENV_FILE_VAR} is set, but there is no file at that path.")
    try:
        key = dotenv_values(path).get("ANTHROPIC_API_KEY")
    except OSError:
        sys.exit(f"The file named by {ENV_FILE_VAR} could not be read.")  # the OS error would show the path
    if not key:
        sys.exit(f"ANTHROPIC_API_KEY not found or empty in the file named by {ENV_FILE_VAR}.")
    return key


def make_client():
    """An API client using the key from read_api_key() (never printed)."""
    import anthropic

    return anthropic.Anthropic(api_key=read_api_key())


def summarize(path: Path) -> None:
    rec = json.loads(path.read_text(encoding="utf-8"))
    usage = rec["usage"] or {}
    cost = (rec["cost"] or {}).get("usd")
    print(f"\n{rec['site_id']}  ·  {rec['outcome']}  ·  {path.relative_to(REPO)}")
    print(f"  model {rec['model_served']}  ·  {usage.get('input_tokens')} in / "
          f"{usage.get('output_tokens')} out  ·  ${cost}  ·  {rec['seconds']} s")
    if rec["error"]:
        print(f"  ERROR: {rec['error']}")
    for w in rec["warnings"]:
        print(f"  warning: {w}")
    for f in rec["findings"] or []:
        print(f"  {f['issue_type']}  {json.dumps(f['location'], ensure_ascii=False)}  {f['confidence']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Arm A on evidence bundles.")
    parser.add_argument("sites", nargs="+", help="site ids, e.g. dev-01 dev-02")
    args = parser.parse_args()
    client = make_client()
    exit_code = 0
    for site in args.sites:
        out = run_site(client, site)
        summarize(out)
        if json.loads(out.read_text(encoding="utf-8"))["outcome"] != "ok":
            exit_code = 1
    sys.exit(exit_code)
