"""Number the sentences of a captured privacy notice.

Findings cite sentences as notice#S12, so the numbering must be the same
every time: a plain rule, no language model. Headings are kept but not
numbered; numbering runs on across paragraphs and list items.
"""
import re

# A period after one of these does not end a sentence. a.m. and p.m. are left
# out on purpose: "... until 4:30 p.m. The office ..." is more common in
# notices than a capitalised word straight after them.
ABBREVIATIONS = {"e.g.", "i.e.", "etc.", "inc.", "ltd.", "co.", "corp.", "st.", "no.", "mr.", "mrs.", "ms.", "dr.", "vs."}

# End punctuation (plus any closing quote or bracket), then space, then the
# start of a new sentence: a capital letter or digit, maybe after a quote.
_BOUNDARY = re.compile(r"[.!?][\"'”’)\]]*\s+(?=[\"'“‘(\[]?[A-Z0-9])")


def split_sentences(text: str) -> list[str]:
    sentences, start = [], 0
    for m in _BOUNDARY.finditer(text):
        before = text[start : m.end()].rstrip()
        last_word = before.split()[-1].lower() if before.split() else ""
        if last_word in ABBREVIATIONS:
            continue
        sentences.append(before)
        start = m.end()
    rest = text[start:].strip()
    if rest:
        sentences.append(rest)
    return sentences


def number_notice(blocks: list[dict]) -> list[dict]:
    """Captured blocks -> bundle blocks: headings as they are, every other
    block as a list of sentences with ids S1, S2, ... in page order."""
    out, n = [], 0
    for b in blocks:
        if b["kind"] == "heading":
            out.append({"type": "heading", "level": b["level"], "text": b["text"]})
            continue
        sentences = []
        for s in split_sentences(b["text"]):
            n += 1
            sentences.append({"id": f"S{n}", "text": s})
        out.append({"type": b["kind"], "sentences": sentences})
    return out
