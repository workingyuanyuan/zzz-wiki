# Following the sources of this site

The pages are written from the official site's content API (characters, factions, version and banner notices), the official Signal Search details and the Enka.Network store at a pinned commit (`records/pins.json`). `pnpm upstream` compares those sources with what the pages were written from.

```
pnpm upstream            # report. Exit 0: no difference. 1: differences. 2: the check could not be made
pnpm upstream --write    # also record the notices seen, the fingerprints of the cited notices and the channels in upstream/manifest.json
```

It changes no page and reads the English pages only: the other languages carry the same facts, dates and sources. A `GITHUB_TOKEN` in the environment raises GitHub's rate limit for the Enka check; it works without one.

## What is watched, and where the record is

| Watched | Compared with | Kept in |
| --- | --- | --- |
| The announcement list of the content API (channel 296, Traditional Chinese edition, 50 a page, at most three pages), newest first, until a page with no unknown notice newer than the oldest recorded | The notices the pages cite, those in `records/notices.json` and those read at the last `--write` | `manifest.json` (`notices`) |
| The English text (`sContent`) of every official notice a page cites (not the news posts of the row below), published on or after the earliest notice of the newest version | A SHA-256 from the last `--write` | `manifest.json` (`cited`) |
| The newest commit that touches `store/zzz/` in `EnkaNetwork/API-docs` (GitHub API) | `records/pins.json` | `records/pins.json` |
| `gacha/list.json` of the official Signal Search details | The channel ids recorded at the last `--write` | `manifest.json` (`gacha`) |
| The items of the Bangboo channel (gacha type 5001, English edition) | The ids and ranks in `records/bangboo.json` | `records/bangboo.json` |
| The newest 100 posts of the news channel (channel 295, English edition) | The birthday, video and Agent Record posts `records/agents.json` cites, and the English text of each Agent Record | `records/agents.json` (`birthday`, `videos`, `record`) |
| The character list of the content API (channel 287) in five editions (`en-us`, `zh-tw`, `zh-cn`, `ja-jp`, `ko-kr`) | Each agent's introduction and line in `records/agents.json` | `records/agents.json` (`intro`) |
| Not watched: HoYoWiki (`records/hoyowiki.json`), as it is read only in a browser at a human pace | Read again when a version lands (below) | `records/hoyowiki.json` (`read`) |
| Dates in each page's `caveat` | `lastVerified` and the present (UTC+8; a date without a time counts from the end of the day) | The pages |

A line names a notice id, a channel id, a commit or our pages, never a title: a title can name an agent who is not released, and the report goes into a public issue (`AGENTS.md`).

## The report

One line for each difference, then the notes, then a count. A line reads `kind: id: detail`.

| Line | Meaning | What to do |
| --- | --- | --- |
| `new version notice` | An update notice (「x.y版本「…」更新公告」 or 「x.y版本更新說明」) | A new version: follow "A new version" below |
| `new banner notice` | A Signal Search notice (調頻說明, 限時頻道, 獨家重映, 音擎迴響): a version's banners, or its second half | Follow "New banners" below |
| `community section may be old` | Comes with a new version notice when the community section exists | The daily watch looks for guides of the new version (`../COMMUNITY.md`) |
| `cited notice changed` | The text of a cited notice of the current version differs from the last `--write` (a corrected time, an added item) | Read it in the four editions and update the pages it names in every language |
| `cited notice gone` | The content API no longer returns a cited notice | Find where it went in the announcement list and update the URL in every language |
| `not in the manifest` | A cited notice of the current version has no fingerprint yet | Check that the pages it names agree with it, then `--write` |
| `new game data` | Enka's store changed after the pinned commit | Follow "New game data" below |
| `new channel details` | A Signal Search channel opened that the manifest lacks | Fetch the details (`python3 -I pipeline/fetch.py gacha`), compare with `systems/signal-search` (rates, pools, Custom Search candidates, the channels it cites) and update it in every language |
| `new Bangboo` | The Bangboo channel lists an item id that `records/bangboo.json` lacks | Usually with a new version notice: run the pipeline from step 1 (`fetch.py gacha`, then `build_version_content.py`); a Bangboo no notice adds keeps the version "—" |
| `Bangboo rank changed`, `Bangboo left the channel` | The channel's item differs from the record | Fetch the details, run `build_version_content.py` and `build_pages.py`, and check `bangboo` in every language |
| `introduction changed`, `introduction gone` | An agent's introduction or line in that edition differs from the record, or the list no longer holds the agent | `python3 -I pipeline/fetch.py official`, then `build_entities.py`, `build_pages.py`, `to-zh-cn.py`; the agent page quotes the new text |
| `new agent post` | A "Happy Birthday", Character Demo, Agent Combat Intel or Agent Record post of a released agent that the record lacks | `python3 -I pipeline/fetch.py official`, then `build_entities.py`, `build_pages.py`, `to-zh-cn.py`: the agent page gains the birthday, the video or the Agent Record in every language |
| `Agent Record changed` | The English text of a recorded Agent Record post differs from the record | The same steps; the agent page quotes the new text |
| `caveat date passed` | A date in a caveat was in the future when the page was verified and is past now | Update the caveat and the sentences that name it in every language |
| `note: new notice` | Any other new notice: events, maintenance of a tool, guidelines | Nothing is due; `--write` records it as known |

`check not made` with exit 2 is not a report: fix the cause it names and run again. "did not reach known notices in 3 pages" means more than about 150 notices appeared since the last `--write` or the list changed: raise `LIST_PAGES` for that run.

## A new version

The update notice comes out when maintenance starts (06:00 UTC+8); its agents and W-Engines are released only when the notice or the Signal Search details show them obtainable. Run the pipeline in the order of `pipeline/README.md` with `--today` set to the day of the run: `build_records.py` adds only what is released by then (fail closed), and an entry of the version's second half is added by the change after its banner opens.

1. `python3 -I pipeline/fetch.py official`, `notices` and `gacha`.
2. `pipeline/list_notices.py`, `build_records.py`, `fetch_art.py` (art of new agents), `build_entities.py`, `build_pages.py`, `scripts/to-zh-cn.py`.
3. By hand: the systems pages whose facts the notice changes, `LLMS_NOTES` in `src/lib/site.mjs` when a note names the version.
4. A day or more after the update, when HoYoWiki has the new agents and enemies: read it again (`pipeline/hoyowiki_read.mjs` into a new `cache/hoyowiki/<date>.json`, then `pipeline/hoyowiki.py`), `build_pages.py`, `scripts/to-zh-cn.py`. A new agent's page has no skills, Mindscape Cinema or promotion materials until then, and an enemy of the version is not listed.

## New banners

The same pipeline from step 1. A banner notice can name entries whose banner opens later; they stay out until then.

## New game data

Move `commit`, `commit_full`, `date` and `game_version` in `records/pins.json` to the new commit, `python3 -I pipeline/fetch.py enka`, then the pipeline from `build_records.py`. `pnpm verify` checks that no page names an entry that `records/released.json` lacks.

## After updating

1. Set `lastVerified` of each page that was read again.
2. `pnpm upstream --write`, then `pnpm upstream` until no line is left, then `pnpm verify`.
3. What goes live by itself is named in `../WATCH.md`: a diff that touches only `upstream/manifest.json`, or that only replaces a cited notice URL that is gone with one on the same host. Everything else waits for the owner's Merge.

`--write` records every notice read as known and every cited notice as it is now: run it after the pages agree with them. It cannot hide a passed caveat date or new game data: those are read from the pages and the pin.

## Held lines

`upstream/held.json`, where it exists, maps the first two fields of a line (`"<kind>: <id>"`) to what the line waits on. A held line prints as `held: <line> — <reason>`, does not count as a difference, and `--write` records neither its notice, its fingerprint nor its channel. An entry whose line is no longer reported prints as `note: held, not reported: <key>`; remove it then.

## Unattended runs and schedule

`../site-watch.sh` runs this command every day and, when it reports a line, has an agent follow this file on a pull request (`../WATCH.md`); `upstream/unattended.json` names the automatic and version lines. `.github/workflows/upstream.yml` also runs it every day and by hand (`gh workflow run upstream.yml`): a difference on the default branch opens one issue labelled `upstream`, later runs update it and close it when no difference is left. GitHub stops scheduled workflows in a public repository after 60 days without activity; `gh workflow enable upstream.yml` starts them again.
