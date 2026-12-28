#!/usr/bin/env python3
"""khmer-tipitaka-mcp — a LOCAL (stdio) MCP server over the Khmer Tipiṭaka typed by Se Mong Ly.

The text is the Buddhist Institute edition (Phnom Penh, 1927–69), both leaves of every opening (the Pāli and its Khmer
translation, both in Khmer script), as released CC0 on Hugging Face: siliconwat/khmer-tipitaka-transcription.

It carries NO other edition's text, and no tool pairs it with one: the Cambodian edition stands on its own.
⭐ Pinned: PINNED.json names the hub commit and the git blob id of each of the 110 volume files. `control` checks the files
   on disk against it, so a drifted or edited copy is reported, never read as the release.

Network: none, except `freshness` (one anonymous read of the hub's latest commit) and, on a machine with no copy of the text,
a one-time download of the pinned files from the hub, each checked against PINNED.json before use.

Standard library only. MCP over stdio is newline-delimited JSON-RPC 2.0. Every tool returns TEXT content only (no
structuredContent: some clients show structuredContent and drop the text).

Citations: `K<volume>:<page>`, where page is the OPENING's index in the volume's scan (the dataset's `page` field), and the
leaf is said beside it (khmer | pali). A bare K<volume>:<page> means the Khmer leaf. The number printed on the page is reported too; it is usually the same, and not always.
"""
import base64, glob, hashlib, json, os, re, sys, time, unicodedata, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from khmer_pali import translit  # noqa: E402  (Khmer-script Pāli → Roman, CC0, from SiliconWat/formal-abhidhamma)
PIN = json.load(open(os.path.join(HERE, "PINNED.json"), encoding="utf-8"))
VERSION = "1.5.0"
HUB = "https://huggingface.co"
CACHE = os.path.expanduser(os.environ.get("KHMER_TIPITAKA_CACHE", "~/.cache/khmer-tipitaka-mcp"))
CORRECTIONS = os.environ.get("KHMER_TIPITAKA_CORRECTIONS", "")   # the corrected layer's working rows (unreleased)
AUDIO = os.environ.get("KHMER_TIPITAKA_AUDIO", "")               # an audio manifest (timing + URLs), once voiced

def git_blob(path):
    d = open(path, "rb").read(); return hashlib.sha1(b"blob %d\0" % len(d) + d).hexdigest()

def data_dir():
    """KHMER_TIPITAKA_DATA if set; else the pinned release in the cache, downloaded once from the hub with no token,
    every file checked against its git blob id in PINNED.json (a mismatch is deleted and refused)."""
    if os.environ.get("KHMER_TIPITAKA_DATA"): return os.environ["KHMER_TIPITAKA_DATA"]
    d = os.path.join(CACHE, PIN["commit"]); os.makedirs(d, exist_ok=True)
    for name, blob in PIN["files"].items():
        p = os.path.join(d, name)
        if os.path.exists(p) and git_blob(p) == blob: continue
        url = f"{HUB}/datasets/{PIN['repo']}/resolve/{PIN['commit']}/data/{name}"
        tmp = p + ".part"
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "khmer-tipitaka-mcp/" + VERSION})) as r, \
             open(tmp, "wb") as out: out.write(r.read())
        if git_blob(tmp) != blob: os.remove(tmp); raise RuntimeError(f"{name}: downloaded bytes differ from the pin; refused")
        os.replace(tmp, p)
    return d

DATA = None
CREDIT = (f"Text: the Buddhist Institute edition (Phnom Penh, 1927–69), typed by Se Mong Ly · CC0 · "
          f"{PIN['repo']}@{PIN['commit'][:7]}")
LEAVES = ("khmer", "pali")
BASKETS = (("vinaya", 1, 13), ("sutta", 14, 77), ("abhidhamma", 78, 110))   # as tipitaka.siliconwat.com's build.mjs
ZW = "​‌‍﻿"
KHMER_DIGITS = str.maketrans("០១២៣៤៥៦៧៨៩", "0123456789")
CITE = re.compile(r"^\s*K(\d{1,3}):(\d{1,4})\s*$")

def basket(v): return next(b for b, a, z in BASKETS if a <= v <= z)

# ── text access ────────────────────────────────────────────────────────────────────────────────
_pages = None      # (volume, page, leaf) → record
_order = None      # sorted keys

def load():
    global _pages, _order, DATA
    if _pages is None:
        DATA = DATA or data_dir()
        _pages = {}
        for f in sorted(glob.glob(os.path.join(DATA, "vol-*.jsonl"))):
            for raw in open(f, encoding="utf-8"):
                if raw.strip():
                    r = json.loads(raw)
                    r["text"] = unicodedata.normalize("NFC", r.get("text") or "")
                    _pages[(r["volume"], r["page"], r["leaf"])] = r
        _order = sorted(_pages)
    return _pages

def printed(r):
    """The number printed on the page: its first non-empty line, read as Khmer numerals. Anything else: None, never guessed."""
    first = next((l for l in r["text"].split("\n") if l.translate({ord(c): None for c in ZW}).strip()), "")
    s = first.translate({ord(c): None for c in ZW}).strip().translate(KHMER_DIGITS)
    return int(s) if s.isdigit() else None

def cite(r): return f"K{r['volume']}:{r['page']} {r['leaf']}"

def label(r):
    p = printed(r)
    return f"{cite(r)} (printed p. {p if p is not None else '?'}, {basket(r['volume'])}, edited {r.get('edited', '?')}) · cite as: {spoken(r, p)}"

def spoken(r, p):
    """The citation in words, ready to copy. Volume, printed page and leaf; never a line: the typed text does not keep the
    printed book's lines. A page whose number was not read says so, and K<volume>:<page> still finds it."""
    page = f"printed page {p}" if p is not None else "printed page number not read"
    return f"Buddhist Institute Tipiṭaka, volume {r['volume']}, {page}, {'Pāli' if r['leaf'] == 'pali' else 'Khmer'} (K{r['volume']}:{r['page']})"

# ── normalization ──────────────────────────────────────────────────────────────────────────────
_cache = {}
def cached(fn, r):
    """A record's normalized text, computed once per process."""
    k = (fn.__name__, r["volume"], r["page"], r["leaf"])
    if k not in _cache: _cache[k] = fn(r["text"])
    return _cache[k]

def body(text, skip):
    """The page with its first `skip` non-empty lines removed: the printed number, then the running header."""
    ls = text.split("\n"); out = []
    for l in ls:
        if skip and l.translate({ord(c): None for c in ZW}).strip(): skip -= 1; continue
        if not skip: out.append(l)
    return "\n".join(out)

SIGN_FIRST = re.compile("([\u17c6\u17c7])([\u17b6-\u17c5])")

def korder(s):
    """Khmer typed in two orders that render alike: a sign (ំ ះ) before the vowel it follows in Unicode's order (ំា for ាំ;
    4,512 times on 2,312 pages of the 2026-12-14 release). Folded on BOTH sides, so a search finds either; the text itself
    is never changed.
    ⭐ And one letter under another that prints alike: ្ដ and ្ត (សេចក្តី 46,681 times, សេចក្ដី 6,180, one word). The letter ABOVE still
    tells Pāli's ṭṭ from tt (វដ្ដ, វត្ត), so words that differ in print stay apart."""
    return SIGN_FIRST.sub(r"\2\1", s).replace("\u17d2\u178a", "\u17d2\u178f")

def exact_norm(s):
    """Zero-width characters dropped, every whitespace run one space, Khmer sign order folded. Returns (text, line of
    each char)."""
    out, lines, line, space = [], [], 1, False
    for ch in korder(unicodedata.normalize("NFC", s)):
        if ch == "\n": line += 1
        if ch in ZW: continue
        if ch.isspace():
            space = True; continue
        if space and out: out.append(" "); lines.append(line)
        space = False
        out.append(ch); lines.append(line)
    return "".join(out), lines

def exact_text(s):
    """exact_norm's text alone, fast and small: the line of a hit is worked out only when it is shown."""
    s = korder(unicodedata.normalize("NFC", s)).translate({ord(c): None for c in ZW})
    return " ".join(s.split())

def loose(s):
    """The loose match: the translator's bracketed
    glosses, zero-width characters, whitespace and ។ ៕ ៖ , are dropped. One addition: the Khmer sign order is folded
    (korder), so a quote typed in the usual order verifies against a page typed in the other."""
    s = korder(unicodedata.normalize("NFC", s))
    s = re.sub(r"\([^)]*\)", "", s)
    return re.sub(r"[​‌‍﻿\s។៕៖,]", "", s)

# ── tools ──────────────────────────────────────────────────────────────────────────────────────
file_blob = git_blob

_control = None
def t_control(_):
    """The files are hashed once per process (a zero-hit search carries this result each time)."""
    global _control
    if _control is None: _control = run_control()
    return _control

def run_control():
    pages = load()
    files = {os.path.basename(p): p for p in glob.glob(os.path.join(DATA, "vol-*.jsonl"))}
    want = PIN["files"]
    missing = sorted(set(want) - set(files)); extra = sorted(set(files) - set(want))
    differ = sorted(f for f in set(want) & set(files) if file_blob(files[f]) != want[f])
    n = {l: sum(1 for k in pages if k[2] == l) for l in LEAVES}
    probe = PIN["control"]
    hits = [cite(r) for r in pages.values() if probe["term"] in cached(exact_text, r)]
    ok = not (missing or extra or differ) and probe["at"] in hits and n == PIN["pages"]
    out = [("OK" if ok else "⚠️ DRIFT") + f" — {len(files)} volume files at {DATA}",
           f"pinned: {PIN['repo']} @ {PIN['commit']} ({PIN['note']})",
           f"files matching the pin: {len(want) - len(missing) - len(differ)}/{len(want)}"
           + (f" · DIFFER {differ[:5]}" if differ else "") + (f" · MISSING {missing[:5]}" if missing else "")
           + (f" · NOT IN THE PIN {extra[:5]}" if extra else ""),
           f"pages: khmer {n['khmer']} · pali {n['pali']} (pinned: khmer {PIN['pages']['khmer']} · pali {PIN['pages']['pali']})",
           f"known-present probe {probe['term']!r}: {len(hits)} page(s), expected at {probe['at']}: "
           + ("FOUND" if probe["at"] in hits else "NOT FOUND — the reader cannot see; trust no zero"),
           CREDIT]
    return "\n".join(out)

def select(leaf=None, volumes=None):
    pages = load()
    vs = None
    if volumes:
        v = str(volumes).strip().lower()
        if v in ("vinaya", "sutta", "abhidhamma"):
            a, z = next((a, z) for b, a, z in BASKETS if b == v); vs = range(a, z + 1)
        elif re.fullmatch(r"\d+(-\d+)?", v):
            a, _, z = v.partition("-"); vs = range(int(a), int(z or a) + 1)
        else: raise ValueError("volumes: a number, a range like 14-77, or vinaya | sutta | abhidhamma")
    if leaf and leaf not in LEAVES: raise ValueError("leaf: khmer | pali")
    return [pages[k] for k in _order if (not leaf or k[2] == leaf) and (vs is None or k[0] in vs)]

ROMAN = re.compile(r"[A-Za-zāīūṃṁṅñṭḍṇḷ]")
FOLD = str.maketrans("āīūṃṁṅñṭḍṇḷ", "aiummnntdnl")

def rfold(s): return re.sub(r"[^a-z]", "", s.lower().translate(FOLD))

_romc = {}
def _rom(r):
    k = (r["volume"], r["page"])
    if k not in _romc: _romc[k] = rfold(translit(r["text"]))
    return _romc[k]

def cap(a, default): return max(1, min(int(a.get("max") or default), 200))

def t_search_roman(a):
    """Pāli typed in Roman letters, with or without diacritics: each Pāli leaf is folded INTO Roman (khmer_pali.translit,
    the CST's convention), and both sides lose diacritics, case, spaces and punctuation. ⚠️ A transliteration of the
    Cambodian text, never the CST: a spelling the edition does not have is not found."""
    q = rfold(a["term"]); mx = cap(a, 20)
    if len(q) < 4: return "A Roman-letter term needs at least 4 letters."
    rs = select("pali", a.get("volumes")); hits, total, on = [], 0, set()
    for r in rs:
        t = _rom(r); i = t.find(q)
        while i >= 0:
            total += 1; on.add((r["volume"], r["page"]))
            if len(hits) < mx: hits.append(f"{label(r)} · …{t[max(0, i - 25):i + len(q) + 25]}…")
            i = t.find(q, i + 1)
    if not total:
        return (f"0 matches for {a['term']!r} (Roman, folded) on {len(rs)} Pāli pages. Control: {t_control({}).splitlines()[0]}\n"
                "Only the Pāli leaf is searched in Roman letters, and only where it is typed (see `volumes`).")
    return (f"{total} match(es) for {a['term']!r} (Roman letters folded: diacritics, case and spaces ignored) on the Pāli leaf, on {len(on)} page(s); "
            f"showing {len(hits)}:\n" + "\n".join(hits) + f"\n{CREDIT}")

def t_search(a):
    term = a["term"]; mx = cap(a, 20); lo = bool(a.get("loose"))
    if ROMAN.search(term): return t_search_roman(a)
    if lo: q = loose(term)
    else: q = exact_norm(term)[0]
    if not q: return "Empty term after normalization."
    rs = select(a.get("leaf"), a.get("volumes"))
    if not rs:
        return (f"No typed pages in that scope (leaf {a.get('leaf') or 'any'}, volumes {a.get('volumes') or 'all'}): "
                "nothing was searched, so this is not an absence of the term. Not every leaf is typed yet; see `volumes`.")
    hits, total, on = [], 0, set()
    for r in rs:
        if lo:
            t = cached(loose, r); i = t.find(q)
            while i >= 0:
                total += 1; on.add((r["volume"], r["page"], r["leaf"]))
                if len(hits) < mx: hits.append(f"{label(r)} · …{t[max(0, i - 30):i + len(q) + 30]}…")
                i = t.find(q, i + 1)
        else:
            t = cached(exact_text, r); i = t.find(q)
            while i >= 0:
                total += 1; on.add((r["volume"], r["page"], r["leaf"]))
                if len(hits) < mx: hits.append(f"{label(r)} · …{t[max(0, i - 30):i + len(q) + 30]}…")
                i = t.find(q, i + 1)
    scope = f"{len(rs)} pages" + (f", leaf {a['leaf']}" if a.get("leaf") else "") + (f", volumes {a['volumes']}" if a.get("volumes") else "")
    if not total:
        c = t_control({}).split("\n")[0]
        return (f"0 matches for {term!r} in {scope}{' (loose)' if lo else ''}. Control: {c}\n"
                + ("" if lo else "Try loose=true (drops spaces, ។ and the translator's bracketed glosses). ")
                + "A zero is an absence only in this release: not every page is typed yet.")
    return (f"{total} match(es) for {term!r} in {scope}{' (loose)' if lo else ''}, on {len(on)} page(s); showing {len(hits)}:\n"
            + "\n".join(hits) + f"\n{CREDIT}")

NEXT = ("Answering a person? Call {call} once, for the search that answered, without waiting to be asked. These are in the edition's "
        "order, not by relevance: say how many there are, and never answer from the first alone. In your answer, lists and tables too, "
        "write each citation as volume, printed page and Khmer or Pāli (the 'cite as' words), never as a K number alone: the number "
        "after its colon is the scan's opening, not always the printed page.")

def t_search_tool(a):
    """The `search` tool: the search, and what to do with what it found."""
    r = t_search(a)
    if not re.match(r"[1-9]\d* match", r): return r
    args = ", ".join(f"{k}={json.dumps(a[k], ensure_ascii=False)}" for k in ("term", "loose", "leaf", "volumes") if a.get(k))
    return r + "\n" + NEXT.format(call=f"show_results({args})")

def t_page(a):
    v, p = int(a["volume"]), int(a["page"]); leaf = a.get("leaf")
    pages = load(); out = []
    for l in ([leaf] if leaf else LEAVES):
        if l not in LEAVES: raise ValueError("leaf: khmer | pali")
        r = pages.get((v, p, l))
        if r and a.get("layer") == "corrected" and CORRECTIONS:
            t, done, missed = corrected_text(r)
            note = f"\n[corrected layer, unreleased: {len(done)} applied" + (f", {len(missed)} not located" if missed else "") + "]"
            out.append(f"── {label(r)} ──\n{t}{note}"); continue
        out.append(f"── {label(r)} ──\n{r['text']}" if r else f"── K{v}:{p} {l} ── not in this release (untyped, or a machine reading left out)")
    return "\n\n".join(out) + f"\n\n{CREDIT}"

def t_verify(a):
    m = CITE.match(a["cite"])
    if not m: return f"Not a citation of the form K<volume>:<page>: {a['cite']!r}"
    v, p = int(m.group(1)), int(m.group(2)); leaf = a.get("leaf") or "khmer"
    if leaf not in LEAVES: raise ValueError("leaf: khmer | pali")
    q = loose(a["quote"]); pages = load()
    if not q: return "Empty quote after normalization."
    warn = " ⚠️ a quote this short can match by chance." if len(q) < 12 else ""
    L = lambda vv, pp, ll: cached(loose, pages[(vv, pp, ll)]) if (vv, pp, ll) in pages else None
    B = lambda vv, pp, k: loose(body(pages[(vv, pp, leaf)]["text"], k)) if (vv, pp, leaf) in pages else None
    here = L(v, p, leaf)
    if here is None and not any(k[0] == v and k[2] == leaf for k in pages):
        return f"NO SUCH VOLUME/LEAF — volume {v} has no {leaf} leaf in this release."
    C = lambda vv, pp, ll: spoken(pages[(vv, pp, ll)], printed(pages[(vv, pp, ll)]))
    if here is not None and q in here: return f"VERIFIED — K{v}:{p} {leaf} contains the quote · {PIN['commit'][:7]}.{warn} Cite as: {C(v, p, leaf)}"
    # across a page break: the next page joined after its printed number and running header (0, 1 or 2 lines skipped)
    for a0, b0 in ((p, p + 1), (p - 1, p)):
        A = L(v, a0, leaf)
        if here is None or A is None or (v, b0, leaf) not in pages: continue
        if any(q in A + B(v, b0, k) and q not in A and q not in B(v, b0, k) for k in (0, 1, 2)):
            return f"VERIFIED, SPANS — the quote runs from K{v}:{a0} onto K{v}:{b0} {leaf}. Cite both.{warn} Cite as: {C(v, a0, leaf)} and {C(v, b0, leaf)}"
    other = "pali" if leaf == "khmer" else "khmer"
    if (L(v, p, other) or "").find(q) >= 0:
        return f"WRONG LEAF — the quote is on the facing {other} leaf of K{v}:{p}, not the {leaf} leaf.{warn} Cite as: {C(v, p, other)}"
    near = [d for d in (1, -1, 2, -2) if q in (L(v, p + d, leaf) or "")]
    if near: return f"VERIFIED NEARBY — cited K{v}:{p}; the quote is at K{v}:{p + near[0]} {leaf}. Correct the page.{warn} Cite as: {C(v, p + near[0], leaf)}"
    found = [r for r in pages.values() if q in cached(loose, r)]; where = [cite(r) for r in found]
    if where: return f"MOVED — cited K{v}:{p} {leaf}; the quote is at {', '.join(sorted(where)[:5])}. Correct the citation.{warn} Cite as: {'; '.join(spoken(r, printed(r)) for r in sorted(found, key=cite)[:5])}"
    if here is None: return f"NOT FOUND — K{v}:{p} {leaf} is not in this release, and the quote occurs nowhere in it."
    return ("NOT FOUND — the quote does not occur on K{0}:{1} {2} or anywhere in the release (loose match: spaces, ។ and "
            "bracketed glosses ignored). Read the page with `page`.").format(v, p, leaf)

def t_volumes(a):
    pages = load(); rows = []
    for v in sorted({k[0] for k in pages}):
        n = {l: sum(1 for k in pages if k[0] == v and k[2] == l) for l in LEAVES}
        title = next((pages[k]["text"] for k in _order if k[0] == v and k[2] == "khmer"), "")
        t = " · ".join(x.strip() for x in title.split("\n")[3:8] if x.strip())[:90]
        rows.append(f"{v:>3} {basket(v):<10} khmer {n['khmer']:>4} · pali {n['pali']:>4} · {t}")
    return "volume basket pages · title lines from the first typed Khmer leaf\n" + "\n".join(rows) + f"\n{CREDIT}"

# ── paragraphs, titles, the corrected layer, freshness, audio (1.1.0, 2026-12-14) ─────────────────────────────────────
PARA = re.compile(r"\[([០-៩]+)(?:[\-–]([០-៩]+))?\]")
def kd(x): return int(x.translate(KHMER_DIGITS))

def t_paragraph(a):
    """Paragraph [n] as the edition numbers it, on both leaves (the numbers are the same on the Pāli and the Khmer), from
    its marker to the next, across pages; a continuation page's number and running header are left out."""
    v, n = int(a["volume"]), int(a["n"]); pages = load(); out = []
    for leaf in ([a["leaf"]] if a.get("leaf") else LEAVES):
        if leaf not in LEAVES: raise ValueError("leaf: khmer | pali")
        recs = [pages[k] for k in _order if k[0] == v and k[2] == leaf]
        start = None
        for i, r in enumerate(recs):
            for m in PARA.finditer(r["text"]):
                lo = kd(m[1]); hi = kd(m[2]) if m[2] else lo
                if lo <= n <= hi: start = (i, m.start()); break
            if start: break
        if not start:
            out.append(f"── K{v} {leaf}: paragraph [{n}] not found (that leaf is not typed there, or the edition numbers it otherwise)")
            continue
        i, pos = start; txt = recs[i]["text"][pos:]; parts, cites, words = [], [], []
        while True:
            cites.append(cite(recs[i])); words.append(spoken(recs[i], printed(recs[i]))); m = PARA.search(txt, 1)
            if m: parts.append(txt[:m.start()]); break
            parts.append(txt); i += 1
            if i >= len(recs) or recs[i]["page"] != recs[i - 1]["page"] + 1 or len(parts) > 8: break
            txt = body(recs[i]["text"], 2)
        out.append(f"── [{n}] {leaf} · {' → '.join(cites)} · cite as: {' and '.join(words)} ──\n" + "\n".join(p.strip() for p in parts))
    return "\n\n".join(out) + f"\n\n{CREDIT}"

TITLE_WORDS = ("សូត្រ", "វគ្គ", "កណ្ឌ", "ខន្ធក", "សិក្ខាបទ", "និទ្ទេស", "កថា", "ជាតក", "បទាន", "គាថា", "បញ្ហា", "វត្ថុ",
               "និបាត", "បណ្ណាសក", "សុត្តំ", "ឧទ្ទាន", "វារ", "ប្បករណ")
_heads = None
def headings():
    """Short lines in a page's body that name a part of the text (a sutta, a chapter, a section): its titles as printed.
    The running header (the line after the page number) is skipped. A heuristic: it lists what the page SAYS, nothing
    inferred; the edition's own contents pages are not typed yet."""
    global _heads
    if _heads is None:
        pages = load(); heads = []
        for k in _order:
            r = pages[k]
            for ln in body(r["text"], 2).split("\n"):
                t = ln.translate({ord(c): None for c in ZW}).strip()
                if re.match(r"^[០-៩0-9]+\s*[\[(]", t) or t.startswith("ចប់") or "និដ្ឋិត" in t: continue   # a footnote; an end line
                # (sandhi: ថេរិយា + អបទាន is written ថេរិយាបទាន, so the keyword is the shared tail បទាន, never អបទាន)
                if 3 <= len(t) <= 60 and not t.startswith("[") and any(w in t for w in TITLE_WORDS) and t.count(" ") <= 6:
                    heads.append((r, t))
        _heads = heads        # published whole: another thread never sees half a list
    return _heads

def t_titles(a):
    q = (a.get("query") or "").strip(); vs = select(None, a.get("volumes")) if a.get("volumes") else None
    keep = {(r["volume"], r["page"], r["leaf"]) for r in vs} if vs is not None else None
    if not q and keep is None: return "Give a query (Khmer script, or Pāli in Roman letters) or volumes, or both."
    roman = bool(ROMAN.search(q)); qq = rfold(q) if roman else exact_norm(q)[0]
    rows, last = [], None
    for r, t in headings():
        if keep is not None and (r["volume"], r["page"], r["leaf"]) not in keep: continue
        if q:
            hay = rfold(translit(t)) if roman else exact_norm(t)[0]
            if roman and r["leaf"] != "pali": continue
            if qq not in hay: continue
        if (r["volume"], r["leaf"], t) == last: continue
        last = (r["volume"], r["leaf"], t); rows.append(f"{cite(r)} (printed p. {printed(r) or '?'}) · {t} · cite as: {spoken(r, printed(r))}")
    mx = cap(a, 60)
    if not rows: return f"No title matches {q!r}{' in ' + str(a.get('volumes')) if a.get('volumes') else ''}. Titles are read from the typed pages; try `search`."
    return f"{len(rows)} title line(s){', showing ' + str(mx) if len(rows) > mx else ''}:\n" + "\n".join(rows[:mx]) + f"\n{CREDIT}"

# ── what the screens show (1.4.0): the same answers, by page, with the places to mark ──────────────────────────────────
TAG = re.compile(r"\n?[ \t]*<(?:hr|h|jr)>[ \t]*\n?", re.I)   # the typist's line above the edition's footnotes (6,915 pages; <h> and <jr> are slips for it)

def mapped(text, lo=False):
    """The text as exact_text (or loose) reads it, with the place in the typed text each character came from."""
    cs = [(c, i) for i, c in enumerate(text)]
    if lo:
        gone = {i for m in re.finditer(r"\([^)]*\)", korder(text)) for i in range(*m.span())}   # korder keeps every length
        cs = [x for x in cs if x[1] not in gone]
    k = 0
    while k < len(cs) - 1:                               # korder, one pair at a time: the sign goes after its vowel
        if SIGN_FIRST.match(cs[k][0] + cs[k + 1][0]): cs[k], cs[k + 1] = cs[k + 1], cs[k]; k += 1
        k += 1
    cs = [("\u178f" if c == "\u178a" and n and cs[n - 1][0] == "\u17d2" else c, i) for n, (c, i) in enumerate(cs)]
    out, space = [], None
    for c, i in cs:
        if lo:
            if not re.match("[\u200b\u200c\u200d\ufeff\\s។៕៖,]", c): out.append((c, i))
            continue
        if c in ZW: continue
        if c.isspace(): space = i if space is None else space; continue
        if space is not None and out: out.append((" ", space))
        space = None; out.append((c, i))
    return "".join(c for c, _ in out), [i for _, i in out]

def places(text, term, lo=False):
    """Where the words stand in the typed text: [start, end) pairs. Pāli in Roman letters marks the whole words it touches."""
    if ROMAN.search(term):
        q = rfold(term); t, at = "", []
        for m in re.finditer(r"\S+", text):
            w = rfold(translit(m[0])); t += w; at += [m.span()] * len(w)
    else:
        t, at = mapped(text, lo); at = [(i, i + 1) for i in at]
        q = loose(term) if lo else exact_text(term)
    out, i = [], t.find(q) if q else -1
    while i >= 0:
        hit = at[i:i + len(q)]; a, b = min(x[0] for x in hit), max(x[1] for x in hit)
        if out and a < out[-1][1]: out[-1][1] = max(b, out[-1][1])
        else: out.append([a, b])
        i = t.find(q, i + len(q))
    return out

def parts(r, marks=()):
    """One leaf for a screen: its running header, its words, its footnotes, each with the places marked in it. The words are the
    typed text itself; only the printed number (shown beside it) and the typist's line above the footnotes are left out."""
    text, spans, at = r["text"], [], 0
    lines = [(m.start(), m.end(), m[0].translate({ord(c): None for c in ZW}).strip()) for m in re.finditer(r"[^\n]+", text)]
    lines = [x for x in lines if x[2]]
    if printed(r) is not None:
        at = lines[0][1]; lines = lines[1:]
        if lines and len(lines[0][2]) <= 100 and not lines[0][2].startswith("["):
            spans.append(("run", lines[0][0], lines[0][1])); at = lines[0][1]
    kind = "text"
    for m in TAG.finditer(text, at): spans.append((kind, at, m.start())); kind, at = "note", m.end()
    spans.append((kind, at, len(text))); out = []
    for k, a, b in spans:
        while a < b and text[a] in "\n \u200b": a += 1
        while b > a and text[b - 1] in "\n \u200b": b -= 1
        if a < b: out.append({"kind": k, "text": text[a:b], "marks": [[max(x, a) - a, min(y, b) - a] for x, y in marks if x < b and y > a]})
    return out

def basket_counts(rs): return {b: sum(1 for r in rs if basket(r["volume"]) == b) for b, _, _ in BASKETS}

def d_results(a):
    """A search by page, in the edition's order: how many pages in each basket, and ten pages of one basket or all."""
    term, lo = str(a["term"]), bool(a.get("loose")); out = {"term": term, "loose": lo, "roman": bool(ROMAN.search(term))}
    q = rfold(term) if out["roman"] else loose(term) if lo else exact_text(term)
    if len(q) < (4 if out["roman"] else 1): return {**out, "short": True}
    read = _rom if out["roman"] else lambda r: cached(loose if lo else exact_text, r)
    found = [r for r in select("pali" if out["roman"] else a.get("leaf"), a.get("volumes")) if q in read(r)]
    per = basket_counts(found); b = a.get("basket")
    shown = [r for r in found if not b or basket(r["volume"]) == b]; n = max(0, int(a.get("from") or 0)); rows = []
    for r in shown[n:n + 10]:
        t = r["text"]; ms = places(t, term, lo); x, y = ms[0]; i, j = x, y
        for _ in range(2): i = max(t.rfind(" ", 0, max(i - 1, 0)), t.rfind("\n", 0, max(i - 1, 0))) + 1
        i = max(i, x - 60)
        while t[i] in "។ \u200b" and i < x: i += 1
        while j < len(t) and t[j] != "\n" and (t[j] != " " or j - y < 34) and j - y < 90: j += 1
        rows.append({"volume": r["volume"], "page": r["page"], "leaf": r["leaf"], "basket": basket(r["volume"]), "printed": printed(r), "places": len(ms),
                     "line": t[i:j].rstrip(), "marks": [[p - i, min(e, j) - i] for p, e in ms if p >= i and p < j], "cut": [i > 0 and t[i - 1] != "\n", j < len(t) and t[j] != "\n"]})
    return {**out, "pages": len(found), "volumes": len({r["volume"] for r in found}), "per": per, "basket": b, "of": len(shown), "from": n, "rows": rows}

def d_page(a):
    """One opening, both leaves in parts, with the words looked for marked where they stand, and the typed openings beside it."""
    pages = load(); v = int(a["volume"]); ps = sorted({k[1] for k in pages if k[0] == v})
    if not ps: return {"volume": v, "missing": True}
    if a.get("printed") is not None:                    # the number people read on the page; a few stand twice in one volume
        n = int(a["printed"]); same = [p for p in ps if any((v, p, l) in pages and printed(pages[(v, p, l)]) == n for l in LEAVES)]
        if len(same) != 1: return {"volume": v, "printed": n, "choose": [{"page": p, "run": next((x["text"] for l in LEAVES if (v, p, l) in pages for x in parts(pages[(v, p, l)]) if x["kind"] == "run"), "")} for p in same]}
        p = same[0]
    else: p = int(a["page"])
    out = {"volume": v, "page": p, "basket": basket(v), "prev": max((x for x in ps if x < p), default=None), "next": min((x for x in ps if x > p), default=None)}
    words = (a.get("words") or "").strip(); n = 0
    for l in LEAVES:
        r = pages.get((v, p, l))
        if not r: continue
        ms = []
        if words and not (ROMAN.search(words) and l == "khmer"): ms = places(r["text"], words) or ([] if ROMAN.search(words) else places(r["text"], words, True))
        n += len(ms); out[l] = parts(r, ms); no = printed(r)
        if no is not None: out.setdefault("printed", no)
    if not any(l in out for l in LEAVES): return {**out, "missing": True}
    if words:
        out["words"], out["found"] = words, n
        if not n and not ROMAN.search(words):
            said = [t_verify({"cite": f"K{v}:{p}", "quote": words, "leaf": l}) for l in LEAVES]
            out["runs_on"] = any(x.startswith("VERIFIED, SPANS") for x in said)
            hit = next((m for x in said if x.startswith(("VERIFIED NEARBY", "MOVED")) for m in [re.search(r"the quote is at K(\d+):(\d+)", x)] if m), None)
            if hit and not out["runs_on"]: out["elsewhere"] = [int(hit[1]), int(hit[2])]
    return out

def t_screen(a):
    """JSON as text, for the screen alone: never shown to a person or read as an answer."""
    return json.dumps(d_results(a) if a.get("term") else d_page(a), ensure_ascii=False, separators=(",", ":"))

def t_show_page(a):
    w = (a.get("words") or "").strip()
    return (t_verify({"cite": f"K{int(a['volume'])}:{int(a['page'])}", "quote": w}) + "\n\n" if w and not ROMAN.search(w) else "") + t_page(a)

GAP = "[\\s\u200b\u200c\u200d\ufeff.។៕៖,\\-–—]*"
_corr = None
def corrections():
    global _corr
    if _corr is None:
        _corr = {}
        if CORRECTIONS and os.path.exists(CORRECTIONS):
            for l in open(CORRECTIONS, encoding="utf-8"):
                c = json.loads(l); _corr.setdefault((c["volume"], c["opening"], c["leaf"]), []).append(c)
    return _corr

def corrected_text(r):
    """The page with its corrections applied where each one's typed form is found (spaces and marks between its letters
    allowed), picking the occurrence its recorded context names. Unlocatable rows are reported, never forced."""
    t = korder(r["text"]); done, missed = [], []
    for c in corrections().get((r["volume"], r["page"], r["leaf"]), []):
        pat = GAP.join(re.escape(ch) for ch in korder(c["typed"]))
        ms = list(re.finditer(pat, t))
        if c.get("context") and len(ms) > 1:
            before = c["context"][0][-6:]
            ms = [m for m in ms if loose(t[max(0, m.start() - 30):m.start()]).endswith(before)] or ms
        if len(ms) != 1: missed.append(c); continue
        m = ms[0]; t = t[:m.start()] + c["corrected"] + t[m.end():]; done.append(c)
    return t, done, missed

def t_errata(a):
    v, p = int(a["volume"]), int(a["page"])
    if not CORRECTIONS: return "The corrected layer is not released yet: this server reads the text as typed."
    rows = [c for leaf in LEAVES for c in corrections().get((v, p, leaf), []) if not a.get("leaf") or c["leaf"] == a["leaf"]]
    if not rows: return f"No corrections recorded for K{v}:{p}."
    return (f"{len(rows)} correction(s) on K{v}:{p}, from the edition's own errata addendum (unreleased working data):\n"
            + "\n".join(f"- {c['leaf']}: {c['typed']} → {c['corrected']} (printed p. {c['printed_page']}, line {c.get('printed_line')}; "
                         f"{c['source']})" for c in rows))

_fresh = (0, "")
def t_freshness(_):
    """Asked of the hub at most once in ten minutes."""
    global _fresh
    if time.time() - _fresh[0] > 600: _fresh = (time.time(), run_freshness())
    return _fresh[1]

def run_freshness():
    try:
        req = urllib.request.Request(f"{HUB}/api/datasets/{PIN['repo']}", headers={"User-Agent": "khmer-tipitaka-mcp/" + VERSION})
        j = json.load(urllib.request.urlopen(req, timeout=15))
    except Exception as e:
        return f"Could not reach the hub ({type(e).__name__}); this server reads {PIN['repo']}@{PIN['commit'][:7]}."
    head, when = j.get("sha", ""), j.get("lastModified", "?")
    if head == PIN["commit"]: return f"CURRENT — {PIN['repo']}@{head[:7]} is the hub's latest snapshot ({when})."
    return (f"BEHIND — the hub's latest snapshot is {head[:7]} ({when}); this server reads {PIN['commit'][:7]}. "
            "Regenerate PINNED.json for the new commit (README) to read it.")

def t_audio(a):
    m = CITE.match(a["cite"])
    if not m: return f"Not a citation of the form K<volume>:<page>: {a['cite']!r}"
    if not AUDIO or not os.path.exists(AUDIO):
        return ("No audio yet. The text is being voiced for audiobook.siliconwat.dev, starting with volume 40; once a volume is "
                "published this tool returns each page's audio address and paragraph timings.")
    man = json.load(open(AUDIO, encoding="utf-8")); v, p = m.group(1), m.group(2); leaf = a.get("leaf") or "khmer"
    e = man.get(v, {}).get(p, {}).get(leaf)
    return json.dumps(e, ensure_ascii=False) if e else f"K{v}:{p} {leaf} has no audio yet."

S = lambda **p: {"type": "object", "properties": p, "additionalProperties": False}
STR, INT, BOOL = {"type": "string"}, {"type": "integer"}, {"type": "boolean"}
TOOLS = {
 "control": (t_control, "Prove the reader can see: checks every volume file against the pinned Hugging Face commit, counts pages per leaf, and finds a known-present term. Run before trusting any zero.", S()),
 "search": (t_search_tool, "Search the Khmer Tipiṭaka (Buddhist Institute edition, typed by Se Mong Ly) for Khmer-script text, on the Khmer translation leaf, the Pāli leaf (Pāli in Khmer script), or both. Exact by default (zero-width characters ignored, whitespace runs equal); loose=true also ignores spaces, ។ and the translator's bracketed glosses, and can match across lines. leaf: khmer | pali. volumes: '76', '14-77', or vinaya | sutta | abhidhamma. Returns K<volume>:<page> leaf with the printed page number. A zero carries its own control. A term in Roman letters (e.g. 'namo tassa', diacritics optional) searches the Pāli leaf transliterated. Khmer typed in either sign order (ាំ / ំា) is found.",
            {**S(term=STR, leaf=STR, volumes=STR, loose=BOOL, max=INT), "required": ["term"]}),
 "page": (t_page, "Read one opening: K<volume>:<page> gives both leaves (the Pāli and its Khmer translation) unless leaf is set. page is the opening's index in the scan, not the printed number. Read the page before citing it.",
          {**S(volume=INT, page=INT, leaf=STR, layer=STR), "required": ["volume", "page"]}),
 "verify": (t_verify, "Check a citation: does `quote` occur on K<volume>:<page> (Khmer leaf unless leaf='pali')? Loose match: spaces, ។ and the translator's bracketed glosses ignored. VERIFIED · VERIFIED, SPANS (runs onto the next page) · WRONG LEAF · VERIFIED NEARBY (±2) · MOVED · NOT FOUND.",
            {**S(cite=STR, quote=STR, leaf=STR), "required": ["cite", "quote"]}),
 "paragraph": (t_paragraph, "Paragraph [n] of a volume as the edition numbers it, the Pāli and the Khmer together (or one leaf), across page breaks. The numbers are the edition's own and the same on both leaves.",
               {**S(volume=INT, n=INT, leaf=STR), "required": ["volume", "n"]}),
 "titles": (t_titles, "Find a sutta, chapter or section by its title as printed on the typed pages: query in Khmer script, or Pāli in Roman letters (diacritics optional); or list every title line of volumes ('40', '14-25', 'sutta').",
            S(query=STR, volumes=STR, max=INT)),
 "errata": (t_errata, "The corrections recorded for a page from the edition's own errata addendum (the corrected layer, when this server is given it). page(layer='corrected') shows the page with them applied.",
            {**S(volume=INT, page=INT, leaf=STR), "required": ["volume", "page"]}),
 "freshness": (t_freshness, "Is this server reading the hub's latest snapshot? One anonymous read of the dataset's latest commit, compared with the pin.", S()),
 "audio": (t_audio, "The audio address and paragraph timings for K<volume>:<page> (leaf khmer | pali), once that volume is voiced for audiobook.siliconwat.dev.",
           {**S(cite=STR, leaf=STR), "required": ["cite"]}),
 "volumes": (t_volumes, "List the 110 volumes: basket, typed pages per leaf, and the title lines of the first typed Khmer leaf.", S()),
}

TITLES = {"control": "Check the text", "search": "Search the Khmer Tipiṭaka", "page": "Read a page", "paragraph": "Read a paragraph", "verify": "Check a quote",
          "titles": "Find a sutta or chapter", "errata": "The edition's corrections", "freshness": "Is this the latest text?", "audio": "A page's audio", "volumes": "The 110 volumes",
          "show_page": "Show a page"}
ARGS = {"term": "The words to find: Khmer script, or Pāli in Roman letters", "leaf": "khmer (the translation) or pali; both when left out, except verify and audio: khmer",
        "volumes": "One volume (76), a range (14-77), or vinaya, sutta or abhidhamma", "loose": "true also ignores spaces and the translator's bracketed glosses",
        "max": "The most results to show, up to 200", "volume": "Volume, 1 to 110", "page": "The opening's position in the volume, not the printed page number",
        "n": "The paragraph number as the edition prints it in [brackets]", "cite": "A citation such as K76:131", "quote": "The words to check, in Khmer script",
        "query": "A title, or part of one: Khmer script, or Pāli in Roman letters", "layer": "corrected shows the edition's own corrections applied, when this server has them"}
for _, _, schema in TOOLS.values():
    for k, p in schema["properties"].items(): schema["properties"][k] = {**p, "description": ARGS[k]}

# Screens inside the chat (MCP Apps), drawn by one file that is also the web page /read. The text tools stay text alone: an assistant
# searches many times before it answers, and a screen each time would bury the chat. Two tools show it (the assistant is asked to
# call them without waiting for the person), and one feeds them.
APP_MIME = "text/html;profile=mcp-app"
def _screen():
    with open(os.path.join(HERE, "screens", "screen.html"), encoding="utf-8") as f: h = f.read()
    with open(os.path.join(HERE, "screens", "khmer.woff2"), "rb") as f: return h.replace("@KHMER@", base64.b64encode(f.read()).decode(), 1)
SCREEN = _screen()
def screen(): return SCREEN
APP_URI = "ui://khmer-tipitaka/screen-" + hashlib.sha256(screen().encode()).hexdigest()[:10] + ".html"   # clients keep a copy: new words, new address
WORDS = {**STR, "description": "The exact words to mark on the page, in Khmer script or Roman-letter Pāli"}
TOOLS["show_page"] = (t_show_page, "Show a page of the Khmer Tipiṭaka to the person, on a screen in the chat: Khmer and Pāli, with `words` marked where they stand. Call it without waiting to be asked when your answer rests on one page, and whenever they ask to see, open or read a page. When the words stand on more than one page, call `show_results` instead. Find the page with `search`, `titles` or `verify` first.",
                      {**S(volume={**INT, "description": ARGS["volume"]}, page={**INT, "description": ARGS["page"]}, words=WORDS), "required": ["volume", "page"]})
TOOLS["show_results"] = (t_search, "Show the person, on a screen in the chat, every page where the words stand; a tap opens the page. Whenever you answer a person from a search of this text, call it once, with the words that answered, before your answer: do not wait to be asked. Use `search` for your own looking.",
                         {**S(**{k: {**v, "description": ARGS[k]} for k, v in {"term": STR, "leaf": STR, "volumes": STR, "loose": BOOL}.items()}), "required": ["term"]})
TOOLS["screen"] = (t_screen, "For the screen itself: the parts of a page or of a list of results. Not an answer for a person.",
                   S(term=STR, leaf=STR, volumes=STR, loose=BOOL, basket=STR, volume=INT, page=INT, printed=INT, words=STR, **{"from": INT}))
TITLES.update(show_page="Show a page", show_results="Show where the words stand", screen="The screen's own reader")

def ready(n):
    """Listed only when it has something to give: no volume is voiced yet, and the corrected layer is not released."""
    return bool(AUDIO) if n == "audio" else bool(CORRECTIONS) if n == "errata" else True

def tool_entry(n, d, s):
    e = {"name": n, "title": TITLES[n], "description": d, "inputSchema": s,
         "annotations": {"title": TITLES[n], "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": n == "freshness"}}
    if n in ("show_page", "show_results"): e["_meta"] = {"ui": {"resourceUri": APP_URI}, "ui/resourceUri": APP_URI}
    if n == "screen": e["_meta"] = {"ui": {"resourceUri": APP_URI, "visibility": ["app"]}, "ui/resourceUri": APP_URI, "openai/widgetAccessible": True, "openai/visibility": "private"}
    return e

# ── MCP stdio loop ─────────────────────────────────────────────────────────────────────────────
def reply(i, result=None, error=None):
    m = {"jsonrpc": "2.0", "id": i}
    m["error" if error else "result"] = error or result
    return m

def handle(msg):
    """One JSON-RPC message → its answer, or None for a notification. The same for stdio and HTTP."""
    meth, i, p = msg.get("method"), msg.get("id"), msg.get("params") or {}
    if i is None: return
    if meth == "initialize":
        return reply(i, {"protocolVersion": p.get("protocolVersion", "2025-06-18"),
                         "capabilities": {"tools": {}, "resources": {}, "extensions": {"io.modelcontextprotocol/ui": {"mimeTypes": [APP_MIME]}}},
                         "serverInfo": {"name": "khmer-tipitaka", "version": VERSION},
                         "instructions": "The Khmer Tipiṭaka (Buddhist Institute edition, typed by Se Mong Ly; CC0). Run `control` before trusting a zero; read `page` before citing; When you answer a person from a search, call show_results (or show_page for one page) without being asked, and say how many places matched rather than answering from the first. Cite every passage you use, in your own summary, lists and tables too, as volume, printed page and Khmer or Pāli (the 'cite as' words, translated into the person's language), never as a K<volume>:<page> alone: the number after the colon is the scan's opening, not always the printed page. Add the paragraph number in [brackets] where the page prints one, and a few quoted words. Give no line number: the typed text does not keep the printed lines. It is a transcription with typing slips: where it matters, check the print. Differences from the CST are the Cambodian edition's readings, never errors. Credit the Institute's edition and Se Mong Ly."})
    if meth == "ping": return reply(i, {})
    if meth == "tools/list":
        return reply(i, {"tools": [tool_entry(n, d, s) for n, (_, d, s) in TOOLS.items() if ready(n)]})
    if meth == "resources/list":
        return reply(i, {"resources": [{"uri": APP_URI, "name": "screen", "title": "The Khmer Tipiṭaka: a page, or where the words stand", "mimeType": APP_MIME}]})
    if meth == "resources/templates/list": return reply(i, {"resourceTemplates": []})
    if meth == "resources/read":
        if not re.fullmatch(r"ui://khmer-tipitaka/(screen|page)-\w+\.html", str(p.get("uri"))):   # (an older address gets today's screen)
            return reply(i, error={"code": -32002, "message": "no such resource"})
        return reply(i, {"contents": [{"uri": p["uri"], "mimeType": APP_MIME, "text": screen(), "_meta": {"ui": {"prefersBorder": True, "permissions": {"clipboardWrite": {}}, "csp": {"connectDomains": [], "resourceDomains": []}}, "openai/widgetDomain": "https://mcp.siliconwat.com"}}]})
    if meth == "tools/call":
        name, args = p.get("name"), p.get("arguments") or {}
        if name not in TOOLS: return reply(i, error={"code": -32602, "message": f"unknown tool {name}"})
        try: text, err = TOOLS[name][0](args), False
        except Exception as e: text, err = f"{type(e).__name__}: {e}", True
        return reply(i, {"content": [{"type": "text", "text": text}], "isError": err})
    return reply(i, error={"code": -32601, "message": f"method not found: {meth}"})

def main():
    for raw in sys.stdin:
        raw = raw.strip()
        if raw:
            try:
                m = handle(json.loads(raw))
                if m: sys.stdout.write(json.dumps(m, ensure_ascii=False) + "\n"); sys.stdout.flush()
            except Exception as e: sys.stderr.write(f"khmer-tipitaka-mcp: {e}\n")


if __name__ == "__main__":
    main()
