#!/usr/bin/env python3
"""Drive server.py over stdio as an MCP client would. Every check has a KNOWN answer, and several must FAIL.
Exit 0 only if all pass. Known answers: six Khmer citations of the Kisāgotamī story (vol 76), checked by hand against the
page, and the pin's page counts."""
import json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from khmer_tipitaka_mcp import server as S  # noqa: E402  (only to find the data the same way the server does)
DATA = os.environ.get("KHMER_TIPITAKA_DATA") or S.data_dir()
ENV = {"KHMER_TIPITAKA_DATA": DATA}
# Known answers: six Khmer citations of the Kisāgotamī story (Apadāna, vol 76), each checked by hand against the page.
CITES = [
 ("e3-01", "K76:131", "បពិត្រព្រះអង្គដ៏ចម្រើន សូមព្រះអង្គ\u200bឲ្យថ្នាំ\u200bប្រោះ\u200bកូនឲ្យរស់។"),
 ("e3-02", "K76:131", "ជនទាំងឡាយ\u200bដែលស្លាប់\u200bហើយ មិនមានក្នុងផ្ទះណា ចូរនាង\u200bយកគ្រាប់ស្ពៃ\u200bអំពីផ្ទះ\u200bនោះមក (ឲ្យតថាគត)។"),
 ("e4-01", "K76:131", "កាលនោះ ខ្ញុំដើរទៅ\u200bកាន់ក្រុងសាវត្ថី រកមិនបានផ្ទះប្រាកដដូច្នោះ ព្រោះហេតុនោះ នឹងរកគ្រាប់ស្ពៃ\u200bអំពីផ្ទះណាបាន លំដាប់\u200bនោះ ខ្ញុំក៏បាននូវស្មារតីឡើង។"),
 ("e4-02", "K76:132", "ខ្ញុំចោលនូវសាកសព ហើយចូលទៅគាល់ព្រះពុទ្ធ ជាលោកនាយក"),
 ("e4-03", "K76:132", "បុគ្គលណា កាល\u200b\u200bមិន\u200bបានឃើញនូវការកើត និងការ\u200bសូន្យទៅ (នៃបញ្ចក្ខន្ធ) ទេ ហើយរស់នៅមួយរយឆ្នាំក៏ដោយ ជីវិត\u200bរបស់\u200bបុគ្គល អ្នកឃើញនូវការកើតឡើង និងការសូន្យទៅ (នៃបញ្ចក្ខន្ធ) សូម្បី\u200bរស់\u200bនៅ\u200bតែមួយថ្ងៃ ក៏ប្រសើរជាង។"),
 ("e4-04", "K76:132", "អនិច្ចតាធម៌នេះ នឹងថាជាធម៌សម្រាប់ស្រុកមួយក៏ទេ ជាធម៌\u200bសម្រាប់\u200bនិគមមួយក៏ទេ \u200bជាធម៌\u200bសម្រាប់ត្រកូលមួយក៏ទេ ធម៌នុ៎ះឯង សម្រាប់\u200bលោក ព្រមទាំងទេវលោកទាំងអស់។"),
]

class Client:
    def __init__(self, env=None):
        self.p = subprocess.Popen([sys.executable, os.path.join(HERE, "server.py")], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, text=True, env={**os.environ, **(env or {})})
        self.n = 0
    def rpc(self, method, params=None):
        self.n += 1
        self.p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params or {}}) + "\n")
        self.p.stdin.flush()
        return json.loads(self.p.stdout.readline())
    def call(self, name, **args):
        r = self.rpc("tools/call", {"name": name, "arguments": args})["result"]
        assert "structuredContent" not in r, "structuredContent present — Claude clients would drop the text"
        return r["content"][0]["text"]
    def close(self): self.p.stdin.close(); self.p.wait(timeout=10)

fails = 0
def check(label, cond, got=""):
    global fails
    print(("PASS  " if cond else "FAIL  ") + label + ("" if cond else f"\n      got: {got[:300]!r}"))
    fails += 0 if cond else 1

c = Client(ENV)
init = c.rpc("initialize")["result"]
check("initialize names the server", init["serverInfo"]["name"] == "khmer-tipitaka", str(init))
names = {t["name"] for t in c.rpc("tools/list")["result"]["tools"]}
check("eleven tools; audio and errata wait for something to give", names == {"control", "search", "page", "verify", "volumes", "paragraph", "titles", "freshness", "show_page", "show_results", "screen"}, str(names))

r = c.call("control")
check("control: OK, all 110 files match the pin", r.startswith("OK") and "110/110" in r, r)
PIN = json.load(open(os.path.join(HERE, "khmer_tipitaka_mcp", "PINNED.json"), encoding="utf-8"))
want = f"khmer {PIN['pages']['khmer']} · pali {PIN['pages']['pali']} (pinned: khmer {PIN['pages']['khmer']}"
check(f"control: page counts on disk = the pin ({want[:30]}…)", want in r, r)
check("control: credits the Institute and the typist", "Buddhist Institute" in r and "Se Mong Ly" in r, r)

# known answers: every Kisāgotamī citation verifies
cites = [(i, {"cite": k, "quote": q}) for i, k, q in CITES]
for i, k in cites:
    r = c.call("verify", cite=k["cite"], quote=k["quote"])
    check(f"verify {i} {k['cite']}: VERIFIED", r.startswith("VERIFIED —"), r)

q = cites[0][1]["quote"]
# controls that must FAIL, each with its expected verdict
r = c.call("verify", cite="K76:129", quote=q)
check("wrong page two openings off → VERIFIED NEARBY, never VERIFIED", r.startswith("VERIFIED NEARBY"), r)
r = c.call("verify", cite="K76:40", quote=q)
check("wrong page far off → MOVED to K76:131", r.startswith("MOVED") and "K76:131 khmer" in r, r)
flipped = q.replace("ថ្នាំ", "ថ្មាំ", 1)        # one consonant changed: ន → ម
check("(the flip changed the quote)", flipped != q)
r = c.call("verify", cite="K76:131", quote=flipped)
check("one consonant changed → NOT FOUND", r.startswith("NOT FOUND"), r)
swapped = q.replace("ថ្នាំ", "ថ្នំា", 1)        # the same word typed in the other sign order: renders alike, must verify
r = c.call("verify", cite="K76:131", quote=swapped)
check("the other sign order (ំា for ាំ) → still VERIFIED", r.startswith("VERIFIED —"), r)
r = c.call("verify", cite="K76:131", quote=q, leaf="pali")
check("Pāli leaf of a volume with none typed → NO SUCH VOLUME/LEAF", r.startswith("NO SUCH VOLUME/LEAF"), r)
r = c.call("verify", cite="76:131", quote=q)
check("a malformed citation is refused", r.startswith("Not a citation"), r)

# a quote across a page break: the last words of K76:131 + the first of K76:132
p131 = c.call("page", volume=76, page=131, leaf="khmer").split("\n")
p132 = c.call("page", volume=76, page=132, leaf="khmer").split("\n")
tail = [l for l in p131[1:] if l.strip() and not l.startswith("Text:")][-1].split()[-2:]
head = [l for l in p132[2:] if l.strip()][1].split()[:2]
span = " ".join(tail + head)
r = c.call("verify", cite="K76:131", quote=span)
check(f"a quote across the page break → VERIFIED, SPANS ({span[:40]}…)", r.startswith("VERIFIED, SPANS"), r)

r = c.call("search", term="គ្រាប់ស្ពៃ", volumes="76")
check("search: the mustard seed is on K76:131", "K76:131 khmer" in r, r)
r = c.call("search", term="គ្រាប់ស្ពៃ", volumes="1-4", leaf="khmer", max=3)
check("search: volumes 1-4 hold none of K76", "K76" not in r, r)
for term in ("គ្រាប់ស្ពៃ", "namo tassa bhagavato"):
    r = c.call("search", term=term, max=2)
    check(f"search {term!r}: each hit carries its citation, no line number, and the next step",
          r.count("cite as: Buddhist Institute Tipiṭaka, volume ") == 2 and " line " not in r and "show_results" in r, r)
    r = c.call("show_results", term=term, max=2)
    check(f"show_results {term!r}: no instruction to call itself", "Call show_results" not in r, r)
import re
for kw in ({"term": "ខ្ញុំចោលនូវសាកសពហើយចូលទៅគាល់ព្រះពុទ្ធ", "loose": True}, {"term": "ប្រកបដោយមេត្តា", "volumes": "sutta", "leaf": "khmer"}):
    r = c.call("search", **kw); m = re.search(r"Call show_results\((.*?)\) once", r)
    args = {k: json.loads(v) for k, v in re.findall(r'(\w+)=("[^"]*"|true)', m[1])} if m else {}
    check(f"the suggested screen call keeps the search's filters ({', '.join(kw)})", args == kw, r[-400:])
    check("…and finds the same places and pages", c.call("show_results", **args).split(";")[0] == r.split(";")[0], r)
for name, kw in (("verify", {"cite": CITES[0][1], "quote": CITES[0][2]}), ("titles", {"query": "brahmajala"}), ("paragraph", {"volume": 40, "n": 237})):
    check(f"{name}: carries the citation in words", "Buddhist Institute Tipiṭaka, volume " in c.call(name, **kw))
check("search control: a zero asks for no screen", "show_results" not in c.call("search", term="namo tassa bhagavatx"))
r = c.call("search", term="ប្រេងគ្រាប់ស្ពៃ", volumes="vinaya")
check("search: a Vinaya hit by basket (K5:413)", "K5:413 khmer" in r, r)
r = c.call("search", term="ខ្ញុំចោលនូវសាកសព ហើយចូលទៅគាល់ព្រះពុទ្ធ")
check("search exact: a phrase with a space", "K76:132 khmer" in r, r)
r = c.call("search", term="ខ្ញុំចោលនូវសាកសពហើយចូលទៅគាល់ព្រះពុទ្ធ")
check("search exact WITHOUT the space → zero, with a control and a loose hint", r.startswith("0 matches") and "Control: OK" in r and "loose=true" in r, r)
r = c.call("search", term="ខ្ញុំចោលនូវសាកសពហើយចូលទៅគាល់ព្រះពុទ្ធ", loose=True)
check("search loose finds it", "K76:132 khmer" in r, r)
r = c.call("search", term="កុណបំ", leaf="pali", volumes="76")
check("search in an untyped scope says nothing was searched (never a zero)", r.startswith("No typed pages"), r)
r = c.call("search", term="នមោ តស្ស ភគវតោ", leaf="pali", volumes="1")
check("search: the Pāli leaf reads (namo tassa, vol 1)", "K1:" in r and " pali " in r, r)

r = c.call("page", volume=76, page=132)
check("page: both leaves by default, the missing one said", "K76:132 khmer" in r and "K76:132 pali ── not in this release" in r, r)
r = c.call("volumes")
check("volumes: 110 rows", sum(1 for l in r.split("\n") if l[:3].strip().isdigit()) == 110, r[:200])

# 1.1.0 — the sign-order fold: ំា and ាំ render alike, so either spelling finds both
a1 = c.call("search", term="ញុំាង", max=1); a2 = c.call("search", term="ញុាំង", max=1)
n1, n2 = a1.split(" ")[0], a2.split(" ")[0]
check(f"fold: ញុំាង and ញុាំង find the same pages ({n1} = {n2}, > 0)", n1 == n2 and n1.isdigit() and int(n1) > 0, a1 + a2)
# 1.1.0 — paragraph [n], both leaves
r = c.call("paragraph", volume=40, n=237)
check("paragraph [237] of vol 40: the Khmer and the Pāli, both naming kāyagatāsati", r.count("កាយគតាសតិ") >= 2 and "[237] khmer" in r and "[237] pali" in r, r)
r = c.call("paragraph", volume=40, n=99999)
check("paragraph control: [99999] → not found on both leaves", r.count("not found") == 2, r)
# 1.1.0 — Pāli in Roman letters
r = c.call("search", term="namo tassa bhagavato", max=3)
check("Roman: 'namo tassa bhagavato' finds K1:1 pali", "K1:1 pali" in r, r)
r2 = c.call("search", term="namo tassa bhagavatō", max=3)
check("Roman: diacritics optional (same count)", r.split(" ")[0] == r2.split(" ")[0], r2)
r = c.call("search", term="namo tassa bhagavatx")
check("Roman control: one letter wrong → 0 with a control", r.startswith("0 matches") and "Control: OK" in r, r)
# 1.1.0 — titles
r = c.call("titles", query="កិសាគោតមី")
check("titles: Kisāgotamī's apadāna at K76:127", "K76:127 khmer" in r, r)
r = c.call("titles", query="brahmajala")
check("titles in Roman: the Brahmajāla at K14:1 pali", "K14:1 pali" in r, r)
r = c.call("titles", query="qqqqzz")
check("titles control: nonsense → no match", r.startswith("No title matches"), r)
# 1.1.0 — audio before any is published
r = c.call("audio", cite="K40:100")
check("audio: none yet, said plainly", r.startswith("No audio yet"), r)
c.close()

# 1.1.0 — the corrected layer and the audio manifest, from temporary files
tmp = tempfile.mkdtemp()
try:
    corr = os.path.join(tmp, "errata.jsonl")
    with open(corr, "w", encoding="utf-8") as f:
        f.write(json.dumps({"volume": 76, "opening": 132, "leaf": "khmer", "printed_page": 132, "printed_line": 5,
                            "typed": "សាកសព", "corrected": "TESTWORD", "source": "test", "context": None}, ensure_ascii=False) + "\n")
        f.write(json.dumps({"volume": 76, "opening": 132, "leaf": "khmer", "printed_page": 132, "printed_line": 6,
                            "typed": "គ្មានពាក្យនេះទេ", "corrected": "X", "source": "test (absent on purpose)", "context": None}, ensure_ascii=False) + "\n")
    man = os.path.join(tmp, "audio.json")
    json.dump({"40": {"100": {"khmer": {"url": "https://example.invalid/v040/k0100.m4a"}}}}, open(man, "w"))
    d = Client({**ENV, "KHMER_TIPITAKA_CORRECTIONS": corr, "KHMER_TIPITAKA_AUDIO": man})
    r = d.call("page", volume=76, page=132, leaf="khmer", layer="corrected")
    check("corrected layer: the row applied, the absent one reported not located", "TESTWORD" in r and "1 applied" in r and "1 not located" in r, r)
    r = d.call("page", volume=76, page=132, leaf="khmer")
    check("corrected layer control: the typed text is untouched without layer=corrected", "TESTWORD" not in r, r)
    r = d.call("errata", volume=76, page=132)
    check("errata lists both rows", r.count("→") == 2, r)
    r = d.call("audio", cite="K40:100")
    check("audio: the manifest's entry", "k0100.m4a" in r, r)
    r = d.call("audio", cite="K40:101")
    check("audio control: a page with no entry says so", "no audio yet" in r, r)
    d.close()
finally:
    shutil.rmtree(tmp)

# 1.4.0 — two letters that print alike (្ត ្ដ) are one to a search, and the screens' data
sys.path.insert(0, HERE)
from khmer_tipitaka_mcp import server as S
S.DATA = DATA; P = S.load(); count = lambda t: S.t_search({"term": t, "max": 1}).split(" ")[0]
raw = [sum(r["text"].replace("\u200b", "").count(w) for r in P.values()) for w in ("សេចក្តី", "សេចក្ដី")]
check("both spellings of one word find every place of both", count("សេចក្តី") == count("សេចក្ដី") and int(count("សេចក្តី")) >= sum(raw) > max(raw) > 0, (count("សេចក្តី"), raw))
check("control: vaṭṭa and vatta stay apart", count("វដ្ដ") != count("វត្ត"))
check("the typed text keeps both spellings", "សេចក្ដី" in P[(58, 68, "khmer")]["text"].replace("\u200b", ""))
bad = [k for k in S._order[::9] if S.mapped(P[k]["text"])[0] != S.exact_text(P[k]["text"]) or S.mapped(P[k]["text"], True)[0] != S.loose(P[k]["text"])]
check("the marks' map reads every ninth page as the search does", not bad, bad[:5])
for term, lo in (("សេចក្តីមិនក្រោធ", False), ("mā anussavena", False), ("ភិក្ខុទាំងឡាយ", True)):
    d = S.d_results({"term": term, "loose": lo}); w = [r["line"][a:b] for r in d["rows"] for a, b in r["marks"]]
    same = (lambda x: S.rfold(S.translit(x))) if d["roman"] else S.loose; q = S.rfold(term) if d["roman"] else S.loose(term)
    check(f"every mark for {term!r} holds its words", len(w) >= len(d["rows"]) > 0 and all(q in same(x) for x in w), w)
d = S.d_results({"term": "ប្រកបដោយមេត្តា"}); order = [(r["volume"], r["page"]) for r in d["rows"]]
check("results by page, in the edition's order, the baskets adding up", order == sorted(order) and sum(d["per"].values()) == d["pages"] and len(d["rows"]) == 10, d)
d = S.d_page({"volume": 41, "page": 218})
check("the typist's line becomes a footnote, never shown as markup", [x["kind"] for x in d["pali"]] == ["run", "text", "note"] and "<hr" not in json.dumps(d).lower(), d["pali"])
check("a number printed twice offers both; a number not there, none", len(S.d_page({"volume": 59, "printed": 64})["choose"]) == 2 and S.d_page({"volume": 59, "printed": 9998})["choose"] == [])
d = S.d_page({"volume": 41, "page": 230, "words": "ឈ្នះបុគ្គលអ្នកក្រោធ"}); check("words that stand elsewhere: where", d["found"] == 0 and d["elsewhere"] == [58, 68], d)

# the package promises Python 3.9: a newer form of f-string once kept 1.3.0 from opening on anything before 3.12
old = next((p for p in ("/usr/bin/python3", "python3.9", "python3.10", "python3.11") if shutil.which(p) and subprocess.run([p, "-c", "import sys;sys.exit(sys.version_info >= (3, 12))"]).returncode == 0), None)
if old:
    files = [os.path.join(HERE, "khmer_tipitaka_mcp", f) for f in ("server.py", "http.py", "pages.py", "khmer_pali.py")]
    run = lambda code: subprocess.run([old, "-c", code], capture_output=True, text=True)
    r = run("import ast;[ast.parse(open(f, encoding='utf-8').read()) for f in %r]" % files); check("it opens on an older Python", r.returncode == 0, r.stderr[-200:])
    check("control: the form that broke 1.3.0 is refused there", run("import ast;ast.parse('f\"{x[\"a\"]}\"')").returncode != 0)
else: print("SKIP  no Python older than 3.12 here: the 3.9 promise is UNTESTED")

# the pin is a property: a copy with one volume edited must report DRIFT
tmp = tempfile.mkdtemp()
try:
    src = PIN
    data = DATA
    for f in src["files"]: os.symlink(os.path.join(data, f), os.path.join(tmp, f))
    os.remove(os.path.join(tmp, "vol-076.jsonl"))
    shutil.copy(os.path.join(data, "vol-076.jsonl"), os.path.join(tmp, "vol-076.jsonl"))
    with open(os.path.join(tmp, "vol-076.jsonl"), "a", encoding="utf-8") as f: f.write("\n")
    d = Client({"KHMER_TIPITAKA_DATA": tmp})
    r = d.call("control")
    check("an edited volume → DRIFT naming vol-076", r.startswith("⚠️ DRIFT") and "vol-076.jsonl" in r, r)
    d.close()
finally:
    shutil.rmtree(tmp)

print(f"\n{'ALL PASS' if not fails else f'{fails} FAILED'}")
sys.exit(1 if fails else 0)
