"""The site spec: what a synthetic site contains and does, as facts.

A spec never says why a site behaves as it does or what is wrong with it.
Every model forbids unknown fields, so a label such as an issue type cannot
slip in by mistake: the spec would be refused.
"""
import json
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.bundle.notice import split_sentences
from src.generator.catalogue import CATALOGUE, EMBEDS

TOKEN = r"^[A-Za-z0-9_-]+$"  # cookie names and stored values: plain tokens only


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Paragraph(Strict):
    p: list[str] = Field(min_length=1, description="The paragraph's sentences, in order")


class BulletList(Strict):
    ul: list[str] = Field(min_length=1, description="The list's items, one sentence each")


class EmbedBlock(Strict):
    embed: str = Field(description="Id of an entry in the spec's embeds: where it sits on the page")


class Section(Strict):
    heading: Optional[str] = None  # None: the part before the first heading
    blocks: list[Paragraph | BulletList] = Field(min_length=1)


class HomeSection(Section):
    blocks: list[Paragraph | BulletList | EmbedBlock] = Field(min_length=1)


class Page(Strict):
    title: str
    sections: list[Section] = Field(min_length=1)


class HomePage(Page):
    sections: list[HomeSection] = Field(min_length=1)


class Control(Strict):
    label: str
    element: Literal["button", "link", "text"]
    # accept / reject store the choice; open_settings shows the second screen;
    # save stores accept if any unlocked box is ticked, otherwise reject.
    action: Literal["accept", "reject", "open_settings", "save"]
    # primary/quiet: today's two button looks; prominent: a larger button;
    # muted: a small grey button; faint: a small pale link. On a link or text,
    # primary means the plain look they always had.
    style: Literal["primary", "quiet", "prominent", "muted", "faint"] = "primary"

    @model_validator(mode="after")
    def _style_fits(self):
        allowed = {"button": ("primary", "quiet", "prominent", "muted"),
                   "link": ("primary", "faint"), "text": ("primary",)}[self.element]
        if self.style not in allowed:
            raise ValueError(f"style {self.style!r} does not fit a {self.element}; allowed: {allowed}")
        return self


class Toggle(Strict):
    label: str
    checked: bool = False
    locked: bool = False


class SecondScreen(Strict):
    heading: str
    toggles: list[Toggle] = []
    controls: list[Control] = Field(min_length=1)


class Banner(Strict):
    text: str = Field(description="The banner's text; {link}, if present, marks where the notice link sits")
    link_text: Optional[str] = None  # needed only when the text has a {link}
    first_screen: list[Control] = Field(min_length=1)
    second_screen: Optional[SecondScreen] = None

    @model_validator(mode="after")
    def _controls(self):
        # Zero or one notice link: a banner may have no link at all (dev-11).
        links = self.text.count("{link}")
        if links > 1:
            raise ValueError("banner text may hold at most one {link}")
        if links == 1 and not self.link_text:
            raise ValueError("banner text has a {link}, so link_text is needed")
        first = [c.action for c in self.first_screen]
        second = [c.action for c in self.second_screen.controls] if self.second_screen else []
        if "save" in first:
            raise ValueError("save belongs on the second screen")
        if "open_settings" in second:
            raise ValueError("open_settings belongs on the first screen")
        if ("open_settings" in first) != (self.second_screen is not None):
            raise ValueError("a second screen needs an open_settings control on the first screen, and the other way round")
        if self.accept_route() is None:
            raise ValueError("the banner offers no way to accept")
        if self.reject_route() is None:
            raise ValueError("the banner offers no way to reject")
        return self

    # Routes as (screen, position) pairs, counted from 1; the builder turns
    # them into the clickpath. The shortest route wins.
    def _find(self, controls, action):
        return next((i for i, c in enumerate(controls, 1) if c.action == action), None)

    def _via_settings(self, action):
        if not self.second_screen:
            return None
        n = self._find(self.second_screen.controls, action)
        return [(1, self._find(self.first_screen, "open_settings")), (2, n)] if n else None

    def accept_route(self):
        n = self._find(self.first_screen, "accept")
        return [(1, n)] if n else self._via_settings("accept")

    def reject_route(self):
        n = self._find(self.first_screen, "reject")
        if n:
            return [(1, n)]
        route = self._via_settings("reject")
        ticked = self.second_screen and any(t.checked and not t.locked for t in self.second_screen.toggles)
        if route is None and self.second_screen and not ticked:
            route = self._via_settings("save")  # saving with nothing ticked rejects
        return route


class ChoiceCookie(Strict):
    name: str = Field(pattern=TOKEN)
    max_age_days: int = Field(gt=0)
    accepted: str = Field(pattern=TOKEN)
    rejected: str = Field(pattern=TOKEN)


class FirstPartyCookie(Strict):
    name: str = Field(pattern=TOKEN)
    max_age_days: Optional[int] = Field(default=None, gt=0)  # None: ends with the browser session


class Runs(Strict):
    """When it loads on a page, by the choice stored at that moment."""
    no_choice: bool
    after_accept: bool
    after_reject: bool


class CookiesPerState(Strict):
    """Which variant loads, by the choice stored when it loads. All three
    states are required, so nothing is left to a default."""
    no_choice: Literal["set", "none"]
    after_accept: Literal["set", "none"]
    after_reject: Literal["set", "none"]


class Service(Strict):
    service: str
    tracking_id: str
    runs: Runs
    # What the Reject click does to it if it is already running on the page.
    on_reject_click: Literal["keeps_running", "stops_and_deletes_cookies"] = "keeps_running"
    # "none": the service runs with the switch its vendor documents for
    # sending requests without setting cookies. Per state: that switch in
    # some states only. A "none" in a state where it does not run is allowed
    # and has no effect.
    cookies: Literal["set", "none"] | CookiesPerState = "set"

    def uses_none(self) -> bool:
        if isinstance(self.cookies, CookiesPerState):
            return "none" in self.cookies.model_dump().values()
        return self.cookies == "none"

    @model_validator(mode="after")
    def _known(self):
        if self.service not in CATALOGUE:
            raise ValueError(f"unknown service {self.service!r}; known: {sorted(CATALOGUE)}")
        CATALOGUE[self.service].check_id(self.tracking_id)
        if self.uses_none() and CATALOGUE[self.service].load_js_none is None:
            raise ValueError(f"{self.service}: the vendor documents no way to run without cookies")
        return self


class Embed(Strict):
    id: str = Field(pattern=r"^[a-z][a-z0-9]*$")  # also names the site's load function
    embed: str
    bbox: Optional[str] = Field(default=None, pattern=r"^-?[0-9.]+,-?[0-9.]+,-?[0-9.]+,-?[0-9.]+$")  # maps only
    title: str
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    runs: Runs
    on_reject_click: Literal["keeps_running", "removed"] = "keeps_running"

    @model_validator(mode="after")
    def _known(self):
        if self.embed not in EMBEDS:
            raise ValueError(f"unknown embed {self.embed!r}; known: {sorted(EMBEDS)}")
        if EMBEDS[self.embed].needs_bbox != (self.bbox is not None):
            raise ValueError(f"{self.embed}: bbox is needed for a map and only for a map")
        return self


class Spec(Strict):
    site_id: str = Field(pattern=r"^[a-z0-9-]+$")
    site_name: str
    home: HomePage
    notice: Page
    banner: Banner
    choice_cookie: ChoiceCookie
    first_party_cookies: list[FirstPartyCookie] = []
    services: list[Service] = []
    embeds: list[Embed] = []

    @model_validator(mode="after")
    def _sentences_survive(self):
        """The bundle numbers notice sentences with its own splitter. If a spec
        sentence would split differently, S-numbers would shift, so refuse."""
        for section in self.notice.sections:
            for block in section.blocks:
                if isinstance(block, Paragraph):
                    groups = [block.p]
                else:
                    groups = [[item] for item in block.ul]
                for sentences in groups:
                    for s in sentences:
                        if " ".join(s.split()) != s:
                            raise ValueError(f"extra whitespace in notice sentence: {s!r}")
                    back = split_sentences(" ".join(sentences))
                    if back != sentences:
                        raise ValueError(f"notice sentences would split differently: {sentences} -> {back}")
        names = [s.service for s in self.services]
        if len(names) != len(set(names)):
            raise ValueError("a service is listed twice")
        return self

    @model_validator(mode="after")
    def _embeds_placed(self):
        """Every embed sits on the home page exactly once, and every placement
        names a known embed."""
        placed = [b.embed for s in self.home.sections for b in s.blocks if isinstance(b, EmbedBlock)]
        ids = [e.id for e in self.embeds]
        if sorted(placed) != sorted(ids) or len(ids) != len(set(ids)):
            raise ValueError(f"each embed must be placed once on the home page: embeds {ids}, placed {placed}")
        return self


def load(path: Path) -> Spec:
    return Spec.model_validate(json.loads(Path(path).read_text(encoding="utf-8")))
