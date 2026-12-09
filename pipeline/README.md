# Pipeline

Scripts that read the sources into `cache/` (not committed), write the records in `records/`, and write the pages from the records. `SOURCES.md` says what each source allows; `upstream/README.md` when to run what.

| Order | Command | Writes |
| --- | --- | --- |
| 1 | `python3 -I pipeline/fetch.py enka` | `cache/enka/<commit>/`: Enka store files and `docs/zzz/api.md` (as `api.md`) at the commit in `records/pins.json` |
| 1 | `python3 -I pipeline/fetch.py official` | `cache/official/`: factions and announcement lists in four editions, characters in five (the global site's `zh-cn` edition too, for the introductions) |
| 1 | `python3 -I pipeline/fetch.py notices` | `cache/notices/`: full text of every notice in `records/notices.json` (run after step 2 when it adds one) |
| 1 | `python3 -I pipeline/fetch.py gacha` | `cache/gacha/<day>/`: the Signal Search channels open that day, four editions, and the stable, exclusive, W-Engine and Bangboo channels (1001, 2001, 3001, 5001) also in `zh-cn` (`fetch.py gacha 1001 2001 3001 5001 --edition=zh-cn` fetches those files) |
| 2 | `python3 -I pipeline/list_notices.py` | `records/notices.json`: version and banner notices |
| 3 | `python3 -I pipeline/build_records.py --today="YYYY-MM-DD HH:MM:SS"` | `records/released.json`, `versions.json`, `banners.json`: what is released by that UTC+8 time, and nothing else |
| 4 | `python3 -I pipeline/fetch_art.py` | `public/art/`: agent art and the key visual (needs `magick`) |
| 5 | `uv run -q --with opencc-python-reimplemented python3 -I pipeline/build_entities.py` | `records/agents.json` (Lv. 1 and Lv. 60 stats, Base HP, ATK and DEF by promotion, the six core skill enhancements), `w-engines.json` (Lv. 1 and Lv. 60 values), `drive-discs.json`; stops when `api.md` no longer gives the formulas or the W-Engine formula misses the document's example |
| 5b | `uv run -q --with opencc-python-reimplemented python3 -I pipeline/build_version_content.py` | `records/version-content.json` (per version: Bangboo, main story chapters, agent stories, outfits, Drive Disc sets and where they drop, permanent modes, stable channel additions) and `records/bangboo.json` (every Bangboo, five languages); `--check` exits 1 when a record would change, `--show 1.1 2.0` prints what was read, side by side |
| 5c | `uv run -q --with opencc-python-reimplemented python3 -I pipeline/build_glossary.py` | `records/glossary.json`: the glossary's terms in five languages, each name with where it was read (Enka key, notice and edition, Signal Search details, or `converted` for a Simplified name); `--check` exits 1 when the record would change |
| 6 | `uv run -q --with opencc-python-reimplemented python3 -I pipeline/build_pages.py` | the generated pages in four languages (banner history, game modes and glossary included), `src/agent-order.json` |
| 6b | `python3 -I pipeline/build_community.py` | `community/` in four languages from `records/community/`, `src/community-guides.json` (`--check <claims.json>` validates claims, writes nothing) |
| 7 | `uv run -q --with opencc-python-reimplemented scripts/to-zh-cn.py` | every `zh-cn` page |

Then `pnpm verify`. `build_records.py --check` and `list_notices.py --check` exit 1 when a record would change.

`build_version_content.py` aligns the four editions of each version notice's "[New Content]" part by section and item and stops when a count differs; a requirement that names a story piece, place or stage no version notice adds needs an entry in its `PREREQ` table, and the base game's story parts are in `BASE_CHAPTERS` (names read from the four editions of the notice given there; the script stops when an edition lacks one). Shop listings of earlier outfits, stable channel additions, the Potential Archive store's Bangboo and permanent nodes are read from the whole notice. A Bangboo that store lists and no version notice adds comes from an event notice in `EVENT_BANGBOO_NOTICES` (fetch it with `fetch.py notice <id>`). It keeps nothing of an agent or W-Engine that `records/released.json` lacks.

`build_glossary.py` takes each name from a list in the script and stops when no source in that edition holds it. A Simplified name comes from Enka's `zh-cn` strings or the `zh-cn` edition of a channel's details (1001, 2001, 3001, 5001); any other is converted from the Traditional one, and left out when it holds a word the `zh-cn` edition writes otherwise (`DIFFERS`: 頻道 / 频段, 訊號 / 信号) and no `zh-cn` edition gives it. Notices are searched among those of `records/notices.json` only. `scripts/to-zh-cn.py` writes the same game terms on every zh-cn page (`GAME_TERMS`; on community pages only the compound terms, since 频道 can mean a video channel there). The banner history lists the limited channels of `records/banners.json`, and a channel that a version notice names for a new S-Rank entry when no banner notice of that version lists it (2.8's first half: dates and A-Rank entries "—").

Helpers: `notice_text.py` reads notices (update times, banner channels and their names in each edition, spelling fixes); `lint_page.py` checks one page without a build; `check_prose.py` flags citation phrases, hedges, timed content and sentences about the site. `records/terms.json` holds the game's terms (specialties, attributes and their special forms) in each language.
