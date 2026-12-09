"""Fetch the sources into cache/ (not committed). SOURCES.md says what each allows.

  python3 -I pipeline/fetch.py enka              # Enka.Network store files and docs/zzz/api.md at the pinned commit
  python3 -I pipeline/fetch.py official          # official site: characters and news (5 editions), factions, notice lists (4 editions)
  python3 -I pipeline/fetch.py notices           # full text of the notices the records cite (version, banner)
  python3 -I pipeline/fetch.py notice <id> ...   # full text of named notices, 4 editions
  python3 -I pipeline/fetch.py gacha             # the official Signal Search details: current channels and their items
  python3 -I pipeline/fetch.py gacha 5001 --edition=zh-cn   # one channel, one edition

Only named files and the official site's own content API are read, one request at a time,
one second apart. HoYoWiki is never read by script (SOURCES.md).
"""

import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache"
PINS = json.loads((ROOT / "records" / "pins.json").read_text(encoding="utf-8"))

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
ENKA_FILES = ["avatars.json", "weapons.json", "equipments.json", "locs.json", "property.json"]
# The formulas the records use (Formulas: Agent Stats, Approximate W-Engine), at the same commit.
ENKA_DOCS = {"api.md": "docs/zzz/api.md"}
CONTENT = "https://sg-public-api-static.hoyoverse.com/content_v2_user/app/3e9196a4b9274bd7"
# The global official site's editions; the mainland site is not read (zh-cn pages are written from zh-tw).
EDITIONS = ["en-us", "zh-tw", "ja-jp", "ko-kr"]
# The global site's zh-cn edition is read for the character list and the news channel only: the
# agents' introductions and lines, and the titles and videos of the news posts, which the zh-cn
# pages give as that edition gives them.
EXTRA_EDITIONS = {"characters": ["zh-cn"], "news": ["zh-cn"]}
# Channels of the official site's content API (its own CHANNEL_ID_CONFIG): characters, factions,
# announcements, news (birthday posts and video posts, pipeline/news.py).
CHANNELS = {"characters": 287, "factions": 286, "announcements": 296, "news": 295}


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://zenless.hoyoverse.com/"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            time.sleep(1)
            return data
        except Exception as e:  # noqa: BLE001
            if attempt == 2:
                raise
            print(f"retry {url}: {e}", file=sys.stderr)
            time.sleep(5)
    raise RuntimeError(url)


def get_json(url: str):
    d = json.loads(get(url))
    if d.get("retcode", 0) != 0:
        raise RuntimeError(f"{url}: {d.get('message')}")
    return d


def enka() -> None:
    commit = PINS["enka"]["commit"]
    out = CACHE / "enka" / commit
    out.mkdir(parents=True, exist_ok=True)
    for f in ENKA_FILES:
        url = f"https://raw.githubusercontent.com/EnkaNetwork/API-docs/{commit}/store/zzz/{f}"
        (out / f).write_bytes(get(url))
        print("enka", f)
    for name, path in ENKA_DOCS.items():
        (out / name).write_bytes(get(f"https://raw.githubusercontent.com/EnkaNetwork/API-docs/{commit}/{path}"))
        print("enka", path)


def content_list(chan: int, lang: str) -> list:
    items, page = [], 1
    while True:
        d = get_json(f"{CONTENT}/getContentList?iPageSize=100&iPage={page}&sLangKey={lang}&iChanId={chan}")["data"]
        items += d["list"]
        if len(items) >= d["iTotal"] or not d["list"]:
            return items
        page += 1


def official() -> None:
    out = CACHE / "official"
    out.mkdir(parents=True, exist_ok=True)
    for name, chan in CHANNELS.items():
        for lang in EDITIONS + EXTRA_EDITIONS.get(name, []):
            items = content_list(chan, lang)
            (out / f"{name}-{lang}.json").write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
            print("official", name, lang, len(items))


def notice(ids: list[str]) -> None:
    out = CACHE / "notices"
    out.mkdir(parents=True, exist_ok=True)
    for i in ids:
        for lang in EDITIONS:
            path = out / f"{i}-{lang}.json"
            if path.exists():
                continue
            d = get_json(f"{CONTENT}/getContent?iInfoId={i}&sLangKey={lang}")["data"]
            path.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
            print("notice", i, lang, d.get("sTitle"))


GACHA = "https://operation-webstatic.hoyoverse.com/gacha_info/nap/prod_gf_jp"


# The Bangboo channel (gacha_type 5001) is also read in its zh-cn edition: the source of the
# Simplified Bangboo names (records/bangboo.json), which Enka's strings do not hold. The stable,
# exclusive and W-Engine channels (1001, 2001, 3001) are read in it for the Simplified game terms
# that scripts/to-zh-cn.py applies (频段, 信号).
GACHA_ZH_CN = {1001, 2001, 3001, 5001}


def gacha(only: set[int] | None = None, editions: list[str] | None = None) -> None:
    """The Signal Search probability page's data (gs.hoyoverse.com/static/nap-official-gacha-probability/):
    the channels open on the day of the fetch, each with its rules and items, in four editions
    (five for the Bangboo channel). `only` and `editions` limit a run to named channels and editions."""
    day = time.strftime("%Y-%m-%d")
    out = CACHE / "gacha" / day
    out.mkdir(parents=True, exist_ok=True)
    lst = get_json(f"{GACHA}/gacha/list.json")["data"]["list"]
    (out / "list.json").write_text(json.dumps(lst, ensure_ascii=False, indent=1), encoding="utf-8")
    for g in lst:
        if only and g["gacha_type"] not in only:
            continue
        langs = EDITIONS + (["zh-cn"] if g["gacha_type"] in GACHA_ZH_CN else [])
        for lang in editions or langs:
            if lang not in langs:
                continue
            d = json.loads(get(f"{GACHA}/{g['gacha_id']}/{lang}.json"))
            (out / f"{g['gacha_type']}-{lang}.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        print("gacha", g["gacha_type"], g["gacha_name"])


def notices() -> None:
    """Every notice that records/notices.json lists."""
    listed = json.loads((ROOT / "records" / "notices.json").read_text(encoding="utf-8"))
    notice([str(n["id"]) for n in listed])


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "enka":
        enka()
    elif cmd == "official":
        official()
    elif cmd == "notices":
        notices()
    elif cmd == "gacha":
        # gacha [<gacha_type> ...] [--edition=<edition>]: all channels, or the named ones.
        args = sys.argv[2:]
        eds = [a.split("=", 1)[1] for a in args if a.startswith("--edition=")]
        types = {int(a) for a in args if a.isdigit()}
        gacha(types or None, eds or None)
    elif cmd == "notice":
        notice(sys.argv[2:])
    else:
        print(__doc__)
        sys.exit(2)
