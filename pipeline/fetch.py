"""Fetch the sources into cache/ (not committed). SOURCES.md says what each allows.

  python3 -I pipeline/fetch.py enka              # Enka.Network store files at the pinned commit
  python3 -I pipeline/fetch.py official          # official site: characters, factions, notice lists, 4 editions
  python3 -I pipeline/fetch.py notices           # full text of the notices the records cite (version, banner)
  python3 -I pipeline/fetch.py notice <id> ...   # full text of named notices, 4 editions
  python3 -I pipeline/fetch.py gacha             # the official Signal Search details: current channels and their items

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
CONTENT = "https://sg-public-api-static.hoyoverse.com/content_v2_user/app/3e9196a4b9274bd7"
# The global official site's editions; the mainland site is not read (zh-cn pages are written from zh-tw).
EDITIONS = ["en-us", "zh-tw", "ja-jp", "ko-kr"]
# Channels of the official site's content API (its own CHANNEL_ID_CONFIG): characters, factions, announcements.
CHANNELS = {"characters": 287, "factions": 286, "announcements": 296}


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
        for lang in EDITIONS:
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


def gacha() -> None:
    """The Signal Search probability page's data (gs.hoyoverse.com/static/nap-official-gacha-probability/):
    the channels open on the day of the fetch, each with its rules and items, in four editions."""
    day = time.strftime("%Y-%m-%d")
    out = CACHE / "gacha" / day
    out.mkdir(parents=True, exist_ok=True)
    lst = get_json(f"{GACHA}/gacha/list.json")["data"]["list"]
    (out / "list.json").write_text(json.dumps(lst, ensure_ascii=False, indent=1), encoding="utf-8")
    for g in lst:
        for lang in EDITIONS:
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
        gacha()
    elif cmd == "notice":
        notice(sys.argv[2:])
    else:
        print(__doc__)
        sys.exit(2)
