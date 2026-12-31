"""The pages a person sees at mcp.siliconwat.com. site/ holds the words, the style and the drawing; legal/ the terms and the privacy
policy; this file the frame round them. The pages load nothing from outside and count nothing. Neither folder is in the PyPI package:
without them only a one-line page is served."""
import gzip, hashlib, html, os, re

HOST = "https://mcp.siliconwat.com"
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SITE_DIR, LEGAL_DIR = os.path.join(ROOT, "site"), os.path.join(ROOT, "legal")
HERE_TOO = os.path.isdir(SITE_DIR) and os.path.isdir(LEGAL_DIR)
def read(folder, name):
    with open(os.path.join(folder, name), "rb") as f: return f.read()
def text(folder, name): return read(folder, name).decode("utf-8")

# The example on the front page: whole sentences of K15:274, letter for letter (test_http.py looks for them on the pinned page)
LEAVES = {"pali": ("សោ ", "មេត្តាសហគតេន ចេតសា", " ឯកំ ទិសំ ផរិត្វា វិហរតិ តថា ទុតិយំ តថា តតិយំ តថា ចតុត្ថំ ឥតិ ឧទ្ធមធោ តិរិយំ សព្វធិ សព្វត្តតាយ សព្វាវន្តំ លោកំ មេត្តាសហគតេន ចេតសា វិបុលេន មហគ្គតេន អប្បមាណេន អវេរេន អព្យាបជ្ឈេន ផរិត្វា វិហរតិ។"),
          "khmer": ("ភិក្ខុនោះមានចិត្ត", "ប្រកបដោយមេត្តា", " រមែងផ្សាយ\u200bទៅកាន់ទិសទី ១ ទិសទី ២ ទិសទី ៣ ទិសទី ៤ ទាំងទិសខាងលើ ទិសខាង\u200bក្រោមនិងទិសទទឹងបានដូចគ្នា មានចិត្តប្រកប\u200bដោយមេត្តាដ៏ទូលាយ ធំ រក\u200bប្រមាណមិនបាន មិនមានពៀរ មិនមានព្យាបាទ ផ្សាយទៅកាន់\u200bលោកទាំងពួងគ្រប់ទិសគ្រប់តំបន់ ។")}

WHO = '<a href="https://thonly.org">Thon Ly</a> {} · <a href="https://missaquarius.com">Miss Aquarius</a><span class="sm">℠</span> Titleholder {}'
WORDS = {"en": dict(name="The Khmer Tipiṭaka", home="/", support="/support", read="Read", sup="Support", terms="Terms", privacy="Privacy", share="Share", copied="Link copied",
                    system="System", light="Light", dark="Dark", lang="Language", look="Light or dark", skip="Skip to the page", who=WHO.format("is the Founder", "is the Reciter")),
         "km": dict(name="ព្រះត្រៃបិដកខ្មែរ", home="/km", support="/km/support", read="អាន", sup="ជំនួយ", terms="លក្ខខណ្ឌ", privacy="ឯកជនភាព", share="ចែករំលែក", copied="បានចម្លងតំណ",
                    system="ប្រព័ន្ធ", light="ភ្លឺ", dark="ងងឹត", lang="ភាសា", look="ភ្លឺ ឬងងឹត", skip="រំលងទៅទំព័រ", who=WHO.format("ជាស្ថាបនិក", "ជាអ្នកសូត្រ"))}
DRAFT = '<p class="kmd">ភាសាខ្មែរ៖ សេចក្តីព្រាងរបស់យើង មិនទាន់បានពិនិត្យ · <span lang="en">Khmer: our draft, not yet reviewed</span></p>'
SHARE = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 15V3m0 0L7 8m5-5 5 5M5 12v7a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-7"/></svg>'
KINDS = {"site.css": "text/css; charset=utf-8", "site.js": "text/javascript; charset=utf-8", "logo-motion.js": "text/javascript; charset=utf-8", "icon.svg": "image/svg+xml", "favicon.ico": "image/x-icon", "og.png": "image/png", "fonts/latin.woff2": "font/woff2", "fonts/khmer-title.woff2": "font/woff2"}

ASSETS = {"/" + n: (read(SITE_DIR, n), k) for n, k in KINDS.items()} if HERE_TOO else {}
if ASSETS: ASSETS["/fonts/khmer.woff2"] = (read(HERE, os.path.join("screens", "khmer.woff2")), "font/woff2")
TAG = hashlib.sha256(b"".join(b for b, _ in ASSETS.values())).hexdigest()[:10]   # a new style is a new address: no browser keeps the old one

def shell(lang, title, body, en, km=None, desc=""):
    """One page. en, km = its address in each language; km None = the page is only in English (the legal text)."""
    w, e, path = WORDS[lang], html.escape, km if lang == "km" else en
    langs = alt = ""
    if km:
        cur = {l: ' aria-current="page"' if l == lang else "" for l in ("en", "km")}
        langs = f'<nav class="seg" aria-label="{w["lang"]}"><a href="{en}" data-lang="en" lang="en"{cur["en"]}>EN</a><a href="{km}" data-lang="km" lang="km"{cur["km"]}>ខ្មែរ</a></nav>'
        alt = "".join(f'<link rel="alternate" hreflang="{l}" href="{HOST}{p}">' for l, p in (("en", en), ("km", km), ("x-default", en)))
    look = "".join(f'<button type="button" data-theme-choice="{c}" aria-pressed="{"true" if c == "system" else "false"}">{w[c]}</button>' for c in ("system", "light", "dark"))
    return f"""<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{HOST}{path}">{alt}
<meta property="og:type" content="website"><meta property="og:site_name" content="Silicon Wat ℠"><meta property="og:url" content="{HOST}{path}"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:image" content="{HOST}/og.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:alt" content="An open book at dusk, with five towers of lit glass standing up out of its pages."><meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#fcfbfe" media="(prefers-color-scheme: light)"><meta name="theme-color" content="#0a0a0f" media="(prefers-color-scheme: dark)">
<link rel="icon" type="image/svg+xml" href="/icon.svg"><link rel="apple-touch-icon" href="https://siliconwat.com/assets/apple-touch-icon.png?v=2">
<link rel="preload" href="/fonts/latin.woff2" as="font" type="font/woff2" crossorigin><link rel="stylesheet" href="/site.css?{TAG}"><script src="/site.js?{TAG}"></script><script src="/logo-motion.js" defer></script></head>
<body><a class="skip" href="#main">{w["skip"]}</a>
<header><a class="home" href="{w["home"]}">{LOGO}<span>{w["name"]}</span></a><div class="tools">{langs}<button type="button" class="share" aria-label="{w["share"]}" data-done="{w["copied"]}">{SHARE}</button></div></header>
<main id="main">{body}</main>
<footer>{DRAFT if lang == "km" else ""}<nav class="links"><a href="/read">{w["read"]}</a><a href="{w["support"]}">{w["sup"]}</a><a href="/terms">{w["terms"]}</a><a href="/privacy">{w["privacy"]}</a><a href="mailto:support@siliconwat.dev">support@siliconwat.dev</a></nav>
<div class="end"><span>Silicon Wat <span class="sm">℠</span> · {w["who"]}</span><span class="seg" role="group" aria-label="{w["look"]}">{look}</span></div></footer>
<p class="toast" role="status" hidden></p></body></html>""".encode()

def leaves(pali, khmer):
    row = lambda head, lang, t: f'<section class="leaf"><h3>{head}</h3><p lang="{lang}">{t[0]}<mark>{t[1]}</mark>{t[2]}</p></section>'
    return row(pali, "pi-Khmr", LEAVES["pali"]) + row(khmer, "km", LEAVES["khmer"])

def home(lang):
    b = text(SITE_DIR, f"home.{lang}.html").replace("<!--book-->", '<div class="pic" aria-hidden="true">' + text(SITE_DIR, "book.svg").strip() + "</div>")
    return re.sub("<!--leaves:(.*?):(.*?)-->", lambda m: leaves(m[1], m[2]), b)

def doc(body): return f'<div class="doc">{body}</div>'

def legal(name):
    """terms or privacy, from legal/<name>.md alone (# title, ## heading, paragraphs); the notice and the links stand outside the text."""
    blocks = [b.strip() for b in text(LEGAL_DIR, name + ".md").split("\n\n") if b.strip()]; title = html.escape(blocks[0][2:])
    body = "".join(f"<h2>{html.escape(b[3:])}</h2>" if b.startswith("## ") else f"<p>{html.escape(b)}</p>" for b in blocks[1:])
    return shell("en", f"{title} · mcp.siliconwat.com", doc(f"""<h1>{title}</h1><p class="n">A draft, not yet reviewed by a lawyer. It may change before the final version.</p>{body}
<p>Drafted with Miss Aquarius℠, an AI. <a href="https://legal.333.eco/mcp.siliconwat.com/{name}/">Every version of this document, timestamped</a>.</p>"""), "/" + name, desc=f"{title}: the Khmer Tipiṭaka for AI assistants, at mcp.siliconwat.com.")

EN, KM = "The Khmer Tipiṭaka, for AI assistants", "ព្រះត្រៃបិដកខ្មែរ សម្រាប់ជំនួយការ AI"
EN_D = "Search, read and cite the Khmer Tipiṭaka page by page, in Pāli and Khmer, from your AI assistant. Free, with no account."
KM_D = "ស្វែងរក អាន និងយោងព្រះត្រៃបិដកខ្មែរ ពីមួយទំព័រទៅមួយទំព័រ ទាំងភាសាបាលី និងភាសាខ្មែរ។ ឥតគិតថ្លៃ។"
if HERE_TOO:
    LOGO = text(SITE_DIR, "logo.svg").strip()            # both drawings, light and dark; the style shows one
    PAGES = {"/": shell("en", EN, home("en"), "/", "/km", EN_D), "/km": shell("km", KM, home("km"), "/", "/km", KM_D),
             "/support": shell("en", "Support · The Khmer Tipiṭaka", doc(text(SITE_DIR, "support.en.html")), "/support", "/km/support", "Help with the Khmer Tipiṭaka for AI assistants, and a person to write to."),
             "/km/support": shell("km", "ជំនួយ · ព្រះត្រៃបិដកខ្មែរ", doc(text(SITE_DIR, "support.km.html")), "/support", "/km/support", KM_D),
             "/terms": legal("terms"), "/privacy": legal("privacy")}
else:
    PAGES = {"/": f'<!doctype html><html lang="en"><meta charset="utf-8"><title>{EN}</title><h1>{EN}</h1><p>Assistants connect at /mcp. <a href="/read">Read it here</a>.</p></html>'.encode()}
SITEMAP = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(f"<url><loc>{HOST}{p}</loc></url>" for p in ("/", "/km", "/read", "/support", "/km/support", "/terms", "/privacy")) + "</urlset>\n"
CSP = "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; img-src 'self' https://siliconwat.com; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"

def answer(path, gz):
    """(body, kind, headers) of a page or one of its files, or None."""
    if path in PAGES: body, kind, more = PAGES[path], "text/html; charset=utf-8", {"Content_Security_Policy": CSP}
    elif path in ASSETS: (body, kind), more = ASSETS[path], {"Cache_Control": "public, max-age=86400"}
    else: return None
    if (path, "gz") not in _GZ and kind.startswith(("text", "image/svg")): _GZ[path, "gz"] = gzip.compress(body, 9, mtime=0)
    if (path, "gz") in _GZ:
        more["Vary"] = "Accept-Encoding"
        if gz: return _GZ[path, "gz"], kind, {**more, "Content_Encoding": "gzip"}
    return body, kind, more
_GZ = {}
