"""Agents' birthdays, official videos and Agent Records from the official site's news channel (content API channel 295).

The official site posts "Happy Birthday <agent>" on the agent's birthday every year, and a post for
each Character Demo and Agent Combat Intel video, with the video embedded from YouTube; each edition
embeds its own region's upload. build_entities.py writes what this module finds into
records/agents.json; build_pages.py and scripts/to-zh-cn.py write it into the pages.

  posts(news, agents, unreleased, official_names) -> ({agent id: birthday}, {agent id: [video]},
                                                      {agent id: record}, left_out)
  video_table(videos, key, head)                   -> Markdown table lines, the titles as the edition gives them

A birthday is the month and day (UTC+8, the content API's time) of the agent's "Happy Birthday" posts;
posts of different years that disagree stop the build. A post that names an unreleased entry in any
edition's title is left out; an Agent Record also when its text names one (a quotation is not cut).
"""

import re
import sys

# Record key -> edition of the news channel.
EDITIONS = {"en": "en-us", "zh-tw": "zh-tw", "zh-cn": "zh-cn", "ja": "ja-jp", "ko": "ko-kr"}

BIRTHDAY = re.compile(r"^Happy Birthday,?\s+(?P<n>.+?)\s*[|丨｜]")
# The older titles ("… | Zenless Zone Zero Billy Character Demo") first.
VIDEO = [("demo", re.compile(r"\| Zenless Zone Zero (?P<n>.+?) Character Demo$")),
         ("demo", re.compile(r"^(?P<n>[^|]+?) Character Demo\b")),
         ("combat", re.compile(r"^Agent Combat Intel: (?P<n>.+?) \|"))]
# "Agent Record | Phoenix", "Agent Record ｜ Jane Doe", "(Catchy) Agent Record | Hugie".
RECORD = re.compile(r"Agent Record\s*[|｜]\s*(?P<n>.+?)$")
YOUTUBE = re.compile(r"youtube\.com/embed/([\w-]{11})")
# A name in a post title that is neither the agent's short nor full English name, and the official
# post that names both (it is cited with the birthday).
ALIASES = {"xiao'guang": ("ye-shunguang", 162002)}
# A name in a post title that no official post ties to an agent: the post is left out.
UNTIED = {"silver soldier - anby"}


def match(name, agents):
    """The agent a title's English name is: short or full name, or by its first word (below)."""
    n = name.strip().strip('"').lower()
    for a in agents:
        if n in (a["name"]["en"].lower(), (a["full_name"].get("en") or "").lower()):
            return a
    # A one-word name, or a full name the official site's list does not give ("Burnice White"): the
    # first word, when it is the first word of exactly one agent's short name.
    hits = [a for a in agents if a["name"]["en"].lower().split(" ")[0] == n.split(" ")[0]]
    return hits[0] if len(hits) == 1 else None


def _title(x):
    return re.sub(r"\s+", " ", x["sTitle"]).strip()


def posts(news, agents, unreleased, official_names):
    """news: {record key: [items]} in the five editions. official_names: lower-case English names of every
    character on the official site, released or not."""
    by_id = {k: {x["iInfoId"]: x for x in items} for k, items in news.items()}
    slug = {a["slug"]: a for a in agents}
    birthdays, videos, records, left_out = {}, {}, {}, []

    def editions(iid):
        out = {k: by_id[k].get(iid) for k in EDITIONS}
        missing = [k for k, x in out.items() if x is None]
        if missing:
            sys.exit(f"news post {iid}: not in the {missing} editions")
        return out

    def names_unreleased(xs):
        return sorted({n for x in xs.values() for n in unreleased if n in _title(x)})

    def agent_of(name, iid):
        a = match(name, agents)
        if a:
            return a, None
        alias = ALIASES.get(name.strip().strip('"').lower())
        if alias:
            return slug[alias[0]], alias[1]
        n = name.strip().strip('"').lower()
        if n in UNTIED:
            left_out.append((iid, [name]))
            return None, None
        if n in official_names or n.split(" ")[0] in {o.split(" ")[0] for o in official_names}:
            return None, None  # an agent that is not released
        sys.exit(f"news post {iid}: no agent is named {name!r} (pipeline/news.py ALIASES)")

    for x in sorted(news["en"], key=lambda x: (x["dtStartTime"], x["iInfoId"])):
        t = _title(x)
        iid = x["iInfoId"]
        m = BIRTHDAY.match(t)
        if m:
            a, via = agent_of(m.group("n"), iid)
            if not a:
                continue
            xs = editions(iid)
            named = names_unreleased(xs)
            if named:
                left_out.append((iid, named))
                continue
            b = birthdays.setdefault(a["id"], {"month": None, "day": None, "posts": [], "alias_post": None})
            month, day = int(x["dtStartTime"][5:7]), int(x["dtStartTime"][8:10])
            if b["month"] is not None and (b["month"], b["day"]) != (month, day):
                sys.exit(f"{a['slug']}: birthday posts on {b['month']}-{b['day']} and {month}-{day} ({iid})")
            b["month"], b["day"] = month, day
            b["posts"].append({"id": iid, "date": x["dtStartTime"][:10], "title": {k: _title(y) for k, y in xs.items()}})
            if via:
                ys = editions(via)
                b["alias_post"] = {"id": via, "date": ys["en"]["dtStartTime"][:10], "title": {k: _title(y) for k, y in ys.items()}}
            continue
        m = RECORD.search(t)
        if m:
            a, _ = agent_of(m.group("n"), iid)
            if not a:
                continue
            xs = editions(iid)
            named = sorted({n for x in xs.values() for n in unreleased if n in _title(x) + x["sContent"]})
            if named:
                left_out.append((iid, named))
                continue
            if a["id"] in records:
                sys.exit(f"{a['slug']}: two Agent Record posts ({records[a['id']]['id']}, {iid})")
            records[a["id"]] = {"id": iid, "date": x["dtStartTime"][:10],
                                "title": {k: _title(y) for k, y in xs.items()},
                                "html": {k: y["sContent"] for k, y in xs.items()}}
            continue
        for kind, rx in VIDEO:
            m = rx.search(t)
            if not m:
                continue
            a, _ = agent_of(m.group("n"), iid)
            if not a:
                break
            xs = editions(iid)
            named = names_unreleased(xs)
            if named:
                left_out.append((iid, named))
                break
            ids = {k: YOUTUBE.findall(y["sContent"]) for k, y in xs.items()}
            bad = {k: v for k, v in ids.items() if len(v) != 1}
            if bad:
                sys.exit(f"news post {iid}: not one YouTube video in each edition: {bad}")
            videos.setdefault(a["id"], []).append({"id": iid, "kind": kind, "date": x["dtStartTime"][:10],
                                                   "title": {k: _title(y) for k, y in xs.items()},
                                                   "youtube": {k: v[0] for k, v in ids.items()}})
            break
    return birthdays, videos, records, left_out


_ESC = re.compile(r"([\\`*_\[\]<>~])")


def video_table(videos, key, head):
    """Rows of the edition `key`: the title as that edition gives it, linked to its video, and the post's date."""
    out = [f"| {head[0]} | {head[1]} |", "| --- | --- |"]
    for v in videos:
        title = _ESC.sub(r"\\\1", v["title"][key]).replace("|", "\\|")
        out.append(f"| [{title}](https://www.youtube.com/watch?v={v['youtube'][key]}) | {v['date']} |")
    return out
