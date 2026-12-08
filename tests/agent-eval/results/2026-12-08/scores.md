# Agent test, 2026-12-08

12 questions from `questions.json`, 3 fetches per question at most. One reader model (Claude Sonnet, a fresh subagent with only `fetch.mjs`) per side, one run, the site served locally (`pnpm preview`). Questions, expected answers and scores by the author of the site. Fetches counted from the logs in this folder.

| Question | This site | Fetches | Original sources | Fetches |
| --- | --- | --- | --- | --- |
| q01 W-Engine pity and featured rate | pass | 2 | fail | 0 |
| q02 Sunbringer and the standard banner | partial: answer and "limited never join", missed the Custom Search candidates | 0 (pages of q01 and q05) | fail | 0 |
| q03 3.4 banner end on the America server | pass | 2 | fail | 0 |
| q04 3.4 update start and banner opening | pass | 0 (pages of q03) | fail | 2 |
| q05 Sunbringer attribute, specialty, faction | pass | 1 | fail | 1 |
| q06 Ellen base ATK Lv. 60 | pass | 1 | fail | 0 |
| q07 Miyabi's banners | pass | 1 | fail | 0 |
| q08 Woodpecker Electro 2-piece | pass | 1 | fail | 0 |
| q09 Yixuan and Ether | pass | 1 | fail | 0 |
| q10 Platforms and launch | pass | 1 (and the home page of q01) | fail | 2 |
| q11 Faction with most agents | pass | 1 | fail | 0 |
| q12 Agent count | partial: 64 and 51, missed the second-half release qualifier | 0 (home page of q01) | fail | 0 |
| Total | 10 pass, 2 partial, 0 fail | 11 | 0 pass | 5 |

The original sources gave the reader nothing: the official news page is drawn by scripts (14 characters without them) and the Fandom wiki answered 403 to the test's fetch tool.

Causes of the partial answers: q02's second qualifier is in the body of `systems/signal-search`, not its caveat; q12 was answered from the home page's count, whose row carries no qualifier, without opening `agents/` whose caveat has it.
