// The screen in real headless Chrome: inside a stand-in chat (the MCP Apps messages, a phone's width) and as the web page /read.
//   python3 -m khmer_tipitaka_mcp.http &   node test_screen.mjs http://127.0.0.1:8080 [folder for pictures]
// Needs Chrome, and puppeteer-core (from a global Lighthouse, or PUPPETEER=<its folder>).
import { createRequire } from "node:module"; import { execSync } from "node:child_process"; import path from "node:path"; import http from "node:http";
const base = process.argv[2] || "http://127.0.0.1:8080", shots = process.argv[3];
const lh = process.env.PUPPETEER || path.join(execSync("npm root -g").toString().trim(), "lighthouse");
const puppeteer = createRequire(path.join(lh, "package.json"))("puppeteer-core");
let fails = 0; const check = (l, ok, got = "") => { console.log((ok ? "PASS  " : "FAIL  ") + l + (ok ? "" : "\n      got: " + String(got).slice(0, 300))); fails += !ok; };
const rpc = async (method, params) => (await (await fetch(base + "/mcp", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ jsonrpc: "2.0", id: 1, method, params }) })).json()).result;
const tools = (await rpc("tools/list", {})).tools, uri = tools.find((t) => t.name === "show_page")._meta.ui.resourceUri;
const screen = (await rpc("resources/read", { uri })).contents[0].text;
// the stand-in chat: a sandboxed frame with no origin, as the real ones are; its only way out is the host
const host = (args, opt) => `<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><body style="margin:12px;background:#ddd"><iframe id="f" sandbox="allow-scripts" style="width:100%;height:300px;border:0"></iframe><script>
const f=document.getElementById("f"),opt=${JSON.stringify(opt)};window.log=[];addEventListener("message",async(e)=>{const m=e.data;if(e.source!==f.contentWindow)return;log.push(m.method);const say=(result)=>f.contentWindow.postMessage({jsonrpc:"2.0",id:m.id,result},"*");
if(m.method==="ui/initialize")say({hostInfo:{name:"stand-in",version:"1"},hostContext:{theme:opt.theme||"light",locale:opt.locale||"en-US",displayMode:"inline",availableDisplayModes:opt.full?["inline","fullscreen"]:["inline"]}});
else if(m.method==="ui/notifications/initialized")f.contentWindow.postMessage({jsonrpc:"2.0",method:"ui/notifications/tool-input",params:{arguments:${JSON.stringify(args)}}},"*");
else if(m.method==="ui/request-display-mode"){f.style.height="820px";say({mode:"fullscreen"})}
else if(m.method==="ui/notifications/size-changed"){f.style.height=m.params.height+"px"}
else if(m.method==="tools/call"){const r=await fetch("/mcp",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({jsonrpc:"2.0",id:1,method:"tools/call",params:m.params})});say((await r.json()).result)}});
fetch("/screen").then((r)=>r.text()).then((t)=>{f.srcdoc=t})</script>`;
let now = ["{}", {}];
const front = http.createServer(async (q, s) => {
  if (q.url === "/mcp") { const b = []; for await (const c of q) b.push(c); const r = await fetch(base + "/mcp", { method: "POST", headers: { "Content-Type": "application/json" }, body: Buffer.concat(b) }); s.end(Buffer.from(await r.arrayBuffer())); return; }
  s.setHeader("Content-Type", "text/html; charset=utf-8"); s.end(q.url === "/screen" ? screen : host(...now)); });
await new Promise((ok) => front.listen(0, "127.0.0.1", ok)); const chat = `http://127.0.0.1:${front.address().port}/`;
const browser = await puppeteer.launch({ executablePath: process.env.CHROME || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: "new", args: ["--hide-scrollbars"] });
const errors = [];
async function open(w, where, pic) { const p = await browser.newPage(); p.on("pageerror", (e) => errors.push(e.message)); p.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); }); await p.setViewport({ width: w, height: 844, deviceScaleFactor: 1 }); await p.goto(where); p.pic = pic; return p; }
async function inChat(args, opt = {}, w = 390) { now = [args, opt]; const p = await open(w, chat); const el = await p.waitForSelector("#f"); let fr; for (let i = 0; i < 60; i++) { fr = await el.contentFrame(); if (fr && await fr.$(".q,.where,.say").catch(() => null)) break; await new Promise((k) => setTimeout(k, 100)); } return [p, fr]; }
const text = (f) => f.evaluate(() => document.getElementById("app").innerText), tap = (f, label) => f.evaluate((l) => { const b = [...document.querySelectorAll("button")].find((x) => x.innerText.includes(l) || x.getAttribute("aria-label") === l); if (!b) throw new Error("no button " + l); b.click(); }, label);
const until = (f, fn, ...a) => f.waitForFunction(fn, { timeout: 20000 }, ...a).then(() => true, () => false), snap = async (p, n) => { if (shots) await p.screenshot({ path: path.join(shots, n + ".png"), fullPage: true }); };
const TERM = "ប្រកបដោយមេត្តា", QUOTE = "កុំប្រកាន់ ដោយគ្រាន់តែឮតាមគ្នា";
{ const [p, f] = await inChat({ term: TERM }, { full: true }); let t = await text(f);
  check("results in the chat: two pages, the count, the baskets", /On 136 typed pages, in 41 volumes/.test(t) && (await f.$$(".hit")).length === 2, t); await snap(p, "chat-results");
  check("no sideways scroll", await f.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await tap(f, "See all"); check("full screen: ten pages", await until(f, () => document.querySelectorAll(".hit").length === 10));
  await tap(f, "Show more"); check("show more: twenty", await until(f, () => document.querySelectorAll(".hit").length === 20));
  await tap(f, "Sutta 115"); check("one basket", await until(f, () => document.querySelector(".hit .w")?.innerText.startsWith("Sutta · Volume 15 · page 274"))); await snap(p, "full-results");
  await f.evaluate(() => document.querySelector(".hit").click()); check("a tap opens the page, both places marked", await until(f, () => document.querySelector(".where") && document.querySelectorAll("mark").length === 2)); await snap(p, "full-page");
  check("a mark holds exactly the words", await f.evaluate((w) => [...document.querySelectorAll("mark")].every((m) => m.textContent.replace(/[\u200b\s]/g, "") === w), TERM));
  await tap(f, "Pāli"); check("the facing Pāli, nothing marked", await f.evaluate(() => { const v = [...document.querySelectorAll(".leaf")].filter((x) => !x.hidden); return v.length === 1 && v[0].lang === "pi-Khmr" && !v[0].querySelector("mark"); }));
  await tap(f, "The next page"); check("the next page, still the Pāli", await until(f, () => document.querySelector(".where").innerText.includes("K15:275")) && await f.evaluate(() => document.querySelector(".leaf:not([hidden])").lang === "pi-Khmr"));
  await tap(f, "Results"); check("back to the same results", await until(f, () => document.querySelectorAll(".hit").length === 10));
  await p.close(); }
{ const [p, f] = await inChat({ volume: 41, page: 218, words: QUOTE }); const t = await text(f);
  check("a quote checked: short, said, marked", /These words are on this page/.test(t) && !!(await f.$(".cut mark")), t); await snap(p, "chat-quote");
  await tap(f, "Read the whole page"); check("a chat with no full screen: the page opens in place", await until(f, () => document.querySelector(".nav") && !document.querySelector(".cut")));
  await tap(f, "Pāli"); check("the edition's footnote under a line, no markup", await f.evaluate(() => !!document.querySelector(".leaf:not([hidden]) .note") && !document.body.innerText.includes("<hr>"))); await snap(p, "chat-footnote"); await p.close(); }
{ const [p, f] = await inChat({ volume: 41, page: 230, words: "ឈ្នះបុគ្គលអ្នកក្រោធ" }); check("words that stand elsewhere: said, and offered", /not on this page/.test(await text(f))); await tap(f, "They are at K58:68");
  check("…and opened there; its Pāli not typed, said once", await until(f, () => /Only the Khmer of this page/.test(document.body.innerText) && !!document.querySelector("mark"))); await snap(p, "chat-elsewhere"); await p.close(); }
{ const [p, f] = await inChat({ term: "ទូរសព្ទដៃ" }, { theme: "dark", locale: "km-KH" }); const t = await text(f); check("no page, in Khmer and dark", t.includes("មិនមាននៅលើទំព័រ") && t.includes("មិនទាន់បានពិនិត្យ") && await f.evaluate(() => document.documentElement.dataset.theme === "dark" && document.documentElement.lang === "km"), t); await snap(p, "chat-none-km-dark"); await p.close(); }
{ const [p, f] = await inChat({ volume: 15, page: 274 }, {}, 900); check("a computer's chat: the two leaves side by side", await f.evaluate(() => { const b = [...document.querySelectorAll(".leaf")].map((x) => x.getBoundingClientRect()); return b.length === 2 && b[0].top === b[1].top && b[0].right < b[1].left; })); await snap(p, "chat-wide"); await p.close(); }
{ const p = await open(390, base + "/read?v=15&p=274"); check("the web page opens", await until(p, () => document.querySelector(".nav"))); await snap(p, "web");
  check("the Khmer letters it carries load under the page's own policy", await p.evaluate(async () => { const s = document.styleSheets[0].cssRules[0].style.src, f = new FontFace("X", s.slice(s.indexOf("url("))); await f.load(); return f.status === "loaded"; }).catch(() => false));
  await tap(p, "Volume 15"); check("the page field is 16px or more", await p.evaluate(() => parseFloat(getComputedStyle(document.getElementById("pn")).fontSize) >= 16)); await snap(p, "web-go");
  await tap(p, "Show volumes"); await tap(p, "59"); await p.type("#pn", "64"); await tap(p, "Open the page"); check("a number that stands twice: both offered", await until(p, () => document.querySelectorAll(".hit").length === 2));
  await p.evaluate(() => document.querySelectorAll(".hit")[1].click()); check("…and opened", await until(p, () => document.querySelector(".where") && document.querySelector(".where").innerText.includes("K59:64")));
  check("its address names the page", p.url().endsWith("?v=59&p=64"), p.url()); await p.goBack(); check("Back goes back", await until(p, () => document.querySelector(".where") && document.querySelector(".where").innerText.includes("K15:274")));
  await tap(p, "ខ្មែរ"); await p.reload(); check("the language is kept", await until(p, () => document.documentElement.lang === "km" && document.querySelector(".where"))); await snap(p, "web-km");
  await p.goto(base + "/read?v=15&p=9999"); check("a page that is not there says so", await until(p, () => document.querySelector(".say"))); await p.close(); }
{ const p = await open(1280, base + "/read?v=15&p=274"); await until(p, () => document.querySelector(".nav")); await snap(p, "web-wide"); await p.close(); }
check("no error in any page", !errors.length, errors.join(" | "));
await browser.close(); front.close(); console.log(fails ? `\n${fails} FAILED` : "\nALL PASS"); process.exit(fails ? 1 : 0);
