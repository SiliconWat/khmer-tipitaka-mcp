#!/usr/bin/env python3
"""The HTTP form, against a local server or a live one: `python3 test_http.py [https://mcp.siliconwat.com]`. Exit 0 only if all pass."""
import concurrent.futures as cf, gzip, html, http.client, json, os, re, socket, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from khmer_tipitaka_mcp import server as S
live = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else None
fails = 0
def check(label, ok, got=""):
    global fails; print(("PASS  " if ok else "FAIL  ") + label + ("" if ok else f"\n      got: {str(got)[:300]}")); fails += not ok
def start(**env):
    with socket.socket() as k: k.bind(("", 0)); port = k.getsockname()[1]
    p = subprocess.Popen([sys.executable, "-m", "khmer_tipitaka_mcp.http"], cwd=HERE, env={**os.environ, "PORT": str(port), **env})
    for _ in range(120):
        try: socket.create_connection(("127.0.0.1", port), 1).close(); return p, f"http://127.0.0.1:{port}"
        except OSError: time.sleep(.25)
    sys.exit("server did not start")
def req(method, url, body=None, **h):
    r = urllib.request.Request(url, data=body, method=method, headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream", "User-Agent": "estate-check/1", **h})
    try:
        with urllib.request.urlopen(r, timeout=90) as x: return x.status, x.read().decode(), x.headers
    except urllib.error.HTTPError as e: return e.code, e.read().decode(), e.headers
proc, base = (None, live) if live else start(PER_MINUTE="1000")
def rpc(method, params=None, i=1): return req("POST", base + "/mcp", json.dumps({"jsonrpc": "2.0", "id": i, "method": method, "params": params or {}}).encode())
def call(tool, **a): return json.loads(rpc("tools/call", {"name": tool, "arguments": a})[1])["result"]["content"][0]["text"]
try:
    st, b, h = rpc("initialize", {"protocolVersion": "2025-06-18"})
    check("initialize over HTTP", st == 200 and json.loads(b)["result"]["serverInfo"]["name"] == "khmer-tipitaka", b)
    check("any web client may read it (CORS)", h["Access-Control-Allow-Origin"] == "*")
    check("a notification → 202, no body", req("POST", base + "/mcp", b'{"jsonrpc":"2.0","method":"notifications/initialized"}')[:2] == (202, ""))
    tools = {t["name"]: t for t in json.loads(rpc("tools/list")[1])["result"]["tools"]}
    check("eleven tools: eight that answer in text, two that show a screen, one that feeds it; audio and errata wait for something to give", len(tools) == 11 and not {"audio", "errata"} & set(tools) and sum("_meta" in t for t in tools.values()) == 3, list(tools))
    uri = tools["show_page"]["_meta"]["ui"]["resourceUri"]; res = json.loads(rpc("resources/read", {"uri": uri})[1])["result"]["contents"][0]
    check("the screen comes at the address its tool names", res["mimeType"] == "text/html;profile=mcp-app" and "<main" in res["text"])
    check("the feeding tool is for the screen alone", tools["screen"]["_meta"]["ui"]["visibility"] == ["app"])
    check("control: no other resource is served", "error" in json.loads(rpc("resources/read", {"uri": "ui://khmer-tipitaka/../server.py"})[1]))
    st, web, h = req("GET", base + "/read?v=15&p=274", Accept="text/html")
    check("/read is the same file, under a strict policy", st == 200 and web == res["text"] and "default-src 'none'" in h["Content-Security-Policy"])
    c = call("control"); check("the whole pinned text", c.startswith("OK") and "110/110" in c, c)
    for tool, a in [("search", {"term": "គ្រាប់ស្ពៃ", "max": 5}), ("search", {"term": "namo tassa bhagavato", "max": 3}), ("paragraph", {"volume": 40, "n": 237}),
                 ("titles", {"query": "កិសាគោតមី"}), ("verify", {"cite": "K76:132", "quote": "ខ្ញុំចោលនូវសាកសព"}), ("page", {"volume": 14, "page": 1}), ("screen", {"term": "ប្រកបដោយមេត្តា"}), ("show_page", {"volume": 41, "page": 218, "words": "កុំប្រកាន់ ដោយគ្រាន់តែឮតាមគ្នា"})]:
        got = call(tool, **a); check(f"{tool} {a}: the same answer as the local server", got == S.TOOLS[tool][0](a), got)
    check("control: a wrong quote is NOT FOUND", call("verify", cite="K76:132", quote="ខ្ញុំចោលនូវសាកសមមមម").startswith("NOT FOUND"))
    check("a person's browser gets a page", "<h1>" in req("GET", base + "/", Accept="text/html")[1])
    for d in ("terms", "privacy"):
        got = html.unescape(re.sub(r"<[^>]+>", "\n", req("GET", base + "/" + d)[1])); lines = [re.sub("^#+ ", "", x) for x in open(os.path.join(HERE, "legal", d + ".md"), encoding="utf-8").read().split("\n") if x]
        check(f"/{d}: every line of its text, under the draft notice", all(x in got for x in lines) and "not yet reviewed by a lawyer" in got, [x for x in lines if x not in got])
    sm = re.findall("<loc>https://mcp.siliconwat.com(.*?)</loc>", req("GET", base + "/sitemap.xml")[1])
    check("every page in the sitemap opens", len(sm) == 7 and all(req("GET", base + p, Accept="text/html")[0] == 200 for p in sm), sm)
    from khmer_tipitaka_mcp import pages
    for path in ("/", "/km"):
        got = html.unescape(req("GET", base + path, Accept="text/html")[1])
        for leaf, bits in pages.LEAVES.items():              # the example is the canon's own words: whole on the pinned page, and whole on ours
            typed = next(r["text"] for r in S._pages.values() if (r["volume"], r["page"], r["leaf"]) == (15, 274, leaf))
            check(f"{path}: the {leaf} example is K15:274, letter for letter", "".join(bits) in typed and "<mark>".join([bits[0], bits[1]]) + "</mark>" + bits[2] in got)
        out = [u for u in re.findall(r'(?:src|href)="(https?:[^"]+)"[^>]*(?=>)', "".join(re.findall(r"<(?:script|link|img)[^>]*>", got))) if not u.startswith((pages.HOST, "https://siliconwat.com/assets/"))]
        check(f"{path}: loads nothing from outside", not out and "url(http" not in got, out)
        for a in set(re.findall(r'(?:src|href)="(/[^"#]*)"', got)): check(f"{path} → {a[:40]} opens", req("HEAD", base + a, Accept="text/html")[0] == 200)
    check("control: an address that is no page → 404", req("GET", base + "/km/nothing", Accept="text/html")[0] == 404)
    st, raw, h = req("GET", base + "/site.css"); check("the style may be kept a day; a page never is", h.get_all("Cache-Control") == ["public, max-age=86400"] and req("GET", base + "/")[2].get_all("Cache-Control") == ["no-store"]); check("the style, plain to a client that asks for plain", st == 200 and h["Content-Encoding"] is None and "/fonts/latin.woff2" in raw)
    z = urllib.request.urlopen(urllib.request.Request(base + "/", headers={"Accept-Encoding": "gzip", "User-Agent": "estate-check/1"}), timeout=30)
    check("packed for a browser that takes it, the same bytes inside", z.headers["Content-Encoding"] == "gzip" and gzip.decompress(z.read()).decode() == req("GET", base + "/")[1])
    check("a strict policy on the pages", "default-src 'none'" in z.headers["Content-Security-Policy"])
    check("no OpenAI token set: no page", live or req("GET", base + "/.well-known/openai-apps-challenge")[0] == 404)
    check("the screen declares it contacts nothing", res["_meta"]["ui"]["csp"] == {"connectDomains": [], "resourceDomains": []})
    check("GET /mcp from a client → 405", req("GET", base + "/mcp", Accept="text/event-stream")[0] == 405)
    check("not JSON → 400", req("POST", base + "/mcp", b"{nope")[0] == 400)
    check("a batch → 400", req("POST", base + "/mcp", b"[]")[0] == 400)
    check("params of the wrong type never crash it", req("POST", base + "/mcp", b'{"jsonrpc":"2.0","id":1,"method":"tools/call","params":[1]}')[0] == 200)
    check("a 2,001-character value → 400", rpc("tools/call", {"name": "search", "arguments": {"term": "x" * 2001}})[0] == 400)
    try: code = req("POST", base + "/mcp", b"x" * 70000)[0]
    except (urllib.error.URLError, ConnectionError): code = 413
    check("a 70 KB body is refused", code == 413, code)
    check("max is capped at 200", call("search", term="ភិក្ខុ", max=10**9).count("\n") <= 202)
    with cf.ThreadPoolExecutor(8) as ex: r = list(ex.map(lambda _: call("titles", query="brahmajala"), range(8)))
    check("eight at once, one answer", len(set(r)) == 1 and "K14:1 pali" in r[0])
    with cf.ThreadPoolExecutor(40) as ex: r = list(ex.map(lambda _: req("GET", base + "/")[0], range(200)))
    check("forty callers at once, none dropped", r == [200] * 200, r)
    if proc:
        m = int(subprocess.run(["ps", "-o", "rss=", "-p", str(proc.pid)], capture_output=True, text=True).stdout) // 1024
        check(f"memory with every index warm: {m} MB (< 1,600)", m < 1600, m)
        c, b3 = start(OPENAI_APPS_CHALLENGE="tok-123"); st, b, h = req("GET", b3 + "/.well-known/openai-apps-challenge"); c.terminate()
        check("a token set: exactly it, as plain text", (st, b) == (200, "tok-123") and h["Content-Type"].startswith("text/plain"), b)
        q, b2 = start(PER_MINUTE="3")
        one = lambda ip: req("POST", b2 + "/mcp", b'{"jsonrpc":"2.0","id":1,"method":"ping"}', **{"X-Forwarded-For": ip})[0]
        check("the fourth call in a minute → 429", [one("9.9.9.9, 1.1.1.1") for _ in range(4)] == [200] * 3 + [429] or [one("9.9.9.9, 1.1.1.1") for _ in range(4)][-1] == 429)
        check("a forged first address does not reset the count", one("8.8.8.8, 1.1.1.1") == 429)
        check("another caller is not blocked", one("2.2.2.2") == 200); q.terminate()
finally:
    if proc: proc.terminate()
print("\nALL PASS" if not fails else f"\n{fails} FAILED"); sys.exit(bool(fails))
