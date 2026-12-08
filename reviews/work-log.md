# Work log

Who wrote what, who checked it, and how much was checked.

## 2026-12-08: first build of the site

- Written by Claude Opus (main session): the pipeline (`fetch.py`, `list_notices.py`, `build_records.py`, `build_entities.py`, `build_pages.py`, `fetch_art.py`), the records, every generated page in four languages and `zh-cn` by script; by hand `systems/signal-search` (from the Signal Search details of the channels open on 2026-12-08, four editions) and `systems/servers-and-time` (from the 3.4 notices in four editions; the server offsets and daily reset from The Escapist alone, with a footnote); the skin; the checks (`lint_page.py`, `check_prose.py`, `check-dist.mjs` with the released-only check) and `scripts/upstream.mjs`.
- Checked by script: `pnpm verify` (495 pages); `lint_page.py` and `check_prose.py` on every hand-written page; every cited notice id against the cached notices; the external source URLs answer 200. The released-only check found no name of an unreleased entry in any output.
- Prose ledger: every unit read by Gemini through agy (Codex's login was revoked), 1,327 units; 14 flagged sentences about the pages (index descriptions, the agent list's caveat, the home heading in ja and ko) were rewritten and read again, none accepted.
- Agent test: `tests/agent-eval/results/2026-12-08/` (this site 10 pass, 2 partial of 12; original sources 0).

## 2026-12-08: community section 社群攻略

- Written by Claude Opus (delegated run): `pipeline/build_community.py`, `records/community/` (3 sources, 121 claims), the pages under `community/` in en, zh-tw, ja and ko, and `watch.json` / `seen.json`. Claims were written from the videos' speech (Qwen3-ASR), corrected against the burned-in subtitles and on-screen cards (OCR of the subtitle band for `BV1mi1rzZEKk`, frames read by eye for `BV1xZ16zREh1`), from the pinned comments, and, for the tier list, from the chart in pinned comment `322347075057`.
- Checked by agy (Gemini), a second model, against the local media: every claim, 121 of 121. 梦轩dada's 挽昼 guide: 33 claims against one-minute clips and the pinned comment, 31 supported, 2 partly (a 4-piece set condition left out the 麗娜 case; an English line added "scored modes she is built for"), both fixed. 梦轩dada's 知更鸟 guide: 21 claims, 20 supported, 1 partly (the zh-tw line said 下場 where the creator said 出場), fixed. 老袜不是老袜's tier chart: 67 claims against the chart image, 67 right, no portrait left uncovered.
- Prose reader (Gemini via agy) read the section's new units with the rest of the site: none flagged.
