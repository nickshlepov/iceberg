"""The consent banner of a real website: find it, press what Nick confirmed, check.

    look = observe(visit)                      proposes: which boxes look like a banner
    follow(visit, sheet, control)              opens the settings for the second look
    choose(visit, sheet, "reject", page_two)   the confirmed clicks, then all checks

The sheet is what Nick confirmed for one site:
    {"present": True,
     "controls": [{"type": "button", "label": "Accept"}, ...],   first screen, in order
     "answers": {"Reject non-essential": "reject", "Settings": "opens settings"},
     "opened": ["Settings"],     settings whose screen Nick has seen on a look
     "reject": [{"type": "button", "label": "Settings"}, {"type": ..., "label": ...}],
     "accept": [{"type": "button", "label": "Accept"}]}
"reject" or "accept" is None if the banner offers no such way anywhere, so it is
refused while a control opens settings that nobody has looked at. Every label
that is not on the rubric's word lists needs an answer:
    "accept", "reject", "neither", "opens settings", or
    "saves switches"  a button like "Save my choices"; it rejects only if every
                      switch is off, and that is checked at the click

Two rules everything here serves:
  - A label that is not on the lists is a question, never clicked on a guess.
  - A visit counts as "after_reject" only when all checks have passed. It starts
    as "failed", so an error at any point leaves it that way.
"""
from dataclasses import dataclass, field
from pathlib import Path

from playwright.sync_api import Error

# The rubric's word lists and its rule for comparing labels, from the one place
# that is tested against the rubric.
from src.baseline.rules import ACCEPT, REJECT
from src.baseline.rules import _norm as norm

PAGE_SCRIPT = Path(__file__).with_name("banner_page.js").read_text(encoding="utf-8")
CLICK_SECONDS = 5

ACCEPTS, REJECTS, NEITHER, SAVES, SETTINGS, CLOSES, QUESTION = (
    "accept", "reject", "neither", "saves switches", "opens settings", "close", "question")
ANSWERS = (ACCEPTS, REJECTS, NEITHER, SAVES, SETTINGS)
SWITCHES = ("checkbox", "radio")
_LISTED = {**{norm(w): ACCEPTS for w in ACCEPT}, **{norm(w): REJECTS for w in REJECT}}
_CLOSE = {"×", "✕", "✖", "✗", "x", "close", "fermer", "dismiss"}

# Boxes of widespread consent tools. Only a help in finding: a banner of an
# unknown tool is found by its words. Names from memory, to be seen in practice.
TOOLS = {
    "OneTrust": "#onetrust-banner-sdk, #onetrust-pc-sdk",
    "Cookiebot": "#CybotCookiebotDialog",
    "Didomi": "#didomi-notice, .didomi-popup-container",
    "Usercentrics": "#usercentrics-root, #usercentrics-cmp-ui",
    "CookieYes": ".cky-consent-container, #cookie-law-info-bar",
    "Complianz": ".cmplz-cookiebanner",
    "Osano": ".osano-cm-dialog, .cc-window",
    "TrustArc": "#truste-consent-track",
    "iubenda": "#iubenda-cs-banner",
    "Termly": "#termly-code-snippet-support",
    "Quantcast": ".qc-cmp2-container",
    "HubSpot": "#hs-eu-cookie-confirmation",
}


class SheetError(ValueError):
    """The confirmed sheet is incomplete or contradicts itself."""


class ChoiceFailed(Exception):
    """The choice could not be made or verified; the message says why."""


@dataclass
class Banner:
    text: str
    controls: list[dict]        # type, label, means
    tool: str | None
    sure: bool                  # False: shown to Nick as "perhaps a banner"
    in_frame: bool
    switches_on: list[str]
    switch_count: int
    _elements: list = field(repr=False, default_factory=list)
    _box: object = field(repr=False, default=None)

    def facts(self) -> dict:
        """What goes into a record: no elements."""
        return {k: getattr(self, k) for k in ("text", "controls", "tool", "sure", "in_frame", "switches_on")}

    def picture(self) -> bytes:
        # scale: the same size on a screen with a higher resolution (MacBook)
        return self._box.screenshot(animations="disabled", scale="css")


def meaning(label: str, aria: str = "", answers: dict | None = None) -> str:
    """What a control does, by the rubric's lists or else by Nick's answer."""
    label = norm(label)
    if label in _LISTED:
        return _LISTED[label]
    for asked, answer in (answers or {}).items():
        if norm(asked) == label:
            return answer
    # A "×" is neither accept nor reject, unless it is itself labelled as one.
    if label in _CLOSE and norm(aria) not in _LISTED:
        return CLOSES
    return QUESTION


# --- finding ---

def find(visit) -> list[Banner]:
    """All boxes that look like a banner now, the likeliest first. Raises
    ChoiceFailed if a frame could not be read: "none found" must mean it."""
    banners = []
    for frame in visit.page.frames:
        main = frame == visit.page.main_frame
        for attempt in range(3):
            try:
                if not main and not frame.frame_element().is_visible():
                    break
                handle = frame.evaluate_handle(
                    PAGE_SCRIPT, {"listed": list(_LISTED), "isFrame": not main, "tools": TOOLS})
                banners += _banners(handle, in_frame=not main)
                break
            except Error:
                if not main and frame.is_detached():
                    break
                if attempt == 2:
                    raise ChoiceFailed("a frame of the page could not be searched for a banner")
                visit.page.wait_for_timeout(500)  # the frame may just be changing
    return sorted(banners, key=lambda b: (not b.sure, -sum(c["means"] in (ACCEPTS, REJECTS) for c in b.controls)))


def _banners(handle, in_frame: bool) -> list[Banner]:
    found = handle.evaluate("""(all) => all.map((b) => ({
        text: b.text, tool: b.tool, sure: b.sure, on: b.switchesOn, count: b.switchCount,
        controls: b.controls.map(({type, label, aria}) => ({type, label, aria}))}))""")
    banners = []
    for i, b in enumerate(found):
        banners.append(Banner(
            text="\n".join(" ".join(line.split()) for line in b["text"].splitlines() if line.strip()),
            controls=[_control(c) for c in b["controls"]],
            tool=b["tool"], sure=b["sure"], in_frame=in_frame, switches_on=b["on"], switch_count=b["count"],
            _elements=[handle.evaluate_handle("(all, [i, j]) => all[i].controls[j].el", [i, j]).as_element()
                       for j in range(len(b["controls"]))],
            _box=handle.evaluate_handle("(all, i) => all[i].el", i).as_element(),
        ))
    return banners


def _control(c: dict) -> dict:
    control = {"type": c["type"], "label": c["label"], "means": meaning(c["label"], c["aria"])}
    if c["aria"] and norm(c["aria"]) != norm(c["label"]):
        control["aria"] = c["aria"]  # a hidden second label, for example on a "×"
    return control


def observe(visit) -> dict:
    """On a page that has settled: the banners before and after one scroll to
    the bottom. Used by the look and in every visit. Clicks nothing."""
    before = find(visit)
    scrolled = visit.scroll()
    after = find(visit)
    return {"banners": before, "after_scroll": after, "scrolled": scrolled,
            # False if the scroll made a banner disappear, appear or change.
            "stable": [_signature(b.controls) for b in before if b.sure]
            == [_signature(b.controls) for b in after if b.sure]}


def _signature(controls: list[dict]) -> list[tuple]:
    """Two banners are the same if they offer the same controls in the same order."""
    return [(c["type"], norm(c["label"])) for c in controls]


# --- the confirmed sheet ---

def check_sheet(sheet: dict) -> None:
    """Refuse a sheet that leaves anything open or contradicts itself."""
    paths = {a: sheet.get(a) for a in (ACCEPTS, REJECTS)}
    controls, answers = sheet.get("controls") or [], sheet.get("answers") or {}
    if not isinstance(sheet.get("present"), bool):
        raise SheetError("it is not confirmed whether there is a banner")
    if not sheet["present"]:
        if controls or any(paths.values()):
            raise SheetError("'no banner' is confirmed, but controls or clicks are given")
        return
    if not controls:
        raise SheetError("the banner's controls are missing")
    named = controls + [step for path in paths.values() for step in path or []]
    labelled = {norm(c["label"]) for c in named if norm(c.get("aria", "")) in _LISTED}
    for label, answer in answers.items():
        if answer not in ANSWERS:
            raise SheetError(f"{label!r}: the answer must be one of {', '.join(ANSWERS)}")
        if norm(label) in _LISTED and answer != _LISTED[norm(label)]:
            raise SheetError(f"{label!r} is on the rubric's list of {_LISTED[norm(label)]} options")
        if norm(label) in _CLOSE and norm(label) not in labelled and answer != NEITHER:
            raise SheetError("a close button is neither accept nor reject")
    means = [meaning(c["label"], c.get("aria", ""), answers) for c in controls]
    open_questions = [c["label"] for c, m in zip(controls, means) if m == QUESTION]
    if open_questions:
        raise SheetError(f"not answered yet: {', '.join(map(repr, open_questions))}")
    opened = {norm(label) for label in sheet.get("opened") or []}
    unseen = [c["label"] for c, m in zip(controls, means) if m == SETTINGS and norm(c["label"]) not in opened]
    for action, path in paths.items():
        if path is None:
            if action in means:
                raise SheetError(f"the first screen has a way to {action}, but no clicks for it are confirmed")
            if unseen:
                raise SheetError(f"no way to {action} is confirmed, but nobody has seen what {unseen[0]!r} opens")
            continue
        if not path:
            raise SheetError(f"the clicks for {action} are empty")
        *steps, last = [meaning(step["label"], step.get("aria", ""), answers) for step in path]
        if last != action and not (action == REJECTS and last == SAVES):
            raise SheetError(f"the last click for {action} ({path[-1]['label']!r}) does not {action}")
        if any(s in (ACCEPTS, REJECTS, SAVES, QUESTION, CLOSES) for s in steps):
            raise SheetError(f"a click before the last one for {action} is itself a choice, or not answered")


# --- pressing and verifying ---

def choose(visit, sheet: dict, action: str, second_page: str) -> dict:
    """Make one choice on the opened, settled home page: scroll once, press the
    confirmed controls, check that the banner closed, open the second page,
    check that it did not return. Returns the outcome, also kept in visit.record:

        result  "made", "not made" (nothing to press: a fact about the site) or "failed"
        state   "after_reject" or "after_accept" if made, else None
    """
    if action not in (ACCEPTS, REJECTS):
        raise ValueError(action)
    check_sheet(sheet)
    outcome = {"asked": action, "result": "failed", "state": None, "reason": "did not finish", "clicks": []}
    visit.record["choice"] = outcome
    try:
        if not visit.record["pages"] or not _loaded(visit.record["pages"][-1]):
            raise ChoiceFailed("the home page did not load")  # not the same as "no banner"
        _expect(visit, sheet, "before the scroll")
        visit.scroll()
        _expect(visit, sheet, "after the scroll")
        if not sheet["present"]:
            outcome.update(result="not made", reason="no banner")
        elif sheet[action] is None:
            outcome.update(result="not made", reason=f"no way to {action} was offered")
        else:
            _press(visit, sheet, action, sheet[action], outcome["clicks"])
            _expect_none(visit, sheet, "the banner did not close after the click")
            if not _loaded(visit.open(second_page)):
                raise ChoiceFailed("the second page did not load")
            _expect_none(visit, sheet, "the banner returned on the second page")
            outcome.update(result="made", state=f"after_{action}", reason=None)
    except ChoiceFailed as e:
        outcome["reason"] = str(e)
    except Error as e:
        outcome["reason"] = "browser error: " + e.message.splitlines()[0]
    return outcome


def check_without_choice(visit, sheet: dict) -> dict:
    """The visit before a choice, on the opened, settled home page: is the banner
    the confirmed one, before and after one scroll? Presses nothing. "picture" is
    taken before the scroll: the banner's first screen."""
    check_sheet(sheet)
    seen = {"as_confirmed": False, "reason": None, "banner": None, "picture": None}
    try:
        banner = _expect(visit, sheet, "before the scroll")
        if banner:
            seen.update(banner=banner.facts(), picture=banner.picture())
        visit.scroll()
        _expect(visit, sheet, "after the scroll")
        seen["as_confirmed"] = True
    except ChoiceFailed as e:
        seen["reason"] = str(e)
    except Error as e:
        seen["reason"] = "browser error: " + e.message.splitlines()[0]
    return seen


def follow(visit, sheet: dict, control: dict) -> list[Banner]:
    """For the second look: press one control of the first screen that Nick has
    marked as "opens settings", and return what is there then. Nothing else can
    be pressed here, so a look never makes a choice."""
    first_screen = _signature(sheet.get("controls") or [])
    if (control["type"], norm(control["label"])) not in first_screen or control["type"] in SWITCHES \
            or meaning(control["label"], control.get("aria", ""), sheet.get("answers")) != SETTINGS:
        raise SheetError(f"{control['label']!r} is not confirmed as a control that opens the settings")
    _click(visit, control)
    return find(visit)


def _press(visit, sheet, action, path, clicks):
    for step in path[:-1]:
        _click(visit, step)
        clicks.append(step["label"])
    last = path[-1]
    if meaning(last["label"], last.get("aria", ""), sheet.get("answers")) == SAVES:
        # "Save my choices" with a switch still on would accept something.
        banner, _ = _locate(visit, last)
        if banner.switch_count == 0:
            raise ChoiceFailed("no switches were found, so saving them proves no rejection")
        if banner.switches_on:
            raise ChoiceFailed(f"switches still on: {', '.join(map(repr, banner.switches_on))}")
    _click(visit, last, final=True)
    clicks.append(last["label"])


def _locate(visit, step: dict):
    """The one control with exactly this type and label, inside a banner."""
    matches = [(b, e) for b in find(visit) for c, e in zip(b.controls, b._elements)
               if (c["type"], norm(c["label"])) == (step["type"], norm(step["label"]))]
    if len(matches) != 1:
        raise ChoiceFailed(f"the control {step['label']!r} was found {len(matches)} times, not once")
    return matches[0]


def _click(visit, step: dict, final: bool = False):
    _, element = _locate(visit, step)
    if final:
        # The evidence "after the click" starts here, at the choice itself and
        # not at a "Settings" click before it: until now nothing was chosen.
        visit.phase = "after_click"
    try:
        # Without force: a control that is covered or moving is not clicked.
        element.click(timeout=CLICK_SECONDS * 1000)
    except Error:
        raise ChoiceFailed(f"the control {step['label']!r} could not be clicked")
    visit.settle("click")


def _loaded(page: dict) -> bool:
    return page["error"] is None and page["status"] is not None and page["status"] < 400


def _expect(visit, sheet: dict, when: str) -> Banner | None:
    """The banner in this visit must be the one Nick confirmed, or be absent as
    confirmed. Each look is noted in the visit, as failed until it has passed."""
    check = {"when": when, "as_confirmed": False}
    visit.record["banner_checks"].append(check)
    banners = find(visit)
    check["changed"] = True  # from here on a failure means another banner, not a technical problem
    same = [b for b in banners if sheet["present"] and _signature(b.controls) == _signature(sheet["controls"])]
    if sheet["present"] and not same:
        raise ChoiceFailed(f"the confirmed banner was not there {when}")
    if not sheet["present"] and any(b.sure for b in banners):
        raise ChoiceFailed(f"a banner was there {when}, although 'no banner' is confirmed")
    check.update(as_confirmed=True, changed=False)
    return same[0] if same else None


def _expect_none(visit, sheet: dict, problem: str):
    # Any likely banner counts, not only the confirmed one: a different box in
    # its place ("Are you sure?") would mean that nothing has been decided yet.
    confirmed = _signature(sheet["controls"])
    if any(b.sure or _signature(b.controls) == confirmed for b in find(visit)):
        raise ChoiceFailed(problem)
