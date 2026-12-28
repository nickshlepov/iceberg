"""Run the rule-based baseline (plan/baseline-spec-v1.md) on evidence bundles.

Usage, from the repository root:
    python -m src.baseline.run dev-01 dev-02

No API call, no key, no network, no cost. Reads only runs/bundles/<site>/
bundle.json (checked against bundle.sha256), the rule table and, for their
hashes, the spec and the rubric. Each run is logged to
runs/arms/<site>/<UTC time>.json with arm "baseline", next to the arms'
logs, so the shared scorer reads it unchanged:
    python -m src.scoring.score --keys <folder> --arm baseline --types R4 R5 R6

One run per site (spec 10, decision 7A) and rubric version (Nick, 22 Dec): a
site that already has a baseline log with outcome "ok" under the current
rubric version is refused. A failed run may be run again.
"""
import argparse
import hashlib
import json
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from src.arms.findings import SCHEMA_VERSION, SchemaFailure, validate
from src.arms.labels import split_of
from src.baseline.rules import find_all
from src.baseline.table import TABLE_FILE, TABLE_VERSION, TableError, load_table, sha256_file
from src.bundle.bundle import BUNDLES_DIR
from src.capture.capture import REPO
from src.rubric import RUBRIC_FILE, RUBRIC_VERSION  # the one rubric all arms read

ARM = "baseline"
RUNS_DIR = REPO / "runs" / "arms"
SPEC_FILE = REPO / "plan" / "baseline-spec-v1.md"
SPEC_VERSION = "baseline-spec@v1"


class BundleMismatch(Exception):
    """The bundle on disk does not match its recorded fingerprint."""


class AlreadyRun(Exception):
    """The site already has a completed baseline run."""


def load_bundle(site_id: str) -> tuple[dict, str]:
    """The bundle and its fingerprint, checked against bundle.sha256 so the
    run is tied to exactly this evidence. The banner screenshot is not read."""
    folder = BUNDLES_DIR / site_id
    data = (folder / "bundle.json").read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    recorded = (folder / "bundle.sha256").read_text(encoding="utf-8").split()[0]
    if digest != recorded:
        raise BundleMismatch(f"{site_id}: bundle.json does not match bundle.sha256; rebuild the bundle")
    return json.loads(data.decode("utf-8")), digest


def already_run(site_id: str) -> Path | None:
    """An existing baseline log with outcome "ok" under the current rubric
    version for this site, if any. Reads only the arm, outcome and rubric
    version fields."""
    for path in sorted((RUNS_DIR / site_id).glob("*.json")):
        try:
            log = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        same_rubric = (log.get("rubric") or {}).get("version") == RUBRIC_VERSION
        if log.get("arm") == ARM and log.get("outcome") == "ok" and same_rubric:
            return path
    return None


def _rel(path: Path) -> str:
    try:
        return Path(path).resolve().relative_to(REPO).as_posix()
    except ValueError:
        return str(path)  # a file outside the repository (tests only)


def run_site(site_id: str) -> Path:
    """One baseline run for one site; writes and returns the log file.
    Raises AlreadyRun, before writing anything, if the site was done."""
    done = already_run(site_id)
    if done:
        raise AlreadyRun(f"{site_id}: already has a baseline run with {RUBRIC_VERSION} ({done.name}); "
                         "one run per site and rubric version")

    started = datetime.now(timezone.utc)
    t0 = time.monotonic()
    record = {
        "run_id": f"{started.strftime('%Y-%m-%dT%H%MZ')}-{uuid.uuid4().hex[:4]}",
        "timestamp": started.isoformat(timespec="seconds"),
        "arm": ARM,
        "site_id": site_id,
        "dataset": "synthetic",
        "split": split_of(site_id),
        # Rule-based: no model, no prompt, no tokens.
        "model_requested": None, "model_served": None, "effort": None, "thinking": None, "max_tokens": None,
        "prompt": None,
        "spec": {"version": SPEC_VERSION, "sha256": sha256_file(SPEC_FILE)},
        "rule_table": {"file": _rel(TABLE_FILE), "version": TABLE_VERSION, "sha256": sha256_file(TABLE_FILE)},
        "rubric": {"version": RUBRIC_VERSION, "sha256": sha256_file(RUBRIC_FILE)},
        "schema_version": SCHEMA_VERSION,
        "bundle_sha256": None,
        "outcome": None,  # ok | bundle_error | table_error | harness_error
        "findings": None,
        "warnings": [],
        "error": None,
        "missing": [],
        "usage": None,
        "cost": {"usd": 0.0},
        "seconds": None,
    }
    try:
        table = load_table(TABLE_FILE)
        bundle, record["bundle_sha256"] = load_bundle(site_id)
        # The same schema check as the arms' answers: same shape, or no findings.
        findings, warnings = validate(json.dumps({"findings": find_all(bundle, table)}))
        record.update(outcome="ok", findings=findings, warnings=warnings)
    except TableError as e:
        record.update(outcome="table_error", error=str(e))
    except (BundleMismatch, FileNotFoundError, json.JSONDecodeError) as e:
        record.update(outcome="bundle_error", error=str(e))
    except (SchemaFailure, KeyError, TypeError) as e:
        record.update(outcome="harness_error", error=f"{type(e).__name__}: {e}")
    record["seconds"] = round(time.monotonic() - t0, 3)

    # Microseconds and a short random part in the name, so two runs in one
    # clock tick (coarse on some systems) never share it; "x" mode: a log is
    # never overwritten.
    path = RUNS_DIR / site_id / f"{started.strftime('%Y-%m-%dT%H%M%S%fZ')}-{uuid.uuid4().hex[:4]}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "x", encoding="utf-8", newline="\n") as out:
        out.write(json.dumps(record, indent=2, ensure_ascii=False) + "\n")
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the rule-based baseline on evidence bundles.")
    parser.add_argument("sites", nargs="+", help="site ids, e.g. dev-01 dev-02")
    args = parser.parse_args()
    exit_code = 0
    for site in args.sites:
        try:
            path = run_site(site)
        except AlreadyRun as e:
            print(f"{site}  ·  REFUSED: {e}")
            exit_code = 1
            continue
        rec = json.loads(path.read_text(encoding="utf-8"))
        print(f"{site}  ·  {rec['outcome']}  ·  {_rel(path)}")
        if rec["error"]:
            print(f"  ERROR: {rec['error']}")
            exit_code = 1
        for f in rec["findings"] or []:
            print(f"  {f['issue_type']}  {json.dumps(f['location'], ensure_ascii=False)}")
    sys.exit(exit_code)
