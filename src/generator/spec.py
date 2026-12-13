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
from src.generator.catalogue import CATALOGUE

TOKEN = r"^[A-Za-z0-9_-]+$"  # cookie names and stored values: plain tokens only


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Paragraph(Strict):
    p: list[str] = Field(min_length=1, description="The paragraph's sentences, in order")


class BulletList(Strict):
    ul: list[str] = Field(min_length=1, description="The list's items, one sentence each")


Block = Paragraph | BulletList


class Section(Strict):
    heading: Optional[str] = None  # None: the part before the first heading
    blocks: list[Block] = Field(min_length=1)


class Page(Strict):
    title: str
    sections: list[Section] = Field(min_length=1)


class Control(Strict):
    label: str
    element: Literal["button", "link", "text"]
    action: Literal["accept", "reject"]
    style: Literal["primary", "quiet"] = "primary"


class Banner(Strict):
    text: str = Field(description="The banner's text; {link} marks where the notice link sits")
    link_text: str
    first_screen: list[Control] = Field(min_length=1)

    @model_validator(mode="after")
    def _controls(self):
        actions = [c.action for c in self.first_screen]
        if actions.count("accept") != 1 or actions.count("reject") != 1:
            # A banner without a reject control on its first screen needs a
            # second screen, which this version does not build yet.
            raise ValueError("first_screen needs exactly one accept and one reject control")
        if self.text.count("{link}") != 1:
            raise ValueError("banner text needs exactly one {link}")
        return self


class ChoiceCookie(Strict):
    name: str = Field(pattern=TOKEN)
    max_age_days: int = Field(gt=0)
    accepted: str = Field(pattern=TOKEN)
    rejected: str = Field(pattern=TOKEN)


class FirstPartyCookie(Strict):
    name: str = Field(pattern=TOKEN)
    max_age_days: Optional[int] = Field(default=None, gt=0)  # None: ends with the browser session


class Runs(Strict):
    """When the service loads on a page, by the choice stored at that moment."""
    no_choice: bool
    after_accept: bool
    after_reject: bool


class Service(Strict):
    service: str
    tracking_id: str
    runs: Runs
    # What the Reject click does to it if it is already running on the page.
    on_reject_click: Literal["keeps_running", "stops_and_deletes_cookies"] = "keeps_running"

    @model_validator(mode="after")
    def _known(self):
        if self.service not in CATALOGUE:
            raise ValueError(f"unknown service {self.service!r}; known: {sorted(CATALOGUE)}")
        CATALOGUE[self.service].check_id(self.tracking_id)
        return self


class Spec(Strict):
    site_id: str = Field(pattern=r"^[a-z0-9-]+$")
    site_name: str
    home: Page
    notice: Page
    banner: Banner
    choice_cookie: ChoiceCookie
    first_party_cookies: list[FirstPartyCookie] = []
    services: list[Service] = []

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


def load(path: Path) -> Spec:
    return Spec.model_validate(json.loads(Path(path).read_text(encoding="utf-8")))
