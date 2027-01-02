"""Counts for the research report: the gate, attempts and missing sites.

    python -m src.real.report gate-01 gate-10       one round of the gate
    python -m src.real.report sample-01 sample-80

From the first name to the last, both included. Names only, never an address, and no
note of Nick's, because a note could name a municipality. The report is printed and
saved as reports/<first>-to-<last>.md beside the folders of the sites.

The rule of the gate (plan): 9 of 10 sites pass, and there is no silent failure. A
site that Nick's ordinary browser cannot open either is replaced, so the last name of
a round may be gate-11. Every other site counts, also one without a complete pair.
"""
import argparse
import sys
from collections import Counter
from pathlib import Path

from src.real.attempts import OWN_FAILURES
from src.real.capture import MISSING, REASONS, NotReady, folder_of, read_json, stand_of
from src.real.gate import redone

ROUND, NEEDED = 10, 9
REPLACED = ("no-website", "cannot-open")
OPEN, PASSES, FAILS, SILENT, MISSED = "open", "passes", "does not pass", "SILENT FAILURE", "missing"


def names(first: str, last: str) -> list[str]:
    folder_of(first), folder_of(last)  # refuses anything that is no name of a real site
    (kind, a), (other, b) = first.split("-"), last.split("-")
    if kind != other or int(a) > int(b):
        raise NotReady("please give the first and the last name of one kind, for example gate-01 gate-10")
    return [f"{kind}-{n:02d}" for n in range(int(a), int(b) + 1)]


def line_of(site: str, folder: Path) -> dict:
    """What the files of one site say."""
    now, missing = stand_of(site, folder), read_json(folder / MISSING)
    sheets = [read_json(f) for f in sorted(folder.glob("browser/*/gate.json"))]
    sheets = [s for s in sheets if all(s["result"]["pair"]["complete"])]  # without a complete pair the attempts go on
    sheet = sheets[-1] if sheets else None
    reason = missing["reason"] if missing else ("banner-alternates" if now["alternates"] else "attempts-used-up") if now["used_up"] else None
    result = MISSED if reason else OPEN if sheet is None else SILENT if sheet["silent_failure"] else PASSES if sheet["passes"] else FAILS
    return {"site": site, "result": result, "reason": reason, "attempts": now["needed"] or now["attempts"], "success": now["success"],
            "contact_days": now["contact_days"], "own_failures": [f for day in now["days"].values() for f in day["own_failures"]],
            "explained": bool(sheet and sheet["passes"] and sheet["by_explanation"]),
            "redos": sum(len(redone(own)) for own in folder.glob("browser/*"))}


def gate_verdict(lines: list[dict]) -> list[str]:
    counted = [x for x in lines if x["reason"] not in REPLACED]
    waiting, silent = [x["site"] for x in counted if x["result"] == OPEN], sum(x["result"] == SILENT for x in counted)
    passing, explained = sum(x["result"] == PASSES for x in counted), sum(x["explained"] for x in counted)
    told = [f"{passing} of {len(counted)} sites pass; silent failures: {silent}; replaced: {len(lines) - len(counted)}."]
    if len(counted) != ROUND or waiting:
        why = f"still open: {', '.join(waiting)}" if waiting else f"{len(counted)} sites count, not {ROUND}"
        return [*told, f"No verdict yet ({why})."]

    def verdict(number):
        return "passes" if number >= NEEDED and not silent else "does not pass"
    return [*told, f"**The gate {verdict(passing)}.**",
            f"Without the explained differences ({explained} site(s)) the gate {verdict(passing - explained)}: {passing - explained} of {ROUND}."]


def report(lines: list[dict]) -> str:
    first, last, gate = lines[0]["site"], lines[-1]["site"], lines[0]["site"].startswith("gate")
    missing, own = Counter(x["reason"] for x in lines if x["reason"]), Counter(f for x in lines for f in x["own_failures"])
    out = [f"# {first} to {last}", ""]
    if gate:
        out += ["## The gate", "", *gate_verdict(lines), "", f"Page 1 of the gate sheet was redone {sum(x['redos'] for x in lines)} time(s).", ""]
    out += ["## Sites", "", "| Site | Result | Attempts | Days of contact | Failures on our side |" + (" Explained difference | Page 1 redone |" if gate else ""),
            "| --- | --- | --- | --- | --- |" + (" --- | --- |" if gate else "")]
    for x in lines:
        plain = "captured" if x["success"] else "open"
        result = f"missing: {REASONS[x['reason']]}" if x["reason"] else x["result"] if gate else plain
        out.append(f"| {x['site']} | {result} | {x['attempts']} | {x['contact_days']} | {len(x['own_failures'])} |"
                   + (f" {'yes' if x['explained'] else 'no'} | {x['redos']} |" if gate else ""))
    out += ["", f"## Missing sites: {sum(missing.values())}", "", *(f"- {words}: {missing[key]}" for key, words in REASONS.items()),
            "", f"## Failures on our side, which did not count as attempts: {sum(own.values())}", "", *(f"- {words}: {own[key]}" for key, words in OWN_FAILURES.items())]
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Counts over several real websites.")
    parser.add_argument("first", help="for example gate-01")
    parser.add_argument("last", help="for example gate-10")
    args = parser.parse_args(argv)
    try:
        text = report([line_of(site, folder_of(site)) for site in names(args.first, args.last)])
    except NotReady as e:
        print(f"REFUSED: {e}")
        return 1
    out = folder_of(args.first).parent / "reports" / f"{args.first}-to-{args.last}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8", newline="\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
