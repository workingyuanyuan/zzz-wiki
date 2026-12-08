"""Write the records from the cached sources (pipeline/fetch.py).

  python3 -I pipeline/build_records.py          # records/released.json, agents.json, w-engines.json,
                                                 # drive-discs.json, versions.json, banners.json
  python3 -I pipeline/build_records.py --check  # rebuild in memory and fail on any difference

Release is read from the official notices only: an entry is released when a banner notice whose
period has begun features it, or when the version notice that adds it says it is obtained otherwise
(an event, a login gift) and that version's update has happened, or when a version notice lists it
among the Battle Pass's W-Engine choices and that update has happened (version and date unknown when
no notice adds it by name). An agent that no version notice
from 1.1 on adds, and that a notice names, was in the game at launch (1.0). Everything else written
here is filtered by records/released.json (AGENTS.md: unreleased content stays out).

"Today" is the date of the build run, given by --today (default: the system date, UTC+8).
"""

import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import notice_text as nt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REC = ROOT / "records"
CACHE = ROOT / "cache"
PINS = json.loads((REC / "pins.json").read_text(encoding="utf-8"))
ENKA = CACHE / "enka" / PINS["enka"]["commit"]
EDITIONS = {"en": "en-us", "zh-tw": "zh-tw", "ja": "ja-jp", "ko": "ko-kr"}
LANGS = ["en", "zh-tw", "zh-cn", "ja", "ko"]
ENKA_LANG = {"en": "en", "zh-tw": "zh-tw", "zh-cn": "zh-cn", "ja": "ja", "ko": "ko"}


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower().replace("&", " and ")).strip("-")
    return s


# Official site name (chara-name-en, upper case for some) -> Enka English short name, where the
# first word does not match.
OFFICIAL_EN = {"NEKO": "Nekomata", "ELEVEN": "Soldier 11", "Nekomiya Mana": "Nekomata"}

# Attribute codes in Enka's ElementTypes; the first of two is the special form of the second.
ATTRIBUTES = ["Physics", "Fire", "Ice", "Elec", "Ether", "Wind", "Lumen"]


def today_utc8(arg: str | None) -> str:
    if arg:
        return arg
    return (datetime.now(timezone.utc) + timedelta(hours=8)).strftime("%Y-%m-%d %H:%M:%S")


def main(argv: list[str]) -> int:
    check = "--check" in argv
    today = today_utc8(next((a.split("=", 1)[1] for a in argv if a.startswith("--today=")), None))
    locs = load(ENKA / "locs.json")
    avatars = load(ENKA / "avatars.json")
    weapons = load(ENKA / "weapons.json")
    equips = load(ENKA / "equipments.json")
    notices = load(REC / "notices.json")

    def loc(key: str) -> dict:
        return {l: locs[ENKA_LANG[l]].get(key, "") for l in LANGS}

    # Name (zh-tw, as notices write it) -> Enka id, for agents and W-Engines.
    agent_by_tw = {locs["zh-tw"][v["Name"]]: k for k, v in avatars.items()}
    weapon_by_tw = {locs["zh-tw"][v["ItemName"]]: k for k, v in weapons.items() if v["ItemName"] in locs["zh-tw"]}

    def norm(s: str) -> str:
        return s.replace("·", "-").replace("‧", "-").replace("・", "-").replace(" ", "")

    weapon_by_norm = {norm(k): v for k, v in weapon_by_tw.items()}

    # Spellings in a notice that differ from the game's (zh-tw notice -> Enka zh-tw string).

    def agent_id(name: str) -> str | None:
        name = nt.NOTICE_SPELLING.get(name, name)
        if name in agent_by_tw:
            return agent_by_tw[name]
        # Notices use full or short forms: 星見雅 / 雅, 月城柳 / 柳, 淺羽悠真 / 悠真.
        for tw, k in agent_by_tw.items():
            if name.endswith(tw) and len(tw) >= 1 and name != tw and len(name) - len(tw) <= 2:
                return k
        return None

    def weapon_id(name: str) -> str | None:
        return weapon_by_tw.get(name) or weapon_by_norm.get(norm(name))

    def ident(name: str, kind: str) -> int | None:
        k = agent_id(name) if kind == "agent" else weapon_id(nt.NOTICE_SPELLING.get(name, name))
        return int(k) if k else None

    # --- Versions and banners from the notices.
    versions = []
    for n in notices:
        if n["kind"] != "version":
            continue
        v = nt.version_update(n["id"])
        start = v["start"] or ("2024-07-04 10:00:00" if n["version"] == "1.0" else None)
        versions.append({
            "version": n["version"],
            "notice": n["id"],
            "title": {l: nt.load(n["id"], e)["sTitle"].strip() for l, e in EDITIONS.items()},
            "update": {"at": start, "clock": "UTC+8"},
            "new": v,
        })
    versions.sort(key=lambda v: [int(x) for x in v["version"].split(".")])
    vstarts = [(v["version"], v["update"]["at"]) for v in versions]

    def version_at(when: str) -> str:
        cur = "1.0"
        for ver, at in vstarts:
            if at and at <= when:
                cur = ver
        return cur

    banners = []
    for n in notices:
        if n["kind"] != "banner":
            continue
        for b in nt.banner(n["id"]):
            # The update a notice's "after the update" refers to: the first update after publication.
            upd = next((at for _, at in vstarts if at and at >= n["published"][:10]), None)
            # The same channels in the other editions, in the notice's order.
            other = {ed: nt.channel_names(n["id"], ed) for ed in nt.CHANNEL_HEAD}
            for ed, names in other.items():
                if len(names) != len(b["channels"]):
                    sys.exit(f"notice {n['id']}: {len(names)} channel names in {ed}, {len(b['channels'])} in zh-tw")
            for i, c in enumerate(b["channels"]):
                start, end = nt.period_bounds(c["period"], upd)
                if start is None and c["channel"] == "熱門卡司":
                    # The permanent channel opens at launch (its notice gives no period).
                    start = {"at": vstarts[0][1], "clock": "UTC+8", "after_update": True}
                banners.append({
                    "notice": n["id"],
                    "channel": c["channel"],
                    "names": {"en": other["en-us"][i], "zh-tw": c["channel"], "ja": other["ja-jp"][i], "ko": other["ko-kr"][i]},
                    "kind": c["kind"],
                    "start": start,
                    "end": end,
                    "s": [e["name"] for e in c["s"]],
                    "a": [e["name"] for e in c["a"]],
                    # Enka ids of the featured entries (None: a name that matches nothing).
                    "s_ids": [ident(e["name"], c["kind"]) for e in c["s"]],
                    "a_ids": [ident(e["name"], c["kind"]) for e in c["a"]],
                })

    # --- Release of each agent and W-Engine.
    released: dict[str, dict] = {}

    def mark(kind: str, ident: str | None, version: str, at: str | None, clock: str | None, notice: int, how: str):
        if not ident:
            return
        key = f"{kind}:{ident}"
        if key in released:
            return
        if at and at > today:
            return
        released[key] = {"kind": kind, "id": int(ident), "version": version, "date": at[:10] if at else None,
                         "clock": clock, "notice": notice, "how": how}

    unresolved = []
    # Banners in time order: the first that features an entry and has begun releases it.
    for b in sorted(banners, key=lambda b: (b["start"] or {}).get("at") or "9999"):
        st = b["start"] or {}
        at = st.get("at")
        if not at or at > today:
            continue
        for name in b["s"] + b["a"]:
            ident = agent_id(name) if b["kind"] == "agent" else weapon_id(name)
            if ident is None:
                unresolved.append((b["notice"], name))
                continue
            mark("agent" if b["kind"] == "agent" else "w-engine", ident, version_at(at), at, st.get("clock"), b["notice"], "banner")

    # Entries a version notice adds that are obtained otherwise (events, gifts), once the update has happened.
    added_later = set()
    for v in versions:
        at = v["update"]["at"]
        for kind, key in (("agent", "agents"), ("w-engine", "w_engines")):
            for e in v["new"][key]:
                ident = agent_id(e["name"]) if kind == "agent" else weapon_id(e["name"])
                if ident is None:
                    unresolved.append((v["notice"], e["name"]))
                    continue
                if v["version"] != "1.0":
                    added_later.add(f"{kind}:{ident}")
                ob = e.get("obtain") or []
                # Obtained other than by a banner (an event, a login gift): released at the update.
                if any("頻道" not in o for o in ob) and at and at <= today:
                    mark(kind, ident, v["version"], at, "UTC+8", v["notice"], "update")

    # Items of the Signal Search channels open on the day of the gacha fetch (the official probability
    # page): the permanent channel and the S-Rank lists of the limited ones hold every standard entry.
    gday = sorted(p.name for p in (CACHE / "gacha").iterdir())[-1]
    for f in sorted((CACHE / "gacha" / gday).glob("*-zh-tw.json")):
        g = load(f)
        for k, items in g.items():
            if not (k.startswith("items_") or k.endswith("_customize_items")) or not items:
                continue
            for it in items:
                ident = str(it["origin_item_id"])
                kind = "agent" if ident in avatars else "w-engine" if ident in weapons else None
                if kind:
                    mark(kind, ident, "1.0", None, None, 0, f"pool:{gday}:{g['gacha_type']}")

    # W-Engines a version notice lists as the choices of the Battle Pass's (麗都城募) Great Builder's
    # Certificate (偉大建設者憑證), released at that version's update when nothing above released them.
    # The four editions list the same W-Engines in the same order, each as Enka's strings write it.
    pass_ids: dict[str, list[str]] = {}
    for v in versions:
        ids = []
        for name in nt.pass_w_engines(v["notice"]):
            ident = weapon_id(nt.NOTICE_SPELLING.get(name, name))
            if ident is None:
                sys.exit(f"notice {v['notice']}: Battle Pass W-Engine {name} matches no W-Engine in Enka's zh-tw strings")
            ids.append(ident)
        for l, ed in EDITIONS.items():
            listed = nt.pass_w_engines(v["notice"], ed)
            want = [locs[ENKA_LANG[l]][weapons[k]["ItemName"]] for k in ids]
            if listed != want:
                sys.exit(f"notice {v['notice']} ({ed}): Battle Pass W-Engines {listed}, Enka's names of the zh-tw list {want}")
        pass_ids[v["version"]] = ids
        at = v["update"]["at"]
        if ids and at and at <= today:
            for ident in ids:
                mark("w-engine", ident, None, None, None, v["notice"], "pass")

    # The version is the one whose notice adds the entry. Its date is the first banner featuring it
    # that started within that version, or the update itself when it is obtained otherwise; when the
    # archive holds neither, the date is unknown. An entry no notice from 1.1 on adds is from launch (1.0).
    adds = {}
    for v in versions:
        for kind, key in (("agent", "agents"), ("w-engine", "w_engines")):
            for e in v["new"][key]:
                ident = agent_id(e["name"]) if kind == "agent" else weapon_id(e["name"])
                if ident:
                    adds.setdefault(f"{kind}:{ident}", v)
    span = {ver: (at, vstarts[i + 1][1] if i + 1 < len(vstarts) else "9999") for i, (ver, at) in enumerate(vstarts)}
    for key, r in released.items():
        v = adds.get(key)
        if r["how"] == "pass" and not v:
            continue  # in the Battle Pass list only: no notice adds it by name, so version and date are unknown
        ver = v["version"] if v else "1.0"
        lo, hi = span[ver]
        if r["version"] != ver or not (r["date"] and lo[:10] <= r["date"] < hi[:10]):
            first = None
            for b in sorted(banners, key=lambda b: (b["start"] or {}).get("at") or "9999"):
                at = (b["start"] or {}).get("at")
                if not at or not (lo <= at < hi):
                    continue
                names = b["s"] + b["a"]
                ids = [agent_id(n) if b["kind"] == "agent" else weapon_id(n) for n in names]
                if r["kind"] == ("agent" if b["kind"] == "agent" else "w-engine") and str(r["id"]) in ids:
                    first = b
                    break
            if first:
                r.update({"version": ver, "date": first["start"]["at"][:10], "clock": first["start"]["clock"], "notice": first["notice"], "how": "banner"})
            elif v and any("頻道" not in o for o in next(e for e in v["new"]["agents" if r["kind"] == "agent" else "w_engines"] if (agent_id(e["name"]) if r["kind"] == "agent" else weapon_id(e["name"])) == str(r["id"]))["obtain"]):
                r.update({"version": ver, "date": v["update"]["at"][:10], "clock": "UTC+8", "notice": v["notice"], "how": "update"})
            else:
                r.update({"version": ver, "date": None, "clock": None, "how": "launch" if not v else "version"})
    for b in banners:
        if b["kind"] == "agent" and not b["s"] and b["channel"] not in ("卓越搭檔",):
            print("banner without an S-Rank entry:", b["notice"], b["channel"], file=sys.stderr)

    if unresolved:
        print("unresolved names:", sorted(set(n for _, n in unresolved)), file=sys.stderr)

    # The records keep only released entries (fail closed): a version notice also names entries
    # that open later in that version, and Bangboo are out of scope.
    for v in versions:
        v["new"].pop("bangboo", None)
        for kind, key in (("agent", "agents"), ("w-engine", "w_engines")):
            keep = []
            for e in v["new"][key]:
                ident = agent_id(e["name"]) if kind == "agent" else weapon_id(e["name"])
                if ident and f"{kind}:{ident}" in released:
                    keep.append({"id": int(ident), **e})
            v["new"][key] = keep
        ids = [int(i) for i in pass_ids.get(v["version"], []) if f"w-engine:{i}" in released]
        if ids:
            v["pass_w_engines"] = ids
    banners = [b for b in banners if all(f"agent:{i}" in released for i in b["s_ids"] + b["a_ids"] if b["kind"] == "agent")
               and all(f"w-engine:{i}" in released for i in b["s_ids"] + b["a_ids"] if b["kind"] != "agent")]

    out = {
        "released.json": {"today": today[:10], "entries": sorted(released.values(), key=lambda r: (r["kind"], r["id"]))},
        "versions.json": versions,
        "banners.json": banners,
    }
    if check:
        bad = [f for f, data in out.items() if load(REC / f) != data]
        if bad:
            print("differs:", bad)
            return 1
        return 0
    for f, data in out.items():
        (REC / f).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ag = [r for r in released.values() if r["kind"] == "agent"]
    print(f"released: {len(ag)} agents, {len(released) - len(ag)} W-Engines; versions {len(versions)}; banners {len(banners)}")
    missing = [locs["en"][v["Name"]] for k, v in avatars.items() if f"agent:{k}" not in released]
    print("agents in Enka not released by the notices:", missing)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
