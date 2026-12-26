"""Score arm runs against answer keys and print the run summary form.

    python -m src.scoring.score --keys <folder> --arm A [--sites dev-01 dev-02]
                                [--runs <log> ...] [--out <file>] [--details]
                                [--types R4 R5 R6]

Keys live outside the repository: <folder>/<site_id>.json (format in
src/scoring/keys.py). By default the latest run log of the arm per site is
taken from runs/arms/<site>/; --runs names logs instead.

The form shows counts only. Planted locations are key content, so the
per-finding table appears only with --details, and only in the saved file.
Default file: runs/scores/<arm>/<UTC time>.md (git-ignored). Before the
freeze, test-set scores go to a private folder with --out.

Rules (plan "Scoring", decisions of 14 December):
- hit: same issue type and matching location (primary or alias); several
  findings on one planted issue count once, the extra copies are neutral;
- a finding on a borderline case is neutral, counted as "borderline flagged";
- any other finding is a false alarm; identical false alarms (same type, same
  location) count once; a false alarm on a decoy also counts toward
  "decoys flagged" (distinct decoys);
- a failed run is listed as failed and its planted issues count as misses;
  it is left out of the false-signal rate (decision Q8, 19 December);
- pooled precision, recall and F1 over all scored sites.

--types (baseline spec, section 9): only the listed issue types count.
Findings, planted issues, borderline cases and decoys of other types are
left out, so an arm and the rule-based baseline can be compared on the same
subset. The baseline is scored only this way, on R4, R5 and R6.
"""
import argparse
import json
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from src.capture.capture import REPO
from src.scoring.keys import Key, KeyError_, R7Aliases, load_key, places
from src.scoring.match import location_matches, r7_matches

RUNS_DIR = REPO / "runs" / "arms"
SCORES_DIR = REPO / "runs" / "scores"
FALSE_SIGNAL_LIMIT = 0.20  # plan: an arm above this is unacceptable, whatever its F1
ALL_TYPES = ["R1", "R2", "R3", "R4", "R5", "R6", "R7"]
BASELINE_ARM = "baseline"
BASELINE_TYPES = {"R4", "R5", "R6"}  # baseline spec 9: never a seven-type F1


@dataclass
class SiteScore:
    site_id: str
    status: str  # "ok", "failed (<outcome>)" or "no run"
    findings: int | None = None
    hits: list = field(default_factory=list)  # ids of planted issues hit
    misses: list = field(default_factory=list)
    false_alarms: int = 0
    decoys_flagged: set = field(default_factory=set)
    decoys_total: int = 0
    borderline_flagged: set = field(default_factory=set)
    type_only: dict = field(default_factory=lambda: {"tp": 0, "fp": 0, "fn": 0})
    details: list = field(default_factory=list)  # (finding, outcome, entry id)
    log: dict | None = None

    @property
    def failed(self):
        return self.status.startswith("failed")


def _hits_issue(issue, f) -> bool:
    if f["issue_type"] != issue.issue_type:
        return False
    if isinstance(issue.aliases, R7Aliases):
        return r7_matches(issue.location, [a.model_dump() for a in issue.aliases.sentence],
                          [a.model_dump() for a in issue.aliases.target], f["location"])
    return any(location_matches(issue.issue_type, p, f["location"]) for p in places(issue))


def _hits_entry(types, entry, f) -> bool:
    t = f["issue_type"]
    return t in types and any(location_matches(t, p, f["location"]) for p in places(entry))


def score_site(key: Key, findings: list[dict] | None, status: str = "ok") -> SiteScore:
    """Count one site. findings=None means the run failed: nothing is
    counted as found, and every planted issue is a miss."""
    s = SiteScore(site_id=key.site_id, status=status, decoys_total=len(key.decoys))
    if findings is None:
        s.misses = [i.id for i in key.issues]
        s.type_only["fn"] = len(key.issues)
        return s
    s.findings = len(findings)
    counted_alarms = []  # false alarms already counted, for the "count once" rule
    counted_by_type = {}  # findings counted as hit or false alarm, per type (type-only score)

    for f in findings:
        t = f["issue_type"]
        issue = next((i for i in key.issues if _hits_issue(i, f)), None)
        if issue is not None:
            if issue.id in s.hits:
                s.details.append((f, "duplicate of a hit (neutral)", issue.id))
            else:
                s.hits.append(issue.id)
                counted_by_type[t] = counted_by_type.get(t, 0) + 1
                s.details.append((f, "hit", issue.id))
            continue
        case = next((b for b in key.borderline if _hits_entry([b.issue_type], b, f)), None)
        if case is not None:
            s.borderline_flagged.add(case.id)
            s.details.append((f, "borderline (neutral)", case.id))
            continue
        decoy = next((d for d in key.decoys if _hits_entry(d.issue_types, d, f)), None)
        if decoy is not None:
            s.decoys_flagged.add(decoy.id)
        same = any(g["issue_type"] == t and (location_matches(t, g["location"], f["location"])
                                            or location_matches(t, f["location"], g["location"]))
                   for g in counted_alarms)
        if same:
            s.details.append((f, "duplicate of a false alarm (counted once)", decoy.id if decoy else ""))
            continue
        counted_alarms.append(f)
        s.false_alarms += 1
        counted_by_type[t] = counted_by_type.get(t, 0) + 1
        s.details.append((f, "false alarm" + (" on a decoy" if decoy else ""), decoy.id if decoy else ""))

    s.misses = [i.id for i in key.issues if i.id not in s.hits]
    # Type-only score (plan rule 1, reported alongside): a counted finding is
    # right if the site has a planted issue of its type, up to the number of
    # such issues; the location is ignored.
    for t in {i.issue_type for i in key.issues} | set(counted_by_type):
        planted = sum(1 for i in key.issues if i.issue_type == t)
        found = counted_by_type.get(t, 0)
        tp = min(planted, found)
        s.type_only["tp"] += tp
        s.type_only["fp"] += found - tp
        s.type_only["fn"] += planted - tp
    return s


def prf(tp: int, fp: int, fn: int):
    """Precision, recall and F1; None where undefined (nothing to divide)."""
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    if p is None or r is None:
        return p, r, None
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def pooled(scores: list[SiteScore]):
    scored = [s for s in scores if s.status != "no run"]
    tp = sum(len(s.hits) for s in scored)
    fp = sum(s.false_alarms for s in scored)
    fn = sum(len(s.misses) for s in scored)
    return (tp, fp, fn), prf(tp, fp, fn)


# ---------------------------------------------------------------- run logs

def latest_log(arm: str, site_id: str, runs_dir: Path = RUNS_DIR) -> Path | None:
    """The newest run log of this arm for this site (file names are UTC times)."""
    for path in sorted((runs_dir / site_id).glob("*.json"), reverse=True):
        try:
            if json.loads(path.read_text(encoding="utf-8")).get("arm") == arm:
                return path
        except (OSError, json.JSONDecodeError):
            continue
    return None


def restrict(key: Key, types) -> Key:
    """A copy of the key with only the given issue types; a decoy keeps only
    its types inside the subset and drops out if none is left."""
    types = set(types)
    decoys = [d.model_copy(update={"issue_types": [t for t in d.issue_types if t in types]})
              for d in key.decoys if types & set(d.issue_types)]
    return key.model_copy(update={
        "issues": [i for i in key.issues if i.issue_type in types],
        "borderline": [b for b in key.borderline if b.issue_type in types],
        "decoys": decoys,
    })


def score_log(key: Key, log: dict, types=None) -> SiteScore:
    """Score one run log; with types, only those issue types count."""
    if types is not None:
        key = restrict(key, types)
    outcome = log.get("outcome")
    if outcome == "ok" and isinstance(log.get("findings"), list):
        findings = log["findings"]
        if types is not None:
            findings = [f for f in findings if f.get("issue_type") in types]
        s = score_site(key, findings)
    else:
        s = score_site(key, None, status=f"failed ({outcome})")
    s.log = log
    return s


# ---------------------------------------------------------------- the form

def _fmt(x, digits=2):
    return "n/a" if x is None else f"{x:.{digits}f}"


def _versions(logs, getter):
    values = sorted({str(getter(l)) for l in logs})
    return " / ".join(values) if values else "–"


def render(arm: str, scores: list[SiteScore], keys: dict, keys_folder, notes: list[str], details=False,
           types=None) -> str:
    logs = [s.log for s in scores if s.log]
    g = lambda *path: (lambda l: _get(l, *path))
    # A subset score must never be mistaken for a full one: say so on line one.
    subset = f" · types {', '.join(sorted(types))} only (subset view)" if types is not None else ""
    lines = [
        f"Arm {arm} · prompt {_versions(logs, g('prompt', 'version'))} · rubric {_versions(logs, g('rubric', 'version'))}"
        f" · model {_versions(logs, g('model_served'))} · effort {_versions(logs, g('effort'))}{subset}",
        f"Sites: {', '.join(s.site_id for s in scores)} · keys: {keys_folder} "
        f"({', '.join(k.key_version for k in keys.values())})",
        "",
        f"{'site':<10}{'status':<26}{'findings':>9}{'hits':>6}{'misses':>8}{'false alarms':>14}"
        f"{'decoys flagged':>16}{'tokens in/out':>16}{'cost':>11}{'time':>9}",
    ]
    for s in scores:
        u = (s.log or {}).get("usage") or {}
        tokens = f"{u.get('input_tokens', '–')}/{u.get('output_tokens', '–')}" if s.log else "–"
        cost = _get(s.log, "cost", "usd")
        secs = (s.log or {}).get("seconds")
        dash = s.failed or s.status == "no run"
        lines.append(
            f"{s.site_id:<10}{s.status:<26}"
            f"{'–' if s.findings is None else s.findings:>9}"
            f"{'–' if dash else len(s.hits):>6}"
            f"{'–' if s.status == 'no run' else len(s.misses):>8}"
            f"{'–' if dash else s.false_alarms:>14}"
            f"{'–' if dash else f'{len(s.decoys_flagged)} of {s.decoys_total}':>16}"
            f"{tokens:>16}"
            f"{'–' if cost is None else f'${cost:.4f}':>11}"
            f"{'–' if secs is None else f'{secs:.1f} s':>9}"
        )

    (tp, fp, fn), (p, r, f1) = pooled(scores)
    scored = [s for s in scores if s.status != "no run"]
    total_cost = sum(_get(s.log, "cost", "usd") or 0 for s in scores)
    total_secs = sum((s.log or {}).get("seconds") or 0 for s in scores)
    # Decision Q8: failed runs are left out of the false-signal rate, top and
    # bottom, like sites with no run; their unflagged decoys would otherwise make
    # the rate look better. The same `failed` list feeds the "Failed runs" note.
    failed = [s for s in scores if s.failed]
    rated = [s for s in scored if not s.failed]
    flagged = sum(len(s.decoys_flagged) for s in rated)
    decoys = sum(s.decoys_total for s in rated)
    rate = flagged / decoys if decoys else None
    to = {k: sum(s.type_only[k] for s in scored) for k in ("tp", "fp", "fn")}
    tp_, tr_, tf_ = prf(to["tp"], to["fp"], to["fn"])
    lines += [
        "",
        f"Totals: precision {_fmt(p)}, recall {_fmt(r)}, F1 {_fmt(f1)} (pooled, strict; TP {tp}, FP {fp}, FN {fn})"
        f" · cost ${total_cost:.4f} · time {total_secs:.1f} s",
        f"False-signal rate: {flagged} of {decoys} decoys flagged = {_fmt(rate)}"
        + ("" if rate is None else (" (above the 20% limit)" if rate > FALSE_SIGNAL_LIMIT else " (within the 20% limit)"))
        + f"; failed runs: {len(failed)}",
        f"Type-only score (alongside, not the main result): precision {_fmt(tp_)}, recall {_fmt(tr_)}, F1 {_fmt(tf_)}",
    ]

    if failed:
        ok = [s for s in scored if not s.failed]
        _, (_, _, f1_ok) = pooled(ok)
        notes.insert(0, f"Failed runs: {', '.join(f'{s.site_id} {s.status}' for s in failed)}; their planted issues count "
                        f"as misses. F1 without failed sites: {_fmt(f1_ok)}")
    borderline = sum(len(s.borderline_flagged) for s in scored)
    if borderline:
        notes.append(f"Borderline flagged (neutral): {borderline}")
    for s in scores:
        for w in (s.log or {}).get("warnings") or []:
            notes.append(f"{s.site_id} warning: {w}")
        if (s.log or {}).get("missing"):
            notes.append(f"{s.site_id} missing details: {s.log['missing']}")
        if (s.log or {}).get("error"):
            notes.append(f"{s.site_id} error: {s.log['error']}")
    lines += ["", "Notes:"] + [f"- {n}" for n in notes or ["none"]]

    if details:
        lines += ["", "Details (key content: keep private)", ""]
        for s in scores:
            lines.append(f"{s.site_id}:")
            for f, outcome, entry in s.details:
                lines.append(f"  {f['issue_type']} {json.dumps(f['location'], ensure_ascii=False)} -> {outcome} {entry}".rstrip())
            for m in s.misses:
                lines.append(f"  missed {m}")
    return "\n".join(lines) + "\n"


def _get(d, *path):
    for p in path:
        if not isinstance(d, dict):
            return None
        d = d.get(p)
    return d


# ---------------------------------------------------------------- command line

def check_types(arm: str, types) -> None:
    """Stop with a message if --types names an unknown type, or if the
    rule-based baseline would get a score outside R4, R5 and R6."""
    unknown = [t for t in types or [] if t not in ALL_TYPES]
    if unknown:
        sys.exit(f"Unknown issue type(s) {unknown}; use R1 to R7")
    if arm == BASELINE_ARM and (types is None or not set(types) <= BASELINE_TYPES):
        sys.exit("The baseline is scored only on R4, R5 and R6 (baseline spec 9): add --types R4 R5 R6")


def run(keys_folder: Path, arm: str, sites=None, run_files=None, runs_dir: Path = RUNS_DIR, types=None,
        allow_mixed_rubrics=False):
    """Score and return (scores, keys, notes). types: only these issue types count.
    Runs under different rubric versions are refused unless allow_mixed_rubrics."""
    check_types(arm, types)
    keys_folder = Path(keys_folder)
    if not keys_folder.is_dir():
        sys.exit(f"No key folder at {keys_folder}")
    notes = []
    logs = {}
    for path in run_files or []:
        log = json.loads(Path(path).read_text(encoding="utf-8"))
        if log.get("arm") != arm:
            sys.exit(f"{path} is a run of arm {log.get('arm')}, not {arm}")
        if log.get("site_id") in logs:
            sys.exit(f"two runs given for {log.get('site_id')}; this version scores one run per site")
        logs[log.get("site_id")] = log
    if sites is None:
        sites = sorted(logs) if run_files else sorted(p.stem for p in keys_folder.glob("*.json"))

    scores, keys = [], {}
    for site in sites:
        try:
            key = load_key(keys_folder, site)
        except KeyError_ as e:
            sys.exit(f"Key problem: {e}")
        if key is None:
            notes.append(f"{site}: no key in the folder; not scored")
            continue
        keys[site] = key
        log = logs.get(site)
        if log is None and not run_files:
            path = latest_log(arm, site, runs_dir)
            log = json.loads(path.read_text(encoding="utf-8")) if path else None
        if log is None:
            scores.append(SiteScore(site_id=site, status="no run", decoys_total=len(key.decoys)))
            notes.append(f"{site}: no run of arm {arm}; left out of the totals, which are incomplete")
            continue
        scores.append(score_log(key, log, types))

    # Nick, 22 Dec: one table, one rubric version, unless explicitly allowed.
    versions = sorted({str(_get(s.log, "rubric", "version")) for s in scores if s.log})
    if len(versions) > 1:
        if not allow_mixed_rubrics:
            sys.exit(f"Refused: these runs use different rubric versions ({', '.join(versions)}); "
                     "score them separately, or add --allow-mixed-rubrics.")
        notes.insert(0, f"Mixed rubric versions in one table: {', '.join(versions)}")

    # Plan v0.2: results of different model versions are never pooled, so no
    # option allows it. Compared by the model asked for, because a call that
    # failed has no answering model.
    by_model = {}
    for s in scores:
        if s.log:
            by_model.setdefault(str(s.log.get("model_requested")), []).append(s.site_id)
    if len(by_model) > 1:
        sys.exit("Refused: these runs use different models ("
                 + "; ".join(f"{model}: {', '.join(names)}" for model, names in sorted(by_model.items()))
                 + "); score each model separately, with --sites or --runs.")
    return scores, keys, notes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Score arm runs against answer keys.")
    parser.add_argument("--keys", type=Path, required=True, help="folder with <site_id>.json keys (outside the repository)")
    parser.add_argument("--arm", required=True)
    parser.add_argument("--sites", nargs="+")
    parser.add_argument("--runs", nargs="+", type=Path, help="run logs to score (default: latest per site)")
    parser.add_argument("--out", type=Path, help="file to save the form to (default runs/scores/<arm>/<time>.md)")
    parser.add_argument("--details", action="store_true", help="add the per-finding table to the saved file only")
    parser.add_argument("--types", nargs="+", help="score only these issue types, e.g. R4 R5 R6 (subset view)")
    parser.add_argument("--allow-mixed-rubrics", action="store_true",
                        help="score runs made under different rubric versions in one table (old v0.1 logs)")
    args = parser.parse_args()

    scores, keys, notes = run(args.keys, args.arm, args.sites, args.runs, types=args.types,
                              allow_mixed_rubrics=args.allow_mixed_rubrics)
    if not scores:
        sys.exit("Nothing to score.\n" + "\n".join(notes))
    form = render(args.arm, scores, keys, args.keys, list(notes), types=args.types)
    print(form)
    suffix = "-" + "".join(sorted(args.types)) if args.types else ""
    out = args.out or SCORES_DIR / args.arm / (datetime.now(timezone.utc).strftime("%Y-%m-%dT%H%M%SZ") + suffix + ".md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(args.arm, scores, keys, args.keys, list(notes), details=args.details, types=args.types),
                   encoding="utf-8", newline="\n")
    print(f"saved: {out}")
