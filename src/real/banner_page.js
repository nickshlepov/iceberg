// Runs in the page and in each of its frames (see banner.py). Only reads.
// Returns the boxes that look like a consent banner, each with its controls and
// the elements themselves, so that exactly what was described can be clicked.
({listed, isFrame, tools}) => {
  const WORDS = /cookie|t[ée]moins?\b|consent|traceur|tracking technolog/i;
  const LONGEST = 5000;      // letters; a longer box is page content, not a banner
  const OWN_TEXT = 15;       // letters besides the controls. A box with less is
                             // the small "Cookie settings" button many sites keep
  const clean = (s) => (s || "").replace(/\s+/g, " ").trim();
  const norm = (s) => clean(s.replace(/’/g, "'")).toLowerCase();
  const isListed = (c) => listed.includes(norm(c.label));

  // --- walking through open shadow DOM ---
  const up = (n) => n.parentElement || (n.getRootNode() instanceof ShadowRoot ? n.getRootNode().host : null);
  const inside = (outer, n) => { for (; n; n = up(n)) if (n === outer) return true; return false; };
  const below = (root) => {
    const found = [];
    const visit = (n) => { for (const c of n.children) { found.push(c); if (c.shadowRoot) visit(c.shadowRoot); visit(c); } };
    if (root.shadowRoot) visit(root.shadowRoot);
    visit(root);
    return found;
  };
  const drawn = (el) => el.checkVisibility({checkOpacity: true, checkVisibilityCSS: true});
  const textOf = (el) => {
    const parts = [el.innerText || ""];
    for (const host of [el, ...below(el)].filter((e) => e.shadowRoot && drawn(e)))
      for (const c of host.shadowRoot.children)
        if (!/^(STYLE|SCRIPT|LINK|TEMPLATE)$/.test(c.tagName) && drawn(c)) parts.push(c.innerText || "");
    return parts.join("\n");
  };
  const letters = (s) => (s.match(/\p{L}/gu) || []).length;

  // A box slid out of the window counts as gone. A box in the normal flow of the
  // page does not, just because the page has been scrolled.
  const pinned = (el) => { for (; el; el = up(el)) if (/fixed|sticky/.test(getComputedStyle(el).position)) return true; return false; };
  const shown = (el) => {
    const r = el.getBoundingClientRect();
    if (!drawn(el) || r.width < 2 || r.height < 2 || r.right <= 0 || r.left >= innerWidth) return false;
    return pinned(el) ? r.bottom > 0 && r.top < innerHeight : r.bottom + scrollY > 0;
  };

  // --- controls: the same rules for type and label as in src/capture/capture.py ---
  const typeOf = (el) => {
    const tag = el.tagName, role = el.getAttribute("role");
    if (tag === "BUTTON" || role === "button") return "button";
    if (tag === "INPUT") {
      const t = (el.getAttribute("type") || "text").toLowerCase();
      if (["button", "submit", "reset"].includes(t)) return "button";
      if (t === "hidden") return null;
      return t === "text" ? "text field" : t;
    }
    if (tag === "SELECT") return "select";
    if (tag === "TEXTAREA") return "text field";
    if ((tag === "A" && el.hasAttribute("href")) || role === "link") return "link";
    const pointer = getComputedStyle(el).cursor === "pointer";
    const parentPointer = up(el) && getComputedStyle(up(el)).cursor === "pointer";
    if (el.hasAttribute("onclick") || el.tabIndex >= 0 || (pointer && !parentPointer)) return "text";
    return null;
  };
  const labelOf = (el) => {
    if (el.tagName === "INPUT" && ["button", "submit", "reset"].includes(el.type)) return clean(el.value);
    if (el.labels && el.labels.length) return clean(el.labels[0].innerText);
    return clean(el.innerText) || clean(el.getAttribute("aria-label"));
  };
  const controlsOf = (box) => {
    const found = [];
    for (const el of below(box)) {
      if (!drawn(el) || found.some((f) => inside(f.el, el))) continue;
      const type = typeOf(el);
      // A shadow host or a scrolling box can be "focusable" without being a control.
      if (type === "text" && (el.shadowRoot || below(el).some((c) => c.tagName === "BUTTON"))) continue;
      if (type) found.push({el, type, label: labelOf(el), aria: clean(el.getAttribute("aria-label"))});
    }
    return found;
  };
  // Switches that are on and could be turned off, also when they are hidden
  // behind a drawn picture of a switch or in another tab of the banner.
  const switchesOn = (box) => below(box)
    .filter((el) => (el.tagName === "INPUT" && /^(checkbox|radio)$/.test(el.type) && el.checked && !el.disabled)
      || (/^(switch|checkbox|radio)$/.test(el.getAttribute("role") || "") && el.tagName !== "INPUT"
          && el.getAttribute("aria-checked") === "true" && el.getAttribute("aria-disabled") !== "true"))
    .map(labelOf);
  const switchCount = (box) => below(box)
    .filter((el) => (el.tagName === "INPUT" && /^(checkbox|radio)$/.test(el.type))
      || /^(switch|checkbox|radio)$/.test(el.getAttribute("role") || "")).length;

  const describe = (el) => {
    const tool = Object.keys(tools).find((name) => { for (let n = el; n; n = up(n)) if (n.matches(tools[name])) return true; return false; });
    const text = textOf(el), controls = controlsOf(el);
    let own = text;
    for (const c of controls) if (c.label) own = own.replace(c.label, " ");
    return {el, text, controls, tool: tool || null, own: letters(own), listed: controls.filter(isListed).length};
  };
  const isBanner = (b) => b.controls.length > 0 && b.text.length <= LONGEST
    && (b.tool || WORDS.test(b.text)) && (b.listed > 0 || b.own >= OWN_TEXT);

  // --- 1. boxes that lie over the page, dialogs, and boxes of known tools ---
  const anyTool = Object.values(tools).join(",");
  const everything = document.body ? below(document.body) : [];
  const over = everything.filter((el) => /fixed|sticky/.test(getComputedStyle(el).position)
    || (el.tagName === "DIALOG" && el.open) || /^(alert)?dialog$/.test(el.getAttribute("role") || "")
    || el.getAttribute("aria-modal") === "true" || el.matches(anyTool));
  if (isFrame && document.body) over.push(document.body);  // the frame itself is the box
  const boxes = over.filter(shown).map(describe).filter(isBanner);
  // Boxes in boxes: take the smallest one that has lost no control.
  const outer = boxes.filter((b) => !boxes.some((o) => o !== b && o.el !== b.el && inside(o.el, b.el)));
  const found = outer.map((o) => boxes
    .filter((b) => inside(o.el, b.el) && b.controls.length === o.controls.length)
    .reduce((a, b) => (inside(a.el, b.el) ? b : a), o));
  // A frame can also be a form or a video that happens to mention cookies.
  for (const b of found) b.sure = !isFrame || b.el !== document.body || b.listed > 0 || Boolean(b.tool);

  // --- 2. boxes in the normal flow: around each remaining button, the smallest one
  // with an own text about cookies. Without a listed label this is only a "perhaps".
  for (const button of everything.filter((el) => shown(el) && typeOf(el))) {
    const type = typeOf(button), known = listed.includes(norm(labelOf(button)));
    if ((type !== "button" && !known) || outer.some((b) => inside(b.el, button))) continue;
    for (let el = up(button); el && el !== document.body; el = up(el)) {
      if (textOf(el).length > LONGEST / 2) break;
      const b = describe(el);
      if (!WORDS.test(b.text) || b.own < OWN_TEXT) continue;
      if (!found.some((f) => inside(f.el, el))) {
        for (let i = found.length - 1; i >= 0; i--) if (inside(el, found[i].el)) found.splice(i, 1);
        found.push({...b, sure: b.listed > 0});
      }
      break;
    }
  }
  return found.map((b) => ({...b, switchesOn: switchesOn(b.el), switchCount: switchCount(b.el)}));
}
