"""Build a synthetic site and its clickpath from a spec.

    python -m src.generator.build data/synthetic/specs/dev-01.json [--out DIR]

Writes DIR/site/ (index.html, privacy.html, style.css, js/) and
DIR/clickpath.json. Default DIR: runs/generated/<site_id>/ (git-ignored).
For held-out test sites, point --out at a private folder outside the
repository.

Everything written here is part of a site an analyst will see, so the output
holds no comments or names about what the site does wrong (rule 1 in
data/synthetic/README.md).
"""
import argparse
import json
import shutil
import sys
import textwrap
from html import escape
from pathlib import Path

from src.generator.catalogue import CATALOGUE, EMBEDS
from src.generator.spec import BulletList, EmbedBlock, Page, Spec, load

REPO = Path(__file__).resolve().parents[2]
DEFAULT_OUT = REPO / "runs" / "generated"
SYNTHETIC = REPO / "data" / "synthetic"

STYLE = """\
body { font-family: Arial, sans-serif; margin: 0; color: #222; line-height: 1.5; }
header { background: #1f4e5f; color: #fff; padding: 12px 24px; }
header .site-name { font-size: 1.4em; margin: 0 0 6px; font-weight: bold; }
nav a { color: #fff; margin-right: 16px; }
main { max-width: 760px; padding: 16px 24px 160px; }
footer { padding: 12px 24px; font-size: 0.9em; color: #555; }
iframe { border: 1px solid #ccc; }
.banner { position: fixed; left: 0; right: 0; bottom: 0; background: #f4f4f4;
          border-top: 1px solid #ccc; padding: 16px 24px; }
.banner [hidden], .banner[hidden] { display: none; }
.banner-buttons { display: flex; gap: 12px; align-items: center; }
.btn { font-size: 1em; padding: 8px 20px; border: 1px solid #1f4e5f;
       background: #1f4e5f; color: #fff; border-radius: 4px; cursor: pointer; }
.btn-quiet { background: #fff; color: #1f4e5f; }
.text-control { color: #555; font-size: 0.9em; }
"""
# Added to style.css only when a control uses the style, so older specs keep
# a byte-identical style.css. #6e6e6e keeps about 4.6:1 contrast on the
# banner's #f4f4f4.
STYLE_EXTRA = {
    "prominent": ".btn-lg { font-size: 1.15em; padding: 9px 23px; }\n",
    "muted": ".btn-sm { font-size: 0.85em; padding: 6px 14px; background: #e8e8e8; color: #555; border: none; }\n",
    "faint": "a.link-sm { font-size: 0.8em; color: #6e6e6e; text-decoration: underline; }\n",
}
# Spec style -> class. Plain size names, so the site's own markup never
# describes a control as played down (rule 1 in data/synthetic/README.md).
BUTTON_CLASS = {"primary": "btn", "quiet": "btn btn-quiet", "prominent": "btn btn-lg", "muted": "btn btn-sm"}


def _t(s: str) -> str:
    """Escape page text. Apostrophes stay as they are, so the page reads as written."""
    return escape(s, quote=False)


def _embed_div(spec: Spec, embed_id: str) -> str:
    e = next(e for e in spec.embeds if e.id == embed_id)
    src = escape(EMBEDS[e.embed].url(e.bbox))
    return f'    <div id="{e.id}" data-src="{src}"></div>'


def _main(spec: Spec, page: Page) -> str:
    lines = [f"    <h1>{_t(page.title)}</h1>"]
    for section in page.sections:
        if section.heading:
            lines.append(f"\n    <h2>{_t(section.heading)}</h2>")
        for block in section.blocks:
            if isinstance(block, BulletList):
                items = "\n".join(f"      <li>{_t(i)}</li>" for i in block.ul)
                lines.append(f"    <ul>\n{items}\n    </ul>")
            elif isinstance(block, EmbedBlock):
                lines.append(_embed_div(spec, block.embed))
            else:
                lines.append(f"    <p>{_t(' '.join(block.p))}</p>")
    return "\n".join(lines)


def control_id(screen: int, n: int) -> str:
    """Ids by position, so two screens never share one."""
    return f"consent-{screen}-{n}"


def _control(c, cid: str) -> str:
    if c.element == "button":
        return f'<button type="button" id="{cid}" class="{BUTTON_CLASS[c.style]}">{_t(c.label)}</button>'
    if c.element == "link":
        cls = ' class="link-sm"' if c.style == "faint" else ""  # primary: the plain link as before
        return f'<a href="#" id="{cid}"{cls}>{_t(c.label)}</a>'
    return f'<span id="{cid}" class="text-control" tabindex="0">{_t(c.label)}</span>'


def _buttons(controls, screen: int, indent: str) -> str:
    inner = "\n".join(f"{indent}  {_control(c, control_id(screen, n))}" for n, c in enumerate(controls, 1))
    return f'{indent}<div class="banner-buttons">\n{inner}\n{indent}</div>'


def _banner(spec: Spec) -> str:
    b = spec.banner
    text = _t(b.text)
    if b.link_text:  # a banner without a notice link has none to put in
        text = text.replace("{link}", f'<a href="privacy.html">{_t(b.link_text)}</a>')
    out = [
        '  <div id="consent-banner" class="banner" role="dialog" aria-label="Cookie choices" hidden>',
        '    <div id="banner-main">',
        f"      <p>{text}</p>",
        _buttons(b.first_screen, 1, "      "),
        "    </div>",
    ]
    if b.second_screen:
        s = b.second_screen
        out += ['    <div id="banner-settings" hidden>', f"      <p><strong>{_t(s.heading)}</strong></p>"]
        for n, t in enumerate(s.toggles, 1):
            attrs = "".join([" checked" if t.checked else "", " disabled" if t.locked else ""])
            out.append(f'      <p><label><input type="checkbox" id="consent-option-{n}"{attrs}> {_t(t.label)}</label></p>')
        out += [_buttons(s.controls, 2, "      "), "    </div>"]
    out.append("  </div>")
    return "\n".join(out)


def _style(spec: Spec) -> str:
    b = spec.banner
    used = {c.style for c in b.first_screen + (b.second_screen.controls if b.second_screen else [])}
    return STYLE + "".join(rule for style, rule in STYLE_EXTRA.items() if style in used)


def _html(spec: Spec, page: Page, title: str) -> str:
    name = _t(spec.site_name)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{_t(title)}</title>
  <link rel="stylesheet" href="style.css">
  <script src="js/site.js"></script>
  <script src="js/services.js"></script>
</head>
<body>
  <header>
    <p class="site-name">{name}</p>
    <nav>
      <a href="index.html">Home</a>
      <a href="privacy.html">Privacy</a>
    </nav>
  </header>

  <main>
{_main(spec, page)}
  </main>

  <footer>
    <p>© {name} · <a href="privacy.html">{_t(spec.notice.title)}</a></p>
  </footer>

{_banner(spec)}
  <script src="js/consent.js"></script>
</body>
</html>
"""


def _site_js(spec: Spec) -> str:
    out = ["// Cookies used by the site's own pages."]
    for c in spec.first_party_cookies:
        life = f"; max-age={c.max_age_days * 86400}" if c.max_age_days else ""
        out.append(f"""(function () {{
  if (!/(?:^|; ){c.name}=/.test(document.cookie)) {{
    var id = '';
    for (var i = 0; i < 26; i++) id += 'abcdefghijklmnopqrstuvwxyz0123456789'[Math.floor(Math.random() * 36)];
    document.cookie = '{c.name}=' + id + '; path=/{life}; SameSite=Lax';
  }}
}})();""")
    return "\n".join(out) + "\n"


def _condition(spec: Spec, runs) -> str | None:
    """JS test on the stored choice for when something loads; None = always."""
    cc = spec.choice_cookie
    allowed = [v for v, on in ((None, runs.no_choice), (cc.accepted, runs.after_accept),
                               (cc.rejected, runs.after_reject)) if on]
    lit = lambda v: "null" if v is None else f"'{v}'"
    if len(allowed) == 3:
        return None
    if len(allowed) == 2:
        (left_out,) = [v for v in (None, cc.accepted, cc.rejected) if v not in allowed]
        return f"siteChoice !== {lit(left_out)}"
    if len(allowed) == 1:
        return f"siteChoice === {lit(allowed[0])}"
    return "false"


def _guarded(call: str, cond: str | None, indent: str = "") -> list[str]:
    if cond == "false":
        return []
    return [indent + (call if cond is None else f"if ({cond}) {call}")]


def _body(js: str, tracking_id: str) -> str:
    return textwrap.indent(textwrap.dedent(js), "  ").replace("{id}", tracking_id)


def _fn(embed_id: str) -> str:
    return embed_id[0].upper() + embed_id[1:]


def _none_choices(spec: Spec, s) -> list | None:
    """For per-state cookies that differ by state: the stored-choice values
    (None = no choice yet) that get the cookie-free variant. None otherwise:
    plain "set"/"none", or the same in every state, build as before."""
    if isinstance(s.cookies, str):
        return None
    cc, c = spec.choice_cookie, s.cookies
    values = [v for v, mode in ((None, c.no_choice), (cc.accepted, c.after_accept),
                                (cc.rejected, c.after_reject)) if mode == "none"]
    return values if 0 < len(values) < 3 else None


def _load_body(spec: Spec, s) -> tuple[str, str]:
    """(parameter list, body) of a service's load function."""
    e = CATALOGUE[s.service]
    none_for = _none_choices(spec, s)
    if none_for is None:
        cookie_free = s.cookies == "none" or (not isinstance(s.cookies, str) and s.cookies.no_choice == "none")
        return "", _body(e.load_js_none if cookie_free else e.load_js, s.tracking_id)
    # A click passes the new choice in; a page load uses the stored one.
    lits = ", ".join("null" if v is None else f"'{v}'" for v in none_for)
    return "choice", "\n".join([
        "  if (choice === undefined) choice = siteChoice;",
        f"  if ([{lits}].indexOf(choice) !== -1) {{",
        textwrap.indent(_body(e.load_js_none, s.tracking_id), "  "),
        "  } else {",
        textwrap.indent(_body(e.load_js, s.tracking_id), "  "),
        "  }",
    ])


def _services_js(spec: Spec) -> str:
    cc = spec.choice_cookie
    out = [
        "// Outside services used on this site.",
        "var siteChoice = (function () {",
        f"  var m = document.cookie.match(/(?:^|; ){cc.name}=({cc.accepted}|{cc.rejected})/);",
        "  return m ? m[1] : null;",
        "})();",
        "var siteLoaded = {};",
    ]
    for s in spec.services:
        e = CATALOGUE[s.service]
        params, body = _load_body(spec, s)
        out += [
            "",
            f"function load{e.function}({params}) {{",
            f"  if (siteLoaded.{e.function}) return;",
            f"  siteLoaded.{e.function} = true;",
            body,
            "}",
            f"function stop{e.function}() {{",
            _body(e.stop_js, s.tracking_id),
            "}",
        ]
    for e in spec.embeds:
        # Only on a page that has the placeholder, and only once.
        out += [
            "",
            f"function load{_fn(e.id)}() {{",
            f"  var box = document.getElementById('{e.id}');",
            "  if (!box || box.firstChild) return;",
            "  var f = document.createElement('iframe');",
            f"  f.title = '{e.title.replace(chr(39), chr(92) + chr(39))}';",
            f"  f.width = {e.width}; f.height = {e.height};",
            "  f.src = box.getAttribute('data-src');",
            "  box.appendChild(f);",
            "}",
            f"function stop{_fn(e.id)}() {{",
            f"  var box = document.getElementById('{e.id}');",
            "  if (box) box.innerHTML = '';",
            "}",
        ]
    out.append("")
    for s in spec.services:
        out += _guarded(f"load{CATALOGUE[s.service].function}();", _condition(spec, s.runs))
    return "\n".join(out) + "\n"


def _consent_js(spec: Spec) -> str:
    cc, b = spec.choice_cookie, spec.banner
    # What a stored choice starts or stops at the moment of the click.
    items = [(CATALOGUE[s.service].function, s.runs, s.on_reject_click != "keeps_running") for s in spec.services]
    items += [(_fn(e.id), e.runs, e.on_reject_click != "keeps_running") for e in spec.embeds]
    # Load functions that pick a variant by choice get the new choice passed
    # in, because siteChoice was read when the page loaded.
    by_choice = {CATALOGUE[s.service].function for s in spec.services if _none_choices(spec, s)}
    arg = lambda fn, value: f"'{value}'" if fn in by_choice else ""
    on_accept = [f"      load{fn}({arg(fn, cc.accepted)});" for fn, runs, _ in items if runs.after_accept]
    on_reject = []
    for fn, runs, stops in items:
        if runs.no_choice and stops:
            on_reject.append(f"      stop{fn}();")
        elif runs.after_reject:
            on_reject.append(f"      load{fn}({arg(fn, cc.rejected)});")

    out = [
        "// Cookie banner.",
        "(function () {",
        "  var banner = document.getElementById('consent-banner');",
        "  function saveChoice(value) {",
        f"    document.cookie = '{cc.name}=' + value + '; path=/; max-age={cc.max_age_days * 86400}; SameSite=Lax';",
        "  }",
        "  function finish(value) {",
        "    saveChoice(value);",
        "    banner.hidden = true;",
        f"    if (value === '{cc.accepted}') {{",
        *on_accept,
        "    } else {",
        *on_reject,
        "    }",
        "  }",
        "  if (siteChoice === null) banner.hidden = false;",
    ]
    # Embeds sit in the page body, so they are loaded here, at its end.
    for e in spec.embeds:
        out += _guarded(f"load{_fn(e.id)}();", _condition(spec, e.runs), "  ")

    def on_click(cid, body):
        return [f"  document.getElementById('{cid}').addEventListener('click', function (e) {{",
                "    e.preventDefault();", *body, "  });"]

    screens = [(1, b.first_screen)] + ([(2, b.second_screen.controls)] if b.second_screen else [])
    for screen, controls in screens:
        for n, c in enumerate(controls, 1):
            if c.action == "accept":
                body = [f"    finish('{cc.accepted}');"]
            elif c.action == "reject":
                body = [f"    finish('{cc.rejected}');"]
            elif c.action == "open_settings":
                body = ["    document.getElementById('banner-main').hidden = true;",
                        "    document.getElementById('banner-settings').hidden = false;"]
            else:  # save: any unlocked box ticked means accept
                boxes = [f"consent-option-{i}" for i, t in enumerate(b.second_screen.toggles, 1) if not t.locked]
                ticked = " || ".join(f"document.getElementById('{x}').checked" for x in boxes) or "false"
                body = [f"    finish(({ticked}) ? '{cc.accepted}' : '{cc.rejected}');"]
            out += on_click(control_id(screen, n), body)
    out.append("})();")
    return "\n".join(out) + "\n"


def clickpath(spec: Spec) -> dict:
    sel = lambda route: [f"#{control_id(screen, n)}" for screen, n in route]
    return {
        "start": "index.html",
        "accept": sel(spec.banner.accept_route()),
        "reject": sel(spec.banner.reject_route()),
        "notice": "privacy.html",
        "banner": "#consent-banner",
    }


def build(spec: Spec, out_dir: Path) -> tuple[Path, Path]:
    """Write the site and its clickpath under out_dir; return both paths."""
    out_dir = Path(out_dir).resolve()
    if out_dir.is_relative_to(SYNTHETIC):
        # Hand-built sites live there, and held-out sites must never go there.
        sys.exit(f"Refusing to write into {SYNTHETIC}: choose another --out")
    site_dir, clickpath_file = out_dir / "site", out_dir / "clickpath.json"
    if site_dir.exists():
        if not clickpath_file.exists():
            sys.exit(f"{site_dir} exists and was not made by the generator; refusing to replace it")
        shutil.rmtree(site_dir)  # an earlier build of ours

    files = {
        "index.html": _html(spec, spec.home, spec.site_name),
        "privacy.html": _html(spec, spec.notice, f"{spec.notice.title} · {spec.site_name}"),
        "style.css": _style(spec),
        "js/site.js": _site_js(spec),
        "js/services.js": _services_js(spec),
        "js/consent.js": _consent_js(spec),
    }
    for rel, text in files.items():
        path = site_dir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    clickpath_file.write_text(json.dumps(clickpath(spec), indent=2) + "\n", encoding="utf-8", newline="\n")
    return site_dir, clickpath_file


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build a synthetic site from a spec.")
    parser.add_argument("spec", type=Path)
    parser.add_argument("--out", type=Path, help="output folder (default runs/generated/<site_id>/)")
    args = parser.parse_args()
    spec = load(args.spec)
    site_dir, cp = build(spec, args.out or DEFAULT_OUT / spec.site_id)
    print(f"site:      {site_dir}\nclickpath: {cp}")
