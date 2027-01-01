"""robots.txt: may the pages of a capture be opened?

    found = read(visit, "https://www.example.ca")     one file per origin
    allows(found, "https://www.example.ca/privacy")

Nick's decision: a file that does not exist or is refused (4xx) means no
restrictions; a server error (5xx) or no answer means "not readable", and then
nothing is opened.

The file is fetched by the browser itself, in a visit of its own, so that it
adds nothing to the evidence. The browser has no name of its own in robots.txt,
so the rules for everybody ("User-agent: *") apply. Python's own reader
is not used: it does not know "*" and "$" inside a rule, and takes the first
rule that fits instead of the longest (RFC 9309).
"""
import re
from urllib.parse import unquote, urlsplit

from playwright.sync_api import Error

RULES, NO_RULES, NOT_READABLE = "rules", "no restrictions", "not readable"
SECONDS = 30


def origin(address: str) -> str:
    parts = urlsplit(address)
    return f"{parts.scheme}://{parts.netloc.rpartition('@')[2]}"


def read(visit, where: str) -> dict:
    """Fetch one robots.txt in an open visit. Starts as not readable."""
    found = {"origin": where, "result": NOT_READABLE, "status": None, "text": ""}
    answers = []

    def note(response):
        if response.request.is_navigation_request() and response.frame == visit.page.main_frame:
            answers.append(response)
    visit.page.on("response", note)
    try:
        visit.page.goto(where + "/robots.txt", timeout=SECONDS * 1000)
    except Error:
        pass  # Chrome also reports an error for an empty 404; the status decides
    finally:
        visit.page.remove_listener("response", note)
    if not answers:
        return found
    found["status"] = answers[-1].status  # the last one: redirects are followed
    if 400 <= found["status"] < 500:
        found["result"] = NO_RULES
    elif 200 <= found["status"] < 300:
        try:
            found.update(text=answers[-1].body().decode("utf-8-sig", "replace"), result=RULES)
        except Error:
            pass  # for example sent as a download
    return found


def allows(found: dict, address: str) -> bool:
    if found["result"] == NO_RULES:
        return True
    if found["result"] != RULES:
        return False
    parts = urlsplit(address)
    path = unquote(parts.path or "/") + (f"?{unquote(parts.query)}" if parts.query else "")
    fitting = [(len(rule), kind == "allow") for kind, rule in _rules(found["text"]) if _fits(rule, path)]
    return max(fitting)[1] if fitting else True  # the longest rule counts; "allow" wins a tie


def _rules(text: str) -> list[tuple[str, str]]:
    """All rules of the groups for everybody. Several "User-agent" lines in a row
    share the rules below them."""
    rules, agents, in_rules = [], [], False
    for line in text.splitlines():
        name, colon, value = line.split("#")[0].partition(":")
        name, value = name.strip().lower(), value.strip()
        if not colon:
            continue
        if name == "user-agent":
            agents = [value] if in_rules else agents + [value]
            in_rules = False
        elif name in ("allow", "disallow"):
            in_rules = True
            if "*" in agents and value:  # an empty "Disallow:" forbids nothing
                rules.append((name, unquote(value)))
    return rules


def _fits(rule: str, path: str) -> bool:
    end = rule.endswith("$")
    pattern = ".*".join(re.escape(piece) for piece in rule.removesuffix("$").split("*"))
    return re.match(pattern + ("$" if end else ""), path) is not None
