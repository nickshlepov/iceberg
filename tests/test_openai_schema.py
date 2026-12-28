"""Arm B's answer format allows exactly the answers arm A's format allows."""
import json

import pytest

from src.arms.findings import SCHEMA
from src.arms.openai_schema import OPENAI_SCHEMA, adapt


def nodes(node, path="$"):
    """Every object in the schema with its place."""
    if isinstance(node, dict):
        yield path, node
        for k, v in node.items():
            yield from nodes(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from nodes(v, f"{path}[{i}]")


def undo(new, old):
    """Take back the two documented changes, and nothing else."""
    if isinstance(old, list):
        assert len(new) == len(old)
        return [undo(n, o) for n, o in zip(new, old)]
    if not isinstance(old, dict):
        return new
    new = dict(new)
    if "const" in old:
        assert len(new["enum"]) == 1
        new["const"] = new.pop("enum")[0]
    if ("const" in old or "enum" in old) and "type" not in old:
        values = [old["const"]] if "const" in old else old["enum"]
        # The stated type must be true for every listed value, or it would forbid some.
        assert all(isinstance(v, {"string": str, "number": (int, float)}[new["type"]]) for v in values)
        del new["type"]
    return {k: undo(v, old[k]) if k in old else v for k, v in new.items()}


def test_undoing_the_two_changes_gives_arm_a_s_format_back():
    assert OPENAI_SCHEMA != SCHEMA
    assert undo(OPENAI_SCHEMA, SCHEMA) == SCHEMA


def test_arm_a_s_format_is_not_touched():
    before = json.dumps(SCHEMA)
    adapt(SCHEMA)
    assert json.dumps(SCHEMA) == before and '"const"' in before


def test_no_const_is_left_and_every_list_of_values_has_a_type():
    for path, node in nodes(OPENAI_SCHEMA):
        assert "const" not in node, path
        assert "enum" not in node or node["type"] in ("string", "number"), path


def test_strict_mode_rules():
    # OpenAI: an object at the top; every field required; no other fields; no anyOf at the top.
    assert OPENAI_SCHEMA["type"] == "object" and "anyOf" not in OPENAI_SCHEMA
    for path, node in nodes(OPENAI_SCHEMA):
        if node.get("type") == "object":
            assert node["additionalProperties"] is False, path
            assert sorted(node["required"]) == sorted(node["properties"]), path


def test_the_sdk_s_own_strict_step_changes_nothing():
    from openai.lib._pydantic import _ensure_strict_json_schema
    copy = json.loads(json.dumps(OPENAI_SCHEMA))
    assert _ensure_strict_json_schema(copy, path=(), root=copy) == OPENAI_SCHEMA


@pytest.mark.parametrize("values", [["a", 1], [True, False], [None]])
def test_a_list_without_one_clear_type_stops(values):
    with pytest.raises(ValueError):
        adapt({"enum": values})
