# Rules for agents maintaining this site

An unofficial wiki for the game Zenless Zone Zero (絕區零 / 绝区零; developer miHoYo, published outside mainland China by HoYoverse / COGNOSPHERE), at `https://yuanaruru.com/zzz-wiki/` from the public repository `workingyuanyuan/zzz-wiki`; the deploy workflow runs `pnpm verify`. The rules in `../AGENTS.md` apply; this file holds what is specific to this site.

Read before the work: `SOURCES.md` before fetching a source or writing from one (what each allows, how to read it, what was checked); `pipeline/README.md` before running a pipeline script or changing a record; `upstream/README.md` when `pnpm upstream` reports a difference or a version lands; `../COMMUNITY.md` before working on `community/`. Who wrote and checked what goes in `reviews/work-log.md`; questions and test results in `tests/agent-eval/`.

## Decisions

By the owner (2026-12-08) unless marked `agent`; the owner may change an agent's default.

- Languages: English at the root, Traditional Chinese (`/zh-tw/`), Simplified Chinese (`/zh-cn/`, written by script from `zh-tw`), Japanese (`/ja/`) and Korean (`/ko/`). No human review of the Japanese and Korean text: the checks are scripts and the prose ledger's reader.
- Sources: public sources only. Never the decoded client data (`dimbreath/ZenlessData` and its copies: COGNOSPHERE had the GitHub copy removed under the DMCA on 2024-07-22) or a site built from it. Read by script: the Enka.Network store files (`EnkaNetwork/API-docs`, `store/zzz/`) at the commit in `records/pins.json`, and the official site's content API (characters, factions, notices) in its four editions.
- HoYoWiki (`wiki.hoyolab.com`, the publisher's wiki; its terms forbid scraping and copying) is read only in a browser at a human pace, never through its API, and only facts are kept (owner, 2026-12-09): skill names, Mindscape Cinema names and promotion materials of each agent, and enemy names, weaknesses and resistances, in our tables; also each skill's multipliers at Lv. 1 to 16 (row labels and numbers) and its level-up materials (Denny and items per level) (owner, 2026-12-11), a number kept only where every edition that gives it gives the same; a value its editions or agents disagree on is left out (a name one edition lacks is given in English), and an enemy entry newer than the newest one a released notice names is left out (`pipeline/hoyowiki.py`, `pipeline/hoyowiki_read.mjs`).
- The game's own text is left out: skill, core skill and Mindscape descriptions, W-Engine and Drive Disc effects. The exception (owner, 2026-12-09): each agent page quotes the agent's introduction and line from the official site's agent list, and the text of the agent's "Agent Record" post in the news channel (check 17), as its language's edition gives them (`zh-cn`: the global site's `zh-cn` edition), word for word with bold, line breaks and gaps kept; an introduction or Agent Record that names an unreleased entry, or whose title no official text ties to a released agent, is left out whole, never cut (`pipeline/intro.py`, `pipeline/news.py`, check 15). Facts stay ours, in our tables: names (skills and Mindscape Cinema included), rarity, attribute, specialty, faction, base stats, signature W-Engine, voice actors, release, banners.
- Birthdays and videos (owner, 2026-12-09): an agent's birthday is the month and day of the official site's "Happy Birthday" posts for that agent (news channel 295; years that disagree stop the build; a nickname in a title counts only where an official post names both); its official videos are the Character Demo and Agent Combat Intel posts, each language linking the YouTube video its edition embeds under the title that edition gives (`pipeline/news.py`, check 16).
- Unreleased content stays out. An entry is added in the first change after its release, which an official notice dates; no page names an announced entry, a coming version or a test server. `records/released.json` holds every released id with its version and the notice that dates it (a Battle Pass W-Engine that no notice adds by name: version unknown, the notice that lists it); the pipeline writes nothing for an id that is not there (fail closed), and `pnpm verify` fails for a record, page or `dist/` string of an id that is not there.
- Art: each agent's full-figure art from the agent's page on the official site, whole and unaltered, and the home page key visual from the official site; credited in `art`. Remove an image when the publisher asks.
- Scope (agent, 2026-12-08): one page per agent; W-Engines, Drive Disc sets, Bangboo, outfits, main story chapters, enemies, promotion materials by specialty, skill materials (chips by attribute, amounts per level, core skill items by agent) and the Signal Search history as lookup tables written from records; version pages with dated tables written from records; systems pages by hand. Bangboo names and ranks come from the Bangboo channel's Signal Search details (five editions, `zh-cn` included); a Bangboo outside the channel from the version notice that adds it.
- Version pages list only what a table holds (agents, W-Engines, Bangboo, chapters, outfits, Drive Disc sets, permanent modes, stable channel additions); a notice's system adjustments and optimizations stay out (owner, 2026-12-08).
- Combat mechanics and Drive Disc main and sub stat values may rest on players' tests (NGA and the like) alone, each value with its footnote; a value no test states is left out (owner, 2026-12-08).
- Service (agent): the global service; its four official editions are the sources of names in English, Traditional Chinese, Japanese and Korean, Enka's `zh-cn` strings of Simplified names. Global and mainland services update at the same time.
- Clock (agent): a date keeps the kind its notice gives. A version update is one instant for every server (the notice's UTC+8 time); "server time" in a notice is each server's own clock (America UTC-5, Europe UTC+1, Asia and TW/HK/MO UTC+8; no notice gives them, so `systems/servers-and-time` cites them to a secondary source with a footnote). The Japanese and Korean editions write server times as the Asia server's clock in JST or KST. Each date in the records says which kind it is.
- Look (owner, 2026-12-08): taken from the game's interface as its official trailers show it, not from another site: lime pill tabs with heavy condensed italics (section headings, the current section and page), thick black bezels on rounded dark panels (tables), a white chat bubble (the answer line), the Proxy's case file in cream paper with stitching and spiral binding (page notes), a polaroid with a paper clip (agent art), halftone dots on the ground. Barlow Condensed 800 italic (SIL OFL 1.1) for Latin display text; Chinese, Japanese and Korean stay upright. Continuous motion: diagonal stripes drifting behind the sidebar, the lime mark before the site name pulsing like a recording light; the article does not move.
- The owner confirms every change before it goes live. `pnpm upstream` runs every day in a workflow that keeps one issue; the issue names only our pages and released ids, never a string or an id that only the newer source holds.

## Commands

```
pnpm verify      # prose check, build, acceptance checks. Run it before you call a change done.
pnpm upstream    # compare the sources with what the pages were written from (upstream/README.md)
pnpm build; pnpm check     # build; acceptance checks on an existing dist/
pnpm preview     # serve dist/ at http://127.0.0.1:4402/zzz-wiki/ with GitHub Pages style headers
node scripts/prose-review.mjs run      # after a build: read the prose not yet read
python3 -I pipeline/lint_page.py <page.md> [...]     # check one page without a build
python3 -I pipeline/check_prose.py [page.md ...]     # citation phrases, disclaimers, time-limited content, sentences about the site
uv run --with opencc-python-reimplemented scripts/to-zh-cn.py       # write the zh-cn pages from the zh-tw pages
```

After a change to a record or a new pin, run the scripts in the order `pipeline/README.md` gives, then `pnpm verify`.

## Content rules

- Pages live in `src/content/docs/` and its language folders. Addresses use the official English name in lower case with hyphens: `agents/ellen`, `versions/3-4`. A section's index page is `<section>/index.md`.
- Written by script, never by hand: agent pages, `agents/index`, `w-engines/`, `drive-discs/`, `enemies`, `materials`, `skill-materials`, the dated tables of version pages, `systems/factions`, `systems/attributes`, `community/`, and every `zh-cn` page.
- Every page has `aliases`; title and aliases are the same set in every language, and the Simplified title is among the aliases of the `zh-tw` page.
- Links and images are root-relative without the site's sub-path: `/agents/ellen/`, `/art/agents/ellen.webp`. Links in `zh-tw`, `ja` and `ko` pages start with `/zh-tw/`, `/ja/`, `/ko/`; image paths do not.
- Description limits: English 110, Chinese 70, Japanese 70, Korean 90 characters.
- Names: English, Traditional Chinese, Japanese and Korean from the official site's edition in that language (full names from the character pages, short names from Enka's strings); Simplified from Enka's `zh-cn` strings. Chinese pages use the game's own terms (代理人, 音擎, 驅動光碟 / 驱动盘, 調頻, 獨家頻道; `records/terms.json`).
- No tier lists, team builds or damage rankings on fact pages; players' ratings belong to the community section (`../COMMUNITY.md`), which takes no guide on an unreleased entry and no claim made on a test server.
- Community section (agent, 2026-12-08): `pipeline/build_community.py` writes `community/` (index, `tier-list`, one guide page per agent) from `records/community/` (`sources.json`, `claims.json`; `_about` gives the fields). `pnpm scout` watches the creators taken (`records/community/watch.json`), Bilibili keywords and NGA board `fid=510464` (空洞漫游指南). `checkCommunity` fails a judgment without its source link; fact pages never link the section.
- Run `check_prose.py` and `lint_page.py` on every hand-written page. Screenshots go in `../preview/zzz-wiki/`.

## Skin rules

- The skin is `src/styles/zzz.css`; its header and site name are in `src/components/SiteTitle.astro`. Text drawn with CSS `content` (marks, tails, clips) needs a pattern in the decoration check of `scripts/check-dist.mjs`.
