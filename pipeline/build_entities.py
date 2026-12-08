"""Write records/agents.json, records/w-engines.json and records/drive-discs.json from Enka's store
files, the official site's character and faction lists and records/released.json.

  uv run --with opencc-python-reimplemented python3 -I pipeline/build_entities.py

Only released entries are written (AGENTS.md). Base stats follow Enka's formula
(docs/zzz/api.md, Formulas, Agent Stats): base + growth x (level - 1) / 10000 + promotion
bonus + core skill bonus, each part floored. Level 60 means promotion 6 and core skill F (6).
"""

import json
import math
import re
import sys
from pathlib import Path

import opencc

ROOT = Path(__file__).resolve().parent.parent
REC = ROOT / "records"
CACHE = ROOT / "cache"
PINS = json.loads((REC / "pins.json").read_text(encoding="utf-8"))
ENKA = CACHE / "enka" / PINS["enka"]["commit"]
OFFICIAL = CACHE / "official"
EDITIONS = {"en": "en-us", "zh-tw": "zh-tw", "ja": "ja-jp", "ko": "ko-kr"}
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


def main() -> int:
    locs = load(ENKA / "locs.json")
    avatars = load(ENKA / "avatars.json")
    weapons = load(ENKA / "weapons.json")
    equips = load(ENKA / "equipments.json")
    released = load(REC / "released.json")["entries"]
    rel = {(e["kind"], str(e["id"])): e for e in released}

    def loc(key: str) -> dict:
        return {l: locs[l].get(key, "") for l in LANGS}

    # Official characters, matched to Enka ids by the English name.
    chars = {l: load(OFFICIAL / f"characters-{e}.json") for l, e in EDITIONS.items()}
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
            "release": {k2: r[k2] for k2 in ("version", "date", "clock", "notice")},
            "art": art,
        })
    agents.sort(key=lambda a: (tuple(int(x) for x in a["release"]["version"].split(".")), a["release"]["date"] or "", a["id"]))

    sig = {a["signature_w_engine"]: a["id"] for a in agents if a["signature_w_engine"]}
    wengines = []
    for k, w in weapons.items():
        r = rel.get(("w-engine", k))
        if not r:
            continue
        wengines.append({
            "id": int(k),
            "name": loc(w["ItemName"]),
            "rarity": {4: "S", 3: "A", 2: "B"}[w["Rarity"]],
            "specialty": w["ProfessionType"],
            "base_atk": w["MainStat"]["PropertyValue"],
            "secondary": {"property": w["SecondaryStat"]["PropertyId"], "value": w["SecondaryStat"]["PropertyValue"]},
            "signature_of": sig.get(int(k)),
            "release": {k2: r[k2] for k2 in ("version", "date", "clock", "notice")},
        })
    wengines.sort(key=lambda w: ("SAB".index(w["rarity"]), w["id"]))

    discs = []
    for k, s in equips["Suits"].items():
        discs.append({"id": int(k), "name": loc(s["Name"]), "set_bonus_2": [{"property": int(p), "value": v} for p, v in s["SetBonusProps"].items()]})
    discs.sort(key=lambda d: d["id"])

    for name, data in (("agents.json", agents), ("w-engines.json", wengines), ("drive-discs.json", discs)):
        (REC / name).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"agents {len(agents)}, W-Engines {len(wengines)}, Drive Disc sets {len(discs)}")
    print("no official entry:", [a["name"]["en"] for a in agents if not a["full_name"]])
    print("no faction:", sorted({(a["name"]["en"], a["faction_channel"]) for a in agents if not a["faction"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
