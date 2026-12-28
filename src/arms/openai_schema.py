"""The finding schema in the form OpenAI's strict mode documents.

OpenAI's guide does not list `const` as supported, and every enum in it states
its type. So `const: x` becomes a list with the one allowed value x, and every
list of allowed values gets its type. Both ways of writing allow exactly the
same answers, and every answer still goes through validate() in findings.py.
"""
from src.arms.findings import SCHEMA


def _type_of(values: list) -> str:
    if all(isinstance(v, str) for v in values):
        return "string"
    if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in values):
        return "number"
    raise ValueError(f"no single type for the allowed values {values!r}")


def adapt(node):
    """A copy of the schema with those two changes and no other."""
    if isinstance(node, list):
        return [adapt(x) for x in node]
    if not isinstance(node, dict):
        return node
    out = {k: adapt(v) for k, v in node.items()}
    if "const" in out:
        out["enum"] = [out.pop("const")]
    if isinstance(out.get("enum"), list):
        out["type"] = _type_of(out["enum"])
    return out


OPENAI_SCHEMA = adapt(SCHEMA)
