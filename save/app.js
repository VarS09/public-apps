"use strict";
const DEFAULTS = { repo: "VarS09/utilities", path: "bookmarks/saved.tsv" };
const KINDS = ["paper", "notes", "article", "video", "book"];
const STORE = "save-to-library";
const $ = id => document.getElementById(id);

// The same files run as a web page (GitHub Pages; Android "Share" target; laptop bookmarklet) and as a browser
// extension popup (Safari, Chrome, Brave, Edge, …: manifest.json). EXT is the extension API, or null on the web page.
const EXT = (globalThis.browser && browser.runtime && browser.runtime.id) ? browser
          : (globalThis.chrome && chrome.runtime && chrome.runtime.id) ? chrome : null;
if (EXT) document.body.classList.add("ext");

async function loadCfg() {
  try {
    if (EXT) { const r = await EXT.storage.local.get(STORE); return r[STORE] || null; }
    return JSON.parse(localStorage.getItem(STORE) || "null");
  } catch { return null; }
}
async function storeCfg(c) {
  try {
    if (EXT) { await EXT.storage.local.set({ [STORE]: c }); return true; }
    localStorage.setItem(STORE, JSON.stringify(c)); return true;
  } catch { return false; }
}
async function forgetCfg() {
  try { if (EXT) await EXT.storage.local.remove(STORE); else localStorage.removeItem(STORE); } catch {}
}
let cfg = null;

// ---- what was shared: the page's address parameters, or the extension's current tab ----
function firstUrl(s) { const m = (s || "").match(/https?:\/\/[^\s<>"']+/); return m ? m[0].replace(/[).,;]+$/, "") : ""; }
let sharedUrl = "", sharedTitle = "";
async function readShared() {
  if (EXT) {
    try { const [tab] = await EXT.tabs.query({ active: true, currentWindow: true });
      if (tab && /^https?:/.test(tab.url || "")) { sharedUrl = tab.url; sharedTitle = (tab.title || "").trim(); } } catch {}
    return;
  }
  const params = new URLSearchParams(location.search);
  sharedUrl = (params.get("url") && firstUrl(params.get("url"))) || firstUrl(params.get("text")) || "";
  sharedTitle = (params.get("title") || "").trim();
  if (!sharedTitle && params.get("text")) sharedTitle = params.get("text").replace(firstUrl(params.get("text")), "").trim();
}

// ---- GitHub contents API ----
function api(path, opts = {}) {
  return fetch("https://api.github.com/" + path, {
    ...opts,
    headers: { "Authorization": "Bearer " + cfg.token, "Accept": "application/vnd.github+json",
               "X-GitHub-Api-Version": "2022-11-28", ...(opts.headers || {}) },
    cache: "no-store",
  });
}
const enc = new TextEncoder(), dec = new TextDecoder();
function b64decode(b) { const bin = atob(b.replace(/\s/g, "")); const u = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i); return dec.decode(u); }
function b64encode(s) { const u = enc.encode(s); let bin = "";
  for (let i = 0; i < u.length; i += 0x8000) bin += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000));
  return btoa(bin); }
function contentsPath() { return "repos/" + cfg.repo + "/contents/" + cfg.path.split("/").map(encodeURIComponent).join("/"); }

async function readFile() {
  const r = await api(contentsPath());
  if (r.status === 404) return { text: "", sha: null };
  if (!r.ok) throw new Error(await explain(r));
  const j = await r.json();
  if (j.content || !j.size) return { text: j.content ? b64decode(j.content) : "", sha: j.sha };
  const b = await api("repos/" + cfg.repo + "/git/blobs/" + j.sha);       // files over 1 MB
  if (!b.ok) throw new Error(await explain(b));
  return { text: b64decode((await b.json()).content), sha: j.sha };
}
async function explain(r) {
  if (r.status === 401) return "the key is not valid (expired or mistyped). Open Settings.";
  if (r.status === 403) return "the key may not write to this repository. Open Settings.";
  if (r.status === 404) return "repository not found, or the key has no access to it.";
  let m = ""; try { m = (await r.json()).message || ""; } catch {}
  return "GitHub answered " + r.status + (m ? " (" + m + ")" : "") + ".";
}

// ---- labels from the file ----
let fileCache = null;
function parse(text) {
  const rows = [];
  for (const line of text.split("\n")) {
    if (!line.trim() || line.startsWith("added\t") || line.startsWith("#")) continue;
    const c = line.split("\t"); rows.push({ added: c[0] || "", url: (c[1] || "").trim(), labels: c[2] || "" });
  }
  return rows;
}
function keyOf(u) {
  const a = u.match(/(?:arxiv\.org|alphaxiv\.org)\/(?:abs|pdf|html|overview)\/([a-z\-]+(?:\.[A-Z]{2})?\/\d{7}|\d{4}\.\d{4,5})/i);
  if (a) return "arxiv:" + a[1].toLowerCase();
  const d = decodeURIComponent(u).match(/(10\.\d{4,9}\/[^\s?#&]+)/);
  if (d) return "doi:" + d[1].replace(/(\.pdf|\/full|\/abstract|\/epdf|\/pdf)$/i, "").toLowerCase();
  return u.replace(/#.*$/, "").replace(/\/$/, "");
}
const selected = new Set();
let kind = "";
function renderLabelChips(all) {
  const box = $("labelChips"); box.textContent = "";
  if (!all.length) { const p = document.createElement("span"); p.className = "empty";
    p.textContent = "None yet. Type one below."; box.append(p); return; }
  for (const l of all) {
    const b = document.createElement("button");
    b.type = "button"; b.className = "chip"; b.textContent = l;
    b.setAttribute("aria-pressed", selected.has(l.toLowerCase()) ? "true" : "false");
    b.onclick = () => { const k = l.toLowerCase();
      selected.has(k) ? selected.delete(k) : selected.add(k);
      b.setAttribute("aria-pressed", selected.has(k) ? "true" : "false"); };
    box.append(b);
  }
}
let knownLabels = [];
function labelsFrom(rows) {
  const count = new Map();
  for (const r of rows) for (let l of r.labels.split(",")) { l = l.trim();
    if (!l || KINDS.includes(l.toLowerCase())) continue;
    const k = l.toLowerCase(); const e = count.get(k) || { name: l, n: 0 }; e.n++; count.set(k, e); }
  return [...count.values()].sort((a, b) => b.n - a.n || a.name.localeCompare(b.name)).map(e => e.name);
}
function renderTypeChips() {
  const box = $("typeChips"); box.textContent = "";
  for (const k of ["", ...KINDS]) {
    const b = document.createElement("button");
    b.type = "button"; b.className = "chip"; b.textContent = k || "automatic";
    b.setAttribute("aria-pressed", kind === k ? "true" : "false");
    b.onclick = () => { kind = k; renderTypeChips(); };
    box.append(b);
  }
}
function checkDuplicate() {
  const u = $("url").value.trim(); const el = $("dup");
  if (!fileCache || !u) { el.hidden = true; return; }
  const k = keyOf(u); const prev = parse(fileCache.text).filter(r => keyOf(r.url) === k);
  if (!prev.length) { el.hidden = true; return; }
  const last = prev[prev.length - 1];
  el.textContent = "Already saved on " + last.added + (last.labels.trim() ? " (labels: " + last.labels.trim() + ")" : "") +
    ". Saving again replaces its labels if you pick any.";
  el.hidden = false;
  if (!selected.size) for (const l of last.labels.split(",")) { const t = l.trim().toLowerCase();
    if (t && !KINDS.includes(t)) selected.add(t); }
  renderLabelChips(knownLabels);
}
async function loadLabels() {
  setStatus("status", "", "");
  try { fileCache = await readFile(); knownLabels = labelsFrom(parse(fileCache.text)); }
  catch (e) { fileCache = null; knownLabels = []; setStatus("status", "err", "Could not read your list: " + e.message); }
  renderLabelChips(knownLabels); checkDuplicate();
}
function addTypedLabels() {
  const raw = $("newLabel").value; $("newLabel").value = "";
  for (let l of raw.split(",")) { l = l.replace(/[\t\n\r]/g, " ").trim(); if (!l) continue;
    const k = l.toLowerCase(); if (KINDS.includes(k)) { kind = k; renderTypeChips(); continue; }
    if (!knownLabels.some(x => x.toLowerCase() === k)) knownLabels.push(l);
    selected.add(k); }
  renderLabelChips(knownLabels);
}

// ---- saving ----
function today() { const d = new Date(); return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" +
  String(d.getDate()).padStart(2, "0"); }
function setStatus(id, cls, msg, html) { const el = $(id); el.className = "status " + cls;
  if (html) el.innerHTML = html; else el.textContent = msg; }
async function save() {
  addTypedLabels();
  const url = firstUrl($("url").value.trim());
  if (!url) { setStatus("status", "err", "Paste a link that starts with http."); return; }
  const names = knownLabels.filter(l => selected.has(l.toLowerCase()));
  if (kind) names.push(kind);
  const clean = s => s.replace(/[\t\n\r]+/g, " ").trim();
  const line = [today(), clean(url), names.map(clean).join(", "), clean($("title").value)].join("\t") + "\n";
  $("save").disabled = true; setStatus("status", "", "Saving…");
  try {
    for (let attempt = 0; attempt < 3; attempt++) {
      const f = await readFile();
      let text = f.text || "added\turl\tlabels\ttitle\n";
      if (!text.endsWith("\n")) text += "\n";
      const short = clean($("title").value) || url;
      const r = await api(contentsPath(), { method: "PUT", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: "Save: " + short.slice(0, 72), content: b64encode(text + line),
                               ...(f.sha ? { sha: f.sha } : {}) }) });
      if (r.ok) { fileCache = { text: text + line, sha: (await r.json()).content.sha };
        setStatus("status", "ok", "", "Saved. It appears in the library within a minute or two.");
        if (EXT || window.opener) setTimeout(() => window.close(), 1200);
        return; }
      if (r.status !== 409 && r.status !== 422) throw new Error(await explain(r));
    }
    throw new Error("the file kept changing while saving; try again.");
  } catch (e) { setStatus("status", "err", "Not saved: " + (e.message || e)); }
  finally { $("save").disabled = false; }
}

// ---- views ----
function libraryUrl() { const dir = cfg.path.replace(/[^/]*$/, "");
  return "https://github.com/" + cfg.repo + "/blob/HEAD/" + dir + "library.md"; }
function showSave() {
  $("setupView").hidden = true; $("saveView").hidden = false; $("toSettings").hidden = false;
  $("url").value = sharedUrl; $("title").value = sharedUrl ? sharedTitle : "";
  $("libLink").href = libraryUrl();
  renderTypeChips(); loadLabels();
  if (!sharedUrl) $("url").focus();
}
function showSetup() {
  $("saveView").hidden = true; $("setupView").hidden = false; $("toSettings").hidden = true;
  $("backToSave").hidden = !cfg;
  $("token").value = cfg ? cfg.token : ""; $("repo").value = cfg ? cfg.repo : DEFAULTS.repo;
  $("path").value = cfg ? cfg.path : DEFAULTS.path;
  const page = location.origin + location.pathname;
  $("bookmarklet").href = "javascript:(()=>{window.open('" + page + "?url='+encodeURIComponent(location.href)+" +
    "'&title='+encodeURIComponent(document.title),'savetolibrary','width=500,height=720')})()";
}
async function saveSetup() {
  const c = { token: $("token").value.trim(), repo: $("repo").value.trim().replace(/^https:\/\/github\.com\//, "").replace(/\/$/, ""),
              path: $("path").value.trim().replace(/^\//, "") || DEFAULTS.path };
  if (!c.token || !/^[^/\s]+\/[^/\s]+$/.test(c.repo)) { setStatus("setupStatus", "err", "Fill in the key and owner/repository."); return; }
  setStatus("setupStatus", "", "Checking…");
  const prev = cfg; cfg = c;
  try {
    const r = await api("repos/" + c.repo);
    if (!r.ok) throw new Error(await explain(r));
    const j = await r.json();
    if (j.permissions && j.permissions.push === false) throw new Error("the key can read but not write this repository.");
    if (!(await storeCfg(c))) throw new Error("this browser does not allow storing the key (private window?).");
    setStatus("setupStatus", "ok", "Ready."); setTimeout(showSave, 500);
  } catch (e) { cfg = prev; setStatus("setupStatus", "err", "Not ready: " + e.message); }
}

$("save").onclick = save;
$("addLabel").onclick = addTypedLabels;
$("newLabel").addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); addTypedLabels(); } });
$("url").addEventListener("change", checkDuplicate);
$("toSettings").onclick = showSetup;
$("backToSave").onclick = showSave;
$("saveSetup").onclick = saveSetup;
$("forget").onclick = async () => { await forgetCfg(); cfg = null; showSetup();
  setStatus("setupStatus", "ok", "Key removed from this device."); };
$("bookmarklet").onclick = e => { e.preventDefault(); setStatus("setupStatus", "", "Drag the button to the bookmarks bar instead of clicking it."); };

if (!EXT && "serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
(async () => { cfg = await loadCfg(); await readShared(); cfg ? showSave() : showSetup(); })();
