// annotate.js: spatial notes on a ui-proposal prototype, plus a read-only `#ann=<base64url>` playback overlay.
// Zero dependencies, no network. Load it with <script src="./annotate.js" defer></script> next to proposal.html.
(() => {
  "use strict";
  if (window.__annLoaded) return;
  window.__annLoaded = true;
  const d = document, root = d.documentElement, UI = "data-ann-ui";
  const meta = (name) => (d.querySelector(`meta[name="${name}"]`)?.content || "").trim();
  const list = (s) => s.split(",").map((x) => x.trim()).filter(Boolean);
  const rev = meta("ann-rev") || "unknown";
  const variants = list(meta("ann-variants") || "a,b");
  const states = list(meta("ann-states"));
  const storeKey = "ann::" + location.pathname + "::" + rev;
  const el = (tag, attrs = {}, text = "") => {
    const n = d.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    if (text) n.textContent = text;
    return n;
  };
  const docRect = (r) => ({ x: Math.round(r.left + scrollX), y: Math.round(r.top + scrollY), w: Math.round(r.width), h: Math.round(r.height) });

  d.head.appendChild(el("style", { [UI]: "1" })).textContent = `
[data-ann-ui]{font:13px/1.3 system-ui,sans-serif;box-sizing:border-box}
.ann-bar{position:fixed;right:12px;bottom:12px;z-index:2147483646;display:flex;flex-wrap:wrap;gap:4px;align-items:center;max-width:calc(100vw - 24px);padding:6px;background:#111;color:#fff;border-radius:8px;box-shadow:0 4px 16px #0006}
.ann-bar button,.ann-pop button,.ann-modal button{font:inherit;padding:3px 8px;border:1px solid #666;border-radius:5px;background:#222;color:#fff;cursor:pointer}
.ann-bar button:disabled{opacity:.45;cursor:not-allowed}
.ann-bar button[aria-pressed=true]{background:#ffd400;color:#000;border-color:#ffd400}
.ann-bad{color:#ff6b6b;font-weight:700}
.ann-layer{position:absolute;left:0;top:0;width:0;height:0;z-index:2147483645;pointer-events:none}
.ann-box{position:absolute;outline:3px solid #ff2d55;background:#ff2d5514;box-shadow:0 0 0 1px #fff}
.ann-box>span{position:absolute;left:-3px;top:-24px;padding:2px 6px;background:#ff2d55;color:#fff;font-weight:700;border-radius:4px;white-space:pre-wrap;max-width:420px;pointer-events:auto;cursor:pointer}
.ann-box[data-ann-focus="1"]{outline:4px solid #ffd400;background:#ffd40022}
.ann-box[data-ann-focus="1"]>span{background:#ffd400;color:#000}.ann-dim .ann-box:not([data-ann-focus="1"]){opacity:.35}.ann-preview{outline:2px dashed #ff2d55}
.ann-pop,.ann-modal{position:fixed;z-index:2147483647;background:#fff;color:#111;border:1px solid #888;border-radius:8px;padding:8px;box-shadow:0 8px 28px #0007;display:flex;flex-direction:column;gap:6px}
.ann-pop{width:320px}.ann-modal{left:50%;top:50%;transform:translate(-50%,-50%);width:min(680px,94vw)}
.ann-pop textarea{min-height:90px}.ann-modal textarea{min-height:50vh;font:12px ui-monospace,monospace}
.ann-error{position:fixed;left:0;right:0;top:0;z-index:2147483647;padding:10px 14px;background:#b00020;color:#fff;font-weight:700}
html.ann-on,html.ann-on *{cursor:crosshair}`;

  // UTF-8 safe base64url, so comments in any language survive the URL hash.
  const encode = (obj) => {
    let bin = "";
    for (const b of new TextEncoder().encode(JSON.stringify(obj))) bin += String.fromCharCode(b);
    return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  };
  const decode = (s) => {
    if (!/^[A-Za-z0-9_-]+$/.test(s)) throw new Error("not base64url");
    const bin = atob(s.replace(/-/g, "+").replace(/_/g, "/").padEnd(Math.ceil(s.length / 4) * 4, "="));
    return JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(Uint8Array.from(bin, (c) => c.charCodeAt(0))));
  };

  const params = () => new URLSearchParams(location.search);
  const current = () => ({ v: params().get("v") || variants[0], state: params().get("state") || "" });
  const syncRoot = () => { const c = current(); root.dataset.annVariant = c.v; root.dataset.annState = c.state; return c; };
  const matchesView = (n, c) => (n.v == null || n.v === c.v) && (n.state == null || n.state === c.state);
  syncRoot();

  const banner = (msg) => d.body.appendChild(el("div", { [UI]: "1", "data-ann-error": "1", class: "ann-error", role: "alert" }, "annotate.js: " + msg));
  const layer = el("div", { [UI]: "1", class: "ann-layer" });
  const boxFor = (note, i, focusId) => {
    let b = note.bbox;
    if (!b) {
      const target = note.selector && d.querySelector(note.selector);
      if (!target) throw new Error(`note ${note.id}: no bbox and selector ${note.selector || "(none)"} matches nothing`);
      b = docRect(target.getBoundingClientRect());
    }
    if (![b.x, b.y, b.w, b.h].every(Number.isFinite)) throw new Error(`note ${note.id}: bbox needs numeric x, y, w, h`);
    const box = el("div", { [UI]: "1", class: "ann-box", "data-ann-box": note.id, title: note.comment || "" });
    Object.assign(box.style, { left: b.x + "px", top: b.y + "px", width: b.w + "px", height: b.h + "px" });
    if (note.id === focusId) box.setAttribute("data-ann-focus", "1");
    box.appendChild(el("span", { [UI]: "1" }, `#${i + 1}` + (note.id === focusId && note.comment ? " " + note.comment : "")));
    return box;
  };
  const draw = (visible, focusId, all = visible) => {
    layer.replaceChildren(...visible.map((n) => boxFor(n, all.indexOf(n), focusId)));
    layer.classList.toggle("ann-dim", Boolean(focusId));
    if (!layer.isConnected) root.appendChild(layer); // on <html>, so body margins never shift document coordinates
  };
  const resolvePayload = (data) => {
    const isArr = Array.isArray(data);
    const notes = isArr ? data : data?.notes;
    if (!Array.isArray(notes) || !notes.length) throw new Error("payload has no notes array");
    if (!notes.every((n) => n && typeof n.id === "string" && n.id)) throw new Error("every note needs a string id");
    const revStr = (x) => (typeof x === "string" ? x.trim() : "");
    let payloadRev;
    if (isArr) {
      const revs = notes.map((n) => revStr(n.rev));
      if (revs.some((r) => !r)) throw new Error("every note needs a non-empty rev");
      if (new Set(revs).size !== 1) throw new Error("notes have conflicting ann-rev values");
      payloadRev = revs[0];
    } else {
      payloadRev = revStr(data?.rev);
      if (!payloadRev) throw new Error("payload missing non-empty rev");
      if (notes.some((n) => n.rev !== undefined && revStr(n.rev) !== payloadRev)) throw new Error("note rev conflicts with payload rev");
    }
    return { notes, payloadRev };
  };

  // Read-only playback: #ann=<base64url>&focus=<id>. No toolbar, no listeners, nothing saved.
  const hash = new URLSearchParams(location.hash.slice(1));
  if (hash.has("ann")) {
    const run = () => {
      const cur = syncRoot();
      window.dispatchEvent(new CustomEvent("ann:change", { detail: cur }));
      let notes, payloadRev;
      try {
        ({ notes, payloadRev } = resolvePayload(decode(hash.get("ann"))));
      } catch (err) {
        return banner(`#ann= payload rejected (${err.message})`);
      }
      if (rev === "unknown" || payloadRev !== rev) return banner(`stale notes: payload ann-rev ${payloadRev}, page ann-rev ${rev}`);
      const focus = hash.get("focus");
      const visible = notes.filter((n) => matchesView(n, cur));
      let focusNote = null;
      if (focus) {
        focusNote = notes.find((n) => n.id === focus);
        if (!focusNote) return banner(`focus ${focus} is not a note id`);
        if (!matchesView(focusNote, cur)) return banner(`focus ${focus} belongs to v=${focusNote.v ?? "*"}, state=${focusNote.state ?? "*"}, not v=${cur.v}, state=${cur.state}`);
      }
      const hasScroll = Boolean(focusNote && (Number.isFinite(focusNote.scrollX) || Number.isFinite(focusNote.scrollY)));
      if (hasScroll) scrollTo({ left: Number.isFinite(focusNote.scrollX) ? focusNote.scrollX : 0, top: Number.isFinite(focusNote.scrollY) ? focusNote.scrollY : 0, behavior: "instant" });
      try {
        draw(visible, focus, notes);
      } catch (err) {
        return banner(`#ann= payload rejected (${err.message})`);
      }
      if (focus && !hasScroll) {
        const box = layer.querySelector(`[data-ann-box="${CSS.escape(focus)}"]`);
        if (box) scrollTo({ left: Math.max(0, parseFloat(box.style.left) - 60), top: Math.max(0, parseFloat(box.style.top) - 60), behavior: "instant" });
      }
    };
    return d.readyState === "loading" ? d.addEventListener("DOMContentLoaded", run) : run();
  }

  // Annotate mode.
  let notes = [], storageError = "", on = false, popover = null, start = null, preview = null;
  try {
    const stored = JSON.parse(localStorage.getItem(storeKey) || "[]");
    if (Array.isArray(stored)) notes = stored; else storageError = "stored notes unreadable";
  } catch (err) { storageError = `stored notes unreadable (${err.name})`; }
  const save = () => { try { localStorage.setItem(storeKey, JSON.stringify(notes)); } catch { storageError = "not saved: localStorage blocked"; } render(); };
  const isUI = (t) => t instanceof Element && t.closest(`[${UI}]`);
  const cancelDrag = () => { start = null; preview?.remove(); preview = null; };

  const setParam = (key, value) => {
    const url = new URL(location.href), x = scrollX, y = scrollY;
    url.searchParams.set(key, value);
    history.replaceState(history.state, "", url);
    cancelDrag();
    window.dispatchEvent(new CustomEvent("ann:change", { detail: syncRoot() }));
    requestAnimationFrame(() => scrollTo({ left: x, top: y, behavior: "instant" }));
    render();
  };

  const cssPath = (node) => {
    const parts = [];
    for (let n = node; n && n.nodeType === 1 && n !== d.body && n !== root; n = n.parentElement) {
      if (n.id && d.querySelectorAll("#" + CSS.escape(n.id)).length === 1) { parts.unshift("#" + CSS.escape(n.id)); break; }
      const same = [...n.parentElement.children].filter((c) => c.localName === n.localName);
      parts.unshift(CSS.escape(n.localName) + (same.length > 1 ? `:nth-of-type(${same.indexOf(n) + 1})` : ""));
    }
    return parts.length && !parts[0].startsWith("#") ? "body > " + parts.join(" > ") : parts.join(" > ") || "body";
  };
  const snippet = (node) => (node?.innerText || node?.textContent || "").replace(/\s+/g, " ").trim().slice(0, 60);
  const base = () => ({ ...current(), viewport: { w: innerWidth, h: innerHeight, dpr: devicePixelRatio },
    scrollX: Math.round(scrollX), scrollY: Math.round(scrollY), rev, ts: new Date().toISOString() });
  const nextId = () => "n" + (Math.max(0, ...notes.map((n) => parseInt(n.id.slice(1), 10) || 0)) + 1);

  const noteForClick = (target) => {
    const region = target.closest("[data-ann]");
    const id = region?.getAttribute("data-ann");
    const node = region || target;
    return { id: nextId(), anchor: region ? "data-ann" : "css-path", regionId: id || null,
      selector: region ? `[data-ann="${CSS.escape(id)}"]` : cssPath(target),
      bbox: docRect(node.getBoundingClientRect()), textSnippet: snippet(node), comment: "", ...base() };
  };
  const noteForRegion = (bbox) => {
    const hit = d.elementFromPoint(bbox.x + bbox.w / 2 - scrollX, bbox.y + bbox.h / 2 - scrollY);
    const region = hit?.closest("[data-ann]");
    return { id: nextId(), anchor: "region", regionId: region?.getAttribute("data-ann") || null, selector: null,
      bbox, textSnippet: snippet(hit), comment: "", ...base() };
  };

  const closePopover = () => { popover?.remove(); popover = null; };
  const openPopover = (note, isNew) => {
    closePopover();
    popover = el("div", { [UI]: "1", class: "ann-pop", role: "dialog", "aria-label": `Note ${note.id}` });
    const top = Math.min(Math.max(8, note.bbox.y - scrollY + note.bbox.h + 8), innerHeight - 200);
    Object.assign(popover.style, { left: Math.min(Math.max(8, note.bbox.x - scrollX), innerWidth - 336) + "px", top: top + "px" });
    const label = `${note.id} · ${note.anchor}${note.regionId ? " " + note.regionId : ""} · ${rev}`;
    const area = Object.assign(el("textarea", { "aria-label": "Note", placeholder: "Type or dictate the note" }), { value: note.comment });
    const ok = el("button", {}, "Save"), cancel = el("button", {}, "Cancel"), del = el("button", {}, "Delete");
    const commit = () => {
      if (!area.value.trim()) return area.focus();
      note.comment = area.value.trim();
      if (isNew) notes.push(note);
      closePopover();
      save();
    };
    [ok.onclick, cancel.onclick] = [commit, closePopover];
    del.onclick = () => { notes = notes.filter((n) => n !== note); closePopover(); save(); };
    area.onkeydown = (e) => {
      if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) { e.preventDefault(); commit(); }
      if (e.key === "Escape") { e.preventDefault(); closePopover(); }
    };
    const row = el("div", { style: "display:flex;gap:6px" });
    row.append(ok, cancel, ...(isNew ? [] : [del]));
    popover.append(el("strong", {}, label), area, row);
    d.body.appendChild(popover);
    area.focus();
  };

  // Capture phase: the page under the cursor never sees the click while annotating.
  const swallow = (e) => {
    if (!on || isUI(e.target)) return;
    e.preventDefault();
    e.stopImmediatePropagation();
  };
  for (const type of ["click", "dblclick", "auxclick", "mousedown", "mouseup", "contextmenu", "submit"]) {
    window.addEventListener(type, swallow, true);
  }
  window.addEventListener("pointerdown", (e) => {
    if (!on || isUI(e.target) || e.button !== 0 || start) return;
    swallow(e);
    start = { id: e.pointerId, x: e.pageX, y: e.pageY, target: e.target };
  }, true);
  window.addEventListener("pointermove", (e) => {
    if (!start || e.pointerId !== start.id) return;
    const bbox = { x: Math.min(start.x, e.pageX), y: Math.min(start.y, e.pageY), w: Math.abs(e.pageX - start.x), h: Math.abs(e.pageY - start.y) };
    if (!preview && Math.hypot(bbox.w, bbox.h) <= 8) return;
    if (!layer.isConnected) root.appendChild(layer);
    preview ||= layer.appendChild(el("div", { [UI]: "1", class: "ann-box ann-preview" }));
    Object.assign(preview.style, { left: bbox.x + "px", top: bbox.y + "px", width: bbox.w + "px", height: bbox.h + "px" });
    start.bbox = bbox;
  }, true);
  window.addEventListener("pointerup", (e) => {
    if (!start || e.pointerId !== start.id) return;
    swallow(e);
    const s = start;
    cancelDrag();
    openPopover(s.bbox ? noteForRegion(s.bbox) : noteForClick(s.target), true);
  }, true);
  window.addEventListener("pointercancel", (e) => {
    if (start && e.pointerId === start.id) cancelDrag();
  }, true);
  window.addEventListener("keydown", (e) => {
    const t = e.target;
    if (e.metaKey || e.ctrlKey || e.altKey || t.closest?.("input,textarea,select,[contenteditable]")) return;
    const v = variants[parseInt(e.key, 10) - 1];
    if (v) setParam("v", v);
  });

  const exportNotes = () => {
    if (!notes.length) return;
    const url = location.href.split("#")[0];
    const lines = notes.map((n) => `- ${n.id} [${n.anchor}${n.regionId ? " " + n.regionId : ""}] (v=${n.v}${n.state ? ", state=" + n.state : ""}): ${n.comment}`);
    const text = `UI notes, ann-rev ${rev}, ${url}\n\n${lines.join("\n")}\n\n\`\`\`json\n${JSON.stringify({ rev, url, notes }, null, 2)}\n\`\`\`\n\nPlayback: #ann=${encode({ rev, notes })}\n`;
    const modal = (why) => {
      const box = el("div", { [UI]: "1", class: "ann-modal", role: "dialog", "aria-label": "Export notes" });
      const area = Object.assign(el("textarea", { readonly: "" }), { value: text });
      const copy = el("button", {}, "Select & copy"), close = el("button", {}, "Close"), status = el("span", {}, why);
      copy.onclick = () => { area.select(); status.textContent = d.execCommand("copy") ? "Copied." : "Copy blocked: press Ctrl+C or Cmd+C now."; };
      close.onclick = () => box.remove();
      const row = el("div", { style: "display:flex;gap:6px" });
      row.append(copy, close);
      box.append(status, area, row);
      d.body.appendChild(box);
      area.select();
    };
    if (!window.isSecureContext || !navigator.clipboard) return modal("No clipboard API on this origin (needs https or localhost).");
    navigator.clipboard.writeText(text).then(
      () => { bar.querySelector("[data-act=export]").textContent = `Copied ${notes.length}`; },
      (err) => modal(`Clipboard write failed: ${err.message}`));
  };

  const bar = el("div", { [UI]: "1", class: "ann-bar", role: "toolbar", "aria-label": "Annotate" });
  const chip = (label, pressed, onclick, act) => {
    const b = el("button", { "aria-pressed": String(pressed), ...(act ? { "data-act": act } : {}) }, label);
    return Object.assign(b, { onclick });
  };
  function render() {
    const cur = current(), { v, state: st } = cur;
    const exp = chip("Export", false, exportNotes, "export");
    exp.disabled = !notes.length;
    bar.replaceChildren(
      el("span", { class: rev === "unknown" ? "ann-bad" : "", title: "ann-rev" }, rev === "unknown" ? "ann-rev missing" : rev),
      ...variants.map((x, i) => chip(`${i + 1}:${x}`, x === v, () => setParam("v", x))),
      ...states.map((x) => chip(x, x === st, () => setParam("state", x))),
      chip(on ? "Annotating" : "Annotate", on, () => { on = !on; root.classList.toggle("ann-on", on); cancelDrag(); closePopover(); render(); }),
      el("span", { title: "notes" }, `${notes.length} notes`),
      ...(storageError ? [el("span", { class: "ann-bad" }, storageError)] : []),
      chip("Clear", false, () => { if (notes.length && confirm(`Delete all ${notes.length} notes for ${rev}?`)) { notes = []; save(); } }),
      exp);
    draw(notes.filter((n) => matchesView(n, cur)), null, notes);
    layer.querySelectorAll("[data-ann-box] > span").forEach((s) => {
      s.onclick = () => openPopover(notes.find((n) => n.id === s.parentElement.dataset.annBox), false);
    });
  }
  const mount = () => { d.body.appendChild(bar); render(); };
  d.readyState === "loading" ? d.addEventListener("DOMContentLoaded", mount) : mount();
})();
