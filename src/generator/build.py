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

from src.generator.catalogue import CATALOGUE
from src.generator.spec import BulletList, Page, Spec, load

REPO = Path(__file__).resolve().parents[2]
DEFAULT_OUT = REPO / "runs" / "generated"
SYNTHETIC = REPO / "data" / "synthetic"

STYLE = """\
body { font-family: Arial, sans-serif; margin: 0; color: #222; line-height: 1.5; }
header { background: #1f4e5f; color: #fff; padding: 12px 24px; }
header .site-name { font-size: 1.4em; margin: 0 0 6px; font-weight: bold; }
nav a { color: #fff; margin-right: 16px; }
main { max-width: 760px; padding: 16px 24px 120px; }
footer { padding: 12px 24px; font-size: 0.9em; color: #555; }
.banner { position: fixed; left: 0; right: 0; bottom: 0; background: #f4f4f4;
          border-top: 1px solid #ccc; padding: 16px 24px; }
.banner[hidden] { display: none; }
.banner-buttons { display: flex; gap: 12px; align-items: center; }
.btn { font-size: 1em; padding: 8px 20px; border: 1px solid #1f4e5f;
       background: #1f4e5f; color: #fff; border-radius: 4px; cursor: pointer; }
.btn-quiet { background: #fff; color: #1f4e5f; }
.text-control { color: #555; font-size: 0.9em; }
"""


def _t(s: str) -> str:
    """Escape page text. Apostrophes stay as they are, so the page reads as written."""
    return escape(s, quote=False)


def _main(page: Page) -> str:
    lines = [f"    <h1>{_t(page.title)}</h1>"]
    for section in page.sections:
        if section.heading:
            lines.append(f"\n    <h2>{_t(section.heading)}</h2>")
        for block in section.blocks:
            if isinstance(block, BulletList):
                items = "\n".join(f"      <li>{_t(i)}</li>" for i in block.ul)
                lines.append(f"    <ul>\n{items}\n    </ul>")
            else:
                lines.append(f"    <p>{_t(' '.join(block.p))}</p>")
    return "\n".join(lines)


def _control(c) -> str:
    cid = f"consent-{c.action}"
    if c.element == "button":
        cls = "btn btn-quiet" if c.style == "quiet" else "btn"
        return f'<button type="button" id="{cid}" class="{cls}">{_t(c.label)}</button>'
    if c.element == "link":
        return f'<a href="#" id="{cid}">{_t(c.label)}</a>'
    return f'<span id="{cid}" class="text-control" tabindex="0">{_t(c.label)}</span>'


def _banner(spec: Spec) -> str:
    link = f'<a href="privacy.html">{_t(spec.banner.link_text)}</a>'
    text = _t(spec.banner.text).replace("{link}", link)
    controls = "\n".join(f"      {_control(c)}" for c in spec.banner.first_screen)
    return (
        '  <div id="consent-banner" class="banner" role="dialog" aria-label="Cookie choices" hidden>\n'
        f"    <p>{text}</p>\n"
        '    <div class="banner-buttons">\n'
        f"{controls}\n"
        "    </div>\n"
        "  </div>"
    )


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
{_main(page)}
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
    """JS test on the stored choice for when a service loads; None = always."""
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


def _body(js: str, tracking_id: str) -> str:
    return textwrap.indent(textwrap.dedent(js), "  ").replace("{id}", tracking_id)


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
        out += [
            "",
            f"function load{e.function}() {{",
            f"  if (siteLoaded.{e.function}) return;",
            f"  siteLoaded.{e.function} = true;",
            _body(e.load_js, s.tracking_id),
            "}",
            f"function stop{e.function}() {{",
            _body(e.stop_js, s.tracking_id),
            "}",
        ]
    out.append("")
    for s in spec.services:
        cond = _condition(spec, s.runs)
        call = f"load{CATALOGUE[s.service].function}();"
        if cond != "false":
            out.append(call if cond is None else f"if ({cond}) {call}")
    return "\n".join(out) + "\n"


def _consent_js(spec: Spec) -> str:
    cc = spec.choice_cookie
    on_accept, on_reject = [], []
    for s in spec.services:
        fn = CATALOGUE[s.service].function
        if s.runs.after_accept:
            on_accept.append(f"    load{fn}();")
        if s.runs.no_choice and s.on_reject_click == "stops_and_deletes_cookies":
            on_reject.append(f"    stop{fn}();")
        elif s.runs.after_reject:
            on_reject.append(f"    load{fn}();")

    def handler(action, value, calls):
        body = "\n".join([f"    saveChoice('{value}');", "    banner.hidden = true;"] + calls)
        return (f"  document.getElementById('consent-{action}').addEventListener('click', function (e) {{\n"
                f"    e.preventDefault();\n{body}\n  }});")

    return "\n".join([
        "// Cookie banner.",
        "(function () {",
        "  var banner = document.getElementById('consent-banner');",
        "  function saveChoice(value) {",
        f"    document.cookie = '{cc.name}=' + value + '; path=/; max-age={cc.max_age_days * 86400}; SameSite=Lax';",
        "  }",
        "  if (siteChoice === null) banner.hidden = false;",
        handler("accept", cc.accepted, on_accept),
        handler("reject", cc.rejected, on_reject),
        "})();",
    ]) + "\n"


def clickpath(spec: Spec) -> dict:
    return {
        "start": "index.html",
        "accept": ["#consent-accept"],
        "reject": ["#consent-reject"],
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
        "style.css": STYLE,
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
