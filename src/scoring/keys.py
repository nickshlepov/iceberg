"""Answer-key files: one JSON file per site, kept outside the repository.

A key lists the site's planted issues (each with a primary location and a
fixed list of accepted aliases), its decoys (legitimate features planted to
tempt a false flag) and its borderline cases (arguable, never scored as an
issue). Locations have exactly the shapes of the finding schema, so a key
location and a finding location are the same kind of object.

Keys are checked strictly when loaded: an unknown field, a bad shape or an
overlap stops scoring with a message, so a typo in a key cannot quietly
change a score.
"""
import json
from pathlib import Path
from typing import Literal, Union

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator

from src.arms.findings import LOCATIONS, CookieOrDomainLocation, SentenceLocation
from src.scoring.match import location_matches

IssueType = Literal["R1", "R2", "R3", "R4", "R5", "R6", "R7"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class R7Aliases(_Strict):
    """R7 has two parts, so its aliases are given per part: a finding hits if
    its sentence matches the primary or a sentence alias, and its cookie or
    domain matches the primary or a target alias."""
    sentence: list[SentenceLocation] = []
    target: list[CookieOrDomainLocation] = []


class Issue(_Strict):
    id: str
    issue_type: IssueType
    location: Union[dict, str]
    aliases: Union[list, R7Aliases] = []

    @model_validator(mode="after")
    def _shapes(self):
        shape = TypeAdapter(LOCATIONS[self.issue_type])
        self.location = _dump(shape.validate_python(self.location))
        if self.issue_type == "R7":
            if isinstance(self.aliases, list):
                if self.aliases:
                    raise ValueError(f"{self.id}: R7 aliases are given per part: {{\"sentence\": [...], \"target\": [...]}}")
                self.aliases = R7Aliases()
        else:
            if not isinstance(self.aliases, list):
                raise ValueError(f"{self.id}: aliases must be a list of locations")
            self.aliases = [_dump(shape.validate_python(a)) for a in self.aliases]
        return self


class Decoy(_Strict):
    id: str
    issue_types: list[IssueType] = Field(min_length=1)  # the types a flag on it would claim
    location: Union[dict, str]
    aliases: list = []

    @model_validator(mode="after")
    def _shapes(self):
        for t in self.issue_types:
            shape = TypeAdapter(LOCATIONS[t])
            for loc in [self.location] + self.aliases:
                try:
                    shape.validate_python(loc)
                except Exception:
                    raise ValueError(f"{self.id}: location {loc!r} does not fit issue type {t}") from None
        return self


class Borderline(_Strict):
    id: str
    issue_type: IssueType
    location: Union[dict, str]
    aliases: list = []
    rule: str  # which rule makes it arguable

    @model_validator(mode="after")
    def _shapes(self):
        shape = TypeAdapter(LOCATIONS[self.issue_type])
        self.location = _dump(shape.validate_python(self.location))
        self.aliases = [_dump(shape.validate_python(a)) for a in self.aliases]
        return self


class Key(_Strict):
    site_id: str
    key_version: str
    written: str
    issues: list[Issue] = []
    decoys: list[Decoy] = []
    borderline: list[Borderline] = []

    @model_validator(mode="after")
    def _no_overlaps(self):
        ids = [x.id for x in self.issues + self.decoys + self.borderline]
        if len(ids) != len(set(ids)):
            raise ValueError(f"duplicate ids: {sorted(i for i in ids if ids.count(i) > 1)}")
        # Two entries of the same type must not share a location or alias, or
        # one finding could match both and the counts would depend on order.
        entries = [(i.id, i.issue_type, places(i)) for i in self.issues]
        entries += [(b.id, b.issue_type, places(b)) for b in self.borderline]
        entries += [(d.id, t, places(d)) for d in self.decoys for t in d.issue_types]
        for n, (id_a, type_a, locs_a) in enumerate(entries):
            for id_b, type_b, locs_b in entries[n + 1:]:
                if id_a == id_b or type_a != type_b or type_a == "R7":
                    continue
                if any(location_matches(type_a, a, b) or location_matches(type_a, b, a) for a in locs_a for b in locs_b):
                    raise ValueError(f"{id_a} and {id_b} ({type_a}) share a location or alias")
        return self


def _dump(value):
    return value.model_dump() if isinstance(value, BaseModel) else value


def places(entry) -> list:
    """Primary location plus aliases, for entries whose aliases are a list."""
    if isinstance(entry.aliases, R7Aliases):
        return [entry.location]
    return [_dump(entry.location)] + [_dump(a) for a in entry.aliases]


class KeyError_(Exception):
    """A key file is missing, unreadable or invalid; the message says which."""


def load_key(folder: Path, site_id: str) -> Key | None:
    """The key for one site, or None if the folder has no file for it."""
    path = Path(folder) / f"{site_id}.json"
    if not path.is_file():
        return None
    try:
        key = Key.model_validate(json.loads(path.read_text(encoding="utf-8")))
    except Exception as e:
        raise KeyError_(f"{path.name}: {e}") from None
    if key.site_id != site_id:
        raise KeyError_(f"{path.name}: site_id is {key.site_id!r}, file name says {site_id!r}")
    return key
