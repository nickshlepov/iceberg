// Runs in a page (see notice.py). Only reads, clicks nothing.
// Returns every passage of text on the page in page order, each with the place
// it stands in, so that notice.py can say for each one: notice, not notice, or
// "could not be placed". Also returns the links, large pictures and the browser's
// own text of the content area, for a second check.
({banners}) => {
  const NEVER = /^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE|HEAD|TITLE|DESC|METADATA|LINK|META|IFRAME|OBJECT|EMBED|VIDEO|AUDIO|CANVAS)$/i;
  const FORM = /^(SELECT|TEXTAREA|DATALIST)$/;
  const PARAGRAPH = /^(P|DT|DD|TH|TD|BLOCKQUOTE|PRE|CAPTION)$/;  // as in src/capture/capture.py
  const INLINE_TAG = /^(SPAN|A|B|STRONG|EM|I|SMALL|ABBR|SUP|SUB|U|FONT)$/;
  const LOOKS = /(^|[-_\s])(footer|header|nav|navbar|navigation|menu|breadcrumbs?|sidebar)([-_\s]|$)/i;
  const MORE = /^((read|show|view|see|load|learn) )?more\b|^expand|^show all|^lire (la suite|plus)|^afficher (plus|tout)|^(voir|en savoir) plus/i;

  const clean = (s) => (s || "").replace(/\s+/g, " ").trim();
  const letters = (s) => (s.match(/\p{L}/gu) || []).length;
  const role = (el) => (el.getAttribute("role") || "").toLowerCase();

  // --- walking, also through open shadow DOM ---
  const up = (n) => n.assignedSlot || n.parentElement || (n.getRootNode() instanceof ShadowRoot ? n.getRootNode().host : null);
  const inside = (outer, n) => { for (; n; n = up(n)) if (n === outer) return true; return false; };
  const below = (top) => {
    const found = [];
    const visit = (n) => { for (const c of n.children) { found.push(c); if (c.shadowRoot) visit(c.shadowRoot); visit(c); } };
    visit(top);
    return found;
  };
  const childrenOf = (el) => {
    if (el.shadowRoot) return [...el.shadowRoot.childNodes];
    if (el.tagName === "SLOT" && el.assignedNodes().length) return el.assignedNodes();
    return [...el.childNodes];
  };
  const rawText = (n) => n.nodeType === 3 ? n.data
    : n.nodeType !== 1 || NEVER.test(n.tagName) ? "" : childrenOf(n).map(rawText).join(" ");

  const closedDetails = (el) => el && el.tagName === "DETAILS" && !el.open;
  const isHidden = (el) => {
    const s = getComputedStyle(el);
    return s.display === "none" || s.visibility !== "visible" || s.contentVisibility === "hidden"
      || (closedDetails(el.parentElement) && el.tagName !== "SUMMARY");
  };

  const everything = below(document.body);

  // --- the content area: <main>, or the whole page if there is none ---
  const mains = everything.filter((el) => (el.tagName === "MAIN" || role(el) === "main") && el.checkVisibility());
  const root = mains.reduce((a, b) => (a && letters(rawText(a)) >= letters(rawText(b)) ? a : b), null) || document.body;
  const wholePage = root === document.body;
  const half = letters(rawText(document.body)) / 2;

  const isSiteFrame = (el) => /^(banner|navigation|contentinfo|search)$/.test(role(el)) || el.tagName === "NAV"
    || (/^(HEADER|FOOTER)$/.test(el.tagName) && !(el.parentElement && el.parentElement.closest("article,section,main,[role=main]")));
  const looksLikeSiteFrame = (el) => el !== document.body
    && LOOKS.test(`${el.id} ${el.getAttribute("class") || ""}`) && letters(rawText(el)) < half;
  const isOverlay = (el) => (getComputedStyle(el).position === "fixed" || el.tagName === "DIALOG"
    || /^(alert)?dialog$/.test(role(el)) || el.getAttribute("aria-modal") === "true") && letters(rawText(el)) < half;

  // --- accordions and tabs: a closed panel is part of the page's text ---
  const isToggle = (el) => el.tagName === "SUMMARY" || el.hasAttribute("aria-expanded") || role(el) === "tab";
  const isClosed = (el) => el.tagName === "SUMMARY" ? closedDetails(el.parentElement)
    : el.hasAttribute("aria-expanded") ? el.getAttribute("aria-expanded") === "false"
    : el.getAttribute("aria-selected") !== "true";
  const panelsOf = (toggle) => {
    if (toggle.tagName === "SUMMARY") return toggle.parentElement ? [toggle.parentElement] : [];
    const named = (toggle.getAttribute("aria-controls") || "").split(/\s+/).filter(Boolean)
      .map((id) => toggle.getRootNode().getElementById(id)).filter(Boolean);
    if (named.length) return named;
    // Without a name: the next box after the control, if that box is hidden.
    for (let n = toggle, i = 0; n && n !== root && i < 3; n = n.parentElement, i++)
      if (n.nextElementSibling) return isHidden(n.nextElementSibling) ? [n.nextElementSibling] : [];
    return [];
  };
  const panels = new Set(everything.filter(isToggle).flatMap(panelsOf));
  const opensNothing = (el) => {
    if (isToggle(el)) {
      if (!isClosed(el)) return false;
      const own = letters(rawText(el));
      return !panelsOf(el).some((p) => letters(rawText(p)) > (inside(p, el) ? own : 0));
    }
    const goesNowhere = el.tagName === "BUTTON" || role(el) === "button"
      || (el.tagName === "A" && /^(#$|javascript:)/i.test(el.getAttribute("href") || ""));
    return goesNowhere && MORE.test(clean(rawText(el)));
  };

  // --- the place of each passage ---
  const enter = (el, s) => {
    const n = {...s};
    if (banners.includes(el)) n.region = "banner";
    if (n.region === "banner") return n;
    if (FORM.test(el.tagName)) n.region = "form";
    else if (el === root) n.region = "content";
    else if (s.region === "outside" && isSiteFrame(el)) n.region = "site frame";
    else if (s.region === "content" && isSiteFrame(el)) n.region = wholePage ? "site frame" : "menu";
    else if (s.region === "content" && isOverlay(el)) n.region = "overlay";
    else if (s.region === "content" && wholePage && looksLikeSiteFrame(el)) n.region = "looks like a menu or footer";
    n.hidden = s.hidden || isHidden(el);
    n.panel = s.panel || panels.has(el);
    n.control = s.control || /^(A|BUTTON)$/.test(el.tagName);
    return n;
  };
  const placeOf = (s) => {
    if (s.region === "outside") return s.hidden ? "hidden outside" : "outside";
    if (s.region === "content" && s.hidden) return s.panel ? "expandable" : "hidden";
    return s.region === "overlay" && s.hidden ? "hidden" : s.region;
  };
  const kindOf = (el, kind) => {
    const h = /^H([1-6])$/.exec(el.tagName);
    if (h) return {kind: "heading", level: Number(h[1])};
    if (role(el) === "heading") return {kind: "heading", level: Math.min(6, Number(el.getAttribute("aria-level")) || 2)};
    if (kind.kind === "heading") return kind;
    if (el.tagName === "LI") return {kind: "list_item", level: null};
    return PARAGRAPH.test(el.tagName) ? {kind: "paragraph", level: null} : kind;
  };
  const outOfLine = (el, s) => INLINE_TAG.test(el.tagName) && (/absolute|fixed/.test(s.position) || s.float !== "none");
  const isBlock = (el) => {
    if (/^(H[1-6]|LI)$/.test(el.tagName) || PARAGRAPH.test(el.tagName)) return true;
    const s = getComputedStyle(el);
    // Such as "(opens in a new window)" for screen readers: it must not cut a sentence in two.
    if (outOfLine(el, s)) return false;
    if (/^(inline|contents|none|ruby)$/.test(s.display)) return false;
    return s.display.startsWith("inline") ? [...el.children].some(isBlock) : true;
  };

  // --- reading ---
  const used = new Set();
  const read = (top, state, kind) => {
    const list = [];
    let text = "", controlsOnly = true, waiting = [];
    const flush = (k) => {
      for (const piece of text.split(/\n[^\S\n]*\n/)) {
        if (/[\p{L}\p{N}]/u.test(piece))
          list.push({...k, text: clean(piece), place: placeOf(state), controls_only: controlsOnly});
      }
      list.push(...waiting);
      text = ""; controlsOnly = true; waiting = [];
    };
    const walk = (el, s, k) => {
      for (const c of childrenOf(el)) {
        if (c.nodeType === 3) {
          used.add(c);
          const looseInDetails = closedDetails(el) && placeOf(s) === "content" && letters(c.data);
          if (looseInDetails) { flush(k); list.push({...k, text: clean(c.data), place: "expandable", controls_only: false}); continue; }
          text += c.data.replace(/\s+/g, " ");
          if (/\S/.test(c.data) && !s.control) controlsOnly = false;
          continue;
        }
        if (c.nodeType !== 1) continue;
        if (c.tagName === "BR") { text += "\n"; continue; }
        const next = enter(c, s), place = placeOf(next), readable = place === "content" || place === "expandable";
        if (readable) {
          const box = c.getBoundingClientRect();
          if (/^(EMBED|OBJECT)$/.test(c.tagName) && box.height > 2)
            waiting.push({kind: "paragraph", level: null, text: `embedded document ${c.type || ""}`.trim(), place: "embedded document", controls_only: false});
          if (c.tagName.includes("-") && !c.shadowRoot && box.height >= 10 && !letters(rawText(c)))
            waiting.push({kind: "paragraph", level: null, text: `<${c.tagName.toLowerCase()}>`, place: "unreadable box", controls_only: false});
          if (opensNothing(c))
            waiting.push({kind: "paragraph", level: null, text: clean(rawText(c)) || clean(c.getAttribute("aria-label")) || "(no label)", place: "opens on a click", controls_only: false});
        }
        if (NEVER.test(c.tagName)) continue;
        const k2 = kindOf(c, k), block = isBlock(c);
        if (place !== placeOf(s)) {
          const other = read(c, next, k2);
          if (block || place === "expandable" || !text.trim()) { flush(k); list.push(...other); }
          else waiting.push(...other);  // in the middle of a sentence: keep the sentence whole
        } else if (block) {
          flush(k); walk(c, next, k2); flush(k2);
        } else {
          const apart = outOfLine(c, getComputedStyle(c)) ? " " : "";
          text += apart; walk(c, next, k2); text += apart;
        }
      }
    };
    walk(top, state, kind);
    flush(kind);
    return list;
  };
  const start = enter(document.body, {region: "outside", hidden: false, panel: false, control: false});
  const passages = read(document.body, start, {kind: "paragraph", level: null});

  // --- second look: any text the reading above never touched ---
  const untouched = (n) => {
    for (const c of n.childNodes) {
      if (c.nodeType === 3 && !used.has(c) && letters(c.data))
        passages.push({kind: "paragraph", level: null, text: clean(c.data), place: "not shown", controls_only: false});
      if (c.nodeType !== 1 || NEVER.test(c.tagName)) continue;
      if (c.shadowRoot) untouched(c.shadowRoot);
      untouched(c);
    }
  };
  untouched(document.body);

  // --- links ---
  const whereIs = (a) => {
    for (let el = a; el && el !== document.body; el = up(el)) {
      if (banners.includes(el)) return "banner";
      const name = `${el.tagName} ${role(el)} ${el.id} ${el.getAttribute("class") || ""}`;
      if (isSiteFrame(el) || looksLikeSiteFrame(el))
        return /footer|contentinfo/i.test(name) ? "footer" : /nav|menu/i.test(name) ? "menu" : "header";
      if (el === root) return "content";
    }
    return wholePage ? "content" : "page";
  };
  const links = everything.filter((el) => el.tagName === "A" && el.hasAttribute("href")).map((a) => ({
    label: clean(rawText(a)) || clean(a.getAttribute("aria-label")) || clean(a.title) || clean((a.querySelector("img") || {}).alt),
    address: a.href, where: whereIs(a), visible: a.checkVisibility({checkVisibilityCSS: true}),
  }));

  const pictures = everything.filter((el) => el.tagName === "IMG" && inside(root, el) && el.checkVisibility())
    .filter((el) => { const r = el.getBoundingClientRect(); return r.width >= 300 && r.height >= 150; })
    .map((el) => clean(el.alt) || "(no description)");

  return {root: wholePage ? "body" : "main", passages, links, pictures, browser_text: root.innerText};
}
