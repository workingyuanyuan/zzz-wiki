# Agent test, 2026-12-11

Run 3: the 25 questions of 2026-12-10, on the site after the changes made from runs 1 and 2 (the Custom Search qualifier and Simplified Chinese names on `systems/signal-search`, "released" on the home page's agent count, a weaknesses column in each enemy table, the season in each row of `story`). One reader model (Claude Sonnet, a fresh subagent with only `fetch.mjs`), one run, 3 fetches per question at most, the site served locally (`pnpm preview`). Questions, expected answers and scores by the author of the site. Fetches counted from `fetch-site-3.log`; a page fetched for one question and reused for another counts once, under the first.

| Question | Run 3 | Fetches | Run 2 (2026-12-10) |
| --- | --- | --- | --- |
| q01 W-Engine pity and featured rate | pass | 1 | pass |
| q02 Sunbringer and the standard banner | pass: Custom Search's limited S-Ranks stay out of Star-Studded Cast, without naming the three | 0 | partial |
| q03 3.4 banner end on the America server | pass | 1 | pass |
| q04 3.4 update start and banner opening | pass | 1 | pass |
| q05 Sunbringer attribute, specialty, faction | pass | 1 | pass |
| q06 Ellen base ATK Lv. 60 | pass | 2 (one a guessed URL, 404) | pass |
| q07 Miyabi's banners | pass | 2 | pass |
| q08 Woodpecker Electro 2-piece | pass | 1 | pass |
| q09 Yixuan and Ether | partial: answered "No", then "an Ether-family attribute" | 1 | pass |
| q10 Platforms and launch | pass | 1 | pass |
| q11 Faction with most agents | pass | 1 | pass |
| q12 Agent count | pass: "64 released agents" | 1 | partial |
| q13 Stun promotion seals | pass | 1 | pass |
| q14 Miasma Priest weakness | pass | 1 | fail |
| q15 Bangboo Channel | pass | 2 | pass |
| q16 Deadly Assault | pass | 1 | pass |
| q17 On Campus outfit price | pass | 1 | pass |
| q18 Season 2 Chapter 1 | partial: right answer in 1 fetch, the restart of chapter numbers not stated | 1 | over budget |
| q19 Bangboo Channel in Chinese | pass: both names | 0 | partial |
| q20 Deep Sea Visitor Lv. 60 ATK | pass | 1 | pass |
| q21 Shatter damage | pass | 1 | pass |
| q22 Slot 5 main stats | pass | 1 | pass |
| q23 Miyabi's Mindscape Cinema 6 and Ultimate | pass | 0 | pass |
| q24 Miyabi Mindscape Cinema 2 advice | pass | 2 | pass |
| q25 Roxy's 3.2 banner | pass | 2 | pass |
| Total | 23 pass, 2 partial | 27 | 20 pass, 3 partial, 1 over budget, 1 fail; 33 fetches |

The reader marked q04 and q15 partial itself (no clock time for the banner opening, no Boopon price per search); neither is part of the expected answer, and both answers hold it with its qualifier.

Causes on the site:

- q09: the agent page's attribute row read "Auric Ink (Ether)"; that a special form counts as its base attribute was only in the caveat of `systems/attributes`. The row now says "Auric Ink (counts as Ether)" in each language, for the four agents with a special form (after this run).
- q18: every row now names its season, so "Season 2 Chapter 1" cannot be read as the first chapter; the reader gave the answer without stating the restart. No change.
