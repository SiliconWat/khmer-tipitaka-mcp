#!/usr/bin/env python3
"""The Khmer Tipiṭaka's package for OpenAI's plugin directory: openai/khmer-tipitaka.zip (not committed).

    python3 openai/build.py [https://mcp.siliconwat.com]

Checks the directory's limits (developers.openai.com/plugins/deploy/submission, read 2026-12-22), then RUNS each review case's call against
the server and refuses to build if its answer is not what the case promises. A demo video's address is still needed before submission.
"""
import json, os, re, sys, urllib.request, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); BASE = (sys.argv[1] if len(sys.argv) > 1 else "https://mcp.siliconwat.com").rstrip("/")
P = json.load(open(os.path.join(HERE, "plugin.json"), encoding="utf-8")); X = P["extensions"]["com.openai"]; I, R = X["interface"], X["review"]
bad = []
def need(ok, what): bad.append(what) if not ok else None
for k, n in (("displayName", 30), ("shortDescription", 30), ("longDescription", 4000), ("developerName", 80)): need(0 < len(I[k]) <= n, f"{k}: {len(I[k])} characters, at most {n}")
need(len(I["defaultPrompt"]) <= 3 and all(len(x) <= 128 for x in I["defaultPrompt"]), "defaultPrompt: three at most, 128 characters each")
need(len(R["test_cases"]["positive"]) == 5 and len(R["test_cases"]["negative"]) == 3, "five cases that work and three that must not")
for k in ("composerIcon", "composerIconDark", "logo"): need(os.path.exists(os.path.join(HERE, I[k])), f"{k}: no such file")
def get(u, body=None):
    r = urllib.request.Request(u, data=body, headers={"Content-Type": "application/json", "User-Agent": "estate-check/1"})
    with urllib.request.urlopen(r, timeout=60) as x: return x.status, x.read().decode()
for k in ("websiteURL", "supportURL", "privacyPolicyURL", "termsOfServiceURL"):
    try: ok = get(I[k].replace("https://mcp.siliconwat.com", BASE))[0] == 200
    except Exception: ok = False
    need(ok, f"{k} does not open: {I[k]}")
# what each case promises, asked of the server: (tool, arguments, words its answer must hold)
CALLS = [("show_results", {"term": "ប្រកបដោយមេត្តា"}, "247 match(es)"), ("show_page", {"volume": 41, "page": 218}, "K41:218 khmer (printed p. 218"),
         ("verify", {"cite": "K41:218", "quote": "កុំប្រកាន់ ដោយគ្រាន់តែឮតាមគ្នា"}, "VERIFIED"), ("search", {"term": "mā anussavena"}, "12 match(es)"), ("titles", {"query": "brahmajala"}, "K14:1 pali")]
for case, (tool, a, says) in zip(R["test_cases"]["positive"], CALLS):
    need(tool in case["tools_triggered"], f"{case['description']}: the case does not name {tool}")
    got = json.loads(get(BASE + "/mcp", json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": a}}).encode())[1])["result"]["content"][0]["text"]
    need(says in got, f"{case['description']}: the server did not say {says!r}: {got[:120]!r}")
if bad: sys.exit("NOT BUILT:\n  " + "\n  ".join(bad))
out = os.path.join(HERE, "khmer-tipitaka.zip")
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for f in ("plugin.json", "mcp.json", *(os.path.join("assets", x) for x in sorted(os.listdir(os.path.join(HERE, "assets"))) if not x.startswith("."))): z.write(os.path.join(HERE, f), f)
print(f"built {os.path.relpath(out)} ({os.path.getsize(out) // 1024} KB): every limit met, every case true at {BASE}" + ("" if R.get("demo_recording_url") else "\n⏳ still needed before submitting: review.demo_recording_url (the demo video)"))
