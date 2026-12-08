"""Write records/version-content.json and records/bangboo.json from the version update notices
(their "[New Content]" part, four editions) and the Bangboo channel's Signal Search details.

  uv run -q --with opencc-python-reimplemented python3 -I pipeline/build_version_content.py
  ... build_version_content.py --check   # rebuild in memory, exit 1 when a record would change
  ... build_version_content.py --show 1.1 2.0   # print what was read for those versions, side by side

Each notice's "[New Content]" part (an h3) holds numbered sections (h4): new agents, W-Engines,
Bangboo, story, areas, outfits, events, gameplay, systems, other content. The four editions have the
same sections in the same order and, within a section, the same items: the editions are aligned by
section and item position, and the script stops when a count differs. Facts only are kept (names,
ranks, versions, requirements, prices, where a set drops); descriptions, events, compensation,
adjustments and sale periods are left out.

Released only (AGENTS.md): an entry that names an agent or W-Engine absent from
records/released.json is dropped (an outfit, an agent story, a stable channel addition), and the
script stops when a written string names such an entry.
"""

import html
import json
import re
import sys
from pathlib import Path

import opencc

ROOT = Path(__file__).resolve().parent.parent
REC = ROOT / "records"
CACHE = ROOT / "cache"
NOTICES = CACHE / "notices"
PINS = json.loads((REC / "pins.json").read_text(encoding="utf-8"))
ENKA = CACHE / "enka" / PINS["enka"]["commit"]
EDS = {"en": "en-us", "zh-tw": "zh-tw", "ja": "ja-jp", "ko": "ko-kr"}
LANGS = list(EDS)
T2S = opencc.OpenCC("tw2s")
BANGBOO_CHANNEL = 5001
LAUNCH_BANGBOO_NOTICE = 124563  # 「卓越搭檔」調頻說明, 2024-07-03: the launch channel's S-Rank Bangboo


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


class Stop(Exception):
    pass


def stop(msg: str):
    raise Stop(msg)


# --- Notice text ------------------------------------------------------------------------

def blocks(nid: int, ed: str) -> list[tuple[str, str]]:
    """(tag, text) of each paragraph, heading or line of a notice. Some notices leave <p> open,
    so a block ends where the next one starts."""
    c = load(NOTICES / f"{nid}-{ed}.json")["sContent"]
    out = []
    for m in re.finditer(r"<(h\d|p|li|div|td)\b[^>]*>(.*?)(?=<(?:h\d|p|li|div|td)\b|$)", c, re.S):
        for t in re.split(r"<br\s*/?>", m.group(2)):
            t = re.sub(r"<[^>]+>", "", t)
            t = html.unescape(t).replace("\xa0", " ").replace("​", "").strip()
            if t:
                out.append((m.group(1), t))
    return out


def notice_text(nid: int, ed: str) -> str:
    return "\n".join(t for _, t in blocks(nid, ed))


# The item of a systems section that adds the outfit system (1.5): its outfits are listed in it.
OUTFIT_SYSTEM = {"en": re.compile(r"New System: Outfit"), "zh-tw": re.compile(r"時裝系統"),
                 "ja": re.compile(r"コスチュームシステム"), "ko": re.compile(r"코스튬 시스템")}


NEW_CONTENT = re.compile(r"New Content|全新內容|新コンテンツ|신규 콘텐츠")


def sections(nid: int, ed: str) -> list[tuple[str, list[str]]]:
    b = blocks(nid, ed)
    i = next((k for k, (tag, t) in enumerate(b) if tag == "h3" and NEW_CONTENT.search(t)), None)
    if i is None:
        return []
    j = next((k for k in range(i + 1, len(b)) if b[k][0] == "h3"), len(b))
    secs: list[tuple[str, list[str]]] = []
    for tag, t in b[i + 1: j]:
        if tag == "h4":
            secs.append((t, []))
        elif secs:
            secs[-1][1].append(t)
    return secs


# Section kind from its heading, in the zh-tw and en editions (they must agree).
KIND_ZH = [("agents", r"角色|代理人"), ("w_engines", r"音擎"), ("bangboo", r"邦布"), ("story", r"劇情"),
           ("outfits", r"時裝"), ("gameplay", r"玩法"), ("other", r"其他"), ("area", r"地區|場景"),
           ("events", r"活動"), ("systems", r"系統")]
KIND_EN = [("agents", r"Characters|Agents"), ("w_engines", r"W-Engines"), ("bangboo", r"Bangboo"), ("story", r"Story"),
           ("outfits", r"Outfit"), ("gameplay", r"Gameplay"), ("other", r"Other"), ("area", r"Area"),
           ("events", r"Event"), ("systems", r"System")]


def kind_of(head: str, table) -> str:
    for k, pat in table:
        if re.search(pat, head):
            return k
    stop(f"unknown section heading: {head}")


def aligned_sections(nid: int) -> dict[str, dict[str, list[str]]]:
    """{kind: {lang: lines}} with the four editions checked against each other."""
    s = {l: sections(nid, ed) for l, ed in EDS.items()}
    n = {l: len(x) for l, x in s.items()}
    if len(set(n.values())) != 1:
        stop(f"notice {nid}: section counts differ {n}")
    out: dict[str, dict[str, list[str]]] = {}
    for k in range(n["en"]):
        kz, ke = kind_of(s["zh-tw"][k][0], KIND_ZH), kind_of(s["en"][k][0], KIND_EN)
        if kz != ke:
            stop(f"notice {nid}: section {k + 1} is {kz} in zh-tw and {ke} in en")
        out.setdefault(kz, {l: [] for l in LANGS})
        for l in LANGS:
            out[kz][l] += s[l][k][1]
    return out


BULLET = re.compile(r"^[•●]\s*")


def items(lines: list[str]) -> list[list[str]]:
    """Lines grouped by bullet: each item starts with a bullet line."""
    out: list[list[str]] = []
    for line in lines:
        if BULLET.match(line):
            out.append([BULLET.sub("", line)])
        elif out:
            out[-1].append(line)
    return out


def aligned_items(sec: dict[str, list[str]], what: str) -> list[dict[str, list[str]]]:
    it = {l: items(sec[l]) for l in LANGS}
    n = {l: len(x) for l, x in it.items()}
    if len(set(n.values())) != 1:
        # One edition bullets lines that the others do not: when every edition has the same
        # lines, cut each at the lines where the zh-tw edition starts an item.
        lines = {l: len(sec[l]) for l in LANGS}
        if len(set(lines.values())) != 1:
            stop(f"{what}: item counts differ {n} and line counts differ {lines}")
        starts = [k for k, line in enumerate(sec["zh-tw"]) if BULLET.match(line)]
        bounds = list(zip(starts, starts[1:] + [len(sec["zh-tw"])]))
        return [{l: [BULLET.sub("", x) for x in sec[l][a:b]] for l in LANGS} for a, b in bounds]
    return [{l: it[l][k] for l in LANGS} for k in range(n["en"])]


DATETIME = re.compile(r"(\d{4})(?:/|年)(\d{1,2})(?:/|月)(\d{1,2})日?\s*(\d{1,2}):(\d{2})(?::(\d{2}))?")


def iso(m: re.Match) -> str:
    y, mo, d, h, mi, s = m.groups()
    return f"{y}-{int(mo):02d}-{int(d):02d} {int(h):02d}:{mi}:{s or '00'}"


def available(zh_lines: list[str], update: dict) -> dict:
    """When a story or mode opens: the update instant, or a written server time."""
    for line in zh_lines:
        if re.match(r"(開放時間|活動時間)", line):
            m = DATETIME.search(line)
            if m and "伺服器時間" in line:
                return {"at": iso(m), "clock": "server"}
            return dict(update)
    return dict(update)


def unwrap(s: str) -> str:
    """A name without the brackets a notice puts round it: [x], 「x」 (when they enclose all of it), "x"."""
    s = s.strip().rstrip("。.")
    for a, b in (("[", "]"), ("「", "」"), ('"', '"'), ("“", "”")):
        once = s.count(a) == 2 if a == b else (s.count(a) == 1 and s.count(b) == 1)
        if s.startswith(a) and s.endswith(b) and once and len(s) > 2:
            return s[1:-1].strip()
    if s.startswith("[") and s.endswith("]"):
        return s[1:-1].strip()
    return s


# --- Names of the world ------------------------------------------------------------------

def norm(s: str) -> str:
    return re.sub(r"[\s「」\[\]\"“”『』·・\-:：'’.!！]", "", s).lower()


ZH_NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}

# The Proxies, who have outfits and are not agents (names as the notices write them).
PROXIES = {
    "belle": {"en": "Belle", "zh-tw": "鈴", "zh-cn": "铃", "ja": "リン", "ko": "벨"},
    "wise": {"en": "Wise", "zh-tw": "哲", "zh-cn": "哲", "ja": "アキラ", "ko": "와이즈"},
}

# The main story of version 1.0, which no version notice adds: each part as later notices name it in
# a requirement, read from that notice's four editions (the script stops when an edition lacks the
# name). key, kind, number (chapter or interlude number), of (the part an intermission follows),
# notice, title (None for an intermission, which notices name by the part it follows). Listed in
# story order.
BASE_CHAPTERS = [
    {"key": "s1-prologue", "kind": "prologue", "number": None, "of": None, "notice": 161728,
     "title": {"en": "The Hare and the Proxy", "zh-tw": "兔與繩", "ja": "兎と縄", "ko": "토끼와 로프"}},
    {"key": "s1-prologue-intermission", "kind": "intermission", "number": None, "of": "s1-prologue", "notice": 129572,
     "title": None, "named": {"en": "Prologue - Intermission", "zh-tw": "序章·幕間", "ja": "序章・幕間", "ko": "프롤로그·막간"}},
    {"key": "s1-ch1", "kind": "chapter", "number": 1, "of": None, "notice": 161728,
     "title": {"en": "Cat's Lost & Found", "zh-tw": "貓的失物", "ja": "猫の落とし物", "ko": "고양이의 분실물"}},
    {"key": "s1-ch1-intermission", "kind": "intermission", "number": None, "of": "s1-ch1", "notice": 164775,
     "title": None, "named": {"en": "Chapter 1 - Intermission", "zh-tw": "第一章·幕間", "ja": "第一章・幕間", "ko": "제1장·막간"}},
    {"key": "s1-ch2", "kind": "chapter", "number": 2, "of": None, "notice": 156753,
     "title": {"en": "A Call From the Hollow's Heart", "zh-tw": "在空洞的中心呼喚……？", "ja": "ホロウの中心で…を叫んだ？", "ko": "공동의 중심에서 외치다…?"}},
    {"key": "s1-ch2-intermission", "kind": "intermission", "number": None, "of": "s1-ch2", "notice": 129572,
     "title": None, "named": {"en": "Chapter 2 - Intermission", "zh-tw": "第二章·幕間", "ja": "第二章・幕間", "ko": "제2장·막간"}},
    {"key": "s1-interlude", "kind": "interlude", "number": 2, "of": None, "notice": 125244,
     "title": {"en": "Mission Unthinkable", "zh-tw": "非常任務", "ja": "非常なる任務", "ko": "돌발 임무"}},
    {"key": "s1-interlude-intermission", "kind": "intermission", "number": None, "of": "s1-interlude", "notice": 125244,
     "title": None, "named": {"en": "Chapter 2 Interlude - Intermission", "zh-tw": "第二章間章·幕間", "ja": "第二章間章・幕間", "ko": "제2장 중간장·막간"}},
    {"key": "s1-ch3", "kind": "chapter", "number": 3, "of": None, "notice": 125244,
     "title": {"en": "The Midnight Pursuit", "zh-tw": "危樓夜尋蹤", "ja": "危うし、高楼の夜", "ko": "위험한 건물에서의 수색"}},
]
# An intermission as a zh-tw requirement line names it: 序章·幕間, 第二章·幕間, 第二章間章·幕間.
INTERMISSION_ZH = {c["named"]["zh-tw"]: c["key"] for c in BASE_CHAPTERS if c["kind"] == "intermission"}

# Story pieces, places and stages that a requirement names and no version notice adds, keyed by the
# zh-tw name the requirement gives; each name read from the same requirement line in the other
# editions (notice given; the script stops when an edition lacks it).
PREREQ = {
    "悠然插曲·意外的新顧客": {"kind": "story", "season": 1, "number": None, "notice": 126054,
                     "en": "Leisurely Lull: Unexpected New Customer", "zh-tw": "悠然插曲·意外的新顧客",
                     "ja": "ゆったりとしたひと時・予期せぬ新規顧客", "ko": "여유로운 순간·뜻밖의 손님"},
    "悠然插曲·金翅雀逃跑計畫": {"kind": "story", "season": 1, "number": None, "notice": 127445,
                      "en": "Leisurely Lull: Goldfinch's Escape", "zh-tw": "悠然插曲·金翅雀逃跑計畫",
                      "ja": "ゆったりとしたひと時・カナリアの脱走計画", "ko": "여유로운 순간·방울새 탈출 계획"},
    "洞中諜 上": {"kind": "agent-story", "season": None, "number": None, "notice": 127445,
               "en": "Mole in the Hole (I)", "zh-tw": "洞中諜 上", "ja": "ホロウ：インポッシブル（上）", "ko": "공동 임파서블(상)"},
    "資格考核·外圍": {"kind": "stage", "season": None, "number": None, "notice": 126739,
                "en": "Qualification Assessment — Edge", "zh-tw": "資格考核·外圍", "ja": "資質試験・外周", "ko": "자격 심사·외곽"},
    "式輿防衛戰": {"kind": "mode", "season": None, "number": None, "notice": 127445,
               "en": "Shiyu Defense", "zh-tw": "式輿防衛戰", "ja": "式輿防衛戦", "ko": "시유 방어전"},
    "金手指": {"kind": "place", "season": None, "number": None, "notice": 129572,
             "en": "Godfinger", "zh-tw": "金手指", "ja": "GOD FINGER", "ko": "갓핑거"},
    "戰線肅清·難度五": {"kind": "stage", "season": None, "number": None, "notice": 154662,
                 "en": "Battlefront Purge: Difficulty V", "zh-tw": "戰線肅清·難度五", "ja": "戦線掃討・難易度5", "ko": "전선 소탕·난이도5"},
    "穩定節點第五防線": {"kind": "stage", "season": None, "number": None, "notice": 125244,
                 "en": "Stable Node: Fifth Frontier", "zh-tw": "穩定節點第五防線", "ja": "安定ノード第五防衛線", "ko": "안정 구간 제5방어선"},
}
# Containers a requirement names beside the piece itself: Hollow Zero (the mode a stage belongs to)
# and the Lost Void commission series a requirement unlocks.
PREREQ_IGNORE = {"零號空洞", "迷失之地"}

# Event notices read for the Bangboo they give away (a Bangboo the Potential Archive store lists that
# no version notice adds): the item lines "獲得[...]" of their four editions.
EVENT_BANGBOO_NOTICES = [124779]  # 「孩子的交友監督」活動說明, 2024-07-13
# The Potential Archive store (潛能影集) as each edition's notices name it, on a line that lists
# Bangboo among its items; a Bangboo name ends the same way in each edition.
ARCHIVE = {"en": r"Potential Archive", "zh-tw": r"潛能影集", "ja": r"ポテンシャルアルバム", "ko": r"잠재력 앨범"}
BANGBOO_NAME = {"en": r"\b([A-Z][a-z]+boo)\b", "zh-tw": r"「([^「」]+布)」", "ja": r"「([^「」]+ボンプ)」", "ko": r"「([^「」]+부)」"}


def main(argv: list[str]) -> int:
    check = "--check" in argv
    show = [a for a in argv if re.fullmatch(r"\d+\.\d+", a)] if "--show" in argv else []
    released = load(REC / "released.json")["entries"]
    rel = {(e["kind"], e["id"]) for e in released}
    versions = load(REC / "versions.json")
    agents = load(REC / "agents.json")
    weng = load(REC / "w-engines.json")
    discs = load(REC / "drive-discs.json")
    avatars = load(ENKA / "avatars.json")
    weapons = load(ENKA / "weapons.json")
    locs = load(ENKA / "locs.json")

    # Agents by every name the notices use (short and full, each edition).
    agent_names: dict[str, dict] = {}
    for a in agents:
        for l in LANGS:
            for n in (a["name"].get(l), a["full_name"].get(l)):
                if n:
                    agent_names.setdefault(l, {})[norm(n)] = a
    # Unreleased agents and W-Engines by name: what must never reach a record.
    unreleased_names = set()
    for kind, table, key in (("agent", avatars, "Name"), ("w-engine", weapons, "ItemName")):
        for k, v in table.items():
            if (kind, int(k)) in rel:
                continue
            for l in ("en", "zh-tw", "zh-cn", "ja", "ko"):
                n = locs.get(l, {}).get(v.get(key, ""), "")
                if n and len(n) >= 2:
                    unreleased_names.add(n)

    def agent_by(name: str, lang: str):
        return agent_names.get(lang, {}).get(norm(name))

    def is_unreleased_agent(name: str) -> bool:
        return any(norm(name) == norm(n) for n in unreleased_names)

    w_by = {l: {norm(w["name"][l]): w for w in weng} for l in LANGS}

    # --- The Bangboo channel: every Bangboo it holds, five editions.
    gday = sorted(p.name for p in (CACHE / "gacha").iterdir() if (p / f"{BANGBOO_CHANNEL}-zh-cn.json").exists())
    if not gday:
        stop("no cache/gacha/<day>/5001-zh-cn.json: run python3 -I pipeline/fetch.py gacha")
    gday = gday[-1]
    chan = {}
    for l, ed in list(EDS.items()) + [("zh-cn", "zh-cn")]:
        d = load(CACHE / "gacha" / gday / f"{BANGBOO_CHANNEL}-{ed}.json")
        d = d.get("data", d)
        chan[l] = {r: d[f"items_pet_star_{s}"] or [] for r, s in (("S", 5), ("A", 4))}
    channel_bangboo = []
    for r in ("S", "A"):
        ids = [i["origin_item_id"] for i in chan["en"][r]]
        for l in chan:
            if [i["origin_item_id"] for i in chan[l][r]] != ids:
                stop(f"Bangboo channel: the {r}-Rank items differ between en and {l}")
        for k, i in enumerate(chan["en"][r]):
            channel_bangboo.append({"id": i["origin_item_id"], "rank": r,
                                    "names": {l: chan[l][r][k]["item_name"].strip() for l in ("en", "zh-tw", "zh-cn", "ja", "ko")}})
    chan_by = {l: {norm(b["names"][l]): b for b in channel_bangboo} for l in LANGS}

    out_versions = []
    bangboo_added: dict = {}  # channel id or notice name -> version facts
    outfit_index: dict = {}
    chapter_by_zh: dict[str, dict] = {}
    mode_by_zh: dict[str, dict] = {}
    unresolved: list[str] = []
    dropped: list[str] = []
    skipped_story: list[str] = []
    notes: list[str] = []
    stable_named: dict[str, set] = {}  # version -> (kind, id) its notice names as a stable channel addition

    # The base game's story parts and the prerequisites: every name is in its notice's edition.
    for c in BASE_CHAPTERS:
        for l, ed in EDS.items():
            name = (c["title"] or c["named"])[l]
            if name not in notice_text(c["notice"], ed):
                stop(f"base chapter {c['key']}: {name} is not in notice {c['notice']} {ed}")
        if c["title"]:
            chapter_by_zh[c["title"]["zh-tw"]] = c
    for k, pr in PREREQ.items():
        for l, ed in EDS.items():
            if pr[l] not in notice_text(pr["notice"], ed):
                stop(f"prerequisite {k}: {pr[l]} is not in notice {pr['notice']} {ed}")

    def parse_requires(req_line: str, what: str, it: dict) -> list[dict]:
        """What a zh-tw requirement line names: chapters, modes and prerequisites it quotes, and a
        place it unlocks inside an intermission (在序章·幕間中解鎖「金手指」)."""
        out = []
        for m in re.finditer(r"在(?:主線)?((?:序章|第[一二三四五六七八九十]+章(?:間章)?)·幕間)中?解鎖「([^「」]+)」", req_line):
            if m.group(1) not in INTERMISSION_ZH or m.group(2) not in PREREQ:
                unresolved.append(f"{what}: requirement {m.group(0)}")
                continue
            out.append({"prerequisite": m.group(2), "in": INTERMISSION_ZH[m.group(1)]})
            req_line = req_line.replace(m.group(0), "")
        for q in re.findall(r"「([^「」]+)」", req_line):
            if q in chapter_by_zh:
                out.append({"chapter": chapter_by_zh[q]["key"]})
            elif q in mode_by_zh:
                out.append({"mode": mode_by_zh[q]["key"]})
            elif q in PREREQ:
                out.append({"prerequisite": q})
            elif q not in PREREQ_IGNORE:
                unresolved.append(f"{what}: requirement 「{q}」: " + " | ".join(
                    next((x for x in it[l][1:] if re.search(r"Requirement|How to Unlock|^Complete|條件|条件|조건", x)), "?") for l in LANGS))
        return out

    def parse_outfits(sec: dict[str, list[str]], v: dict, nid: int, rec: dict) -> None:
        n = {l: len(sec[l]) for l in LANGS}
        if len(set(n.values())) != 1:
            stop(f"{nid} outfits: line counts differ {n}")
        cands = sorted([(n_, ("agent", a["id"])) for n_, a in agent_names["zh-tw"].items()]
                       + [(norm(p_["zh-tw"]), ("proxy", k)) for k, p_ in PROXIES.items()], key=lambda x: -len(x[0]))
        heads = []
        for k, line in enumerate(sec["zh-tw"]):
            if line.startswith("※") or line.startswith("*"):
                continue
            bare = BULLET.sub("", line)
            m = re.match(r"^(.+?)\s*[-·]\s*(\[.+\]|「.+」|[^\s].*)$", bare)
            if not m or len(bare) > 40:
                continue
            who = next((c for n_, c in cands if norm(m.group(1)) == n_), None)
            if who is None:
                if is_unreleased_agent(m.group(1)):
                    heads.append((k, ("unreleased", None)))
                continue
            heads.append((k, who))
        for hi, (k, who) in enumerate(heads):
            end = heads[hi + 1][0] if hi + 1 < len(heads) else len(sec["en"])
            names = {}
            for l in LANGS:
                bare = BULLET.sub("", sec[l][k])
                if who[0] == "agent":
                    a = next(x for x in agents if x["id"] == who[1])
                    opts = sorted({x for x in (a["name"].get(l), a["full_name"].get(l)) if x}, key=len, reverse=True)
                elif who[0] == "proxy":
                    opts = [PROXIES[who[1]][l]]
                else:
                    opts = []
                rest = None
                for o in opts:
                    if bare.startswith(o):
                        rest = bare[len(o):]
                        break
                if rest is None:
                    m = re.match(r"^(.+?)(?:\s+-\s*|-|:\s+|：|·|・)(.+)$", bare)
                    rest = m.group(2) if m else None
                if rest is None:
                    stop(f"{nid} outfit heading in {l}: {bare}")
                names[l] = unwrap(re.sub(r"^\s*(?:-|:|：|·|・)\s*", "", rest))
            if who[0] == "unreleased":
                dropped.append(f"{v['version']} outfit of an unreleased agent")
                heads[hi] = (k, who, None)
                continue
            if who[0] == "agent" and ("agent", who[1]) not in rel:
                dropped.append(f"{v['version']} outfit of agent {who[1]}")
                heads[hi] = (k, who, None)
                continue
            heads[hi] = (k, who, {"names": names, "end": end})
        outs = []
        for k, who, o in heads:
            if o is None:
                continue
            key = (who, norm(o["names"]["zh-tw"]))
            if key in outfit_index:
                entry = outfit_index[key]
                fresh = False
            else:
                entry = {("agent" if who[0] == "agent" else "proxy"): who[1], "names": o["names"], "obtain": []}
                outfit_index[key] = entry
                fresh = True
            outs.append((k, o["end"], entry, fresh, who))
        for k, end, entry, fresh, who in outs:
            variants = []
            for j in range(k + 1, end):
                line = sec["en"][j]
                if not line.startswith("※") and not line.startswith("*"):
                    continue
                # "Upon obtaining the X outfit, Proxies will also receive the X (Veil) outfit": a second
                # outfit that comes with this one.
                mv = re.search(r"Upon obtaining the (.+?) outfit, .*?receive the (.+?) outfit", line)
                if mv:
                    vn = {}
                    for l in LANGS:
                        q = re.findall(r"[\[「]([^\[\]「」]+(?:[（(][^()（）]+[)）])?)[\]」]", sec[l][j]) if l != "en" else [mv.group(1), mv.group(2)]
                        if len(q) < 2 or norm(q[0]) != norm(entry["names"][l]):
                            stop(f"{nid} outfit variant line in {l}: {sec[l][j]}")
                        vn[l] = q[1]
                    vkey = (who, norm(vn["zh-tw"]))
                    if vkey not in outfit_index:
                        ve = {("agent" if who[0] == "agent" else "proxy"): who[1], "names": vn,
                              "obtain": [{"kind": "with", "outfit": entry["names"]}]}
                        outfit_index[vkey] = ve
                        variants.append(ve)
                    continue
                # A line that names other outfits of this section covers them too.
                targets = [e for _, _, e, _, _ in outs if e["names"]["en"] in line and e is not entry] + [entry]
                for e in targets:
                    for ob in classify_outfit(line, [sec[l][j] for l in LANGS], v["version"], nid):
                        if ob not in e["obtain"]:
                            e["obtain"].append(ob)
            if fresh:
                rec["outfits"].append(entry)
            rec["outfits"].extend(variants)
        for _, _, entry, fresh, _ in outs:
            if not fresh:
                entry.setdefault("listed_again", []).append(v["version"])

    def shop_listings(nid: int, version: str) -> list[dict]:
        """Lines "• ... 「商城」-「今日穿搭」..." outside the outfit sections: the shop way of an outfit
        that an earlier version added, with the outfits it covers (en names) and the set they come in."""
        b = {l: blocks(nid, ed) for l, ed in EDS.items()}
        out = []
        for k, (tag, line) in enumerate(b["zh-tw"]):
            if not (line.startswith("•") and "今日穿搭" in line):
                continue
            ls = {l: b[l][k][1] if k < len(b[l]) else "" for l in LANGS}
            for l, mark in (("en", "Today's Outfit"), ("ja", "今日のコーデ"), ("ko", "오늘의 코디")):
                if mark not in ls[l]:
                    stop(f"{nid} shop listing: line {k} in {l} is not the same line: {ls[l]}")
            obs = [o for o in classify_outfit(ls["en"], [ls[l] for l in LANGS], version, nid) if o["kind"] == "shop"]
            if len(obs) != 1:
                stop(f"{nid} shop listing: {ls['en']}")
            ob = obs[0]
            ob["since"] = version
            mset = re.search(r"Adds the (.+?) set", ls["en"])
            if mset:
                labels = {"zh-tw": {"商城", "今日穿搭"}, "ja": {"ストア", "今日のコーデ"}, "ko": {"상점", "오늘의 코디"}}
                sn = {"en": mset.group(1)}
                for l in ("zh-tw", "ja", "ko"):
                    q = [x for x in re.findall(r"[\[「]([^\[\]「」]+)[\]」]", ls[l]) if x not in labels[l]]
                    if not q:
                        stop(f"{nid} shop listing set name in {l}: {ls[l]}")
                    sn[l] = q[0]
                ob["set"] = sn
            ob["targets"] = [e["names"]["en"] for e in outfit_index.values() if e["names"]["en"] in ls["en"]]
            for e in outfit_index.values():
                if e["names"]["en"] in ls["en"] and norm(e["names"]["zh-tw"]) not in norm(ls["zh-tw"]):
                    stop(f"{nid} shop listing: {e['names']['zh-tw']} not in the zh-tw line {ls['zh-tw']}")
            if not ob["targets"]:
                stop(f"{nid} shop listing names no known outfit: {ls['en']}")
            out.append(ob)
        return out
    for v in versions:
        if v["version"] == "1.0":
            continue
        nid = v["notice"]
        update = {"at": v["update"]["at"], "clock": "UTC+8"}
        secs = aligned_sections(nid)
        rec = {"version": v["version"], "notice": nid, "bangboo": [], "chapters": [], "agent_stories": [],
               "outfits": [], "drive_discs": [], "modes": [], "stable": []}

        # Bangboo.
        if "bangboo" in secs:
            for it in aligned_items(secs["bangboo"], f"{nid} Bangboo"):
                head = {}
                rank = None
                for l in LANGS:
                    m = re.match(r"(?:([SA])-Rank Bangboo|([SA])級邦布|([SA])級ボンプ|([SA])급 「Bangboo」)[:：]?\s*(.+)$", it[l][0])
                    if not m:
                        stop(f"{nid} Bangboo head in {l}: {it[l][0]}")
                    r = next(g for g in m.groups()[:4] if g)
                    if rank and r != rank:
                        stop(f"{nid} Bangboo rank differs in {l}")
                    rank = r
                    head[l] = unwrap(m.group(5))
                how_en = " ".join(it["en"][1:])
                if "Outstanding Partner" in how_en:
                    how = "channel"
                elif re.search(r"\bevent\b", how_en):
                    how = "event"
                elif "License Level" in how_en and "Lost Void" in how_en:
                    how = "mode"
                else:
                    stop(f"{nid} Bangboo {head['en']}: how obtained? {how_en}")
                cb = chan_by["en"].get(norm(head["en"])) or chan_by["zh-tw"].get(norm(head["zh-tw"]))
                if how == "channel" and not cb:
                    stop(f"{nid} Bangboo {head['en']} is obtained from the channel but not in its items")
                e = {"id": cb["id"] if cb else None, "rank": rank, "names": cb["names"] if cb else head,
                     "notice_names": head, "obtain": how}
                if how == "mode":
                    e["mode"] = "零號空洞：迷失之地"  # zh-tw key of the permanent mode (version 1.4)
                rec["bangboo"].append(e)

        # Story.
        if "story" in secs:
            for it in aligned_items(secs["story"], f"{nid} story"):
                zh = it["zh-tw"][0]
                if re.search(r"信賴|密友|支線|包含部分", zh):
                    skipped_story.append(f"{v['version']}: {zh}")
                    continue
                title = {}
                PFX = {
                    "en": r"^(?:Main Story:?\s*)?(?:Season \d+\s*-?\s*)?(?:Chapter \d+|Epilogue|Interlude)\s*:?\s*|^Special Episode:?\s*|^.+?Agent Story:?\s*",
                    "zh-tw": r"^(?:主線)?(?:第[一二三四五六七八九十]+季)?·?(?:第[一二三四五六七八九十]+章|尾音|間章)[：:]?|^獨家視界[：:]?|^.+?代理人秘聞[：:]?",
                    "ja": r"^(?:メインストーリー)?\s*(?:シーズン\d+)?\s*[・ ]?\s*(?:第[一二三四五六七八九十]+章|アウトロ|間章)\s*[：:]?|^特別劇場[：:]?|^.+?エージェント秘話[：:]?",
                    "ko": r"^(?:메인 스토리)?\s*(?:시즌 \d+)?\s*·?\s*(?:제\d+장|에필로그|중간장)\s*[：:]?|^스페셜 에피소드[：:]?|^.+?에이전트 비화[：:]?",
                }
                for l in LANGS:
                    m = re.match(PFX[l], it[l][0])
                    if not m:
                        stop(f"{nid} story head in {l}: {it[l][0]}")
                    title[l] = unwrap(it[l][0][m.end():])
                    if not title[l]:
                        stop(f"{nid} story head without a title in {l}: {it[l][0]}")
                # Requirement: the zh-tw line quotes what must be completed.
                req_line = next((x for x in it["zh-tw"][1:] if re.match(r"(開放條件|解鎖條件|參與條件)", x)), "")
                requires = parse_requires(req_line, f"{v['version']} story {title['en']}", it)
                avail = available(it["zh-tw"][1:], update)
                m_agent = re.match(r"^(.+?)代理人秘聞", zh)
                if m_agent:
                    a = agent_by(unwrap(m_agent.group(1)), "zh-tw")
                    if not a:
                        if is_unreleased_agent(unwrap(m_agent.group(1))):
                            dropped.append(f"{v['version']} agent story of an unreleased agent")
                            continue
                        stop(f"{nid} agent story of an unknown agent: {zh}")
                    if ("agent", a["id"]) not in rel:
                        dropped.append(f"{v['version']} agent story of agent {a['id']}")
                        continue
                    rec["agent_stories"].append({"agent": a["id"], "title": title, "requires": requires, "available": avail})
                    continue
                season = int(v["version"].split(".")[0])
                ms = re.search(r"第([一二三四五六七八九十]+)季", zh)
                if ms and ZH_NUM[ms.group(1)] != season:
                    stop(f"{nid} story season {ms.group(1)} in version {v['version']}")
                if "獨家視界" in zh:
                    kind, number, part = "special", None, None
                elif "尾音" in zh:
                    kind, number = "epilogue", None
                    part = "A" if "上" in title["zh-tw"][-2:] else "B" if "下" in title["zh-tw"][-2:] else None
                elif "間章" in zh:
                    kind, number, part = "interlude", None, None
                else:
                    mc = re.search(r"第([一二三四五六七八九十]+)章", zh)
                    if not mc:
                        stop(f"{nid} story kind? {zh}")
                    kind, number, part = "chapter", ZH_NUM[mc.group(1)], None
                key = f"s{season}-" + (f"ch{number}" if kind == "chapter" else kind + (f"-{part.lower()}" if part else "")
                                       + (f"-{v['version']}" if kind == "special" else ""))
                ch = {"key": key, "kind": kind, "season": season, "number": number, "part": part, "title": title,
                      "requires": requires, "available": avail}
                rec["chapters"].append(ch)
                chapter_by_zh[title["zh-tw"]] = ch

        # Outfits: a heading line "<character>-[<outfit>]" (zh-tw), then descriptions and ※ lines; in
        # an outfit section, or (1.5) in the item of the systems section that adds the outfit system.
        if "outfits" in secs:
            parse_outfits(secs["outfits"], v, nid, rec)
        if "systems" in secs:
            starts = {}
            for l in LANGS:
                starts[l] = next((k for k, x in enumerate(secs["systems"][l]) if BULLET.match(x) and OUTFIT_SYSTEM[l].search(x)), None)
            if any(x is not None for x in starts.values()):
                if None in starts.values():
                    stop(f"{nid} outfit system item missing in some edition: {starts}")
                part = {}
                for l in LANGS:
                    rest = secs["systems"][l][starts[l] + 1:]
                    stop_at = next((k for k, x in enumerate(rest) if BULLET.match(x)), len(rest))
                    part[l] = rest[:stop_at]
                parse_outfits(part, v, nid, rec)

        # Shop listings outside the outfit sections ("• ... Store - Today's Outfit ..."): an outfit added
        # to the shop by a later version, alone or in a set.
        for ob in shop_listings(nid, v["version"]):
            for target in ob.pop("targets"):
                entry = next((e for e in outfit_index.values() if e["names"]["en"] == target), None)
                if entry is None:
                    stop(f"{nid} shop listing names an outfit no notice added: {target}")
                entry["obtain"] = [o for o in entry["obtain"] if not (o["kind"] == "shop" and not o.get("price"))]
                entry["obtain"].append(dict(ob))
                entry.setdefault("listed_again", []).append(v["version"])

        # Gameplay: permanent modes only.
        if "gameplay" in secs:
            for it in aligned_items(secs["gameplay"], f"{nid} gameplay"):
                body_en = " ".join(it["en"])
                if not re.search(r"permanent", body_en, re.I):
                    continue
                names = {}
                for l in LANGS:
                    h = it[l][0]
                    q = re.findall(r"「([^「」]+)」", h)
                    if q and l != "en":
                        names[l] = q[0]
                    else:
                        h = re.sub(r"^New (?:Challenge at )?HIA:?\s*|\s+Available$", "", h)
                        names[l] = unwrap(h)
                req_line = next((x for x in it["zh-tw"][1:] if re.match(r"(開放條件|解鎖條件|參與條件)", x)), "")
                lv = re.search(r"繩網等級≥?\s*(\d+)", req_line)
                after = parse_requires(req_line, f"{v['version']} mode {names['en']}", it)
                mkey = re.sub(r"[^a-z0-9]+", "-", names["en"].lower()).strip("-")
                mode = {"key": mkey, "names": names, "available": available(it["zh-tw"][1:], update),
                        "requires": {"inter_knot": int(lv.group(1)) if lv else None, "after": after}}
                rec["modes"].append(mode)
                mode_by_zh[names["zh-tw"]] = mode
                mode_by_zh[names["zh-tw"].replace("：", "·")] = mode

        # A permanent node a notice adds to an existing mode, outside its new-content part
        # (1.1: 式輿防衛戰 「紛爭節點」): heading "3. <mode>", the node's name, "新增永久開放節點：「<node>」",
        # its unlock line; the same line numbers in each edition.
        b = {l: [t for _, t in blocks(nid, ed)] for l, ed in EDS.items()}
        for k, line in enumerate(b["zh-tw"]):
            mn = re.match(r"新增永久開放節點：「([^「」]+)」", line)
            if not mn:
                continue
            names = {}
            for l in LANGS:
                head, node, req = b[l][k - 2], unwrap(b[l][k - 1]), b[l][k + 1]
                mh = re.match(r"^\d+\.\s*(.+)$", head)
                if not mh or node not in b[l][k]:
                    stop(f"{nid} permanent node in {l}: {head} / {node} / {b[l][k]}")
                names[l] = f"{mh.group(1)}{'：' if l in ('zh-tw', 'ja') else ': '}{node}"
            it = {l: b[l][k - 2: k + 2] for l in LANGS}
            req_line = b["zh-tw"][k + 1]
            after = parse_requires(req_line, f"{v['version']} node {names['en']}", it)
            for pk, pr in PREREQ.items():
                if pk in req_line and pr["kind"] == "stage" and f"「{pk}」" not in req_line:
                    for l in LANGS:
                        if pr[l] not in b[l][k + 1]:
                            stop(f"{nid} node requirement {pk} not in {l}: {b[l][k + 1]}")
                    after.append({"prerequisite": pk})
            mkey = re.sub(r"[^a-z0-9]+", "-", names["en"].lower()).strip("-")
            mode = {"key": mkey, "names": names, "available": dict(update),
                    "requires": {"inter_knot": None, "after": after}}
            rec["modes"].append(mode)
            mode_by_zh[names["zh-tw"]] = mode

        # Other content: new Drive Disc sets and where they drop; stable channel additions.
        for kind in ("other", "agents", "w_engines"):
            if kind not in secs:
                continue
            sec = secs[kind]
            if kind == "other":
                found = {}
                for l in LANGS:
                    pat = {"en": r"new (?:series of )?Drive Disc", "zh-tw": r"全新.*驅動光碟|驅動光碟.*全新", "ja": r"新(?:たな|シリーズの)ドライバディスク",
                           "ko": r"신규 디스크|신규 시리즈 디스크|시리즈 신규 디스크"}[l]
                    mode_pat = {"en": r"Routine Cleanup|Area Patrol", "zh-tw": r"定期清剿|區域巡防", "ja": r"定期掃討|区域防衛",
                                "ko": r"정기 소탕|구역 순찰"}[l]
                    found[l] = [x for x in sec[l] if re.search(pat, x) and re.search(mode_pat, x)]
                n = {l: len(x) for l, x in found.items()}
                if len(set(n.values())) != 1:
                    stop(f"{nid} Drive Disc lines differ {n}")
                for k in range(n["en"]):
                    ids = {}
                    for l in LANGS:
                        line = found[l][k]
                        ids[l] = sorted(d["id"] for d in discs if norm(d["name"][l]) and norm(d["name"][l]) in norm(line))
                    # A set counts when three editions name it; an edition that spells it otherwise is noted.
                    tally = {}
                    for l in LANGS:
                        for i in ids[l]:
                            tally[i] = tally.get(i, 0) + 1
                    base = sorted(i for i, c in tally.items() if c >= 3)
                    if not base:
                        stop(f"{nid} Drive Disc line names no known set: {found['en'][k]}")
                    for l in LANGS:
                        if ids[l] != base:
                            notes.append(f"{v['version']} Drive Disc line in {l} names {ids[l]}, the other editions {base}: {found[l][k]}")
                    drop = {}
                    for l in LANGS:
                        line = found[l][k]
                        if l == "en":
                            m = re.search(r'Adds (?:new challenge |the |a )?"?(.+?)"?(?: challenge| stage)? to "?(Routine Cleanup|Area Patrol)', line)
                            if not m:
                                stop(f"{nid} Drive Disc drop in en: {line}")
                            drop[l] = {"mode": m.group(2), "stage": m.group(1)}
                        else:
                            q = re.findall(r"「([^「」]+)」", line)
                            drop[l] = {"mode": q[0], "stage": q[1]}
                    for i in base:
                        rec["drive_discs"].append({"id": i, "drop": {"mode": {l: drop[l]["mode"] for l in LANGS},
                                                                     "stage": {l: drop[l]["stage"] for l in LANGS}}})
        # Stable channel additions: lines anywhere in the notice (2.4 lists them outside its new content).
        for line in dict.fromkeys(t for _, t in blocks(nid, "zh-tw")):
            if "熱門卡司" not in line or "常駐頻道" not in line:
                continue
            for piece in re.split(r"(?=•)", line):
                if "熱門卡司" not in piece:
                    continue
                mv = re.search(r"(\d+\.\d+)版本(?:永久|起|更新後)", piece)
                mb = re.search(r"([SA])級(代理人|音擎)\[\[?(.+?)[（(]", piece)
                if not (mv and mb):
                    stop(f"{nid} stable channel line: {piece}")
                if mb.group(2) == "代理人":
                    a = agent_by(mb.group(3), "zh-tw")
                    ident = ("agent", a["id"]) if a else None
                else:
                    w = w_by["zh-tw"].get(norm(mb.group(3)))
                    ident = ("w-engine", w["id"]) if w else None
                if ident is None or ident not in rel:
                    dropped.append(f"{v['version']} stable channel addition {mb.group(3) if ident else '(unreleased)'}")
                    continue
                st = {"kind": ident[0], "id": ident[1], "from_version": mv.group(1)}
                stable_named.setdefault(v["version"], set()).add(ident)
                seen = [x for vv in out_versions + [rec] for x in vv["stable"] if (x["kind"], x["id"]) == ident]
                if not seen:
                    rec["stable"].append(st)
        out_versions.append(rec)

    if unresolved:
        print("unresolved:", *unresolved, sep="\n  ", file=sys.stderr)
        return 1

    # A stable channel addition goes under the version it is added in, when that version's notice
    # names it too (1.6 announces Pulchra for 1.7, and the 1.7 notice lists her).
    by_version = {r["version"]: r for r in out_versions}
    for r in out_versions:
        for st in list(r["stable"]):
            target = by_version.get(st["from_version"])
            if target is not r and target is not None and (st["kind"], st["id"]) in stable_named.get(target["version"], ()):
                r["stable"].remove(st)
                target["stable"].append(st)

    # --- Bangboo records: the channel's, then those a notice adds outside it.
    bangboo = []
    added = {}
    for rec in out_versions:
        for b in rec["bangboo"]:
            key = b["id"] or norm(b["notice_names"]["en"])
            added.setdefault(key, (rec["version"], rec["notice"], b))
    launch = load(NOTICES / f"{LAUNCH_BANGBOO_NOTICE}-zh-tw.json")
    launch_names = re.findall(r"\[([^\[\]]+)\]", launch["sContent"].split("可指定S級邦布一覽")[1].split("※")[0]) if "可指定S級邦布一覽" in launch["sContent"] else []
    if len(launch_names) != 8:
        stop(f"launch Bangboo notice: {len(launch_names)} names")
    for name in launch_names:
        cb = chan_by["zh-tw"].get(norm(name))
        if not cb:
            stop(f"launch Bangboo {name} not in the channel")
        added.setdefault(cb["id"], ("1.0", LAUNCH_BANGBOO_NOTICE, {"obtain": "channel"}))
    for cb in channel_bangboo:
        ver, notice, b = added.get(cb["id"], (None, None, None))
        bangboo.append({"id": cb["id"], "rank": cb["rank"], "names": cb["names"], "zh_cn": "channel",
                        "version": ver, "notice": notice, "obtain": ["channel"]})
    for key, (ver, notice, b) in added.items():
        if isinstance(key, int):
            continue
        names = dict(b["notice_names"])
        names["zh-cn"] = T2S.convert(names["zh-tw"])
        e = {"id": None, "rank": b["rank"], "names": {l: names[l] for l in ("en", "zh-tw", "zh-cn", "ja", "ko")},
             "zh_cn": "converted", "version": ver, "notice": notice, "obtain": [b["obtain"]]}
        if b.get("mode"):
            e["mode"] = mode_by_zh[b["mode"]]["key"]
        bangboo.append(e)
    # The Potential Archive store's Bangboo: a line of a version notice that lists Bangboo among the
    # store's items, the same line in each edition.
    def version_of(at: str) -> str:
        return [v["version"] for v in versions if v["update"]["at"] <= at][-1]

    for v in versions:
        nid = v["notice"]
        lines = {l: [t for _, t in blocks(nid, ed)] for l, ed in EDS.items()}
        hits = {l: [t for t in lines[l] if re.search(ARCHIVE[l], t) and re.search(BANGBOO_NAME[l], t)] for l in LANGS}
        n = {l: len(x) for l, x in hits.items()}
        if len(set(n.values())) != 1:
            stop(f"{nid} Potential Archive lines differ {n}")
        for k in range(n["en"]):
            got = {l: re.findall(BANGBOO_NAME[l], hits[l][k]) for l in LANGS}
            if len({len(x) for x in got.values()}) != 1:
                stop(f"{nid} Potential Archive Bangboo differ: {got}")
            for j in range(len(got["en"])):
                names = {l: got[l][j] for l in LANGS}
                e = next((x for x in bangboo if norm(x["names"]["zh-tw"]) == norm(names["zh-tw"])), None)
                if e is None:
                    # A Bangboo no version notice adds: the event notice that gives it away.
                    for en_ in EVENT_BANGBOO_NOTICES:
                        ev = {l: notice_text(en_, ed) for l, ed in EDS.items()}
                        if all(f"[{names[l]}]" in ev[l] or names[l] in ev[l] for l in LANGS):
                            at = load(NOTICES / f"{en_}-zh-tw.json")["dtStartTime"]
                            cn = T2S.convert(names["zh-tw"])
                            e = {"id": None, "rank": None, "names": {"en": names["en"], "zh-tw": names["zh-tw"], "zh-cn": cn,
                                                                    "ja": names["ja"], "ko": names["ko"]},
                                 "zh_cn": "converted", "version": version_of(at), "notice": en_, "obtain": ["event"]}
                            bangboo.append(e)
                            break
                    if e is None:
                        stop(f"{nid} Potential Archive Bangboo {names['en']}: no record and no event notice names it")
                for l in LANGS:
                    if norm(e["names"][l]) != norm(names[l]):
                        notes.append(f"{v['version']} Potential Archive line names {e['names']['en']} {names[l]!r} in {l}; the record has {e['names'][l]!r}")
                if "potential-archive" not in e["obtain"]:
                    e["obtain"].append("potential-archive")
                e.setdefault("potential_archive", []).append({"version": v["version"], "notice": nid})

    for rec in out_versions:
        for b in rec["bangboo"]:
            b.pop("notice_names", None)
            if b.get("mode"):
                b["mode"] = mode_by_zh[b["mode"]]["key"]

    prereqs = {k: {"kind": p["kind"], "season": p["season"], "number": p["number"], "notice": p["notice"],
                   "title": {l: p[l] for l in LANGS}} for k, p in PREREQ.items()}
    content = {
        "_about": {
            "source": "The \"[New Content]\" part of each version update notice from 1.1 on (records/notices.json, kind version), its four editions aligned by section and item; pipeline/build_version_content.py.",
            "versions": "One entry per version: version, notice id, then what the notice adds. Only entries of released agents and W-Engines (records/released.json).",
            "bangboo": "Bangboo the notice adds: id (Bangboo channel origin_item_id, null when outside the channel), rank, names (the channel's when it holds the Bangboo, else the notice's), obtain: channel (An Outstanding Partner), event (free from an event of that version) or mode (mode key).",
            "chapters": "Main story: key, kind (chapter, special = special episode, epilogue, interlude), season, number, part (A/B), title in four editions, requires (chapter keys, mode keys, or prerequisite keys of the top-level prerequisites map; a prerequisite with in: a place unlocked inside that chapter key), available (at, clock: UTC+8 = the update instant, server = each server's own clock).",
            "base_chapters": "The main story of version 1.0, which no version notice adds, in story order: key, kind (prologue, chapter, intermission, interlude), season 1, number, of (the part an intermission follows), title (null for an intermission), named (an intermission's name), notice (the later notice whose four editions name it).",
            "agent_stories": "Agent stories: agent id, title, requires, available.",
            "outfits": "Outfits first listed by that version: agent id or proxy key, names (outfit name, four editions), obtain: list of {kind: shop|story|event|signal-search|with, price and currency for shop when the notice gives the regular price, since (version, or 'after X' when the notice says after version X ends), set (names of the shop set it is sold in), outfit (for with: the outfit it comes with)}. listed_again: versions whose notices list it again. Discount prices, sale periods and limited bundles are left out.",
            "drive_discs": "Drive Disc sets the notice adds: id (records/drive-discs.json) and where they drop (mode and stage, four editions).",
            "modes": "Game modes, and nodes of a mode, the notice calls permanent: key, names, available, requires (inter_knot level, after: chapter, mode or prerequisite keys).",
            "stable": "Agents and W-Engines added to the Star-Studded Cast stable channel: kind, id, from_version; under the version they are added in when its notice names them, else under the version whose notice announces them.",
            "prerequisites": "Story pieces, places and stages a requirement names that no version notice adds, keyed by their zh-tw name, with the notice whose four editions give the names.",
        },
        "base_chapters": [dict(c, season=1) for c in BASE_CHAPTERS],
        "versions": out_versions,
        "prerequisites": prereqs,
    }
    bb = {
        "_about": {
            "source": f"Every Bangboo of the Bangboo channel (gacha_type {BANGBOO_CHANNEL}, official Signal Search details read {gday}, five editions), then those a version notice adds outside the channel.",
            "fields": "id: the channel's origin_item_id (null outside the channel); rank S/A as the channel lists it (items_pet_star_5 / _4); names in five languages; zh_cn: channel (the channel's zh-cn edition) or converted (OpenCC tw2s of the notice's zh-tw name); version and notice: the version notice that adds it, or the launch channel notice 124563 (1.0), or the event notice that gives it away (version from its publish date), else null (no notice dates it); rank null: no source gives it; obtain: channel, event, mode, potential-archive (the Potential Archive store); mode: the permanent mode key in records/version-content.json; potential_archive: the version notices that list it in that store.",
            "read": gday,
        },
        "entries": bangboo,
    }

    # Fail closed: no written string names an unreleased agent or W-Engine.
    for name, data in (("version-content.json", content), ("bangboo.json", bb)):
        text = json.dumps(data, ensure_ascii=False)
        for n in unreleased_names:
            if n in text and not re.fullmatch(r"[A-Za-z ]{2,4}", n):
                stop(f"{name} would name an unreleased entry: {n}")

    if show:
        for rec in out_versions:
            if rec["version"] in show:
                print_version(rec, content, bb)

    files = {"version-content.json": content, "bangboo.json": bb}
    if check:
        bad = [f for f, d in files.items() if not (REC / f).exists() or load(REC / f) != d]
        if bad:
            print("differs:", bad)
            return 1
        return 0
    if not show:
        for f, d in files.items():
            (REC / f).write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    counts = {k: sum(len(r[k]) for r in out_versions) for k in ("bangboo", "chapters", "agent_stories", "outfits", "drive_discs", "modes", "stable")}
    print(f"Bangboo records {len(bangboo)} ({sum(b['id'] is not None for b in bangboo)} in the channel); per version:", counts)
    if dropped:
        print("left out (unreleased):", *dropped, sep="\n  ")
    print("story items not kept:", len(skipped_story))
    if notes:
        print("notes:", *notes, sep="\n  ")
    return 0


PRICE = {"en": r"Monochrome\s*[×x]\s*([\d,]+)", "zh-tw": r"([\d,]+)\s*菲林底片", "ja": r"モノクローム\s*[×x]\s*([\d,]+)", "ko": r"모노크롬\s*[×x]\s*([\d,]+)"}


def classify_outfit(en: str, lines: list[str], version: str, nid: int) -> list[dict]:
    """Ways an outfit is obtained, from one ※ line (en, with the same line of each edition to check
    the regular price). Discount prices and sale periods are not kept."""
    # A bundle or limited gift box (a paid package that holds the outfit) is a sale, not a way of its own.
    if re.search(r"bundle|Limited Gift|cannot be stacked|Upon obtaining|Known issue", en, re.I):
        return []
    out = []
    if "Encrypted Master Tape" in en:
        out.append({"kind": "signal-search"})
    elif re.search(r"Main Story|main story", en) and re.search(r"free|claim", en):
        out.append({"kind": "story"})
    elif re.search(r"\bevent\b", en):
        out.append({"kind": "event"})
    # "will return through the Store" is a plan, not a way to obtain it.
    if re.search(r"Store|shop", en) and not re.search(r"will return", en):
        m = re.search(r"(?:revert to|discount ends,|permanently available in [^×]*? for) Monochrome ×([\d,]+)", en)
        ob = {"kind": "shop"}
        if m:
            price = int(m.group(1).replace(",", ""))
            for l, line in zip(LANGS, lines):
                got = [int(x.replace(",", "")) for x in re.findall(PRICE[l], line)]
                if price not in got:
                    stop(f"{nid} outfit price {price} not in the {l} line: {line}")
            ob.update({"price": price, "currency": "monochrome"})
        if out and out[0]["kind"] in ("event", "story"):
            ob["since"] = "after " + version  # the shop follows the free way (2.1: after the version ends)
        ma = re.search(r"After (?:the end of Version ([\d.]+)|Version ([\d.]+) ends)", en)
        if ma:
            ob["since"] = "after " + (ma.group(1) or ma.group(2))
        if "permanently available" in en:
            ob["since"] = version
        out.append(ob)
    if not out:
        stop(f"{nid} outfit line: how obtained? {en}")
    return out


def print_version(rec, content, bb):
    print(f"=== {rec['version']} (notice {rec['notice']})")
    for b in rec["bangboo"]:
        print("  Bangboo", b["rank"], " | ".join(b["names"][l] for l in LANGS), "|", b["obtain"])
    for c in rec["chapters"]:
        print("  chapter", c["key"], " | ".join(c["title"][l] for l in LANGS), "| requires", c["requires"], "|", c["available"])
    for s in rec["agent_stories"]:
        print("  agent story", s["agent"], " | ".join(s["title"][l] for l in LANGS), "|", s["requires"], "|", s["available"])
    for o in rec["outfits"]:
        print("  outfit", o.get("agent") or o.get("proxy"), " | ".join(o["names"][l] for l in LANGS), "|", o["obtain"])
    for d in rec["drive_discs"]:
        print("  Drive Disc", d["id"], " | ".join(f"{d['drop']['mode'][l]}: {d['drop']['stage'][l]}" for l in LANGS))
    for m in rec["modes"]:
        print("  mode", " | ".join(m["names"][l] for l in LANGS), "|", m["requires"], "|", m["available"])
    for s in rec["stable"]:
        print("  stable", s)


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Stop as e:
        print("stop:", e, file=sys.stderr)
        sys.exit(2)
