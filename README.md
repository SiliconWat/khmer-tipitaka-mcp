# khmer-tipitaka-mcp

An [MCP](https://modelcontextprotocol.io) server over **the Khmer Tipiṭaka**: the Buddhist Institute edition (Phnom Penh,
1927–69), both leaves of every opening, the **Pāli** and its **Khmer translation**, both in Khmer script, as typed page by page
by **Se Mong Ly** (លី ម៉ុង សែ) and released into the public domain on Hugging Face:
[`siliconwat/khmer-tipitaka-transcription`](https://huggingface.co/datasets/siliconwat/khmer-tipitaka-transcription).

It lets an AI assistant search, read and cite the Cambodian recension exactly, page by page, without guessing.

<!-- mcp-name: io.github.SiliconWat/khmer-tipitaka-mcp -->

## Credit

- **The text:** the Buddhist Institute (ពុទ្ធសាសនបណ្ឌិត្យ), Phnom Penh, whose edition this is. Please credit the Institute's
  edition when you use it.
- **The typing:** Se Mong Ly.
- **Prepared by:** Silicon Wat ℠, with Miss Aquarius℠ (AI collaboration, disclosed).

## Use it without installing anything

Add this address to your AI assistant as a custom connector (no account, free):

```
https://mcp.siliconwat.com/mcp
```

In Claude Code: `claude mcp add --transport http khmer-tipitaka https://mcp.siliconwat.com/mcp`. The same tools, read-only,
up to 600 calls a minute from one address. What you look up is not recorded, nor your address. It runs on Google Cloud.

## Install

Python 3.9+, no dependencies.

```sh
pip install khmer-tipitaka-mcp                              # or: uvx khmer-tipitaka-mcp
claude mcp add khmer-tipitaka -- khmer-tipitaka-mcp          # or any MCP client: the command is `khmer-tipitaka-mcp`
```

On first use it downloads the pinned snapshot from Hugging Face (110 files, ≈ 120 MB) into `~/.cache/khmer-tipitaka-mcp/`,
checking every file against `PINNED.json` before reading it: a file that differs is deleted and refused. To read a copy you
already have, set `KHMER_TIPITAKA_DATA` to its `data/` folder; `control` still checks it against the pin.

## Tools

Every tool returns plain text.

| Tool | Does |
|---|---|
| `control` | Checks the 110 volume files against the pin, counts pages per leaf, finds a known-present word. Run it before trusting any zero |
| `search(term, leaf?, volumes?, loose?, max?)` | Khmer-script search on the Khmer leaf, the Pāli leaf, or both. **Pāli in Roman letters** (`namo tassa bhagavato`, diacritics optional) searches the Pāli leaf transliterated. Khmer typed in either sign order (ាំ / ំា) is found. `loose` also ignores spaces, ។ and the translator's (bracketed glosses). `volumes`: `76`, `14-77`, `vinaya`, `sutta`, `abhidhamma` |
| `page(volume, page, leaf?, layer?)` | One opening, both leaves, with the number printed on the page |
| `paragraph(volume, n, leaf?)` | Paragraph `[n]` as the edition numbers it, the Pāli and the Khmer together, across page breaks |
| `verify(cite, quote, leaf?)` | Does the quote occur at `K<volume>:<page>`? VERIFIED · VERIFIED, SPANS (across a page break) · WRONG LEAF · VERIFIED NEARBY · MOVED · NOT FOUND |
| `titles(query?, volumes?)` | Find a sutta, chapter or section by its title as printed on the typed pages (Khmer, or Pāli in Roman letters), or list a volume's title lines |
| `volumes` | The 110 volumes: basket, typed pages per leaf, title lines |
| `freshness` | Is this the hub's latest snapshot? (one anonymous request) |
| `errata(volume, page)` | Corrections recorded for a page from the edition's own errata addendum, when the server is given them (`KHMER_TIPITAKA_CORRECTIONS`) |
| `audio(cite)` | A page's audio address and paragraph timings, once that volume is voiced (audiobook.siliconwat.dev, in preparation) |

| `show_page(volume, page, words?)` | Shows the page to the person, on a screen in the chat, `words` marked where they stand. The assistant is asked to call it unprompted when its answer rests on one page |
| `show_results(term, …)` | Shows every page where the words stand, ten at a time; a tap opens the page. The assistant is asked to call it unprompted after a search that answers |

**Screens.** In an assistant that supports [MCP Apps](https://modelcontextprotocol.io), the two `show_` tools draw a screen in the chat,
in English or Khmer. Elsewhere they answer in text, like the rest. The same screen is a web page, for anyone with no assistant:
[mcp.siliconwat.com/read](https://mcp.siliconwat.com/read). It shows the typed text and our labels only, nothing an AI wrote, and loads nothing
from outside. (A thirteenth tool, `screen`, feeds it.) In a search, two letters that print alike (្ត and ្ដ) count as one.

**Citations.** `K<volume>:<page>` with the leaf beside it (`K76:131 khmer`). `page` is the opening's position in the volume
(the dataset's `page` field); the number printed on the page is reported beside it and is a different number.

## Read this first

- **It is a transcription, typed by one person.** It has typing slips. Check the print where it matters.
- **It follows the Cambodian edition**, which differs from the Burmese-line text most software knows (the Chaṭṭha Saṅgāyana)
  in thousands of places. Those differences are the edition's readings, not errors. This server carries no other edition's text.
- **Not every page is typed yet** (the Pāli leaf of many volumes is still being typed). A search over an untyped range says so
  instead of returning a zero.
- **Network:** installed on your computer, none except the first-run download and the `freshness` tool. It stores nothing about you.

## Test

```sh
python3 test_server.py     # known answers, including controls that must fail
python3 test_http.py       # the hosted form
node test_screen.mjs http://127.0.0.1:8080   # the screens, in a real browser (start the hosted form first)
```

The website's pages: words in `site/*.html` (English and Khmer, changed together), style in `site/site.css`, the frame in `khmer_tipitaka_mcp/pages.py`. They
load nothing from outside and count nothing. The reader at `/read` is the same file an assistant shows in a chat. The Khmer of our own labels is a draft.

## License

The code: [CC0 1.0](LICENSE). The Khmer font the screens carry is Noto Serif Khmer, under the [SIL Open Font License](khmer_tipitaka_mcp/screens/OFL.txt). The site's two title fonts, Literata and Noto Serif Khmer, are under the same license ([site/fonts](site/fonts/OFL.txt)). The text: CC0 1.0, the Buddhist Institute's edition credited.

---

*Offered as a gift of the Dhamma. Sabbadānaṃ dhammadānaṃ jināti — the gift of the Dhamma surpasses every gift (Dhammapada 354).*
