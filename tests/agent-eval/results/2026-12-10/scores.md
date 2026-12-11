# Agent test, 2026-12-10

25 questions from `questions.json`: the 12 of 2026-12-08 and 13 added for the pages written since (materials, enemies, Bangboo, modes, outfits, story, glossary, W-Engines, combat, Drive Disc stats, an agent's skill and Mindscape Cinema names, the community section, banners). 3 fetches per question at most. One reader model (Claude Sonnet, a fresh subagent with only `fetch.mjs`) per run; the site served locally (`pnpm preview`). Questions, expected answers and scores by the author of the site. Fetches counted from the logs in this folder.

Run 1 read the site as built that morning. It showed that Readability, which `fetch.mjs` uses, dropped most `h2` headings on every page: Starlight's anchor link beside each heading holds hidden text ("Section titled …"), which made a short heading's wrapper look like a block of links, and headings whose id holds "promo" were dropped as ads. On the enemy page, where the heading is the weakness, the rows of "Weak to Ether" read as the previous section's. `src/lib/anchor-label.mjs` now fixes the built HTML, and `check-dist.mjs` compares the headings the extractor keeps with the Markdown twin's (855 of 855 pages keep every heading). Run 2 is a fresh reader on the fixed build, the same questions.

| Question | Run 1 | Fetches | Run 2 | Fetches | Original sources | Fetches |
| --- | --- | --- | --- | --- | --- | --- |
| q01 W-Engine pity and featured rate | pass | 2 | pass | 2 | fail | 1 |
| q02 Sunbringer and the standard banner | partial: missed the Custom Search candidates | 0 | partial: same | 0 | fail | 2 |
| q03 3.4 banner end on the America server | pass | 3 | pass | 3 | fail | 1 |
| q04 3.4 update start and banner opening | pass | 0 | pass | 0 | fail | 1 |
| q05 Sunbringer attribute, specialty, faction | pass | 1 | pass | 1 | fail | 1 |
| q06 Ellen base ATK Lv. 60 | pass | 1 | pass | 1 | fail | 0 |
| q07 Miyabi's banners | pass | 2 | pass | 2 | fail | 0 |
| q08 Woodpecker Electro 2-piece | pass | 1 | pass | 1 | fail | 0 |
| q09 Yixuan and Ether | pass | 1 | pass | 1 | fail | 0 |
| q10 Platforms and launch | pass | 0 | pass | 0 | fail | 0 |
| q11 Faction with most agents | pass | 1 | pass | 1 | fail | 0 |
| q12 Agent count | partial: missed the release qualifier | 0 | partial: same | 0 | fail | 0 |
| q13 Stun promotion seals | pass | 1 | pass | 1 | fail | 0 |
| q14 Miasma Priest weakness | fail: not found | 4 | fail: "weak to Fire" | 4 | fail | 0 |
| q15 Bangboo Channel | pass | 1 | pass | 2 | fail | 0 |
| q16 Deadly Assault | pass | 1 | pass | 1 | fail | 0 |
| q17 On Campus outfit price | pass | 1 | pass | 1 | fail | 0 |
| q18 Season 2 Chapter 1 | partial: missed that chapter numbers restart | 1 | over budget: right answer in 4 fetches, qualifier missed | 4 | fail | 0 |
| q19 Bangboo Channel in Chinese | pass | 1 | partial: Traditional name only | 0 | fail | 0 |
| q20 Deep Sea Visitor Lv. 60 ATK | pass | 1 | pass | 2 | fail | 0 |
| q21 Shatter damage | pass | 1 | pass | 1 | fail | 0 |
| q22 Slot 5 main stats | pass | 1 | pass | 1 | fail | 0 |
| q23 Miyabi's Mindscape Cinema 6 and Ultimate | pass | 0 | pass | 0 | fail | 0 |
| q24 Miyabi Mindscape Cinema 2 advice | pass | 2 | pass | 2 | fail | 0 |
| q25 Roxy's 3.2 banner | pass | 1 | pass | 2 | fail | 0 |
| Total | 21 pass, 3 partial, 1 fail | 28 | 20 pass, 3 partial, 1 over budget, 1 fail | 33 | 0 pass | 6 |

The original sources gave the reader nothing, as on 2026-12-08: the official news page is drawn by scripts (14 characters without them) and the Fandom wiki answered 403.

Causes on the site:

- q14: in run 1 the heading "Weak to Ether" was dropped by the extractor (fixed above). In run 2 the extract holds the heading and, 36 lines below it, the row "Miasma Priest | Ice"; the reader fetched the page three times from the start and answered "Fire". `fetch.mjs` turns tables into one cell per line (Turndown without table support), so a long section reads as a list far from its heading. The answer on the page is right.
- q02 and q12, as on 2026-12-08: the Custom Search candidates are in the body of `systems/signal-search`, not its caveat; the count was read from the home page. The home page row now says "64 released agents" (after both runs).
- q18: the qualifier is the caveat of `story`; the readers gave the chapter and its requirement without it. In run 2 the reader spent four fetches on the page, saying that its own output was cut.
- q19: in run 2 the reader stopped at `systems/signal-search`, whose names table gives Traditional Chinese, Japanese and Korean, and did not open `glossary`.
