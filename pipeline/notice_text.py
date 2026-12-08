"""Plain text of a cached official notice (cache/notices/<id>-<edition>.json), and parsers for
the two kinds the records use: version update notices and banner (調頻) notices.

Only the zh-tw edition is parsed for structure; the other editions give names by position.
"""

import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOTICES = ROOT / "cache" / "notices"


def load(nid: int | str, edition: str = "zh-tw") -> dict:
    return json.loads((NOTICES / f"{nid}-{edition}.json").read_text(encoding="utf-8"))


def text(nid: int | str, edition: str = "zh-tw") -> str:
    d = load(nid, edition)
    t = re.sub(r"<br\s*/?>|</p>|</div>|</li>|</tr>|</h\d>|</td>", "\n", d["sContent"])
    t = re.sub(r"<[^>]+>", "", t)
    t = html.unescape(t).replace("\xa0", " ").replace("​", "")
    return re.sub(r"\n\s*\n+", "\n", t).strip()


# [名稱(屬性·特性)] for agents, [名稱(特性)] for W-Engines. Names may hold brackets of their own.
BRACKET = re.compile(r"\[([^\[\]()（）]+?)\[?[（(]([^()（）]+)[)）]\]")  # one notice writes [愛麗絲[(異常·物理)]
# 2024/08/14 06:00:00, 2024/8/14 06:00
DATETIME = re.compile(r"(\d{4})/(\d{1,2})/(\d{1,2}) (\d{1,2}):(\d{2})(?::(\d{2}))?")


def iso(m: re.Match) -> str:
    y, mo, d, h, mi, s = m.groups()
    return f"{y}-{int(mo):02d}-{int(d):02d} {int(h):02d}:{mi}:{s or '00'}"


def version_update(nid: int | str) -> dict:
    """Update start (UTC+8), and the new agents, W-Engines and Bangboo the notice lists."""
    t = text(nid)
    out: dict = {"id": int(nid), "start": None, "agents": [], "w_engines": [], "bangboo": []}
    m = re.search(r"【更新開始時間】\s*\n?\s*" + DATETIME.pattern + r"[^\n]*UTC\+8", t)
    if m:
        out["start"] = iso(re.match(DATETIME, m.group(0).split("】")[1].strip()))
    # Sections: 一、全新角色 … 二、全新音擎 … 三、全新邦布 … 四、…
    sections = re.split(r"\n(?:[一二三四五六七八九十]+、|▶)", "\n" + t)
    for sec in sections:
        head = sec.split("\n", 1)[0]
        if "角色" in head or "代理人" in head:
            key = "agents"
        elif "音擎" in head:
            key = "w_engines"
        elif "邦布" in head:
            key = "bangboo"
        else:
            continue
        pending = []  # entries listed since the last obtain line, which says how they are obtained
        last = None
        for line in sec.split("\n"):
            line = line.strip()
            m = re.match(r"[●•]\s*(?:([SAB])級|[^\[\s]*?)(代理人|音擎)\[(.+?)[（(]([^()（）]+)[)）]\]", line)
            mb = re.match(r"[●•]\s*([SA])級邦布\[(.+?)\]", line)
            if m or (mb and key == "bangboo"):
                e = ({"rank": m.group(1), "name": m.group(3), "tags": m.group(4), "obtain": []} if m
                     else {"rank": mb.group(1), "name": mb.group(2), "obtain": []})
                out[key].append(e)
                if last is not None and last["obtain"]:
                    pending = []
                pending.append(e)
                last = e
                continue
            if pending and "獲得" in line and not line.startswith(("•", "●")):
                # A "*" line names the entries it covers; a plain line follows its own entry.
                targets = [e for e in pending if e["name"] in line] if line.startswith(("*", "※")) else [last]
                for e in targets or pending:
                    e["obtain"].append(line.lstrip("*※ "))
    return out


# The Battle Pass (麗都城募) W-Engine choice: the one line of a version notice that lists the W-Engines
# the Great Builder's Certificate (偉大建設者憑證) offers, one to choose. Per edition: a phrase only that
# line holds, the word after which the names follow, and how a name is written.
PASS_LINE = {
    "zh-tw": ("「偉大建設者」", "音擎", r"\[([^\[\]]+)\]"),
    "en-us": ("Great Builder's Certificate", "W-Engines:", None),  # comma-separated, ends with "."
    "ja-jp": ("「偉大なる建設者の証」", "音動機", r"「([^「」]+)」"),
    "ko-kr": ("「위대한 건설자」", "W-엔진", r"\[([^\[\]]+)\]"),
}


def pass_w_engines(nid: int | str, edition: str = "zh-tw") -> list[str]:
    """The W-Engines a version notice lists as the Great Builder's Certificate choices, in its order."""
    key, after, name = PASS_LINE[edition]
    lines = [l for l in text(nid, edition).split("\n") if key in l and after in l]
    if len(lines) > 1:
        raise ValueError(f"notice {nid} ({edition}): {len(lines)} Battle Pass W-Engine lines")
    if not lines:
        return []
    part = lines[0].rsplit(after, 1)[1]
    if name is None:
        return [n.strip().rstrip(".").strip() for n in part.split(",")]
    return re.findall(name, part)


def _entries(line: str) -> tuple[list, list]:
    """S and A entries named in one featured line, each once, in order."""
    def uniq(items):
        seen, out = set(), []
        for n, g in items:
            if n not in seen:
                seen.add(n)
                out.append({"name": n, "tags": g})
        return out
    s_part, _, a_part = line.partition("A級")
    s = uniq(BRACKET.findall(s_part)) if "S級" in s_part else []
    a = [e for e in uniq(BRACKET.findall(a_part)) if e["name"] not in {x["name"] for x in s}]
    return s, a


PERIOD = re.compile(r"(?:調頻活動時間為|活動時間|調頻時間|【活動時間】)[】：:\s]*\n?\s*(?:•\s*)?([^\n，]+)")


def _period(block: str) -> str | None:
    m = PERIOD.search(block)
    if not m:
        return None
    p = m.group(1).replace("（伺服器時間）", "").replace("(伺服器時間)", "").strip()
    return p if (DATETIME.search(p) or "後" in p) else None


# A notice that spells a name otherwise than the official agent list or the game data.
NOTICE_SPELLING = {"塞維里安": "賽維里安", "維序者·特化型": "維序者-特化型"}

# A notice that spells a channel name otherwise than all the others.
CHANNEL_SPELLING = {"慵懒逐浪": "慵懶逐浪"}


def banner(nid: int | str) -> list[dict]:
    """The channels a banner notice opens: name, kind, period, featured S and A entries."""
    t = text(nid)
    title = load(nid)["sTitle"].strip()
    period = _period(t)
    channels = []
    # Newer notices: one block per channel, opened by "「名」調頻活動".
    heads = list(re.finditer(r"^「([^」]+)」(?:調頻活動|調頻說明)\s*$", t, re.M))
    for i, m in enumerate(heads):
        block = t[m.end(): heads[i + 1].start() if i + 1 < len(heads) else len(t)]
        block = block.split("\n※")[0]
        line = next((l for l in block.split("\n") if "[" in l and ("提升" in l or "包含" in l)), "")
        channels.append({"channel": m.group(1), "line": line, "period": _period(block) or period})
    if not channels:
        m = re.match(r"「(.+)」(?:調頻說明|调频说明)", title)
        name = m.group(1) if m else title
        line = next((l for l in t.split("\n") if "S級" in l and "提升" in l and "[" in l), "")
        if not line and "常駐頻道" in t:
            # The permanent channel: its trial line names the S-Rank agents it holds.
            trial = next((l for l in t.split("\n") if "可試用代理人" in l), "")
            line = "S級" + trial.split("可試用代理人", 1)[1].split("體驗")[0] + "的調頻" if trial else ""
        if not line:
            line = next((l for l in t.split("\n") if "[" in l and "提升" in l), "")
        channels.append({"channel": CHANNEL_SPELLING.get(name, name), "line": line, "period": period})
    for c in channels:
        line = c.pop("line")
        if "包含" in line:  # a rerun: every listed S entry can be chosen as the featured one
            c["s"] = [{"name": n, "tags": g} for n, g in BRACKET.findall(line.split("包含", 1)[1])]
            c["a"] = []
        else:
            c["s"], c["a"] = _entries(line)
        head = line.split("的調頻")[0].split("包含")[0]
        c["kind"] = "w-engine" if "音擎" in head and "代理人" not in head else "agent"
    return [{"notice": int(nid), "title": title, "channels": channels}]


def period_bounds(period: str | None, update_start: str | None) -> tuple[dict | None, dict | None]:
    """Start and end of a banner period. A start "after the update" (or after launch) is the update
    instant (UTC+8); a written date is server time (each server's own clock)."""
    if not period:
        return None, None
    dates = list(DATETIME.finditer(period))
    before = period[: dates[0].start()] if dates else period
    after_update = any(w in before for w in ("更新後", "上線後", "開啟後", "開服"))
    if after_update:
        start = {"at": update_start, "clock": "UTC+8", "after_update": True}
        end = {"at": iso(dates[0]), "clock": "server"} if dates else None
        return start, end
    if len(dates) >= 2:
        return {"at": iso(dates[0]), "clock": "server"}, {"at": iso(dates[1]), "clock": "server"}
    if len(dates) == 1:
        return {"at": iso(dates[0]), "clock": "server"}, None
    return None, None


# Channel names in the en-us, ja-jp and ko-kr editions, in the order the
# notice lists them. A notice for one channel names it in its title.
CHANNEL_HEAD = {
    "en-us": re.compile(r'^\s*"?([^"\n]{2,60}?)"?\s+(?:Signal Search|Channel)(?: Details| Event| Guide)?\s*$', re.M),
    "ja-jp": re.compile(r"^\s*(?:変調イベント)?「(.{1,40})」(?:変調詳細|変調イベント)?\s*$", re.M),
    "ko-kr": re.compile(r"^\s*「(.{1,40})」\s*변조 (?:이벤트|안내|설명)\s*$", re.M),
}


def channel_names(nid: int | str, edition: str) -> list[str]:
    pat = CHANNEL_HEAD[edition]
    names: list[str] = []
    for m in pat.finditer(text(nid, edition)):
        if m.group(1) not in names:
            names.append(m.group(1).strip())
    if not names:
        m = pat.match(load(nid, edition).get("sTitle", "").strip())
        if m:
            names.append(m.group(1).strip())
    return names
