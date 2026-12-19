"""Facts read from HoYoWiki (wiki.hoyolab.com), the publisher's wiki, into records/hoyowiki.json.

HoYoWiki is read in a browser at a human pace (pipeline/hoyowiki_read.mjs), never through its API, and
only facts are kept (AGENTS.md, SOURCES.md): skill names, skill multipliers and level-up materials,
Mindscape Cinema names and promotion materials of each agent, and the names, weaknesses and resistances of
the enemies. Its five editions (en-us, zh-tw,
zh-cn, ja-jp, ko-kr) are filled in by hand and disagree in places, so a value is taken only where the
editions or the agents agree, and is left out ("unknown") where they do not:

- Skills: six groups (Basic Attack, Dodge, Assist, Special Attack, Chain Attack and Ultimate, Core Skill).
  A group is kept only when the editions that give it (three at least) give the same number of names,
  as which edition is complete cannot be told otherwise; an edition's names without a skill type
  ("Pyre") are dropped first when the other editions have none. A name in the wrong script for its
  edition (a Spanish name in the Korean edition, Traditional characters in the Simplified one) leaves
  that edition's group out.
- Multipliers (owner, 2026-12-11): the table under each of the five skill icons (not the core skill's, whose
  columns differ by edition), a block per skill. A group's blocks are compared only where every edition
  that gives the group (three at least, English among them) gives as many blocks (an edition's extra block
  whose heading names none of its skill tabs set aside first), rows paired in order (an edition with
  fewer rows must match English rows number for number); a row is kept only where, at each of the 16
  levels, the editions that give a value there (three at least) give the same number (sign, digits,
  percent sign and unit kind: energy points, per second, seconds; an edition can omit the unit).
  Labels are each edition's own, or English where it has none in its script.
- Level-up materials (owner, 2026-12-11): each skill icon's table ends in a materials row (Lv. 2 to 12 for
  the five skill groups, A to F for the core skill); every such row of every edition is a witness, and a
  level is kept where the witnesses that give it (from three editions at least) give the same items and
  counts, else that level is left out. Items are the entries their icons open; their names are the titles of
  those entries in each edition.
- Mindscape Cinema: six names per edition; a name given twice in one edition is left out in both places.
- Promotion materials depend on specialty alone (every rank and specialty read gave the same counts).
  Each agent's own reading is the count most of its editions give; a specialty takes the counts most of
  its agents give (at least three of them, and three in four; both, where it has two), and an item's
  name in each edition is the name most agents of that specialty give in that edition (three at least;
  both, where it has two). An agent's own reading that differs is reported and its page shows none.
- Enemies: an enemy whose entry several editions list; its weaknesses and resistances are the list that
  at least three editions give (an empty list is unknown, not "none"). Only enemies whose entry id is not
  above the newest entry that a released version's notice names are kept, as HoYoWiki adds an enemy
  when its version is out; a name that holds an unreleased agent's name is left out.

  uv run -q --with opencc-python-reimplemented python3 -I pipeline/hoyowiki.py <reading.json>
  uv run -q --with opencc-python-reimplemented python3 -I pipeline/hoyowiki.py --birthdays <reading.json>
"""

import collections
import json
import re
import sys
from pathlib import Path

import opencc

sys.path.insert(0, str(Path(__file__).resolve().parent))
import news  # noqa: E402
import notice_text  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REC = ROOT / "records"
CACHE = ROOT / "cache"
OUT = REC / "hoyowiki.json"
EDITIONS = {"en": "en-us", "zh-tw": "zh-tw", "zh-cn": "zh-cn", "ja": "ja-jp", "ko": "ko-kr"}
GROUPS = ["basic", "dodge", "assist", "special", "chain", "core"]
ICONS = {"physical": "Physics", "fire": "Fire", "ice": "Ice", "electric": "Elec", "ether": "Ether", "wind": "Wind"}
DENNY = {"en": "Denny", "zh-tw": "丁尼", "zh-cn": "丁尼", "ja": "ディニー", "ko": "데니"}
DENNY_ENTRY = "32"  # the entry the Denny icon of every materials row opens
T2S = opencc.OpenCC("tw2s")
S2T = opencc.OpenCC("s2tw")
# HoYoWiki list names that are neither an agent's short nor full name on the official site, with the
# official post that gives the longer name.
NAMES = {"luciana de montefio": ("lucy", 124273)}  # Agent Record: "Luciana Auxesis Theodoro de Montefio"

HAN = re.compile(r"[㐀-鿿]")
KANA = re.compile(r"[぀-ヿ]")
HANGUL = re.compile(r"[가-힯]")
LATIN = re.compile(r"[A-Za-z]")


def script_ok(text, key, en=None):
    """Whether a name is written in its edition's script. A name in Latin letters alone (Roxy's "R.I.P.")
    passes in any edition when it is the English edition's name, punctuation aside."""
    def bare(x):
        return re.sub(r"[\W_]+", "", x or "").lower()
    if key != "en" and en and not (HAN.search(text) or KANA.search(text) or HANGUL.search(text)) and bare(text) == bare(en):
        return True
    if key == "en":
        return bool(LATIN.search(text)) and not (HAN.search(text) or KANA.search(text) or HANGUL.search(text))
    if key == "ko":
        return bool(HANGUL.search(text)) and not (HAN.search(text) or KANA.search(text))
    if key == "ja":
        return bool(KANA.search(text) or HAN.search(text)) and not HANGUL.search(text)
    ok = bool(HAN.search(text)) and not (KANA.search(text) or HANGUL.search(text))
    if key == "zh-cn":
        # Not Traditional: a zh-cn name that conversion to Simplified changes and conversion to
        # Traditional leaves alone was written in Traditional characters.
        ok = ok and not (T2S.convert(text) != text and S2T.convert(text) == text)
    return ok


def has_type(name):
    return ":" in name or "：" in name


def majority(values, least=3):
    """The value that at least `least` of `values` share, else None."""
    c = collections.Counter(json.dumps(v, ensure_ascii=False) for v in values)
    if not c:
        return None
    v, n = c.most_common(1)[0]
    return json.loads(v) if n >= least else None


def skills_of(reading, report, slug):
    """Each group's names in each edition, or None. A group is kept only when every edition that gives
    it gives the same number of names (after an edition's names without a skill type are dropped,
    when the others have none): which edition is complete cannot be told otherwise."""
    out = {}
    per = {k: reading.get(e, {}).get("skills") or [] for k, e in EDITIONS.items()}
    for g, group in enumerate(GROUPS):
        lists = {k: (v[g] if len(v) == 6 and v[g] else None) for k, v in per.items()}
        typed = [x for x in lists.values() if x and all(has_type(n) for n in x)]
        if typed:
            lists = {k: ([n for n in v if has_type(n)] if v and not all(has_type(n) for n in v) and
                         len([n for n in v if has_type(n)]) == len(typed[0]) else v) for k, v in lists.items()}
        sizes = {len(v) for v in lists.values() if v}
        if len(sizes) != 1 or sum(1 for v in lists.values() if v) < 3:
            out[group] = {k: None for k in EDITIONS}
            report.append(f"{slug}: skills, {group} left out (numbers of names by edition: "
                          f"{ {k: len(v) if v else 0 for k, v in lists.items()} })")
            continue
        names = {}
        for k, v in lists.items():
            en = lists.get("en") or []
            if v and len(set(v)) == len(v) and all(script_ok(n, k, en[i] if i < len(en) else None) for i, n in enumerate(v)):
                names[k] = v
            else:
                names[k] = None
                if v:
                    report.append(f"{slug}: skills, {group}, {k} left out ({v})")
        out[group] = names
    return out


def mindscapes_of(reading, report, slug):
    out = {}
    for k, e in EDITIONS.items():
        v = reading.get(e, {}).get("mindscapes") or []
        if len(v) != 6:
            out[k] = None
            report.append(f"{slug}: Mindscape Cinema, {k} left out ({len(v)} names)")
            continue
        twice = {n for n in v if v.count(n) > 1}
        en = reading.get("en-us", {}).get("mindscapes") or []
        names = [None if n in twice or not script_ok(n, k, en[i] if len(en) == 6 else None) else n for i, n in enumerate(v)]
        for i, n in enumerate(v):
            if names[i] is None:
                report.append(f"{slug}: Mindscape Cinema {i + 1}, {k} left out ({n!r})")
        out[k] = names
    return out


LEVELS = 16
NUM = re.compile(r"^([+-]?)(\d[\d,]*(?:\.\d+)?)\s*(%?)\s*(\D*)$")


# The unit words of the multiplier cells, by kind: energy points, energy per second, seconds. A cell with
# another word after its number (a stray "." or a second "%") is not a number.
UNITS = {"": "", "Pt": "pt", "pt": "pt", "點": "pt", "点": "pt",
         "/s": "/s", "Energy/s": "/s", "Energy/sec": "/s", "Pt/秒": "/s", "pt/秒": "/s", "pt/초": "/s",
         "點/秒": "/s", "点/秒": "/s", "s": "s", "秒": "s", "초": "s"}


def number(cell):
    """A multiplier cell as (sign, number, percent, unit kind), the number without trailing zeros, '-' for a
    level without a value, or None for a cell that is not a number."""
    import decimal
    t = (cell or "").replace(" ", "")
    if t in ("-", "—"):
        return "-"
    m = NUM.match(t)
    if not m or m.group(4) not in UNITS:
        return None
    return (m.group(1), format(decimal.Decimal(m.group(2).replace(",", "")).normalize(), "f"), m.group(3), UNITS[m.group(4)])


HEAD_CELL = re.compile(r"^(Lv\.?\s*\d+)?$", re.I)


def blocks_of(table):
    """The blocks of one icon's table: [(skill name, [(label, [cell] * 16)])]. A block starts with a row of the
    skill's name whose other cells are Lv.1 to Lv.16 (an edition can leave them blank or repeat one), or
    with the first row after a blank row; the materials row is not a block's."""
    out = []
    cur = None
    for row in table:
        if any(isinstance(c, dict) for c in row):
            cur = None
            continue
        cells = [c if isinstance(c, str) else None for c in row]
        while cells and cells[-1] == "":
            cells.pop()
        if not cells or not any(cells):
            cur = None
            continue
        if cur is None or all(HEAD_CELL.match(c or "") for c in cells[1:]):
            cur = (cells[0], [])
            out.append(cur)
        else:
            cur[1].append((cells[0], cells[1:]))
    return out


def _bare(x):
    return re.sub(r"[\W_]+", "", x or "").lower()


def _key(cells):
    """A row's values as compared between editions: one per level, "?" for a level the edition's table
    does not reach, None for a cell that is not a number; or None for a row longer than 16 levels or with
    no value at any level."""
    if len(cells) > LEVELS:
        return None
    v = [number(c) for c in cells] + ["?"] * (LEVELS - len(cells))
    if all(x in ("-", "?") for x in v):
        return None
    return [x if x in ("-", "?", None) else list(x) for x in v]


def _agree(vals):
    """One level's values from several editions as one value, or None where they differ: the same sign,
    number and percent sign, and no two unit kinds (an edition can give the number without its unit)."""
    if not vals or None in vals:
        return None
    if all(v == "-" for v in vals):
        return "-"
    if "-" in vals or len({json.dumps(v[:3]) for v in vals}) != 1 or len({v[3] for v in vals} - {""}) > 1:
        return None
    return vals[0][:3] + [max(v[3] for v in vals)]


def _same(a, b):
    """Two rows' keys give the same number at every level both give."""
    return a is not None and b is not None and all(_agree([x, y]) is not None for x, y in zip(a, b) if "?" not in (x, y))


def multipliers_of(reading, skills, report, slug):
    """Each skill's multiplier rows at Lv. 1 to 16, in the five skill groups (not the core skill, whose
    table has other columns). The editions' blocks are paired by the skill their headings name where all
    of them name one, else in order (a block whose headings name different skills is left out): an edition with more blocks than
    English first loses those whose heading names none of its skill tabs, and one whose blocks still do
    not pair is not compared for that group. In a block, an edition's rows are paired with English in
    order; an edition with fewer rows must give each of them with the same numbers as an English row,
    else the block is left out. A row is kept when, at each of the 16 levels, the editions that give a
    value there (three at least; an edition's table can stop before Lv. 16) give the same number (sign,
    value, percent sign and unit kind; trailing zeros aside, and an edition can omit the unit); an
    edition's label that is empty or in the wrong script is left out."""
    out = []
    for g, group in enumerate(GROUPS[:5]):
        per, tabs = {}, {}
        for k, e in EDITIONS.items():
            t = reading.get(e, {}).get("tables") or []
            s = reading.get(e, {}).get("skills") or []
            if len(t) == 6 and blocks_of(t[g]):
                per[k] = blocks_of(t[g])
                tabs[k] = {_bare(x) for x in (s[g] if len(s) == 6 else [])}
        if "en" not in per:
            if per:
                report.append(f"{slug}: multipliers, {group} left out (no English table)")
            continue
        n = len(per["en"])
        for k in list(per):
            if len(per[k]) > n:
                named = [b for b in per[k] if _bare(b[0]) in tabs[k]]
                if len(named) == n:
                    report.append(f"{slug}: multipliers, {group}, {k}: block not among its skills set aside "
                                  f"({[b[0] for b in per[k] if _bare(b[0]) not in tabs[k]]})")
                    per[k] = named
            if len(per[k]) != n:
                report.append(f"{slug}: multipliers, {group}, {k} not compared ({len(per[k])} blocks, English {n})")
                del per[k]
        if len(per) < 3:
            report.append(f"{slug}: multipliers, {group} left out (editions that pair: {sorted(per)})")
            continue
        # Where every heading of every edition names a different skill tab of the same set, the blocks
        # are paired by skill, as editions can list them in another order.
        idx = {k: [tab_index(h, skills[group].get(k)) for h, _ in v] for k, v in per.items()}
        if all(None not in x and len(set(x)) == n and set(x) == set(idx["en"]) for x in idx.values()):
            if any(x != idx["en"] for x in idx.values()):
                report.append(f"{slug}: multipliers, {group}: blocks paired by skill ({idx})")
            per = {k: [v[idx[k].index(i)] for i in idx["en"]] for k, v in per.items()}
        for b in range(n):
            names = block_names({k: v[b][0] for k, v in per.items()}, skills[group], report, slug)
            if names is None:
                continue
            en_rows = per["en"][b][1]
            given = {}  # edition -> {en row index: (label, key)}
            broken = None
            for k, v in per.items():
                rows = v[b][1]
                if len(rows) == len(en_rows):
                    given[k] = {i: (lab, _key(c), c) for i, (lab, c) in enumerate(rows)}
                    continue
                if len(rows) > len(en_rows):
                    report.append(f"{slug}: multipliers, {per['en'][b][0]}, {k} not compared "
                                  f"({len(rows)} rows, English {len(en_rows)})")
                    continue
                pair, i = {}, 0
                for lab, c in rows:
                    kk = _key(c)
                    while i < len(en_rows) and not _same(kk, _key(en_rows[i][1])):
                        i += 1
                    if i == len(en_rows):
                        break
                    pair[i] = (lab, kk, c)
                    i += 1
                if len(pair) != len(rows):
                    broken = (k, len(rows), len(en_rows))
                    break
                given[k] = pair
            if broken:
                report.append(f"{slug}: multipliers, {per['en'][b][0]} left out ({broken[0]} gives {broken[1]} rows, "
                              f"English {broken[2]}, and its numbers do not all match English rows)")
                continue
            rows = []
            for r, (en_lab, en_cells) in enumerate(en_rows):
                by = {k: p[r] for k, p in given.items() if r in p}
                keys = {k: x[1] for k, x in by.items()}
                levels = [{k: x[i] for k, x in keys.items() if x is not None and x[i] != "?"} for i in range(LEVELS)]
                bad = [i for i, lv in enumerate(levels) if len(lv) < 3 or _agree(list(lv.values())) is None]
                if len(by) < 3 or None in keys.values() or bad:
                    diff = [(i + 1, {k: (x[2][i] if i < len(x[2]) else "?") for k, x in by.items()}) for i in bad]
                    report.append(f"{slug}: multipliers, {per['en'][b][0]} / {en_lab} left out "
                                  f"(editions {sorted(by)}; differs: {diff or [k for k, x in keys.items() if x is None]})")
                    continue
                v = [_agree(list(lv.values())) for lv in levels]
                label = {}
                for k in EDITIONS:
                    lab = by[k][0] if k in by else None
                    label[k] = lab if lab and script_ok(lab, k, en_lab) else None
                if not label["en"]:
                    report.append(f"{slug}: multipliers, {per['en'][b][0]} row {r + 1}: no English label; left out")
                    continue
                rows.append({"label": label, "values": [x if x == "-" else f"{x[0]}{x[1]}{x[2]}{'' if x[3] == 'pt' else x[3]}" for x in v]})
            if rows:
                out.append({"group": group, "name": names, "rows": rows})
    return out


def tab_index(header, tabs):
    """The index of the skill tab a block's heading names: the same name, spaced or punctuated
    differently ("Thunder Bolt", "Thunderbolt"), else the one tab whose part after the type has the
    same name (a heading can give the wrong type), else None."""
    def bare(x):
        return re.sub(r"[\W_]+", "", x or "").lower()

    def tail(x):
        return bare(re.split(r"[:：]", x or "", maxsplit=1)[-1])
    tabs = tabs or []
    same = [i for i, t in enumerate(tabs) if bare(t) == bare(header)]
    if len(same) == 1:
        return same[0]
    same = [i for i, t in enumerate(tabs) if tail(t) and tail(t) == tail(header)]
    return same[0] if len(same) == 1 else None


def block_names(headers, skills, report, slug):
    """A block's skill name in each edition. The editions' headings that name a skill tab must all name
    the same one, and then each edition gives that tab's name; where they name different skills, which
    skill the block is cannot be told and it is left out (None); where none names a tab, each edition's
    heading in its own script."""
    idx = {k: tab_index(h, skills.get(k)) for k, h in headers.items()}
    found = {i for i in idx.values() if i is not None}
    if len(found) == 1:
        i = found.pop()
        return {k: (skills[k][i] if skills.get(k) and i < len(skills[k]) else None) for k in EDITIONS}
    if found:
        report.append(f"{slug}: multipliers, block {headers.get('en')!r} left out (headings name different skills: {idx})")
        return None
    return {k: (headers[k] if headers.get(k) and script_ok(headers[k], k) else None) for k in EDITIONS}


def repeats(items):
    """True when a level's [entry, count] list names one entry more than once."""
    return len({e for e, _ in items}) != len(items)


def materials_of(reading, report, slug):
    """The level-up materials of the five skill groups (Lv. 2 to 12) and of the core skill (A to F):
    {"skill": [{level, items: [[entry, count]]}], "core": [...]}. Every materials row an edition gives (under
    each of the five skill icons, and under the core skill's) is a witness; a level is kept where the
    witnesses that give it, from three editions at least, all give the same items and counts, and is left
    out where any of them differs, or where it names one entry twice (two icons that open the same entry:
    one of them was read wrong, or the source links it wrong, and which item it stands for is unknown)."""
    def cells(row):
        """The cells after the label, without blank cells before the first one with items or after the last
        (an edition can give a blank Lv. 1 cell, another none). A count that is not a number is None, and a
        cell with an icon whose entry was not read is None."""
        out = [sorted([e, int(n.replace(",", "")) if re.fullmatch(r"[\d,]+", n or "") else None] for e, n in c["items"])
               if isinstance(c, dict) and all(e for e, _ in c["items"]) else None for c in row[1:]]
        while out and out[0] is None:
            out.pop(0)
        while out and out[-1] is None:
            out.pop()
        return out
    out = {}
    for what, groups, size, names in (("skill", range(5), 11, None), ("core", [5], 6, "ABCDEF")):
        wit = []
        for k, e in EDITIONS.items():
            t = reading.get(e, {}).get("tables") or []
            if len(t) != 6:
                continue
            for g in groups:
                for r in t[g]:
                    if any(isinstance(c, dict) for c in r):
                        c = cells(r)
                        if len(c) == size:
                            wit.append((k, g, c))
                        else:
                            report.append(f"{slug}: {what} materials, {k} group {g + 1} set aside ({len(c)} cells)")
        steps, dropped = [], []
        for i in range(size):
            given = [(k, g, c[i]) for k, g, c in wit if c[i] is not None]
            vals = {json.dumps(v) for _, _, v in given}
            ok = (len({k for k, _, _ in given}) >= 3 and len(vals) == 1
                  and not any(n is None for _, n in given[0][2]) and any(e == DENNY_ENTRY for e, _ in given[0][2]))
            level = names[i] if names else i + 2
            if ok and repeats(given[0][2]):
                dropped.append(level)
                report.append(f"{slug}: {what} materials, level {level} left out (one entry named twice: {given[0][2]})")
            elif ok:
                steps.append({"level": level, "items": given[0][2]})
            else:
                dropped.append(level)
                if len(vals) > 1:
                    common = collections.Counter(json.dumps(v) for _, _, v in given).most_common(1)[0][0]
                    odd = [f"{k}/{g + 1}: {v}" for k, g, v in given if json.dumps(v) != common]
                    report.append(f"{slug}: {what} materials, level {level} left out (most give {common}; {'; '.join(odd)})")
                else:
                    report.append(f"{slug}: {what} materials, level {level} left out "
                                  f"(editions: {sorted({k for k, _, _ in given})}; {next(iter(vals), None)})")
        out[what] = steps or None
    return out


PAIR = re.compile(r"(\S.*?)\s+([\d,]+)(?=\s|$)")


def promotion_of(reading):
    """{edition key: [(level, [(name, count)])]} from the text of each promotion step."""
    out = {}
    for k, e in EDITIONS.items():
        steps = []
        for p in reading.get(e, {}).get("promotion") or []:
            if p["text"] in ("", "-"):
                continue
            pairs = [(n.strip(), int(c.replace(",", ""))) for n, c in PAIR.findall(p["text"])]
            steps.append((int(p["level"]), pairs))
        out[k] = steps
    return out


def counts(steps, key):
    """[(level, denny, item count)] when each step has Denny and one other item."""
    rows = []
    for level, pairs in steps:
        denny = [c for n, c in pairs if n == DENNY[key]]
        other = [(n, c) for n, c in pairs if n != DENNY[key]]
        if len(denny) != 1 or len(other) != 1:
            return None
        rows.append((level, denny[0], other[0][1]))
    return rows


def released_notice_text():
    """The English text of every notice in records/notices.json (version and banner notices)."""
    import html
    text = []
    for n in json.loads((REC / "notices.json").read_text(encoding="utf-8")):
        f = CACHE / "notices" / f"{n['id']}-en-us.json"
        if f.exists():
            d = json.loads(f.read_text(encoding="utf-8"))
            d = d[0] if isinstance(d, list) else d
            text.append(re.sub(r"<[^>]+>", " ", d.get("sTitle", "") + " " + d.get("sContent", "")))
    return re.sub(r"\s+", " ", html.unescape(" ".join(text)))


def date_enemies(enemies):
    """Match complete names in the additions list in at least two editions of a released notice.
    A variant, visual update or balance change does not date the underlying enemy."""
    patterns = {
        "en": r"(?:Adds (?:the )?)?[Nn]ew enem(?:y|ies)[:,]? (.+?)(?: have been added)?\.?",
        "zh-tw": r"新增了敵人(「.+」)。",
        "ja": r"(?:新たな)?(?:敵|エネミー)(「.+」)(?:を追加しました|が登場)。",
        "ko": r"(?:신규 )?적 (「.+」)[을를이가]? (?:신규 )?추가(?:했습니다\.|되었습니다\.)?",
    }

    def key(name):
        return re.sub(r'[\s「」『』"·・—-]', '', name).casefold()

    for v in json.loads((REC / "versions.json").read_text(encoding="utf-8")):
        names = {}
        for lang, pattern in patterns.items():
            names[lang] = []
            for line in re.split(r"[●•\n]", notice_text.text(v["notice"], EDITIONS[lang])):
                m = re.fullmatch(pattern, line.strip())
                if m:
                    if lang == "en":
                        # The English list puts the separating comma inside a closing quote in 3.0.
                        items = re.split(r',? and |, ', m[1].replace(',"', '",'))
                    else:
                        items = re.findall("「([^」]+)」", m[1])
                    names[lang].extend(map(key, items))
        if len({len(items) for items in names.values()}) != 1:
            sys.exit(f"{v['notice']}: enemy list lengths differ between editions")
        for row in zip(*names.values()):
            hits = [e for e in enemies if sum(bool(e["name"][lang]) and key(e["name"][lang]) == name
                                             for lang, name in zip(names, row)) >= 2]
            if len(hits) > 1 or any("version" in e for e in hits):
                sys.exit(f"{v['notice']}: ambiguous enemy addition {row}")
            if hits:
                hits[0]["version"] = v["version"]


def birthdays(reading):
    """Compare HoYoWiki's Birthday field (English entries) with the birthdays of records/agents.json.
    Prints only; HoYoWiki is a second witness here, not a source of a page."""
    agents = json.loads((REC / "agents.json").read_text(encoding="utf-8"))
    months = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
    by_name = {x["id"]: x["name"] for x in reading["agentIds"] if x["id"]}
    agree, differ, extra = [], [], []
    for eid, text in (reading.get("birthdays") or {}).items():
        a = news.match(by_name[eid], agents) or next((b for b in agents if b["slug"] == NAMES.get(by_name[eid].lower(), ("",))[0]), None)
        if a is None:
            hits = [b for b in agents if (b["full_name"].get("en") or "").lower().split(" ")[0] == by_name[eid].lower().split(" ")[0]]
            a = hits[0] if len(hits) == 1 else None
        if a is None:
            continue
        m = re.match(r"([A-Za-z]{3})\w*\.?\s+(\d{1,2})$", text or "")
        hw = (months.index(m.group(1).lower()) + 1, int(m.group(2))) if m else None
        b = a.get("birthday")
        if not b:
            extra.append((a["slug"], text))
        elif hw == (b["month"], b["day"]):
            agree.append(a["slug"])
        else:
            differ.append((a["slug"], f"{b['month']}-{b['day']}", text))
    print(f"birthdays: {len(agree)} agree, {len(differ)} differ: {differ}")
    print(f"HoYoWiki gives a birthday that no official post dates (not used): {extra}")


def tidy(x):
    """A name as one line: a line break between letters of a script without spaces is dropped, others become a space."""
    if isinstance(x, str):
        x = re.sub(r"(?<=[\u3000-\u9fff\uff00-\uffef])\s*\n\s*|\s*\n\s*(?=[\u3000-\u9fff\uff00-\uffef])", "", x)
        return re.sub(r"\s+", " ", x).strip()
    if isinstance(x, list):
        return [tidy(v) for v in x]
    if isinstance(x, dict):
        return {k: tidy(v) for k, v in x.items()}
    return x


def main():
    if sys.argv[1] == "--birthdays":
        return birthdays(json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")))
    reading = tidy(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
    agents = json.loads((REC / "agents.json").read_text(encoding="utf-8"))
    chars = json.loads((CACHE / "official" / "characters-en-us.json").read_text(encoding="utf-8"))
    official_names = {(json.loads(x["sExt"]).get(f) or "").strip().lower() for x in chars for f in ("chara-name-en", "chara-name")}
    official_names.discard("")
    report = []

    def agent_of(name):
        """Our agent for a HoYoWiki or official English name, or None."""
        n = name.strip().lower()
        a = news.match(name, agents)
        if a is None and n in NAMES:
            a = next(b for b in agents if b["slug"] == NAMES[n][0])
        if a is None:
            # A full name with more or fewer words than the official list gives ("Alexandrina
            # Sebastiane" for "Alexandrina"): one agent whose full name starts with the same word.
            hits = [b for b in agents if (b["full_name"].get("en") or "").lower().split(" ")[0] == n.split(" ")[0]]
            a = hits[0] if len(hits) == 1 else None
        return a

    # Official characters that are not released agents (no agent's official entry): their names keep
    # an enemy or a list entry out.
    ours = {(a.get("art") or {}).get("official_id") for a in agents}
    unreleased = {(json.loads(x["sExt"]).get(f) or "").strip().lower() for x in chars if x["iInfoId"] not in ours
                  for f in ("chara-name-en", "chara-name")} - {""}

    # Agents: HoYoWiki's English list name -> our agent.
    entry_of = {}
    for x in reading["agentIds"]:
        if not x["id"]:
            continue
        a = agent_of(x["name"])
        if a is None:
            if x["name"].strip().lower() in unreleased or any(x["name"].strip().lower().split(" ")[0] == u.split(" ")[0] for u in unreleased):
                continue  # an agent that is not released
            sys.exit(f"HoYoWiki agent {x['name']!r} ({x['id']}): no agent of records/agents.json")
        if a["id"] in entry_of:
            sys.exit(f"{a['slug']}: two HoYoWiki entries ({entry_of[a['id']]}, {x['id']})")
        entry_of[a["id"]] = x["id"]
    missing = [a["slug"] for a in agents if a["id"] not in entry_of]
    if missing:
        report.append(f"no HoYoWiki entry: {missing}")

    rec_agents = {}
    own = {}
    for a in agents:
        eid = entry_of.get(a["id"])
        r = reading["agents"].get(eid) if eid else None
        if not r:
            continue
        skills = skills_of(r, report, a["slug"])
        rec_agents[a["id"]] = {"slug": a["slug"], "entry": eid,
                               "skills": skills,
                               "mindscapes": mindscapes_of(r, report, a["slug"]),
                               "promotion": None,
                               "multipliers": multipliers_of(r, skills, report, a["slug"]),
                               "materials": materials_of(r, report, a["slug"])}
        steps = promotion_of(r)
        per = {k: counts(v, k) for k, v in steps.items()}
        own[a["id"]] = (majority([v for v in per.values() if v], 2), steps)

    # Item names of the level-up materials: each edition's title of the item's entry, in its script.
    items = {}
    for rec in rec_agents.values():
        for what, steps in rec["materials"].items():
            for st in steps or []:
                for e, _ in st["items"]:
                    if e in items:
                        continue
                    got = (reading.get("items") or {}).get(e) or {}
                    items[e] = {k: (got.get(ed) if got.get(ed) and script_ok(got.get(ed), k, got.get("en-us")) else None) for k, ed in EDITIONS.items()}
                    for k in EDITIONS:
                        if not items[e][k]:
                            report.append(f"item entry {e}: no name in {k} ({got.get(EDITIONS[k])!r})")
    for rec in rec_agents.values():
        for what, steps in rec["materials"].items():
            if steps and any(not items[e]["en"] for st in steps for e, _ in st["items"]):
                report.append(f"{rec['slug']}: {what} materials left out (an item with no English name)")
                rec["materials"][what] = None
            elif steps and (items.get(DENNY_ENTRY) or {}).get("en") != DENNY["en"]:
                report.append(f"{rec['slug']}: {what} materials left out (entry {DENNY_ENTRY} is not named {DENNY['en']})")
                rec["materials"][what] = None

    # Promotion: specialty. Every rank and specialty read gave the same counts, and an
    # item's name follows the specialty, so A- and S-Rank agents of one specialty are one group.
    groups = collections.defaultdict(list)
    for a in agents:
        if a["id"] in own and own[a["id"]][0]:
            groups[a["specialty"]].append(a["id"])
    promotion = {}
    for spec, ids in sorted(groups.items()):
        vals = [own[i][0] for i in ids]
        least = min(3, len(vals))
        v = majority(vals, least) if least >= 2 else None
        agree = sum(1 for x in vals if x == v)
        if not v or (len(vals) < 3 and agree < len(vals)) or agree * 4 < len(vals) * 3:
            report.append(f"promotion {spec}: no count most agents give ({agree} of {len(vals)})")
            continue
        promotion[spec] = {"steps": [{"level": l, "denny": d, "count": c} for l, d, c in v], "agents": len(vals), "agree": agree}
        for i in ids:
            if own[i][0] != v:
                report.append(f"{rec_agents[i]['slug']}: promotion counts differ from most {spec} agents; left out")
    # Item names per specialty, step and edition: the name most agents of that specialty give (three at
    # least; every one of them where the specialty has two).
    names = {}
    for a in agents:
        if a["id"] not in own:
            continue
        for k, steps in own[a["id"]][1].items():
            for level, pairs in steps:
                for n, c in pairs:
                    if n != DENNY[k] and script_ok(n, k):
                        names.setdefault((a["specialty"], level, k), []).append(n)
    for spec, p in promotion.items():
        for s in p["steps"]:
            s["item"] = {}
            for k in EDITIONS:
                got = collections.Counter(names.get((spec, s["level"], k), []))
                if got and got.most_common(1)[0][1] >= min(3, p["agents"]):
                    s["item"][k] = got.most_common(1)[0][0]
                else:
                    s["item"][k] = None
                    report.append(f"promotion {spec} Lv. {s['level']}: no item name most agents give in {k}")
    for a in agents:
        g = promotion.get(a["specialty"])
        if a["id"] in rec_agents and g and own[a["id"]][0] == [[s["level"], s["denny"], s["count"]] for s in g["steps"]]:
            rec_agents[a["id"]]["promotion"] = a["specialty"]

    # Enemies.
    # Older readings also caught "+3"/"+5" badges that open the same card.
    # Never let one overwrite the name, or pick the last of two conflicting entries.
    lists = {}
    for k, ed in EDITIONS.items():
        lists[k] = {}
        for x in reading["enemies"].get(ed, {}).get("list", []):
            if not x["id"] or re.fullmatch(r"\+\d+", x["name"]):
                continue
            if lists[k].setdefault(x["id"], x) != x:
                sys.exit(f"Conflicting enemy cards for {ed} entry {x['id']}")
    ids = sorted({i for v in lists.values() for i in v}, key=int)
    text = released_notice_text()
    named = [i for i in ids if lists["en"].get(i) and lists["en"][i]["name"] in text]
    newest = max(int(i) for i in named)
    enemies = []
    for i in ids:
        if int(i) > newest:
            report.append(f"enemy entry {i}: above the newest entry a released notice names ({newest}); left out")
            continue
        xs = {k: v.get(i) for k, v in lists.items()}
        if sum(1 for x in xs.values() if x) < 3:
            report.append(f"enemy entry {i}: in {sum(1 for x in xs.values() if x)} editions; left out")
            continue
        if any(u in (xs["en"] or {}).get("name", "").lower() for u in unreleased):
            report.append(f"enemy entry {i}: names an unreleased agent; left out")
            continue
        name = {k: (x["name"] if x and script_ok(x["name"], k) else None) for k, x in xs.items()}
        if not name["en"]:
            report.append(f"enemy entry {i}: no English name; left out")
            continue

        def attrs(field):
            v = majority([sorted(x[field] or []) for x in xs.values() if x], 3)
            if not v:
                return None
            bad = [x for x in v if x not in ICONS]
            if bad:
                sys.exit(f"enemy entry {i}: unknown attribute icon {bad}")
            return [ICONS[x] for x in v]

        weak, res = attrs("weak"), attrs("res")
        if not weak and not res:
            report.append(f"enemy entry {i} ({name['en']}): no weakness or resistance the editions agree on; left out")
            continue
        enemies.append({"entry": i, "name": name, "weak": weak, "res": res})

    date_enemies(enemies)
    out = {
        "_about": "Facts read from HoYoWiki (wiki.hoyolab.com) in a browser, written by pipeline/hoyowiki.py. "
                  "Keys of skills and Mindscape names: record keys of the five editions; null is unknown. "
                  "multipliers: per skill, rows of a label per edition and the values at Lv. 1 to 16 ('-': none at that level); "
                  "materials: level-up materials of the five skill groups (Lv. 2 to 12) and of the core skill (A to F), "
                  "as [item entry, count], the item names in items. Enemy version: explicit addition in a released update notice (records/versions.json).",
        "read": reading["read"][:10],
        "agents": rec_agents,
        "promotion": promotion,
        "items": {e: items[e] for e in sorted(items, key=int)},
        # Resumed readings can span several days. Older files have just the file's start date.
        "enemies_read": min(reading["enemies"].get(ed, {}).get("read", reading["read"])[:10]
                            for ed in EDITIONS.values()),
        "enemies": enemies,
        "newest_named_enemy_entry": newest,
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"agents {len(rec_agents)}, promotion groups {len(promotion)}, enemies {len(enemies)}")
    for line in report:
        print("  " + line)


# --- Page sections (build_pages.py for en, zh-tw, ja, ko; scripts/to-zh-cn.py for zh-cn) -------------
# `key` is the record key of the edition the names come from; `lab` is the label language
# (zh-cn pages take the zh-tw labels, which scripts/to-zh-cn.py converts).

LABELS = {
    "skills": {"en": "Skills", "zh-tw": "技能", "ja": "スキル", "ko": "스킬"},
    "type": {"en": "Type", "zh-tw": "類型", "ja": "種類", "ko": "유형"},
    "names": {"en": "Names", "zh-tw": "名稱", "ja": "名称", "ko": "이름"},
    "mindscape": {"en": "Mindscape Cinema", "zh-tw": "意象影畫", "ja": "心象映画", "ko": "형상 시네마"},
    "cinema": {"en": "Cinema", "zh-tw": "影畫", "ja": "映画", "ko": "시네마"},
    "name": {"en": "Name", "zh-tw": "名稱", "ja": "名称", "ko": "이름"},
    "materials": {"en": "Promotion materials", "zh-tw": "突破材料", "ja": "突破素材", "ko": "돌파 재료"},
    "promotion": {"en": "Promotion", "zh-tw": "突破", "ja": "突破", "ko": "돌파"},
    "level": {"en": "Level", "zh-tw": "等級", "ja": "レベル", "ko": "레벨"},
    "material": {"en": "Material", "zh-tw": "材料", "ja": "素材", "ko": "재료"},
    "added": {"en": "Added in", "zh-tw": "加入版本", "ja": "実装バージョン", "ko": "추가 버전"},
    "enemy": {"en": "Enemy", "zh-tw": "敵人", "ja": "エネミー", "ko": "적"},
    "weak": {"en": "Weaknesses", "zh-tw": "弱點", "ja": "弱点", "ko": "약점"},
    "res": {"en": "Resistances", "zh-tw": "抗性", "ja": "耐性", "ko": "저항"},
}
GROUP_LABELS = {
    "basic": {"en": "Basic Attack", "zh-tw": "普通攻擊", "ja": "通常攻撃", "ko": "일반 공격"},
    "dodge": {"en": "Dodge", "zh-tw": "閃避", "ja": "回避", "ko": "회피"},
    "assist": {"en": "Assist", "zh-tw": "支援技", "ja": "支援スキル", "ko": "지원 스킬"},
    "special": {"en": "Special Attack", "zh-tw": "特殊技", "ja": "特殊スキル", "ko": "특수 스킬"},
    "chain": {"en": "Chain Attack and Ultimate", "zh-tw": "連攜技與終結技", "ja": "連携スキル・終結スキル", "ko": "콤보 스킬·궁극기"},
    "core": {"en": "Core Skill", "zh-tw": "核心技", "ja": "コアスキル", "ko": "핵심 스킬"},
}
_ESC = re.compile(r"([\\`*_\[\]<>|~])")


def lab_of(table, lab):
    """A label in language `lab`; zh-cn converts the zh-tw label."""
    return T2S.convert(table["zh-tw"]) if lab == "zh-cn" else table[lab]


def esc(text):
    return _ESC.sub(r"\\\1", text)


def _table(head, rows):
    out = ["| " + " | ".join(head) + " |", "| " + " | ".join("---" for _ in head) + " |"]
    return out + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]


def skills_section(rec, key, lab):
    """Skill names by group: the groups the English edition gives (every language shows the same facts),
    in this edition's names, or the English ones where it has none (a name with no source in a
    language stays as the primary page writes it)."""
    rows = []
    for g in GROUPS:
        en = rec["skills"][g].get("en")
        v = rec["skills"][g].get(key) or en
        if en:
            rows.append((lab_of(GROUP_LABELS[g], lab), " / ".join(esc(n) for n in v)))
    if not rows:
        return []
    return [f"## {lab_of(LABELS['skills'], lab)}", ""] + _table([lab_of(LABELS["type"], lab), lab_of(LABELS["names"], lab)], rows) + [""]


SKILL_LABELS = {
    "mult": {"en": "Skill multipliers", "zh-tw": "技能倍率", "ja": "スキル倍率", "ko": "스킬 배율"},
    "skillmat": {"en": "Skill level-up materials", "zh-tw": "技能升級素材", "ja": "スキルレベルアップ素材", "ko": "스킬 레벨업 소재"},
    "coremat": {"en": "Core Skill level-up materials", "zh-tw": "核心技升級素材", "ja": "コアスキルレベルアップ素材", "ko": "핵심 스킬 레벨업 소재"},
    "items": {"en": "Materials", "zh-tw": "素材", "ja": "素材", "ko": "소재"},
}
MULT_COLUMNS = 8
ITEM_SEP = {"en": ", ", "zh-tw": "、", "ja": "、", "ko": ", "}


def item_name(items, entry, key):
    names = items.get(entry) or {}
    return names.get(key) or names.get("en")


def skill_sections(rec, items, key, lab, level_text):
    """The skill names, then the multipliers and the level-up materials (h3 under the skill heading), so that
    scripts/to-zh-cn.py replaces the whole section with the zh-cn edition's names and labels. The
    multipliers are one table per skill (h4: the skill's name), a row per level and a column per
    multiplier, as 16 levels side by side do not fit a page; a skill with more than MULT_COLUMNS
    multipliers has several tables of as many columns, in the source's order. `items`: the item names of
    records/hoyowiki.json; `level_text(n)`: the page's way of writing a level."""
    out = skills_section(rec, key, lab)
    sub = []
    blocks = rec.get("multipliers") or []
    if blocks:
        sub += [f"### {lab_of(SKILL_LABELS['mult'], lab)}", ""]
        for b in blocks:
            sub += [f"#### {esc(b['name'].get(key) or b['name']['en'])}", ""]
            n = -(-len(b["rows"]) // MULT_COLUMNS)
            size = -(-len(b["rows"]) // n)
            for part in (b["rows"][j:j + size] for j in range(0, len(b["rows"]), size)):
                sub += _table([lab_of(LABELS["level"], lab)] + [esc(r["label"].get(key) or r["label"]["en"]) for r in part],
                              [[level_text(i)] + [r["values"][i - 1] for r in part] for i in range(1, LEVELS + 1)]) + [""]
    l = "zh-tw" if lab == "zh-cn" else lab
    for what, head in (("skill", "skillmat"), ("core", "coremat")):
        steps = (rec.get("materials") or {}).get(what)
        if not steps:
            continue
        rows = []
        for st in steps:
            denny = [n for e, n in st["items"] if item_name(items, e, "en") == DENNY["en"]]
            other = [f"{esc(item_name(items, e, key))} ×{n}" for e, n in st["items"] if item_name(items, e, "en") != DENNY["en"]]
            rows.append((level_text(st["level"]) if isinstance(st["level"], int) else st["level"],
                         f"{denny[0]:,}" if denny else "", ITEM_SEP[l].join(other)))
        sub += [f"### {lab_of(SKILL_LABELS[head], lab)}", ""] + _table(
            [lab_of(LABELS["level"], lab), lab_of(DENNY_LABEL, lab), lab_of(SKILL_LABELS["items"], lab)], rows) + [""]
    if sub and not out:
        out = [f"## {lab_of(LABELS['skills'], lab)}", ""]
    return out + sub


def mindscape_section(rec, key, lab):
    """The Mindscape Cinema names the English edition gives, in this edition's names or the English ones."""
    v = rec["mindscapes"].get(key) or [None] * 6
    en = rec["mindscapes"].get("en") or [None] * 6
    rows = [(i + 1, esc(v[i] or en[i])) for i in range(6) if en[i]]
    if not rows:
        return []
    return [f"## {lab_of(LABELS['mindscape'], lab)}", ""] + _table([lab_of(LABELS["cinema"], lab), lab_of(LABELS["name"], lab)], rows) + [""]


def materials_section(rec, promotion, key, lab, level_text):
    """`level_text(level)`: the page's way of writing a level (Lv. 10, Lv.10). An item name the edition
    lacks is the English one."""
    g = promotion.get(rec.get("promotion") or "")
    if not g:
        return []
    rows = []
    for i, s in enumerate(g["steps"]):
        item = s["item"].get(key) or s["item"]["en"]
        rows.append((i + 1, level_text(s["level"]), f"{s['denny']:,}", f"{esc(item)} ×{s['count']}"))
    return [f"## {lab_of(LABELS['materials'], lab)}", ""] + _table(
        [lab_of(LABELS["promotion"], lab), lab_of(LABELS["level"], lab), lab_of(DENNY_LABEL, lab), lab_of(LABELS["material"], lab)], rows) + [""]


DENNY_LABEL = {"en": "Denny", "zh-tw": "丁尼", "ja": "ディニー", "ko": "데니"}
LEVEL_SEP = {"en": ", ", "zh-tw": "、", "ja": "、", "ko": ", "}


def seal_columns(promotion):
    """The levels of each seal: runs of steps that take one item, the same in every specialty (or None)."""
    def runs(steps):
        out = []
        for s in steps:
            if out and out[-1][0] == s["item"]["en"]:
                out[-1][1].append(s["level"])
            else:
                out.append((s["item"]["en"], [s["level"]]))
        return [levels for _, levels in out]
    found = {json.dumps(runs(g["steps"])) for g in promotion.values()}
    return runs(next(iter(promotion.values()))["steps"]) if len(found) == 1 else None


def seal_head(levels, lab, level_text):
    return LEVEL_SEP["zh-tw" if lab == "zh-cn" else lab].join(level_text(x) for x in levels)


def materials_by_specialty(promotion, order, key, lab, spec_name, level_text):
    """One row per specialty: the seal it takes at each run of levels, in this edition's names, or the English
    ones where it has none. `order`: the specialties in the game's order; `spec_name(key)`: the page's term."""
    cols = seal_columns(promotion)
    rows = []
    for spec in order:
        g = promotion.get(spec)
        if not g:
            continue
        by_level = {s["level"]: s["item"] for s in g["steps"]}
        rows.append([spec_name(spec)] + [esc(by_level[c[0]].get(key) or by_level[c[0]]["en"]) for c in cols])
    head = [lab_of({"en": "Specialty", "zh-tw": "特性", "ja": "特性", "ko": "특성"}, lab)] + [seal_head(c, lab, level_text) for c in cols]
    return _table(head, rows) + [""]


ATTR_ORDER = ["Physics", "Fire", "Ice", "Elec", "Ether", "Wind"]
ATTR_SEP = {"en": ", ", "zh-tw": "、", "ja": "・", "ko": ", "}
WEAK_HEAD = {"en": ("Weak to {}", " and "), "zh-tw": ("弱點：{}", "、"), "ja": ("弱点：{}", "・"), "ko": ("약점: {}", ", ")}
OTHER_HEAD = {"en": "Other enemies", "zh-tw": "其他敵人", "ja": "その他のエネミー", "ko": "기타 적"}


def enemies_body(enemies, key, lab, attr_name):
    """The enemy list: one section per set of weakness attributes (single attributes first, in the game's
    order), each a table of its enemies, sorted by the edition's name, with their weaknesses and resistances,
    so that a row read away from its heading still gives both; then the enemies whose weaknesses the editions
    do not agree on. A list they do not agree on is blank.
    One table per section, not one for the page: a readability-style extractor keeps a long table and drops
    the answer. `attr_name(attribute key)`: the page's term for an attribute."""
    l = "zh-tw" if lab == "zh-cn" else lab
    def name(e):
        return e["name"][key] or e["name"]["en"]
    def attrs(xs):
        return ATTR_SEP[l].join(attr_name(x) for x in sorted(xs or [], key=ATTR_ORDER.index))
    def version(v):
        prefix = "" if key == "en" else f"/{key}"
        return f"[{v}]({prefix}/versions/{v.replace('.', '-')}/)" if v else "—"
    def section(head, es):
        rows = [(esc(name(e)), attrs(e["weak"]), attrs(e["res"]), version(e.get("version"))) for e in sorted(es, key=lambda e: name(e).lower())]
        return [f"## {head}", ""] + _table([lab_of(LABELS[x], lab) for x in ("enemy", "weak", "res", "added")], rows) + [""]
    weak = collections.defaultdict(list)
    for e in enemies:
        weak[tuple(sorted(e["weak"] or [], key=ATTR_ORDER.index))].append(e)
    fmt, sep = WEAK_HEAD[l]
    out = []
    for w in sorted((w for w in weak if w), key=lambda w: (len(w) > 1, [ATTR_ORDER.index(x) for x in w])):
        head = fmt.format(sep.join(attr_name(x) for x in w))
        out += section(T2S.convert(head) if lab == "zh-cn" else head, weak[w])
    if weak.get(()):
        out += section(lab_of(OTHER_HEAD, lab), weak[()])
    return out


# --- Skill material page (build_pages.py skill_materials_page; scripts/to-zh-cn.py for zh-cn) ----------
# Every fact comes from the agents' skill and core skill materials rows of records/hoyowiki.json; what
# the page gives once for every agent (the amounts per level, an attribute's chips) is checked here
# against every agent, and the page is not written when one differs.

SKILLMAT_LABELS = {
    "chips": {"en": "Chips by attribute", "zh-tw": "各屬性的晶片", "zh-cn": "各属性的芯片", "ja": "属性ごとのチップ", "ko": "속성별 칩"},
    "skill": {"en": "Denny and chips per skill level", "zh-tw": "每級技能的丁尼與晶片", "zh-cn": "每级技能的丁尼与芯片", "ja": "スキルレベルごとのディニーとチップ", "ko": "스킬 레벨별 데니와 칩"},
    "core": {"en": "Denny and items per core skill level", "zh-tw": "每級核心技的丁尼與材料", "ja": "コアスキルレベルごとのディニーと素材", "ko": "핵심 스킬 레벨별 데니와 재료"},
    "agents": {"en": "Core skill items by agent", "zh-tw": "各代理人的核心技材料", "ja": "エージェントごとのコアスキル素材", "ko": "에이전트별 핵심 스킬 재료"},
    "attribute": {"en": "Attribute", "zh-tw": "屬性", "ja": "属性", "ko": "속성"},
    "agent": {"en": "Agent", "zh-tw": "代理人", "ja": "エージェント", "ko": "에이전트"},
    "chip": {"en": "{} chip", "zh-tw": "{} 晶片", "zh-cn": "{} 芯片", "ja": "{}のチップ", "ko": "{} 칩"},
    "data": {"en": "Higher Dimensional Data", "zh-tw": "高維資料", "zh-cn": "高维数据", "ja": "高次元データ", "ko": "고차원 데이터"},
    "other": {"en": "Other material", "zh-tw": "其他材料", "ja": "その他の素材", "ko": "기타 재료"},
    "total1": {"en": "Total, one skill", "zh-tw": "合計（一項技能）", "ja": "合計（スキル1つ）", "ko": "합계 (스킬 1개)"},
    "total5": {"en": "Total, five skills", "zh-tw": "合計（五項技能）", "ja": "合計（スキル5つ）", "ko": "합계 (스킬 5개)"},
    "total": {"en": "Total", "zh-tw": "合計", "ja": "合計", "ko": "합계"},
}
# The first core material's name starts with this in each edition (the column is named by it).
def _slab(name, lab):
    """A label of the skill material page; the zh-cn edition names the chips 芯片 and the data 高维数据, which no conversion
    of 晶片 and 高維資料 gives."""
    t = SKILLMAT_LABELS[name]
    return t["zh-cn"] if lab == "zh-cn" and "zh-cn" in t else lab_of(t, lab)


DATA_PREFIX = {"en": "Higher Dimensional Data:", "zh-tw": "高維資料：", "zh-cn": "高维数据：", "ja": "高次元データ：", "ko": "고차원 데이터:"}
RANGE_SEP = {"en": "–", "zh-tw": "–", "ja": "〜", "ko": "~"}


def listed_attributes(facts):
    """The attributes whose chip the records give for every run of levels: the page lists only these, as a
    cell for a chip the editions disagree on would read as "none"."""
    return [a for a, by in facts["chips"].items() if all(any(x in by for x in run) for run in facts["runs"])]


def listed_agents(facts, agents):
    """The agents whose two core skill items the records give: the page lists only these, for the same
    reason."""
    return [a for a in agents if all(facts["core_items"].get(a["slug"]) or [None])]


def skill_material_facts(records, agents):
    """What the skill material page gives, from the materials rows of `records` (HoYoWiki records by slug)
    for `agents` (records/agents.json entries, in the page's order), or sys.exit when the agents differ in
    what the page gives once:
      skill: [(level, denny, chip count, [(entry, count)] of the items every agent takes at that level)]
      runs: the levels of each chip, as runs of levels that take one chip in every attribute;
      chips: {attribute: {level: entry}} (the attribute's base form: a special form counts as it);
      core: [(level, denny, count of the first material, count of the other)];
      core_items: {slug: [first material or None, other material or None]}."""
    skill, chips = {}, collections.defaultdict(dict)
    for a in agents:
        for st in ((records.get(a["slug"]) or {}).get("materials") or {}).get("skill") or []:
            lvl, items = st["level"], dict(st["items"])
            denny = items.pop(DENNY_ENTRY, None)
            # The chip is the item that differs between attributes; the rest every agent takes alike.
            skill.setdefault(lvl, []).append((a, denny, items))
    steps = []
    for lvl in sorted(skill):
        given = skill[lvl]
        shared = set.intersection(*(set(items) for _, _, items in given))
        amounts = set()
        for a, denny, items in given:
            own = [e for e in items if e not in shared]
            if len(own) != 1:
                sys.exit(f"skill materials: {a['slug']} Lv. {lvl} takes {len(own)} items that other agents do not take")
            prev = chips[a["attribute"]].setdefault(lvl, own[0])
            if prev != own[0]:
                sys.exit(f"skill materials: {a['attribute']} agents take {prev} and {own[0]} at Lv. {lvl}")
            amounts.add(json.dumps([denny, items[own[0]], sorted([e, items[e]] for e in shared)]))
        if len(amounts) != 1:
            sys.exit(f"skill materials: the agents take different amounts at Lv. {lvl}: {sorted(amounts)}")
        denny, n, sh = json.loads(amounts.pop())
        steps.append((lvl, denny, n, sh))
    levels = [s[0] for s in steps]
    if levels != list(range(2, 13)):
        sys.exit(f"skill materials: levels {levels}, not Lv. 2 to 12")
    # Runs of levels that take one chip, from the attributes that give every level; all must agree.
    runs = set()
    for attribute, by in chips.items():
        if sorted(by) == levels:
            out = []
            for lvl in levels:
                if out and by[out[-1][-1]] == by[lvl]:
                    out[-1].append(lvl)
                else:
                    out.append([lvl])
            runs.add(json.dumps(out))
    if len(runs) != 1:
        sys.exit(f"skill materials: the attributes change chips at different levels: {sorted(runs)}")
    runs = json.loads(runs.pop())
    for attribute, by in chips.items():
        for run in runs:
            if len({by[x] for x in run if x in by}) > 1:
                sys.exit(f"skill materials: {attribute} takes more than one chip at {run}")
    core, core_items = {}, {}
    for a in agents:
        given = ((records.get(a["slug"]) or {}).get("materials") or {}).get("core") or []
        firsts = {e for st in given for e, _ in st["items"] if e != DENNY_ENTRY
                  and len([x for x, _ in st["items"] if x != DENNY_ENTRY]) == 1}
        if len(firsts) > 1:
            sys.exit(f"core materials: {a['slug']} takes {sorted(firsts)} alone at different levels")
        first = next(iter(firsts), None)
        other = None
        for st in given:
            items = dict(st["items"])
            denny = items.pop(DENNY_ENTRY, None)
            if len(items) == 2 and first not in items:
                sys.exit(f"core materials: {a['slug']} level {st['level']} takes two items and neither is its first")
            for e in items:
                if e != first:
                    if other not in (None, e):
                        sys.exit(f"core materials: {a['slug']} takes more than one other item")
                    other = e
            core.setdefault(st["level"], set()).add(json.dumps([denny, items.get(first, 0), sum(n for e, n in items.items() if e != first)]))
        core_items[a["slug"]] = [first, other]
    core_steps = []
    for lvl in sorted(core):
        if len(core[lvl]) != 1:
            sys.exit(f"core materials: the agents take different amounts at level {lvl}: {sorted(core[lvl])}")
        core_steps.append((lvl, *json.loads(next(iter(core[lvl])))))
    if [s[0] for s in core_steps] != list("ABCDEF"):
        sys.exit(f"core materials: levels {[s[0] for s in core_steps]}, not A to F")
    return {"skill": steps, "runs": runs, "chips": dict(chips), "core": core_steps, "core_items": core_items}


def skill_materials_body(facts, items, agents, key, lab, attr_name, agent_cell, level_text):
    """The skill material page's body. `items`: the item names of records/hoyowiki.json; `agents`: the
    agents in the page's order; `attr_name(attribute key)`: the page's term; `agent_cell(agent)`: the
    agent's name as a link; `level_text(n)`: the page's way of writing a level."""
    l = "zh-tw" if lab == "zh-cn" else lab
    def name(e):
        return esc(item_name(items, e, key))
    def span(run):
        return level_text(run[0]) if len(run) == 1 else f"{level_text(run[0])}{RANGE_SEP[l]}{level_text(run[-1])}"
    for slug, (first, _) in facts["core_items"].items():
        n = item_name(items, first, key) if first else None
        if n and not (n.startswith(DATA_PREFIX[key]) or n.startswith(DATA_PREFIX["en"])):
            sys.exit(f"core materials: {slug}'s first material {n!r} is not named as Higher Dimensional Data")
    runs = facts["runs"]
    listed = listed_attributes(facts)
    order = [x for x in ATTR_ORDER + sorted(listed) if x in listed]
    out = [f"## {_slab('chips', lab)}", ""]
    rows = []
    for attribute in dict.fromkeys(order):
        by = facts["chips"][attribute]
        rows.append([attr_name(attribute)] + [name(next(by[x] for x in run if x in by)) for run in runs])
    out += _table([_slab("attribute", lab)] + [span(r) for r in runs], rows) + [""]

    steps = facts["skill"]
    shared = list(dict.fromkeys(e for st in steps for e, _ in st[3]))
    head = [lab_of(LABELS["level"], lab), lab_of(DENNY_LABEL, lab)] + [_slab("chip", lab).format(span(r)) for r in runs] + [name(e) for e in shared]
    rows = []
    for lvl, denny, n, sh in steps:
        sh = dict(sh)
        rows.append([level_text(lvl), f"{denny:,}"] + [str(n) if lvl in r else "" for r in runs] + [str(sh.get(e, "")) for e in shared])
    def total(times):
        return ([f"{times * sum(s[1] for s in steps):,}"] + [str(times * sum(s[2] for s in steps if s[0] in r)) for r in runs]
                + [str(times * sum(dict(s[3]).get(e, 0) for s in steps)) for e in shared])
    rows.append([_slab("total1", lab)] + total(1))
    rows.append([_slab("total5", lab)] + total(5))
    out += [f"## {_slab('skill', lab)}", ""] + _table(head, rows) + [""]

    core = facts["core"]
    head = [lab_of(LABELS["level"], lab), lab_of(DENNY_LABEL, lab), _slab("data", lab), _slab("other", lab)]
    rows = [[lvl, f"{d:,}", str(n1) if n1 else "", str(n2) if n2 else ""] for lvl, d, n1, n2 in core]
    rows.append([_slab("total", lab), f"{sum(s[1] for s in core):,}", str(sum(s[2] for s in core)), str(sum(s[3] for s in core))])
    out += [f"## {_slab('core', lab)}", ""] + _table(head, rows) + [""]

    rows = [[agent_cell(a), attr_name(a["attribute"])] + [name(e) for e in facts["core_items"][a["slug"]]]
            for a in listed_agents(facts, agents)]
    out += [f"## {_slab('agents', lab)}", ""] + _table(
        [_slab("agent", lab), _slab("attribute", lab),
         _slab("data", lab), _slab("other", lab)], rows) + [""]
    return out


if __name__ == "__main__":
    main()
