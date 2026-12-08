"""Write records/glossary.json: the game's terms and currencies with their names in English,
Traditional Chinese, Simplified Chinese, Japanese and Korean, and where each name was read.

  uv run -q --with opencc-python-reimplemented python3 -I pipeline/build_glossary.py [--check]

Each name below is checked against a source in that edition, and the record says which:
  enka:<key>                 Enka's locs.json at the pinned commit (all five editions)
  notice:<id>:<edition>      the first cached official notice whose text holds the name
  gacha:<type>:<edition>     the official Signal Search details (cache/gacha/<TODAY>/): 1001, 2001,
                             3001 or 5001 (zh-cn: the stable, exclusive, W-Engine and Bangboo channels)
  converted                  Simplified only: the Traditional name through the site's conversion
                             (scripts/to-zh-cn.py: its wording list, then OpenCC tw2s)
A name no source holds stops the script. Simplified names come from Enka's zh-cn strings or the
channels' zh-cn editions; any other is converted, and left out (null) when it holds a word that
the zh-cn edition writes differently (DIFFERS) and no zh-cn edition gives it. Nothing here is translated by hand: every
name is the edition's own. --check exits 1 when the record would change.
"""

import glob
import html
import json
import os
import re
import sys
from pathlib import Path

import opencc

ROOT = Path(__file__).resolve().parent.parent
REC = ROOT / "records"
PINS = json.loads((REC / "pins.json").read_text(encoding="utf-8"))
ENKA = ROOT / "cache" / "enka" / PINS["enka"]["commit"]
NOTICES = ROOT / "cache" / "notices"
TODAY = "2026-12-08"
GACHA = ROOT / "cache" / "gacha" / TODAY
EDITIONS = {"en": "en-us", "zh-tw": "zh-tw", "ja": "ja-jp", "ko": "ko-kr"}
LANGS = ["en", "zh-tw", "zh-cn", "ja", "ko"]
T2S = opencc.OpenCC("tw2s")
TERMS = json.loads((REC / "terms.json").read_text(encoding="utf-8"))
# Channels whose Signal Search details are read in their zh-cn edition too (pipeline/fetch.py GACHA_ZH_CN).
CN_CHANNELS = (1001, 2001, 3001, 5001)

# Words the zh-cn edition writes otherwise than the conversion of the zh-tw word, read from the two
# editions of the channels' details (邦布頻道 / 邦布频段, S級訊號 / S级信号, 訊源清單 / 信源清单);
# scripts/to-zh-cn.py applies the same words (GAME_TERMS).
DIFFERS = {"頻道": "频段", "訊號": "信号", "訊源": "信源"}
# The site's wording list for Simplified pages (scripts/to-zh-cn.py VOC), applied before OpenCC.
VOC = [("驅動光碟", "驱动盘")]

# (group, key, names in en / zh-tw / ja / ko, how to read them). `enka` names a locs.json key:
# all five names come from it. `cn` gives a Simplified name to look for in the Bangboo channel's
# zh-cn edition; `cn_enka` an Enka key whose zh-cn string starts with the converted name.
# `tag` matches the name only inside a notice's bracketed tag, "(Ice - Anomaly)".
SPEC = [
    # Signal Search and currencies
    ("search", "signal-search", TERMS["noun"]["search"], {"cn": "调频"}),
    ("search", "exclusive-channel", TERMS["noun"]["exclusive"], {"cn": "独家频段"}),
    ("search", "w-engine-channel", TERMS["noun"]["w_channel"], {"cn": "音擎频段"}),
    ("search", "stable-channel", TERMS["noun"]["stable"], {"cn": "常驻频段"}),
    ("search", "bangboo-channel", {"en": "Bangboo Channel", "zh-tw": "邦布頻道", "ja": "ボンプチャンネル", "ko": "Bangboo 채널"}, {"cn": "邦布频段"}),
    ("search", "polychrome", {"en": "Polychrome", "zh-tw": "菲林", "ja": "ポリクローム", "ko": "폴리크롬"}, {}),
    ("search", "monochrome", {"en": "Monochrome", "zh-tw": "菲林底片", "ja": "モノクローム", "ko": "모노크롬"}, {}),
    ("search", "master-tape", {"en": "Master Tape", "zh-tw": "原裝母帶", "ja": "未加工マスターテープ", "ko": "오리지널 마스터 테이프"}, {}),
    ("search", "encrypted-master-tape", {"en": "Encrypted Master Tape", "zh-tw": "加密母帶", "ja": "暗号化マスターテープ", "ko": "기밀 마스터 테이프"}, {}),
    ("search", "boopon", {"en": "Boopon", "zh-tw": "邦布券", "ja": "ボンプチケット", "ko": "Bangboo 티켓"}, {"cn": "邦布券"}),
    ("search", "bangbuck", {"en": "Bangbuck", "zh-tw": "邦布幣", "ja": "ボンプコイン", "ko": "Bangboo 코인"}, {"cn": "邦布币"}),
    ("search", "residual-signal", {"en": "Residual Signal", "zh-tw": "訊號餘波", "ja": "余波シグナル", "ko": "잔류 신호"}, {"cn": "信号余波"}),
    ("search", "fading-signal", {"en": "Fading Signal", "zh-tw": "訊號殘響", "ja": "残響シグナル", "ko": "잔향 신호"}, {"cn": "信号残响"}),
    ("search", "denny", {"en": "Denny", "zh-tw": "丁尼", "ja": "ディニー", "ko": "데니"}, {}),
    # Agents, gear and the world
    ("game", "agent", TERMS["noun"]["agent"], {}),
    ("game", "proxy", {"en": "Proxy", "zh-tw": "繩匠", "ja": "プロキシ", "ko": "로프꾼"}, {"cn": "绳匠"}),
    ("game", "inter-knot-level", {"en": "Inter-Knot Level", "zh-tw": "繩網等級", "ja": "インターノットレベル", "ko": "로프넷 레벨"}, {}),
    ("game", "core-skill", {"en": "Core Skill", "zh-tw": "核心技", "ja": "コアスキル", "ko": "핵심 스킬"}, {}),
    ("game", "mindscape-cinema", {"en": "Mindscape Cinema", "zh-tw": "意象影畫", "ja": "心象映画", "ko": "형상 시네마"}, {}),
    ("game", "w-engine", TERMS["noun"]["w_engine"], {}),
    ("game", "drive-disc", TERMS["noun"]["drive_disc"], {}),
    # The Korean notices and channel details write 「Bangboo」, not records/terms.json's 방부.
    ("game", "bangboo", TERMS["noun"]["bangboo"], {"cn": "邦布"}),
    ("game", "hollow", {"en": "Hollow", "zh-tw": "空洞", "ja": "ホロウ", "ko": "공동"}, {}),
    # Stats (Enka's strings in all five editions)
    ("stat", "hp", None, {"enka": "HpMax"}),
    ("stat", "atk", None, {"enka": "Atk"}),
    ("stat", "def", None, {"enka": "Def"}),
    ("stat", "impact", None, {"enka": "BreakStun"}),
    ("stat", "crit-rate", None, {"enka": "Crit"}),
    ("stat", "crit-dmg", None, {"enka": "CritDmg"}),
    ("stat", "anomaly-mastery", None, {"enka": "ElementAbnormalPower"}),
    ("stat", "anomaly-proficiency", None, {"enka": "ElementMystery"}),
    ("stat", "pen-ratio", None, {"enka": "PenRatio"}),
    ("stat", "energy-regen", None, {"enka": "SpRecover"}),
]
ENKA_ATTR = {"Physics": "AddedDamageRatio_Physics", "Fire": "AddedDamageRatio_Fire", "Ice": "AddedDamageRatio_Ice",
             "Elec": "AddedDamageRatio_Elec", "Ether": "AddedDamageRatio_Ether", "Wind": "AddedDamageRatio_Wind"}
for k, v in TERMS["attribute"].items():
    SPEC.append(("attribute", k.lower(), v, {"tag": True, **({"cn_enka": ENKA_ATTR[k]} if k in ENKA_ATTR else {})}))
for k, v in TERMS["attribute_form"].items():
    SPEC.append(("attribute_form", k.lower(), {l: v[l] for l in EDITIONS}, {"tag": True}))
for k, v in TERMS["specialty"].items():
    SPEC.append(("specialty", k.lower(), v, {"tag": True}))


def plain(content: str) -> str:
    t = re.sub(r"<[^>]+>", "\n", content)
    return html.unescape(t).replace("\xa0", " ")


def notice_texts(edition: str) -> list[tuple[int, str]]:
    """The version and banner notices of records/notices.json (not every cached notice: the cache also
    holds event notices that other records read)."""
    listed = {n["id"] for n in json.loads((REC / "notices.json").read_text(encoding="utf-8"))}
    out = []
    for f in sorted(glob.glob(str(NOTICES / f"*-{edition}.json")), key=lambda p: int(os.path.basename(p).split("-")[0])):
        if int(os.path.basename(f).split("-")[0]) not in listed:
            continue
        d = json.loads(Path(f).read_text(encoding="utf-8"))
        out.append((int(os.path.basename(f).split("-")[0]), plain(d.get("sContent", ""))))
    return out


def gacha_text(gtype: int, edition: str) -> str:
    p = GACHA / f"{gtype}-{edition}.json"
    if not p.exists():
        return ""
    d = json.loads(p.read_text(encoding="utf-8"))
    d = d.get("data", d)
    return plain(d.get("content", ""))


def found(name: str, text: str, tag: bool) -> bool:
    if not tag:
        return name in text
    edge = r"(?<![A-Za-z])" + re.escape(name) + r"(?![A-Za-z])"
    return re.search(r"[（(][^()（）\n]*" + edge + r"[^()（）\n]*[)）]", text) is not None


def convert(tw: str) -> str:
    for a, b in VOC:
        tw = tw.replace(a, b)
    return T2S.convert(tw)


def main(argv) -> int:
    locs = json.loads((ENKA / "locs.json").read_text(encoding="utf-8"))
    texts = {l: notice_texts(e) for l, e in EDITIONS.items()}
    cn_texts = {g: gacha_text(g, "zh-cn") for g in CN_CHANNELS}
    gone = [g for g, t in cn_texts.items() if not t]
    if gone:
        sys.exit(f"no zh-cn Signal Search details of channel(s) {gone} in {GACHA}: run python3 -I pipeline/fetch.py gacha")
    out, missing = [], []
    for group, key, names, how in SPEC:
        names = dict(names) if names else {}
        read = {}
        if "enka" in how:
            for l in LANGS:
                names[l] = locs[l][how["enka"]].replace("\xa0", " ")
                read[l] = f"enka:{how['enka']}"
        else:
            for l, e in EDITIONS.items():
                n = names[l]
                hit = next((nid for nid, t in texts[l] if found(n, t, how.get("tag"))), None)
                if hit is not None:
                    read[l] = f"notice:{hit}:{e}"
                    continue
                g = next((g for g in CN_CHANNELS if found(n, gacha_text(g, e), how.get("tag"))), None)
                if g:
                    read[l] = f"gacha:{g}:{e}"
                else:
                    missing.append(f"{key} {l}: {n}")
            cn = how.get("cn")
            conv = convert(names["zh-tw"])
            if cn:
                g = next((g for g, t in cn_texts.items() if cn in t), None)
                if g is None:
                    missing.append(f"{key} zh-cn: {cn} (channel details, zh-cn edition)")
                names["zh-cn"], read["zh-cn"] = cn, f"gacha:{g}:zh-cn"
            elif how.get("cn_enka") and locs["zh-cn"][how["cn_enka"]].startswith(conv):
                names["zh-cn"], read["zh-cn"] = conv, f"enka:{how['cn_enka']}"
            elif any(w in names["zh-tw"] for w in DIFFERS):
                names["zh-cn"], read["zh-cn"] = None, None
            else:
                names["zh-cn"], read["zh-cn"] = conv, "converted"
        out.append({"group": group, "key": key, "names": {l: names.get(l) for l in LANGS}, "read": {l: read.get(l) for l in LANGS}})
    if missing:
        sys.exit("names no source holds:\n  " + "\n  ".join(missing))
    record = {
        "_about": {
            "source": "pipeline/build_glossary.py: each name checked against a source in its edition.",
            "read": "enka:<locs.json key> | notice:<id>:<edition> (first cached notice holding the name) | gacha:<type>:<edition> (Signal Search details, read " + TODAY + ") | converted (Simplified from the zh-tw name by the site's conversion) | null (no name: the zh-cn edition writes a word of it otherwise, " + ", ".join(f"{a} / {b}" for a, b in DIFFERS.items()) + ")",
            "groups": "search: Signal Search and currencies; game: agents, gear and the world; stat; attribute; attribute_form; specialty",
        },
        "terms": out,
    }
    text = json.dumps(record, ensure_ascii=False, indent=1) + "\n"
    path = REC / "glossary.json"
    if "--check" in argv:
        return 0 if path.exists() and path.read_text(encoding="utf-8") == text else 1
    path.write_text(text, encoding="utf-8")
    per = {l: sum(1 for t in out if t["names"][l]) for l in LANGS}
    conv = sum(1 for t in out if t["read"]["zh-cn"] == "converted")
    print(f"terms {len(out)}; names per edition {per}; Simplified converted {conv}, left out {len(out) - per['zh-cn']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
