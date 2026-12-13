"""The finding schema (plan: "Finding schema"), shared by every arm.

One definition serves twice: SCHEMA is sent to the API as structured output,
so the model can only answer in this shape, and validate() checks the answer
again in our own code. Output that fails validate() is a schema failure: it is
logged and dropped, never repaired.

Each finding is one of seven shapes, chosen by issue_type, because each issue
type has its own location format.
"""
import json
from typing import Annotated, Literal, Union

import anthropic
from pydantic import BaseModel, ConfigDict, Field, ValidationError, create_model

from src.bundle.notice import split_sentences

SCHEMA_VERSION = "findings@v0.1"

# Evidence references point into the bundle: a notice sentence, the banner or
# one of its controls, or a cookie or host in one of the three visits.
EVIDENCE_PATTERN = (
    r"^(notice#S[0-9]+|banner|banner#control:[0-9]+|"
    r"(before_choice|after_reject|after_accept)#(cookie|host):.+)$"
)


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class R1Location(_Strict):
    element: Literal["purposes", "third_party_sharing", "retention", "user_rights", "contact"]


class SentenceLocation(_Strict):
    sentence: str  # the exact sentence, quoted


class DomainLocation(_Strict):
    domain: str


class CookieOrDomainLocation(_Strict):
    kind: Literal["cookie", "domain"]
    name: str


class R7Location(_Strict):
    sentence: str  # the claim, quoted
    kind: Literal["cookie", "domain"]
    name: str  # the contradicting cookie or domain


LOCATIONS = {
    "R1": R1Location,
    "R2": SentenceLocation,
    "R3": DomainLocation,
    "R4": CookieOrDomainLocation,
    "R5": CookieOrDomainLocation,
    "R6": Literal["consent_banner"],
    "R7": R7Location,
}

# Fields every finding has after issue_type and location, in output order.
_COMMON = {
    "evidence": (list[Annotated[str, Field(pattern=EVIDENCE_PATTERN)]], Field(min_length=1)),
    "statement_kind": (Literal["observation", "inference", "judgement"], ...),
    "confidence": (Literal[0.9, 0.7, 0.5, 0.3], ...),
    "explanation": (str, ...),
}

FINDING_MODELS = {
    t: create_model(
        f"{t}Finding",
        __base__=_Strict,
        issue_type=(Literal[t], ...),
        location=(loc, ...),
        **_COMMON,
    )
    for t, loc in LOCATIONS.items()
}


class FindingsResponse(_Strict):
    # A plain union becomes anyOf in the schema; the API does not accept oneOf.
    findings: list[Union[tuple(FINDING_MODELS.values())]]


def _api_schema() -> dict:
    """The schema sent as output_config.format. transform_schema() removes
    what the API does not support; it also drops string patterns, but the API
    supports simple ones like ours, so the evidence pattern is put back to
    constrain generation itself. validate() still checks the full rules."""
    schema = anthropic.transform_schema(FindingsResponse)
    for model in schema["$defs"].values():
        items = model.get("properties", {}).get("evidence", {}).get("items")
        if items is not None:
            items.pop("description", None)
            items["pattern"] = EVIDENCE_PATTERN
    return schema


SCHEMA = _api_schema()

# String enum fields whose capitalisation the API does not guarantee (per the
# structured-outputs docs); compared case-insensitively, see _canonical_case.
_ENUMS = {
    "issue_type": list(LOCATIONS),
    "statement_kind": ["observation", "inference", "judgement"],
}
_LOCATION_ENUMS = {
    "element": ["purposes", "third_party_sharing", "retention", "user_rights", "contact"],
    "kind": ["cookie", "domain"],
}


class SchemaFailure(Exception):
    """The output does not match the finding schema; the message says where."""


def _canonical_case(value, allowed, where, warnings):
    """The API may return an enum value with different capitalisation. Accept
    it as the listed value and note it; anything else is left for validation."""
    if isinstance(value, str) and value not in allowed:
        for a in allowed:
            if value.lower() == a.lower():
                warnings.append(f"{where}: enum value {value!r} read as {a!r} (capitalisation)")
                return a
    return value


def validate(raw_text: str) -> tuple[list[dict], list[str]]:
    """Parse and validate the model's answer.

    Returns (findings, warnings). Raises SchemaFailure if the answer is not
    valid JSON or any finding does not match its shape. Warnings do not make
    the answer invalid: an explanation longer than two sentences is recorded
    as a warning (decided 13 December), as is an enum read case-insensitively.
    """
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as e:
        raise SchemaFailure(f"not valid JSON: {e}") from None
    if not isinstance(data, dict) or set(data) != {"findings"} or not isinstance(data["findings"], list):
        raise SchemaFailure('top level must be exactly {"findings": [...]}')

    findings, warnings, errors = [], [], []
    for i, f in enumerate(data["findings"]):
        where = f"findings[{i}]"
        if not isinstance(f, dict):
            errors.append(f"{where}: not an object")
            continue
        f = dict(f)
        for key, allowed in _ENUMS.items():
            f[key] = _canonical_case(f.get(key), allowed, f"{where}.{key}", warnings)
        if isinstance(f.get("location"), dict):
            loc = dict(f["location"])
            for key, allowed in _LOCATION_ENUMS.items():
                if key in loc:
                    loc[key] = _canonical_case(loc[key], allowed, f"{where}.location.{key}", warnings)
            f["location"] = loc

        model = FINDING_MODELS.get(f.get("issue_type"))
        if model is None:
            errors.append(f"{where}.issue_type: {f.get('issue_type')!r} is not one of R1-R7")
            continue
        try:
            finding = model.model_validate(f, strict=True).model_dump(mode="json")
        except ValidationError as e:
            for err in e.errors():
                path = ".".join(str(p) for p in err["loc"])
                errors.append(f"{where}.{path}: {err['msg']}")
            continue
        n = len(split_sentences(finding["explanation"]))
        if n > 2:
            warnings.append(f"{where}.explanation: {n} sentences (at most two asked)")
        findings.append(finding)

    if errors:
        raise SchemaFailure("; ".join(errors))
    return findings, warnings
