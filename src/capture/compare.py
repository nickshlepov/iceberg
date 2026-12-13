"""Compare a capture's facts with an expected file.

Used by the regression test (tests/test_capture.py) and by the generator's
check (src/generator/check.py), so both judge a capture the same way.
"""
from collections import Counter


def _missing_extra(want: list, got: list) -> list[str]:
    # Counters, not sets: a cookie name set twice (two domains) must still
    # match exactly.
    want, got = Counter(want), Counter(got)
    parts = []
    if want - got:
        parts.append(f"missing {sorted((want - got).elements())}")
    if got - want:
        parts.append(f"extra {sorted((got - want).elements())}")
    return parts


def differences(expected: dict, actual: dict) -> list[str]:
    """One line per part that differs, naming what is missing (expected but
    not seen) and what is extra (seen but not expected). Both arguments have
    the shape of facts_of() / an expected file."""
    lines = []

    want_c, got_c = expected.get("banner_controls", []), actual["banner_controls"]
    if want_c != got_c:
        parts = _missing_extra(want_c, got_c) or [f"same controls, different order: {got_c}"]
        lines.append("banner controls " + "; ".join(parts))

    exp_states, act_states = expected["states"], actual["states"]
    for state in sorted(set(exp_states) | set(act_states)):
        if state not in act_states:
            lines.append(f"{state}: state missing from capture")
            continue
        if state not in exp_states:
            lines.append(f"{state}: state not in expected file")
            continue
        parts = []
        for fact in ("cookies", "hosts"):
            parts += [f"{fact} {p}" for p in _missing_extra(exp_states[state][fact], act_states[state][fact])]
        if parts:
            lines.append(f"{state}: " + "; ".join(parts))
    return lines
