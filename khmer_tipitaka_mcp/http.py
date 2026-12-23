#!/usr/bin/env python3
"""The hosted form: the same tools over MCP's Streamable HTTP, stateless and read-only. POST one JSON-RPC message to /mcp,
get one JSON answer. No accounts, no sessions, no cookies; a request's words are never logged.

Guards: a 64 KB body, a 2,000-character string, and 600 calls a minute per address, counted in
memory and never written down (high, because an assistant's cloud calls for many people from a few addresses)."""
import json, os, pickle, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from . import pages, server as S

MAX_BODY, MAX_TEXT, PER_MIN = 64 * 1024, 2000, int(os.environ.get("PER_MINUTE", "600"))
_hits, _lock = {}, threading.Lock()

def allowed(ip):
    now = int(time.time() // 60)
    with _lock:
        if _hits.get("minute") != now: _hits.clear(); _hits["minute"] = now
        _hits[ip] = _hits.get(ip, 0) + 1
        return _hits[ip] <= PER_MIN

ROBOTS = f"User-agent: *\nAllow: /\n\nSitemap: {pages.HOST}/sitemap.xml\n"
CHALLENGE = os.environ.get("OPENAI_APPS_CHALLENGE", "").strip()   # OpenAI's domain check: its token, served as plain text; none, no page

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
        for k, v in {"Access-Control-Allow-Origin": "*", "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store", **{k.replace("_", "-"): v for k, v in h.items()}}.items():
            self.send_header(k, v)
        if body: self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body))); self.end_headers()
        if self.command != "HEAD": self.wfile.write(body)
    def path_only(self): return self.path.split("?")[0].rstrip("/") or "/"
    def do_GET(self):
        p = self.path_only(); gz = "gzip" in self.headers.get("Accept-Encoding", "")
        if p == "/mcp":                                  # a person's browser gets the page; a client asking for a stream, 405
            if "text/html" in self.headers.get("Accept", ""): p = "/"
            else: return self.out(405, {"error": "POST one JSON-RPC message"}, Allow="POST, OPTIONS")
        if p == "/read":
            return self.out(200, S.screen().encode(), "text/html; charset=utf-8", X_Frame_Options="DENY",
                            Content_Security_Policy="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; font-src data:; img-src 'self' https://siliconwat.com; connect-src 'self'; base-uri 'none'; form-action 'none'")
        if p == "/.well-known/openai-apps-challenge" and CHALLENGE: return self.out(200, CHALLENGE.encode(), "text/plain; charset=utf-8")
        got = pages.answer(p, gz)
        if got: return self.out(200, got[0], got[1], **got[2])
        if p == "/sitemap.xml": return self.out(200, pages.SITEMAP.encode(), "application/xml; charset=utf-8")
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
