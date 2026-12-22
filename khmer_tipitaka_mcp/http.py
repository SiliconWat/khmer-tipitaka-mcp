#!/usr/bin/env python3
"""The hosted form: the same tools over MCP's Streamable HTTP, stateless and read-only. POST one JSON-RPC message to /mcp,
get one JSON answer. No accounts, no sessions, no cookies; a request's words are never logged.

Guards: a 64 KB body, a 2,000-character string, and 600 calls a minute per address, counted in
memory and never written down (high, because an assistant's cloud calls for many people from a few addresses)."""
import html, json, os, pickle, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from . import server as S

MAX_BODY, MAX_TEXT, PER_MIN = 64 * 1024, 2000, int(os.environ.get("PER_MINUTE", "600"))
_hits, _lock = {}, threading.Lock()

def allowed(ip):
    now = int(time.time() // 60)
    with _lock:
        if _hits.get("minute") != now: _hits.clear(); _hits["minute"] = now
        _hits[ip] = _hits.get(ip, 0) + 1
        return _hits[ip] <= PER_MIN

PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>The Khmer Tipiṭaka for AI assistants</title><style>:root{color-scheme:light dark}body{background:#fcfbfe;color:#16141c}a{color:#c2410c}@media(prefers-color-scheme:dark){:root{--bl-l:none;--bl-d:inline}body{background:#0b0a0f;color:#f1eff6}a{color:#fdba74}}body{font:17px/1.6 system-ui,sans-serif;max-width:38em;margin:3em auto;padding:0 1.2em}code{overflow-wrap:anywhere}</style>
<h1><svg class="body-logo" viewBox="3 6 94 82" style="display:inline-block;vertical-align:-.2em;margin-right:.4em;width:1.38em;height:1.2em" aria-hidden="true"><g style="display:var(--bl-l,inline)"><g fill="#e8590c"><path fill-opacity="0.45" d="M8.5 77V62.3C8.5 51.8 14.96 46.9 17 42C19.04 46.9 25.5 51.8 25.5 62.3V77Z"/><path fill-opacity="0.45" d="M74.5 77V62.3C74.5 51.8 80.96 46.9 83 42C85.04 46.9 91.5 51.8 91.5 62.3V77Z"/><path fill-opacity="0.62" d="M24 77V56.84C24 42.44 31.22 35.72 33.5 29C35.78 35.72 43 42.44 43 56.84V77Z"/><path fill-opacity="0.62" d="M57 77V56.84C57 42.44 64.22 35.72 66.5 29C68.78 35.72 76 42.44 76 56.84V77Z"/><path fill-opacity="0.94" d="M38 77V48.02C38 27.32 47.12 17.66 50 8C52.88 17.66 62 27.32 62 48.02V77Z"/><rect x="5" y="80" width="90" height="6.5" rx="1.6"/></g></g><g style="display:var(--bl-d,none)"><g fill="#ff9a4d"><path fill-opacity="0.5" d="M8.5 77V62.3C8.5 51.8 14.96 46.9 17 42C19.04 46.9 25.5 51.8 25.5 62.3V77Z"/><path fill-opacity="0.5" d="M74.5 77V62.3C74.5 51.8 80.96 46.9 83 42C85.04 46.9 91.5 51.8 91.5 62.3V77Z"/><path fill-opacity="0.68" d="M24 77V56.84C24 42.44 31.22 35.72 33.5 29C35.78 35.72 43 42.44 43 56.84V77Z"/><path fill-opacity="0.68" d="M57 77V56.84C57 42.44 64.22 35.72 66.5 29C68.78 35.72 76 42.44 76 56.84V77Z"/><path fill-opacity="0.96" d="M38 77V48.02C38 27.32 47.12 17.66 50 8C52.88 17.66 62 27.32 62 48.02V77Z"/><rect x="5" y="80" width="90" height="6.5" rx="1.6"/></g></g></svg>The Khmer Tipiṭaka, for AI assistants</h1>
<p>Give your AI assistant this address as a custom connector, and it can search, read and cite the Khmer Tipiṭaka page by page,
in Pāli and Khmer:</p><p><code>https://mcp.siliconwat.com/mcp</code></p>
<p>No assistant? <a href="/read">Read it here</a>, page by page.</p>
<p>It is free, with no account. To run it on your own computer: <a href="https://pypi.org/project/khmer-tipitaka-mcp/">khmer-tipitaka-mcp</a>.</p>
<p>The text is the Buddhist Institute's edition (Phnom Penh, 1927–69), typed by Se Mong Ly and
<a href="https://huggingface.co/datasets/siliconwat/khmer-tipitaka-transcription">free for anyone to use</a>. It has typing
slips, and not every page is typed yet: check the print where it matters.</p>
<p><strong>Privacy.</strong> We do not record what you look up, or your address. Requests run on Google Cloud. Your AI assistant
has its own privacy policy.</p><p>Silicon Wat ℠ · <a href="/support">Support</a> · <a href="/terms">Terms</a> · <a href="/privacy">Privacy</a> · <a href="mailto:support@siliconwat.dev">support@siliconwat.dev</a></p></html>"""

HOST = "https://mcp.siliconwat.com"
SITEMAP = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(f"<url><loc>{HOST}{p}</loc></url>" for p in ("/", "/read", "/support", "/terms", "/privacy")) + "</urlset>\n"
ROBOTS = f"User-agent: *\nAllow: /\n\nSitemap: {HOST}/sitemap.xml\n"

LEGAL_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "legal")
def legal(doc):
    """terms or privacy, from legal/<doc>.md alone (# title, ## heading, paragraphs); the notice and the links stand outside the text."""
    with open(os.path.join(LEGAL_DIR, doc + ".md"), encoding="utf-8") as f: blocks = [b.strip() for b in f.read().split("\n\n") if b.strip()]
    title = blocks[0][2:]; body = "".join(f"<h2>{html.escape(b[3:])}</h2>" if b.startswith("## ") else f"<p>{html.escape(b)}</p>" for b in blocks[1:])
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)} · mcp.siliconwat.com</title><style>:root{{color-scheme:light dark}}body{{background:#fcfbfe;color:#16141c}}a{{color:#c2410c}}@media(prefers-color-scheme:dark){{body{{background:#0b0a0f;color:#f1eff6}}a{{color:#fdba74}}}}body{{font:17px/1.6 system-ui,sans-serif;max-width:38em;margin:2em auto;padding:0 1.2em}}h2{{font-size:1.1em;margin:1.6em 0 .3em}}.n{{border-left:3px solid #c2410c;padding:.2em .9em}}a{{overflow-wrap:anywhere}}</style>
<main><h1>{html.escape(title)}</h1><p class="n">A draft, not yet reviewed by a lawyer. It may change before the final version.</p>{body}</main>
<p>Drafted with Miss Aquarius℠, an AI. <a href="https://legal.333.eco/mcp.siliconwat.com/{doc}/">Every version of this document, timestamped</a>.</p>
<p><a href="/">The Khmer Tipiṭaka, for AI assistants</a> · <a href="/read">Read</a> · <a href="/{'privacy' if doc == 'terms' else 'terms'}">{'Privacy policy' if doc == 'terms' else 'Terms of use'}</a></p></html>"""
LEGAL = {"/" + d: legal(d).encode() for d in ("terms", "privacy") if os.path.isdir(LEGAL_DIR)}   # ours, for mcp.siliconwat.com: not in the PyPI package

CHALLENGE = os.environ.get("OPENAI_APPS_CHALLENGE", "").strip()   # OpenAI's domain check: its token, served as plain text; none, no page
SUPPORT = b"" if not LEGAL else f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Support · The Khmer Tipiṭaka</title><style>:root{{color-scheme:light dark}}body{{background:#fcfbfe;color:#16141c;font:17px/1.6 system-ui,sans-serif;max-width:38em;margin:2em auto;padding:0 1.2em}}a{{color:#c2410c;overflow-wrap:anywhere}}h2{{font-size:1.1em;margin:1.6em 0 .3em}}@media(prefers-color-scheme:dark){{body{{background:#0b0a0f;color:#f1eff6}}a{{color:#fdba74}}}}</style>
<main><h1>Support</h1><p>Questions, problems, or a slip in the typed text: write to <a href="mailto:support@siliconwat.dev">support@siliconwat.dev</a>. A person reads it.</p>
<h2>What to ask your assistant</h2><p>“Show me where the Khmer Tipiṭaka says ប្រកបដោយមេត្តា.”<br>“Show me volume 41, page 218 of the Khmer Tipiṭaka.”<br>“Find the Brahmajāla Sutta in the Khmer Tipiṭaka.”</p>
<h2>It says my words are on no typed page</h2><p>Not every page of the edition is typed yet, and the search looks for the exact words. Try fewer words, or another spelling. You can search in Khmer, or for Pāli in Roman letters (“namo tassa”).</p>
<h2>I found a mistake</h2><p>The text is typed by one person from the printed edition, and it has slips. Send the volume, the page and the line, and we will check the print. Some words that look wrong are the Cambodian edition’s own reading.</p>
<h2>Which numbers are these?</h2><p>“Page” is the number printed on the page. A citation such as K41:218 names the volume and the page’s place in it, which can differ from the printed number.</p>
<h2>Is it free?</h2><p>Yes, with no account. The text belongs to everyone.</p></main>
<p><a href="/">The Khmer Tipiṭaka, for AI assistants</a> · <a href="/read">Read</a> · <a href="/terms">Terms</a> · <a href="/privacy">Privacy</a></p></html>""".encode()

def too_long(x):
    if isinstance(x, str): return len(x) > MAX_TEXT
    if isinstance(x, dict): return any(too_long(v) for v in x.values())
    return isinstance(x, list) and any(too_long(v) for v in x)

class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"; timeout = 30
    def log_message(self, *a): pass                      # never an address or a word
    def out(self, code, body=b"", kind="application/json; charset=utf-8", **h):
        if isinstance(body, (dict, list)): body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        for k, v in {"Access-Control-Allow-Origin": "*", "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store", **h}.items():
            self.send_header(k.replace("_", "-"), v)
        if body: self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body))); self.end_headers()
        if self.command != "HEAD": self.wfile.write(body)
    def path_only(self): return self.path.split("?")[0].rstrip("/") or "/"
    def do_GET(self):
        p = self.path_only()
        if p == "/": return self.out(200, PAGE.encode(), "text/html; charset=utf-8")
        if p == "/mcp":                                  # a person's browser gets the page; a client asking for a stream, 405
            if "text/html" in self.headers.get("Accept", ""): return self.out(200, PAGE.encode(), "text/html; charset=utf-8")
            return self.out(405, {"error": "POST one JSON-RPC message"}, Allow="POST, OPTIONS")
        if p == "/read":
            return self.out(200, S.screen().encode(), "text/html; charset=utf-8", X_Frame_Options="DENY",
                            Content_Security_Policy="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; font-src data:; img-src 'self' https://siliconwat.com; connect-src 'self'; base-uri 'none'; form-action 'none'")
        if p == "/.well-known/openai-apps-challenge" and CHALLENGE: return self.out(200, CHALLENGE.encode(), "text/plain; charset=utf-8")
        if p == "/support" and SUPPORT: return self.out(200, SUPPORT, "text/html; charset=utf-8")
        if p in LEGAL: return self.out(200, LEGAL[p], "text/html; charset=utf-8")
        if p == "/sitemap.xml": return self.out(200, SITEMAP.encode(), "application/xml; charset=utf-8")
        if p == "/robots.txt": return self.out(200, ROBOTS.encode(), "text/plain; charset=utf-8")
        if p == "/healthz-data": return self.out(200, {"version": S.VERSION, "commit": S.PIN["commit"], "ok": S.t_control({}).startswith("OK")})
        self.out(404, {"error": "not found"})
    do_HEAD = do_GET
    def do_DELETE(self): self.out(405, {"error": "no sessions here"}, Allow="POST, OPTIONS")
    def do_OPTIONS(self):
        self.out(204, Access_Control_Allow_Methods="POST, OPTIONS", Access_Control_Max_Age="86400",
                 Access_Control_Allow_Headers="Content-Type, Accept, Authorization, MCP-Protocol-Version, Mcp-Session-Id, Mcp-Method, Mcp-Name")
    def refuse(self, code, n, msg, **h):
        self.close_connection = True                     # the body may be unread: never reuse the connection
        self.out(code, {"jsonrpc": "2.0", "id": None, "error": {"code": n, "message": msg}}, Connection="close", **h)
    def do_POST(self):
        if self.path_only() != "/mcp": return self.refuse(404, -32601, "POST to /mcp")
        # Google's front end appends the caller's address last; anything before it is the caller's own claim
        ip = self.headers.get("X-Forwarded-For", self.client_address[0]).split(",")[-1].strip()
        if not allowed(ip): return self.refuse(429, -32000, "Too many requests: wait a minute", Retry_After="60")
        try: n = int(self.headers.get("Content-Length", ""))
        except ValueError: return self.refuse(411, -32600, "Content-Length needed")
        if not 0 < n <= MAX_BODY: return self.refuse(413, -32600, "The message is empty or over 64 KB")
        try: msg = json.loads(self.rfile.read(n))
        except (ValueError, RecursionError): return self.out(400, S.reply(None, error={"code": -32700, "message": "not JSON"}))
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0": return self.out(400, S.reply(None, error={"code": -32600, "message": "one JSON-RPC 2.0 message"}))
        if too_long(msg.get("params")): return self.out(400, S.reply(msg.get("id"), error={"code": -32602, "message": "a value is over 2,000 characters"}))
        try: ans = S.handle(msg)
        except Exception: ans = S.reply(msg.get("id"), error={"code": -32603, "message": "internal error"})
        self.out(200, ans) if ans else self.out(202)

INDEX = os.environ.get("KHMER_TIPITAKA_INDEX", "")       # made by `--index` when the image is built, by this same code

def warm():
    """Every index, before the first request: built by a request, eight at once each built their own and timed out."""
    S.load(); S.headings(); S.t_control({})
    for r in S._pages.values():
        S.cached(S.loose, r); S.cached(S.exact_text, r)
        if r["leaf"] == "pali": S._rom(r)

NAMES = ("DATA", "_pages", "_order", "_cache", "_romc", "_heads", "_control")
def prepare():
    if INDEX and os.path.exists(INDEX):
        with open(INDEX, "rb") as f: commit, version, state = pickle.load(f)
        if (commit, version) == (S.PIN["commit"], S.VERSION):
            for n, v in state.items(): setattr(S, n, v)
            return
    warm()

class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128                             # the default waiting line is 5: more callers at once were dropped
    def handle_error(self, request, client_address):     # the default prints the caller's address: only the error's kind
        e = sys.exc_info()[0]
        if not issubclass(e, (ConnectionError, TimeoutError)): print("request failed:", e.__name__, file=sys.stderr)

def main():
    if "--index" in sys.argv:
        warm()
        with open(INDEX, "wb") as f: pickle.dump((S.PIN["commit"], S.VERSION, {n: getattr(S, n) for n in NAMES}), f, protocol=5)
        return
    prepare()
    Server(("", int(os.environ.get("PORT", "8080"))), H).serve_forever()

if __name__ == "__main__": main()
