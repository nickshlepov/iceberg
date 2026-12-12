"""The evidence bundle as one readable page, for a reader who is not technical.

Self-contained: the screenshot is embedded and nothing is loaded from
outside. Every piece of text from the site or the capture is escaped. The
page states what was observed and what companies say about their own
cookies and services; it never weighs them.
"""
import base64
from html import escape

TITLES = {
    "before_choice": "Before any choice",
    "after_reject": "After clicking Reject",
    "after_accept": "After clicking Accept",
}
# How each state's sentences begin (cookies are those present at the end of
# the visit, so "held", not "placed": a cookie may predate the click).
COOKIE_LEAD = {
    "before_choice": "Before you made any choice, your browser held",
    "after_reject": "After you clicked Reject and opened a second page, your browser held",
    "after_accept": "After you clicked Accept and opened a second page, your browser held",
}
REQUEST_LEAD = {
    "before_choice": "Before you made any choice, the page sent",
    "after_reject": "After you clicked Reject, the page sent",
    "after_accept": "After you clicked Accept, the page sent",
}

CSS = """
body { font: 16px/1.55 system-ui, -apple-system, "Segoe UI", sans-serif; color: #1d2329;
       max-width: 60rem; margin: 2rem auto; padding: 0 1.25rem; }
h1 { font-size: 1.6rem; margin-bottom: .25rem; }
h2 { font-size: 1.3rem; margin-top: 2.5rem; border-bottom: 1px solid #d5dbe0; padding-bottom: .3rem; }
.meta, .source, .window { color: #56606a; font-size: .9rem; }
.notice { background: #f6f8f9; border-radius: 6px; padding: .5rem 1.25rem; }
.notice h3, .notice h4, .notice h5 { margin: 1.1rem 0 .3rem; }
.sid { display: inline-block; min-width: 2.4rem; font: 600 .75rem/1 ui-monospace, monospace;
       color: #3d6f87; background: #e3eef3; border-radius: 3px; padding: .15rem .3rem;
       margin-right: .3rem; text-align: center; }
table { border-collapse: collapse; width: 100%; margin: .75rem 0 1.25rem; }
th, td { text-align: left; vertical-align: top; border-bottom: 1px solid #e3e7ea; padding: .5rem .6rem; }
th { font-size: .85rem; color: #56606a; font-weight: 600; }
code { font: .9em ui-monospace, monospace; background: #eef1f3; padding: 0 .2rem; border-radius: 3px; }
img.banner { max-width: 100%; border: 1px solid #c9d1d7; border-radius: 4px; }
.bannertext { white-space: pre-wrap; background: #f6f8f9; padding: .6rem .9rem; border-radius: 6px; }
"""


def _description(desc) -> str:
    """Plain-language sentence(s) for a reference entry, or the bare
    "No description available" text, shown as it is with nothing added."""
    if isinstance(desc, str):
        return f"{escape(desc)}."
    sources = "<br>".join(escape(s) for s in desc["sources"])
    return (
        f"It belongs to {escape(desc['run_by'])}, as part of {escape(desc['service'])}. "
        f"{escape(desc['says'])}<div class='source'>Source: {sources}</div>"
    )


def _lifetime(c: dict) -> str:
    days = c["expires_in_days"]
    if days is None:
        return "It has no expiry date, so the browser deletes it when it closes."
    return f"It was set to expire in about {days:g} days."


def _notice(notice: dict) -> str:
    parts, in_list = [], False
    for b in notice["blocks"]:
        if b["type"] == "list_item" and not in_list:
            parts.append("<ul>")
            in_list = True
        if b["type"] != "list_item" and in_list:
            parts.append("</ul>")
            in_list = False
        if b["type"] == "heading":
            level = min(b["level"] + 2, 6)  # page uses h1/h2 itself
            parts.append(f"<h{level}>{escape(b['text'])}</h{level}>")
            continue
        body = " ".join(
            f"<span class='sid'>{s['id']}</span>{escape(s['text'])}" for s in b["sentences"]
        )
        parts.append(f"<li>{body}</li>" if b["type"] == "list_item" else f"<p>{body}</p>")
    if in_list:
        parts.append("</ul>")
    return "\n".join(parts)


def _banner(banner: dict, png: bytes | None) -> str:
    if not banner["present"]:
        return "<p>No cookie banner was visible on the first screen.</p>"
    img = ""
    if png is not None:
        data = base64.b64encode(png).decode("ascii")
        img = f"<img class='banner' alt='Screenshot of the cookie banner' src='data:image/png;base64,{data}'>"
    rows = "\n".join(
        f"<tr><td>{i}</td><td>{escape(c['type'])}</td><td>{escape(c['label'])}</td></tr>"
        for i, c in enumerate(banner["controls"], 1)
    )
    return f"""
<p>This is what the banner looked like when the start page had loaded, before any choice.</p>
{img}
<h3>Text on the banner</h3>
<div class='bannertext'>{escape(banner['text'])}</div>
<h3>Things you can click or set on the banner</h3>
<p class='window'>Listed in page order. The type comes from how the page is built
(a button, a link, plain text that reacts to a click, or a form field such as a checkbox),
not from how it looks.</p>
<table><tr><th>#</th><th>Type</th><th>Label</th></tr>
{rows}
</table>"""


def _state(name: str, state: dict) -> str:
    if state["cookies"]:
        rows = "\n".join(
            f"<tr><td>{COOKIE_LEAD[name]} a cookie called <code>{escape(c['name'])}</code>, "
            f"set for <code>{escape(c['domain'])}</code>. {_lifetime(c)}</td>"
            f"<td>{_description(c['description'])}</td></tr>"
            for c in state["cookies"]
        )
        cookies = f"<table><tr><th>What was observed</th><th>What the reference list says</th></tr>\n{rows}\n</table>"
    else:
        cookies = f"<p>{COOKIE_LEAD[name]} no cookies.</p>"

    by_host = {}
    for r in state["third_party_requests"]:
        by_host.setdefault(r["host"], []).append(r)
    if state["third_parties"]:
        rows = []
        for tp in state["third_parties"]:
            reqs = by_host.get(tp["host"], [])
            n = len(reqs)
            paths = "<br>".join(
                f"<code>{escape(r['path'])}</code> ({escape(r['resource_type'])})" for r in reqs
            )
            rows.append(
                f"<tr><td>{REQUEST_LEAD[name]} {n} request{'s' if n != 1 else ''} to "
                f"<code>{escape(tp['host'])}</code>.<div class='source'>{paths}</div></td>"
                f"<td>{_description(tp['description'])}</td></tr>"
            )
        hosts = (
            "<table><tr><th>What was observed</th><th>What the reference list says</th></tr>\n"
            + "\n".join(rows) + "\n</table>"
        )
    else:
        hosts = f"<p>{REQUEST_LEAD[name]} no requests to other websites.</p>"

    return f"""
<h2>{TITLES[name]}</h2>
<p class='window'>{escape(state['window'])}</p>
<h3>Cookies</h3>
{cookies}
<h3>Requests to other websites</h3>
{hosts}"""


def render_page(bundle: dict, png: bytes | None, digest: str) -> str:
    src = bundle["source"]
    states = "\n".join(_state(name, st) for name, st in bundle["states"].items())
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Evidence bundle · {escape(bundle['site'])}</title>
<style>{CSS}</style>
</head>
<body>
<h1>Evidence bundle · {escape(bundle['site'])}</h1>
<p class="meta">Captured {escape(src['captured_at'])} with {escape(src['browser'])}
(harness {escape(src['harness_version'])}, bundle format {escape(bundle['bundle_format'])}).</p>

<p>This page shows what was recorded when this website was visited, each time in a fresh,
empty browser: once without making a choice on the cookie banner, once clicking Reject and
once clicking Accept. It states what was observed, and what the companies involved say about
their own cookies and services. It does not weigh any of it.</p>

<h2>Privacy notice</h2>
<p class="window">The text of <code>{escape(bundle['notice']['url'])}</code>. Headings are kept;
every sentence has a number (S1, S2, …) so it can be referred to exactly.</p>
<div class="notice">
{_notice(bundle['notice'])}
</div>

<h2>Cookie banner, first screen</h2>
{_banner(bundle['banner'], png)}
{states}

<h2>About this page</h2>
<p class="meta">The file <code>bundle.json</code> holds the same facts. Its SHA-256 fingerprint is
<code>{digest}</code>.</p>
</body>
</html>
"""
