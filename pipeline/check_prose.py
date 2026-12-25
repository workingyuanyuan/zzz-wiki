"""Flag wording kept out of the visible text (owner, 2026-11-21).

Usage: python3 -I pipeline/check_prose.py <page.md> [...]
Pages in English, Traditional Chinese (zh-tw/), Japanese (ja/) and Korean (ko/).
Checks the body only (the frontmatter may name sources), and not quotations: a blockquote line is the
source's own text (an agent's introduction), shown as given. Exit code 1 when a page has a hit.
Each hit is one of:
  SOURCE   the prose names a source; the page notes name it. Allowed only where two sources
           disagree on something a reader acts on; a fact from one player test alone (NGA)
           carries a footnote, whose note line is not checked.
  HEDGE    a disclaimer: what is unknown, unannounced, not stated, or true "as of" a date.
  TIMED    time-limited content: events, sales, sign-ins, compensation, pre-downloads.
  SERVER   a second server's date or a region label beside a date; dates are UTC+8 server
           time, stated once on the home page and on systems/servers-and-time.
  SELF     a sentence about the site or the page instead of the game: who runs the site, what
           it covers, how many pages a section has. The header's "unofficial" label and
           llms.txt say it is unofficial; the description says what the page is about.
With no argument (as in `pnpm verify`), checks every page except zh-cn/, which a script writes
from zh-tw/. Every body line is checked except footnote lines, with the names read from HoYoWiki
(records/hoyowiki.json: skill, Mindscape Cinema, material and enemy names, as each edition writes
them) taken out of the line first.
A line that must keep a hit carries the marker <!-- keep --> nowhere: rewrite it instead, or
add the page to ALLOW below with the reason.
"""
import json
import os
import pathlib
import re
import sys

PATTERNS = {
    'SOURCE': [r'(?-i:NGA)', r'Enka', r'HoYoWiki', r'HoYoLAB', r'Prydwen', r'Game8', r'Fandom', r'wiki\.gg', r'官方公告', r'公告(稱|只|中|寫|列|提到|未)', r'official notices?',
               r'notices? (say|says|name|names|list|lists|use|uses|call|calls)', r'the game data (list|lists|show|shows|give|gives)',
               r'遊戲資料(列|顯示|中|寫)', r'according to', r'根據', r'記載'],
    'HEDGE': [r'截至', r'目前', r'尚未', r'未公布', r'沒有公告', r'未說明', r'未提及', r'不明', r'未知(?!なる境域)',
              r'\bas of\b', r'up to 20\d\d', r'not (yet )?(announced|stated|confirmed|known)', r'\bunknown\b(?! Realm)',
              r'no (official )?notice', r'unverified', r'(?<!版)本頁', r'this page'],
    'TIMED': [r'補償', r'預先下載', r'預下載', r'簽到', r'限時', r'登入活動', r'compensation', r'pre-?download',
              r'limited-time', r'sign-in', r'log-in event', r'過期', r'expire'],
    'SERVER': [r'Americas', r'（Asia', r'\(Asia', r'Asia 伺服器', r'Asia server', r'UTC-5'],
    'SELF': [r'本站', r'this site', r'not run by', r'(並非|不是|非).{0,12}(經營|營運|官方網站)',
             r'(?<![第前後0-9])([2-9]|[1-9][0-9]+|[二三四五六七八九十兩][一二三四五六七八九十]*) ?頁', r'\b(two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|[0-9]+) pages\b'],
}
# Added for Japanese (ja/) and Korean (ko/) pages, which are also checked with PATTERNS.
# 未公開 is not here: it is the game's own value for an undisclosed race.
PATTERNS_JAKO = {
    'SOURCE': [r'によると', r'によれば', r'公式(お知らせ|告知|発表|の発表)', r'お知らせ(では|に(よ|記|書))', r'ゲームデータ(によ|に記|が示)',
               r'に記載', r'에 따르면', r'에 의하면', r'공식 (공지|발표)', r'공지(에서는|에 (따르|의하|적))', r'게임 데이터(에 (따르|의하|적)|가 보여)'],
    'HEDGE': [r'未確認', r'未発表', r'未定', r'現時点', r'時点で', r'現在', r'まだ', r'明らかになっていない', r'分かっていない',
              r'わかっていない', r'記載(が|は)ない', r'言及(が|は)ない', r'このページ', r'本ページ',
              r'확인되지 않', r'확인된 바', r'알 수 없', r'알려지지 않', r'불명', r'미정', r'아직', r'현재', r'시점(에서|으로|까지)',
              r'발표되지 않', r'공개되지 않', r'언급(이|은) 없', r'이 페이지', r'본 페이지'],
    'TIMED': [r'補填', r'お詫び', r'事前ダウンロード', r'ログインボーナス', r'ログイン(イベント|キャンペーン)', r'期間限定', r'有効期限', r'期限切れ',
              r'점검 보상', r'보상 지급', r'사전 다운로드', r'출석', r'기간 한정', r'로그인 이벤트', r'만료'],
    'SERVER': [r'Asia ?サーバー', r'アジアサーバー', r'アメリカ', r'Asia 서버', r'아시아 서버', r'아메리카'],
    'SELF': [r'このサイト', r'当サイト', r'本サイト', r'運営(する|して|では)', r'(?<![0-9])([2-9]|[1-9][0-9]+) ?ページ', r'이 사이트', r'본 사이트', r'운영하지', r'(?<![0-9])([2-9]|[1-9][0-9]+) ?개 페이지'],
}
# Unknown Realm / 未知なる境域 is a faction's name.
# Pages that explain a pattern on purpose.
ALLOW = {
    'systems/servers-and-time.md': {'SERVER'},
    'index.md': {'SERVER'},
}


ALL_PAGES = False


def body_of(text):
    m = re.match(r'---\n.*?\n---\n', text, flags=re.S)
    return text[m.end():] if m else text


HW_PATH = pathlib.Path(__file__).resolve().parent.parent / 'records' / 'hoyowiki.json'
HW = json.loads(HW_PATH.read_text(encoding='utf8')) if HW_PATH.exists() else None


def source_names(rel, key):
    """The names a page gives as HoYoWiki's edition writes them (longest first), or the English ones it falls back to."""
    if not HW:
        return []
    keys = [key, 'en']
    if rel == 'enemies.md':
        names = [e['name'].get(k) for e in HW['enemies'] for k in keys]
    elif rel == 'materials.md':
        names = [st['item'].get(k) for g in HW['promotion'].values() for st in g['steps'] for k in keys]
    elif rel == 'skill-materials.md':
        names = [e.get(k) for e in HW['items'].values() if e['en'] != 'Denny' for k in keys]
    else:
        m = re.fullmatch(r'agents/([a-z0-9-]+)\.md', rel)
        r = next((a for a in HW['agents'].values() if m and a['slug'] == m.group(1)), None)
        if not r:
            return []
        names = [n for g in r['skills'].values() for k in keys for n in (g.get(k) or [])]
        names += [n for k in keys for n in (r['mindscapes'].get(k) or [])]
        if r.get('promotion'):
            names += [st['item'].get(k) for st in HW['promotion'][r['promotion']]['steps'] for k in keys]
    return sorted({n for n in names if n}, key=len, reverse=True)


def patterns_in(text, allowed, jako):
    """The patterns of each kind that match anywhere in the text. No pattern crosses a line, so only
    these can match one of its lines; one search of the page replaces a search of every line."""
    out = {}
    for kind, pats in PATTERNS.items():
        if kind not in allowed:
            found = [p for p in pats + (PATTERNS_JAKO[kind] if jako else []) if re.search(p, text, flags=re.I)]
            if found:
                out[kind] = found
    return out


def check(path):
    norm = path.replace(os.sep, '/')
    rel = re.sub(r'^.*?src/content/docs/(zh-tw/|ja/|ko/)?', '', norm)
    lang = re.search(r'src/content/docs/(zh-tw|ja|ko)/', norm)
    names = source_names(rel, lang.group(1) if lang else 'en')
    allowed = ALLOW.get(rel, set())
    jako = re.search(r'src/content/docs/(ja|ko)/', norm) is not None
    hits = []
    rows = []
    for n, line in enumerate(body_of(open(path, encoding='utf8').read()).split('\n'), 1):
        if re.match(r'\[\^\w+\]:', line) or line.startswith('>'):
            continue
        for name in names:
            line = line.replace(name, ' ')
        rows.append((n, line))
    # '\0' between the lines: a pattern with \s must not look past the end of its line.
    found = patterns_in('\n\0\n'.join(line for _, line in rows), allowed, jako)
    for n, line in rows if found else ():
        for kind, pats in found.items():
            for p in pats:
                m = re.search(p, line, flags=re.I)
                if m:
                    hits.append(f'{kind:6} {path}:{n}: "{m.group(0)}" in: {line.strip()[:90]}')
                    break
    return hits


if __name__ == '__main__':
    bad = False
    ALL_PAGES = not sys.argv[1:]
    paths = sys.argv[1:] or sorted(str(f) for f in pathlib.Path('src/content/docs').rglob('*.md') if 'zh-cn' not in f.parts)
    for path in paths:
        hits = check(path)
        for h in hits:
            print(h)
        if not hits and sys.argv[1:]:
            print(f'ok     {path}')
        bad = bad or bool(hits)
    sys.exit(1 if bad else 0)
