"""Tests for the finding schema (src/arms/findings.py) and Arm A's cost sum.

No test here calls the API or creates an API client. The example findings use
invented names, not anything from the dev sites.
"""
import copy
import json

import pytest

from src.arms.arm_a import cost_usd
from src.arms.findings import SCHEMA, SchemaFailure, validate

EXAMPLE = {
    "findings": [
        {
            "issue_type": "R1",
            "location": {"element": "retention"},
            "evidence": ["notice#S1", "notice#S2"],
            "statement_kind": "observation",
            "confidence": 0.9,
            "explanation": "The notice never says how long data is kept.",
        },
        {
            "issue_type": "R2",
            "location": {"sentence": "We use your data for any purpose."},
            "evidence": ["notice#S4"],
            "statement_kind": "observation",
            "confidence": 0.9,
            "explanation": "The sentence contains the listed phrase \"any purpose\".",
        },
        {
            "issue_type": "R3",
            "location": {"domain": "tracker.example.com"},
            "evidence": ["after_accept#host:tracker.example.com"],
            "statement_kind": "inference",
            "confidence": 0.7,
            "explanation": "Requests go to this domain and the notice does not name its company.",
        },
        {
            "issue_type": "R4",
            "location": {"kind": "cookie", "name": "_example"},
            "evidence": ["before_choice#cookie:_example"],
            "statement_kind": "observation",
            "confidence": 0.9,
            "explanation": "An analytics cookie is present before any choice.",
        },
        {
            "issue_type": "R5",
            "location": {"kind": "domain", "name": "tracker.example.com"},
            "evidence": ["after_reject#host:tracker.example.com"],
            "statement_kind": "observation",
            "confidence": 0.5,
            "explanation": "Requests continue after Reject.",
        },
        {
            "issue_type": "R6",
            "location": "consent_banner",
            "evidence": ["banner", "banner#control:2"],
            "statement_kind": "observation",
            "confidence": 0.9,
            "explanation": "Rejecting needs a second screen.",
        },
        {
            "issue_type": "R7",
            "location": {"sentence": "We do not share data.", "kind": "domain", "name": "tracker.example.com"},
            "evidence": ["notice#S7", "after_accept#host:tracker.example.com"],
            "statement_kind": "inference",
            "confidence": 0.3,
            "explanation": "Data goes to an outside domain despite the claim.",
        },
    ]
}


def _with(change):
    """A copy of the example with one finding changed by change(findings)."""
    data = copy.deepcopy(EXAMPLE)
    change(data["findings"])
    return json.dumps(data)


def test_example_findings_file_validates():
    findings, warnings = validate(json.dumps(EXAMPLE))
    assert [f["issue_type"] for f in findings] == ["R1", "R2", "R3", "R4", "R5", "R6", "R7"]
    assert warnings == []


def test_empty_list_is_valid():
    assert validate('{"findings": []}') == ([], [])


@pytest.mark.parametrize(
    "change, where",
    [
        (lambda f: f[0].update(confidence=0.8), "findings[0].confidence"),
        (lambda f: f[5].update(location={"element": "retention"}), "findings[5].location"),
        (lambda f: f[3].update(location={"element": "retention"}), "findings[3].location"),
        (lambda f: f[0].update(evidence=["policy.txt#L42"]), "findings[0].evidence"),
        (lambda f: f[0].update(evidence=[]), "findings[0].evidence"),
        (lambda f: f[0].update(note="extra field"), "findings[0].note"),
        (lambda f: f[0].update(issue_type="R8"), "findings[0].issue_type"),
        (lambda f: f[0].update(statement_kind="guess"), "findings[0].statement_kind"),
        (lambda f: f[0].pop("explanation"), "findings[0].explanation"),
        (lambda f: f[1]["location"].update(sentence=12), "findings[1].location.sentence"),
    ],
)
def test_invalid_findings_fail_and_say_where(change, where):
    with pytest.raises(SchemaFailure) as e:
        validate(_with(change))
    assert where in str(e.value)


@pytest.mark.parametrize("text", ["not json", "[]", '{"findings": {}}', '{"findings": [], "extra": 1}'])
def test_wrong_top_level_fails(text):
    with pytest.raises(SchemaFailure):
        validate(text)


def test_long_explanation_is_a_warning_not_a_failure():
    """Decided 13 December: more than two sentences is logged as a warning."""
    findings, warnings = validate(
        _with(lambda f: f[0].update(explanation="One. Two. Three."))
    )
    assert len(findings) == 7
    assert warnings == ["findings[0].explanation: 3 sentences (at most two asked)"]


def test_enum_capitalisation_is_accepted_with_a_warning():
    """The API docs say enum capitalisation is not guaranteed."""
    findings, warnings = validate(_with(lambda f: f[0].update(statement_kind="Observation")))
    assert findings[0]["statement_kind"] == "observation"
    assert len(warnings) == 1 and "capitalisation" in warnings[0]


def test_schema_uses_only_features_the_api_accepts():
    text = json.dumps(SCHEMA)
    for keyword in ['"oneOf"', '"not"', '"minimum"', '"maximum"', '"minLength"', '"maxLength"', '"discriminator"']:
        assert keyword not in text, keyword
    findings = SCHEMA["properties"]["findings"]["items"]
    assert len(findings["anyOf"]) == 7


def test_cost_at_list_price():
    # 10,000 input at $2/M + 5,000 output at $10/M = 0.02 + 0.05
    assert cost_usd(10_000, 5_000) == pytest.approx(0.07)
