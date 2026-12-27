"""Write records/agents.json, records/w-engines.json and records/drive-discs.json from Enka's store
files, the official site's character and faction lists and records/released.json.

  uv run --with opencc-python-reimplemented python3 -I pipeline/build_entities.py

Only released entries are written (AGENTS.md). Base stats follow Enka's formula
(docs/zzz/api.md, Formulas, Agent Stats): base + growth x (level - 1) / 10000 + promotion
bonus + core skill bonus, each part floored. Level 60 means promotion 6 and core skill F (6).
An agent's `by_promotion` holds Base HP, ATK and DEF at the first and last level of each
promotion without core skill enhancements, and `core` what each of the six enhancements adds
(the store's values are cumulative). A W-Engine's `base` is its base stat with the property id the store
gives (Base ATK, or Base DEF on Armorer W-Engines; the script stops at any other), and `lv60` its base stat
and advanced stat at level 60 after the fifth modification, by the Approximate W-Engine formula of the same document,
floored; the script stops when cache/enka/<commit>/api.md no longer gives these formulas.
"""

import json
import math
from decimal import Decimal
import re
import sys
from pathlib import Path

import opencc

sys.path.insert(0, str(Path(__file__).resolve().parent))
import news  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REC = ROOT / "records"
CACHE = ROOT / "cache"
PINS = json.loads((REC / "pins.json").read_text(encoding="utf-8"))
ENKA = CACHE / "enka" / PINS["enka"]["commit"]
OFFICIAL = CACHE / "official"
EDITIONS = {"en": "en-us", "zh-tw": "zh-tw", "ja": "ja-jp", "ko": "ko-kr"}
# The character list is also read in the global site's zh-cn edition, for the agents' introductions.
INTRO_EDITIONS = {**EDITIONS, "zh-cn": "zh-cn"}
LANGS = ["en", "zh-tw", "zh-cn", "ja", "ko"]
T2S = opencc.OpenCC("tw2s")

# Property ids (Enka property.json / locs): HP, ATK, DEF, Impact, CRIT Rate, CRIT DMG,
# Anomaly Mastery, Anomaly Proficiency, PEN Ratio, Energy Regen.
STATS = {"hp": "11101", "atk": "12101", "def": "13101", "impact": "12201", "crit_rate": "20101",
         "crit_dmg": "21101", "anomaly_mastery": "31401", "anomaly_proficiency": "31201",
         "pen_ratio": "23101", "energy_regen": "30501"}


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower().replace("&", " and ")).strip("-")


def stat(av: dict, pid: str, level: int, promotion: int, core: int) -> int | None:
    base = av["BaseProps"].get(pid)
    if base is None:
        return None
    growth = math.floor(av.get("GrowthProps", {}).get(pid, 0) * (level - 1) / 10000)
    promo = av["PromotionProps"][promotion - 1].get(pid, 0) if promotion >= 1 else 0
    core_v = av["CoreEnhancementProps"][core].get(pid, 0) if av.get("CoreEnhancementProps") else 0
    return base + growth + promo + core_v


# docs/zzz/api.md, Formulas, Approximate, W-Engine: the two lines the Lv. 60 values follow.
W_MAIN = "MainStat.PropertyValue * (1 + 0.1568166666666667 * Level + 0.8922 * BreakLevel)"
W_SECONDARY = "SecondaryStat.PropertyValue * (1 + 0.3 * BreakLevel)"
# Steel Cushion (14102), the worked example of the same document: 684 ATK and 2400 (CRIT Rate 24%).
W_EXAMPLE = (14102, 684, 2400)
# Promotion steps: (level, promotion). Promotion n holds levels 10(n-1) to 10n; promotion 1 adds nothing.
PROMOTION_ROWS = [(1, 1), (10, 1), (10, 2), (20, 2), (20, 3), (30, 3), (30, 4), (40, 4), (40, 5), (50, 5), (50, 6), (60, 6)]
BASE_STATS = {"hp": "11101", "atk": "12101", "def": "13101"}
# The base stats (MainStat.PropertyId) a W-Engine is known to have: Base ATK and Base DEF.
W_BASE = (12101, 13101)


def w_engine_lv60(w: dict, level: int = 60, modification: int = 5) -> tuple[int, int]:
    """Base stat and advanced stat by the Approximate formula, floored (decimal arithmetic, so that
    a product that is a whole number is not floored one below by binary rounding)."""
    main = Decimal(w["MainStat"]["PropertyValue"]) * (1 + Decimal("0.1568166666666667") * level + Decimal("0.8922") * modification)
    sec = Decimal(w["SecondaryStat"]["PropertyValue"]) * (1 + Decimal("0.3") * modification)
    return math.floor(main), math.floor(sec)


def by_promotion(av: dict) -> list[dict]:
    rows = []
    for level, promo in PROMOTION_ROWS:
        row = {"level": level, "promotion": promo}
        for s, pid in BASE_STATS.items():
            row[s] = stat(av, pid, level, promo, 0)
        rows.append(row)
    return rows


def core_steps(av: dict) -> list[dict]:
    """What each of the six core skill enhancements adds, and the running total (store values)."""
    cep = av.get("CoreEnhancementProps") or []
    out = []
    for i in range(1, len(cep)):
        out.append({"step": i, "adds": {p: v - cep[i - 1].get(p, 0) for p, v in cep[i].items()},
                    "total": dict(cep[i])})
    return out


def main() -> int:
    api = (ENKA / "api.md").read_text(encoding="utf-8")
    for line in (W_MAIN, W_SECONDARY):
        if line not in api:
            sys.exit(f"docs/zzz/api.md at the pin no longer gives: {line}")
    locs = load(ENKA / "locs.json")
    avatars = load(ENKA / "avatars.json")
    weapons = load(ENKA / "weapons.json")
    equips = load(ENKA / "equipments.json")
    released = load(REC / "released.json")["entries"]
    rel = {(e["kind"], str(e["id"])): e for e in released}

    def loc(key: str) -> dict:
        return {l: locs[l].get(key, "") for l in LANGS}

    # Official characters, matched to Enka ids by the English name.
    chars = {l: load(OFFICIAL / f"characters-{e}.json") for l, e in INTRO_EDITIONS.items()}
    factions = {l: load(OFFICIAL / f"factions-{e}.json") for l, e in EDITIONS.items()}
    faction_by_channel = {}
    for l, items in factions.items():
        for f in items:
            ext = json.loads(f["sExt"])
            ch = ext.get("camp-channel")
            if ch:
                name = ext.get("camp-name") or f["sTitle"].strip()
                faction_by_channel.setdefault(ch, {})[l] = re.sub(r"\s*<br\s*/?>\s*", " ", name).strip()
    en_short = {locs["en"][v["Name"]].lower(): k for k, v in avatars.items()}
    alias = {"neko": "1021", "eleven": "1041", "nekomiya mana": "1021"}

    def match(name_en: str) -> str | None:
        n = name_en.strip().lower()
        if n in alias:
            return alias[n]
        if n in en_short:
            return en_short[n]
        # Given name first (Ellen Joe) or family name first (Komano Manato).
        for part in (n.split(" ")[0], n.split(" ")[-1]):
            hits = [k for s, k in en_short.items() if s == part or s.split(" ")[0] == part]
            if len(hits) == 1:
                return hits[0]
        return None

    official = {}
    for x in chars["en"]:
        ext = json.loads(x["sExt"])
        k = match(ext.get("chara-name-en") or ext.get("chara-name") or "")
        if k:
            official[k] = x["iInfoId"]

    def official_entry(k: str, lang: str) -> dict | None:
        iid = official.get(k)
        return next((x for x in chars[lang] if x["iInfoId"] == iid), None) if iid else None

    # Names of the agents and W-Engines that are not released, in every language: an introduction that
    # names one is left out whole (a quotation is not cut), as no page names an unreleased entry.
    unreleased = {n for kind, store in (("agent", avatars), ("w-engine", weapons)) for k, v in store.items()
                  if (kind, k) not in rel for n in loc(v.get("Name") or v.get("ItemName")).values() if len(n) >= 2}
    left_out = []

    agents = []
    for k, av in avatars.items():
        r = rel.get(("agent", k))
        if not r:
            continue
        short = loc(av["Name"])
        full = {}
        vas = {}
        faction = None
        art = None
        for l in EDITIONS:
            x = official_entry(k, l)
            if not x:
                continue
            ext = json.loads(x["sExt"])
            full[l] = (ext.get("chara-name") or "").strip()
            for i in (1, 2):
                name, lang = ext.get(f"chara-cv{i}-name", "").strip(), ext.get(f"chara-cv{i}-lang", "").strip()
                if name:
                    vas.setdefault(l, []).append({"lang": lang, "name": name})
            if faction is None and x["sChanId"]:
                faction = x["sChanId"][0]
            if art is None:
                img = (ext.get("new-chara-cover-inner") or ext.get("chara-cover-inner") or [])
                if img:
                    art = {"url": img[0]["url"], "official_id": x["iInfoId"]}
        # The introduction and the line, as each edition gives them (HTML), in all five editions or none.
        intro = {}
        for l in INTRO_EDITIONS:
            x = official_entry(k, l)
            if x and x["sContent"].strip():
                intro[l] = {"line": json.loads(x["sExt"]).get("chara-line", "").strip(), "html": x["sContent"]}
        if intro and len(intro) != len(INTRO_EDITIONS):
            sys.exit(f"{short['en']}: introduction only in {sorted(intro)}")
        named = sorted({n for x in intro.values() for n in unreleased if n in x["line"] + x["html"]})
        if named:
            left_out.append((short["en"], named))
            intro = {}
        if full.get("zh-tw") and T2S.convert(short["zh-tw"]) == short["zh-cn"]:
            full["zh-cn"] = T2S.convert(full["zh-tw"])
        weapon = str(av.get("WeaponId"))
        lv = lambda level, promo, core: {s: stat(av, pid, level, promo, core) for s, pid in STATS.items() if stat(av, pid, level, promo, core) is not None}
        agents.append({
            "id": int(k),
            "slug": slugify(short["en"]),
            "rarity": {4: "S", 3: "A"}[av["Rarity"]],
            "specialty": av["ProfessionType"],
            "attribute": av["ElementTypes"][-1],
            "attribute_form": av["ElementTypes"][0] if len(av["ElementTypes"]) > 1 else None,
            "name": short,
            "full_name": full,
            "faction": faction_by_channel.get(faction) if faction else None,
            "faction_channel": faction,
            "voice": vas,
            "signature_w_engine": int(weapon) if ("w-engine", weapon) in rel else None,
            "stats": {"lv1": lv(1, 0, 0), "lv60": lv(60, 6, 6)},
            "by_promotion": by_promotion(av),
            "core": core_steps(av),
            "release": {k2: r[k2] for k2 in ("version", "date", "clock", "notice")},
            "art": art,
            "intro": intro or None,
        })
    for a in agents:
        # The table by promotion and the core skill steps add up to the Lv. 1 and Lv. 60 rows.
        first, last = a["by_promotion"][0], a["by_promotion"][-1]
        total = a["core"][-1]["total"] if a["core"] else {}
        for s_, pid in BASE_STATS.items():
            if first[s_] != a["stats"]["lv1"][s_] or last[s_] + total.get(pid, 0) != a["stats"]["lv60"][s_]:
                sys.exit(f"{a['name']['en']}: {s_} by promotion does not add up to the Lv. 1 / Lv. 60 values")
    agents.sort(key=lambda a: (tuple(int(x) for x in a["release"]["version"].split(".")), a["release"]["date"] or "", a["id"]))

    # Birthdays, official videos and Agent Records from the news channel (pipeline/news.py), in five editions.
    news_items = {k: load(OFFICIAL / f"news-{e}.json") for k, e in news.EDITIONS.items()}
    official_names = {(json.loads(x["sExt"]).get(f) or "").strip().lower() for x in chars["en"] for f in ("chara-name-en", "chara-name")}
    official_names |= {locs["en"].get(v["Name"], "").lower() for v in avatars.values()}
    official_names.discard("")
    birthdays, videos, records, news_left_out = news.posts(news_items, agents, unreleased, official_names)
    for a in agents:
        a["birthday"] = birthdays.get(a["id"])
        a["videos"] = videos.get(a["id"], [])
        a["record"] = records.get(a["id"])

    sig = {a["signature_w_engine"]: a["id"] for a in agents if a["signature_w_engine"]}
    wengines = []
    for k, w in weapons.items():
        r = rel.get(("w-engine", k))
        if not r:
            continue
        base = w["MainStat"]["PropertyId"]
        if base not in W_BASE:
            sys.exit(f"W-Engine {k}: base stat property {base} is not one of {W_BASE}; read what it is in the game before adding it")
        wengines.append({
            "id": int(k),
            "name": loc(w["ItemName"]),
            "rarity": {4: "S", 3: "A", 2: "B"}[w["Rarity"]],
            "specialty": w["ProfessionType"],
            "base": {"property": base, "value": w["MainStat"]["PropertyValue"]},
            "secondary": {"property": w["SecondaryStat"]["PropertyId"], "value": w["SecondaryStat"]["PropertyValue"]},
            "lv60": dict(zip(("base", "secondary"), w_engine_lv60(w))),
            "signature_of": sig.get(int(k)),
            "release": {k2: r[k2] for k2 in ("version", "date", "clock", "notice")},
        })
    wengines.sort(key=lambda w: ("SAB".index(w["rarity"]), w["id"]))
    wid, atk, sec = W_EXAMPLE
    if w_engine_lv60(weapons[str(wid)]) != (atk, sec):
        sys.exit(f"W-Engine {wid}: the formula gives {w_engine_lv60(weapons[str(wid)])}, the document's example {(atk, sec)}")
    print(f"W-Engine {wid} at Lv. 60, modification 5: ATK {atk}, advanced stat {sec} (the document's example)")

    discs = []
    for k, s in equips["Suits"].items():
        discs.append({"id": int(k), "name": loc(s["Name"]), "set_bonus_2": [{"property": int(p), "value": v} for p, v in s["SetBonusProps"].items()]})
    discs.sort(key=lambda d: d["id"])

    for name, data in (("agents.json", agents), ("w-engines.json", wengines), ("drive-discs.json", discs)):
        (REC / name).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"agents {len(agents)}, W-Engines {len(wengines)}, Drive Disc sets {len(discs)}")
    print("no official entry:", [a["name"]["en"] for a in agents if not a["full_name"]])
    print("no introduction:", [a["name"]["en"] for a in agents if not a["intro"]])
    print("introduction left out, names an unreleased entry:", left_out)
    print("no birthday post:", [a["name"]["en"] for a in agents if not a["birthday"]])
    print("videos:", sum(len(a["videos"]) for a in agents), "for", sum(bool(a["videos"]) for a in agents), "agents")
    print("Agent Records:", sum(bool(a["record"]) for a in agents), "agents; none for", [a["name"]["en"] for a in agents if not a["record"]])
    print("news post left out (names an unreleased entry, or a name no official post ties to an agent):", news_left_out)
    print("no faction:", sorted({(a["name"]["en"], a["faction_channel"]) for a in agents if not a["faction"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
