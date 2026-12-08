"""Write records/notices.json: the version and banner (調頻) notices of the official site, read
from the announcement list in cache/official/announcements-zh-tw.json (pipeline/fetch.py official).

Usage: python3 -I pipeline/list_notices.py [--check]
A notice is a version notice when its Traditional Chinese title is that of an update notice
(「3.4版本「長日終盡」更新公告」, 「2.2版本更新說明」), a banner notice when it names a Signal
Search (調頻說明, 調頻活動, 限時頻道, 獨家重映, 音擎迴響). The launch notice (公測現已開啟) is
version 1.0. --check exits 1 when the file would change.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIST = ROOT / "cache" / "official" / "announcements-zh-tw.json"
OUT = ROOT / "records" / "notices.json"

VERSION = re.compile(r"^(\d+\.\d+)版本(「[^」]+」)?更新(公告|說明)$")
LAUNCH = re.compile(r"公測現已開啟")
# One early notice is titled in Simplified characters (调频说明).
BANNER = re.compile(r"調頻(說明|活動)|调频说明|限時頻道|獨家重映|音擎迴響")


def main(argv):
    out = []
    for x in json.loads(LIST.read_text(encoding="utf-8")):
        title, nid = x["sTitle"].strip(), int(x["iInfoId"])
        m = VERSION.match(title)
        if m:
            kind, version = "version", m.group(1)
        elif LAUNCH.search(title):
            kind, version = "version", "1.0"
        elif BANNER.search(title):
            v = re.match(r"(\d+\.\d+)版本", title)
            kind, version = "banner", v.group(1) if v else None
        else:
            continue
        out.append({"id": nid, "kind": kind, "version": version, "title_zh_tw": title, "published": x["dtStartTime"]})
    out.sort(key=lambda n: (n["published"], n["id"]))
    text = json.dumps(out, ensure_ascii=False, indent=1) + "\n"
    if "--check" in argv:
        return 0 if OUT.read_text(encoding="utf-8") == text else 1
    OUT.write_text(text, encoding="utf-8")
    print(f"notices: {sum(n['kind'] == 'version' for n in out)} version, {sum(n['kind'] == 'banner' for n in out)} banner")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
