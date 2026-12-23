# Writes the Simplified Chinese pages (src/content/docs/zh-cn/) from the Traditional
# Chinese pages (src/content/docs/zh-tw/). Run it after every change to a zh-tw page:
#
#   uv run --with opencc-python-reimplemented scripts/to-zh-cn.py
#
# Steps: replace names whose Simplified form in the game data is not the plain conversion of the
# Traditional one (from records/), replace Taiwan wording with mainland wording (VOC) and the game's
# Traditional terms with its Simplified ones (GAME_TERMS), convert the characters (OpenCC tw2s),
# swap the title with its Simplified alias, and point links at /zh-cn/.
# Source URLs are kept as they are. An agent page's introduction, Agent Record and official videos are not
# converted: they are replaced by what the official site's zh-cn edition gives (records/agents.json,
# pipeline/intro.py, pipeline/news.py). Its skills, Mindscape Cinema and promotion materials, the enemy list
# and the seal names of the promotion material page and the body of the skill material page are replaced by what HoYoWiki's zh-cn
# edition gives (records/hoyowiki.json, pipeline/hoyowiki.py).
# OpenCC's phrase mode (tw2sp) is not used: it rewrites game terms.

import glob
import json
import os
import re
import sys

from opencc import OpenCC

cc = OpenCC('tw2s')
root = sys.argv[1] if len(sys.argv) > 1 else 'src/content/docs'
RECORDS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'records')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'pipeline'))
import intro  # noqa: E402
import news  # noqa: E402
import hoyowiki as hw  # noqa: E402

INTRO_HEADING = '## 代理人介紹'
AGENTS = json.load(open(os.path.join(RECORDS, 'agents.json'), encoding='utf-8'))
INTROS = {a['slug']: a['intro']['zh-cn'] for a in AGENTS if a.get('intro')}
RECORD_HEADING = '## 代理人檔案'
RECORDS_CN = {a['slug']: a['record']['html']['zh-cn'] for a in AGENTS if a.get('record')}
VIDEO_HEADING = '## 官方影片'
VIDEOS = {a['slug']: a['videos'] for a in AGENTS if a.get('videos')}


def intro_cn(rel, body):
    """Split out an agent page's introduction section; return (body with a placeholder, zh-cn section)."""
    m = re.fullmatch(r'agents/([a-z0-9-]+)\.md', rel)
    if not m or m.group(1) not in INTROS:
        if INTRO_HEADING in body:
            sys.exit(f'{rel}: an introduction with no zh-cn edition in records/agents.json')
        return body, None
    sec = re.search(r'^' + INTRO_HEADING + r'\n.*?(?=^## )', body, re.S | re.M)
    if not sec:
        sys.exit(f'{rel}: no "{INTRO_HEADING}" section')
    src = INTROS[m.group(1)]
    lines = [cc.convert(INTRO_HEADING), '']
    if src['line']:
        lines += intro.quote(src['line']) + ['']
    lines += intro.quote(src['html']) + ['']
    return body[:sec.start()] + '\0INTRO\0\n' + body[sec.end():], '\n'.join(lines) + '\n'

def record_cn(rel, body):
    """Split out an agent page's Agent Record; return (body with a placeholder, the zh-cn edition's text)."""
    m = re.fullmatch(r'agents/([a-z0-9-]+)\.md', rel)
    if not m or m.group(1) not in RECORDS_CN:
        if RECORD_HEADING in body:
            sys.exit(f'{rel}: an Agent Record with no zh-cn edition in records/agents.json')
        return body, None
    sec = re.search(r'^' + RECORD_HEADING + r'\n.*?(?=^## )', body, re.S | re.M)
    if not sec:
        sys.exit(f'{rel}: no "{RECORD_HEADING}" section')
    lines = [cc.convert(RECORD_HEADING), ''] + intro.quote(RECORDS_CN[m.group(1)]) + ['']
    return body[:sec.start()] + '\0RECORD\0\n' + body[sec.end():], '\n'.join(lines) + '\n'


HW_PATH = os.path.join(RECORDS, 'hoyowiki.json')
HW = json.load(open(HW_PATH, encoding='utf-8')) if os.path.exists(HW_PATH) else None
HW_BY_SLUG = {v['slug']: v for v in HW['agents'].values()} if HW else {}
ATTR_ZH = json.load(open(os.path.join(RECORDS, 'terms.json'), encoding='utf-8'))['attribute']
SPEC_ZH = json.load(open(os.path.join(RECORDS, 'terms.json'), encoding='utf-8'))['specialty']


def hoyowiki_cn(rel, body):
    """Replace the sections written from HoYoWiki with its zh-cn edition's names (labels converted)."""
    if not HW:
        return body
    if rel == 'enemies.md':
        # The whole body is the list.
        return '\n' + '\n'.join(hw.enemies_body(HW['enemies'], 'zh-cn', 'zh-cn', lambda x: cc.convert(ATTR_ZH[x]['zh-tw'])))
    if rel == 'skill-materials.md':
        # The whole body is written from the record: item names from the zh-cn edition, or English where it has none.
        agents = json.load(open(os.path.join(RECORDS, 'agents.json'), encoding='utf-8'))
        facts = hw.skill_material_facts(HW_BY_SLUG, agents)
        return '\n' + '\n'.join(hw.skill_materials_body(facts, HW['items'], agents, 'zh-cn', 'zh-cn', lambda x: cc.convert(ATTR_ZH[x]['zh-tw']),
                                                        lambda a: f"[{conv(a['name']['zh-tw'])}](/zh-cn/agents/{a['slug']}/)", lambda x: f'Lv.{x}'))
    if rel == 'materials.md':
        # The seal table: names from the zh-cn edition, or English where it has none.
        heading = cc.convert('## 各特性的認證章')
        sec = re.search(r'^' + heading + r'\n.*?(?=^## |\Z)', body, re.S | re.M)
        if not sec:
            sys.exit(f'{rel}: no "{heading}" section')
        lines = [heading, ''] + hw.materials_by_specialty(HW['promotion'], list(SPEC_ZH), 'zh-cn', 'zh-cn', lambda x: cc.convert(SPEC_ZH[x]['zh-tw']), lambda x: f'Lv.{x}')
        return body[:sec.start()] + '\n'.join(lines) + '\n' + body[sec.end():]
    m = re.fullmatch(r'agents/([a-z0-9-]+)\.md', rel)
    rec = HW_BY_SLUG.get(m.group(1)) if m else None
    if not rec:
        return body
    for heading, lines in (('## 突破材料', hw.materials_section(rec, HW['promotion'], 'zh-cn', 'zh-cn', lambda x: f'Lv.{x}')),
                           ('## 技能', hw.skill_sections(rec, HW['items'], 'zh-cn', 'zh-cn', lambda x: f'Lv.{x}')),
                           ('## 意象影畫', hw.mindscape_section(rec, 'zh-cn', 'zh-cn'))):
        sec = re.search(r'^' + cc.convert(heading) + r'\n.*?(?=^## |\Z)', body, re.S | re.M)
        if not sec:
            if lines:
                sys.exit(f'{rel}: no "{heading}" section')
            continue
        body = body[:sec.start()] + '\n'.join(lines) + '\n' + body[sec.end():]
    return body


def videos_cn(rel, body):
    """Split out an agent page's official videos; return (body with a placeholder, the zh-cn edition's table)."""
    m = re.fullmatch(r'agents/([a-z0-9-]+)\.md', rel)
    if not m or m.group(1) not in VIDEOS:
        if VIDEO_HEADING in body:
            sys.exit(f'{rel}: official videos with no zh-cn edition in records/agents.json')
        return body, None
    sec = re.search(r'^' + VIDEO_HEADING + r'\n.*?(?=^## )', body, re.S | re.M)
    if not sec:
        sys.exit(f'{rel}: no "{VIDEO_HEADING}" section')
    head = re.search(r'^\| (.+?) \| (.+?) \|$', sec.group(0), re.M)
    lines = [cc.convert(VIDEO_HEADING), ''] + news.video_table(VIDEOS[m.group(1)], 'zh-cn', (cc.convert(head.group(1)), cc.convert(head.group(2)))) + ['']
    return body[:sec.start()] + '\0VIDEOS\0\n' + body[sec.end():], '\n'.join(lines) + '\n'


# Taiwan wording -> mainland wording. Applied in order, before the character conversion.
VOC = [
    ('驅動光碟', '驱动盘'), ('機率', '概率'), ('伺服器', '服务器'), ('透過', '通过'), ('介面', '界面'),
    ('資訊', '信息'), ('網路', '网络'), ('預設', '默认'), ('帳號', '账号'), ('登入', '登录'), ('自訂', '自定义'),
    ('晶片', '芯片'),  # HoYoWiki's zh-cn edition: 基础物理芯片 for 基礎物理晶片
    # Devices and key names (systems/controls and the default keys of the guide pages)
    ('滑鼠游標', '鼠标光标'), ('滑鼠巨集', '鼠标宏'), ('滑鼠', '鼠标'), ('空白鍵', '空格键'), ('觸碰板', '触摸板'), ('的圖示為', '的图示为'), ('圖示', '图标'), ('私訊', '私信'),
    ('快速手冊', '快捷手册'),  # the zh-cn edition of notice 126739
    (' 裝置 ', ' 设备 '), ('自身的量表', '自身的资源条'), ('依序打出', '依次打出'), ('依序按下', '依次按下'),
    ('設定選單', '设置菜单'), ('選單', '菜单'), ('按鍵設定', '按键设置'), ('「設定」', '「设置」'), ('內有設定', '内有设置'),
]


def _names():
    """(zh-tw, zh-cn) pairs from the game data where the conversion would give another name, longest first."""
    pairs = []
    for name in ('agents.json', 'w-engines.json', 'drive-discs.json'):
        for e in json.load(open(os.path.join(RECORDS, name), encoding='utf-8')):
            for key in ('name', 'full_name'):
                n = e.get(key) or {}
                tw, cn = n.get('zh-tw'), n.get('zh-cn')
                if tw and cn and cc.convert(tw) != cn:
                    pairs.append((tw, cn))
    return sorted(set(pairs), key=lambda p: -len(p[0]))


# The game's own terms where its zh-cn edition differs from the conversion of the zh-tw edition, read
# from the two editions of the Signal Search details (cache/gacha/<day>/{1001,2001,3001,5001}-zh-cn.json:
# 獨家頻道 / 独家频段, 邦布頻道 / 邦布频段, S級訊號 / S级信号, 訊源清單 / 信源清单, 訂製調頻 / 定制调频). On the site's own
# pages 頻道 and 訊號 only ever mean the game's channel and signal; on community/ pages, which can
# name a creator's video channel, only the game's compound terms are replaced.
GAME_TERMS = [('訂製調頻', '定制调频'), ('頻道', '频段'), ('訊號', '信号'), ('訊源', '信源')]
GAME_TERMS_COMMUNITY = [('訂製調頻', '定制调频')] + [(a, a[:-2] + '频段') for a in ('獨家頻道', '常駐頻道', '音擎頻道', '邦布頻道', '限時頻道')] + [
    ('訊號餘波', '信号余波'), ('訊號殘響', '信号残响'), ('級訊號', '级信号')]

VOC = _names() + VOC

# Table columns and row labels whose cells are names in another language or script (see page()).
KEEP_COLUMNS = {'繁體中文', '日本語', '日文', '其他語言'}
KEEP_ROWS = {'繁體中文', '日文'}
CELL = re.compile(r'(?<!\\)\|')
KANA = re.compile('[\u3040-\u30ff]')
# Text after conversion that must read otherwise: a sentence that names the Traditional term itself.
FIXES = {
    'glossary.md': [('繁体中文版的「频段」在简体版是「频段」，如邦布频段为「邦布频段」',
                     '繁体中文版的「頻道」在简体版是「频段」，如邦布頻道为「邦布频段」')],
}


def conv(s, rel=''):
    for a, b in VOC + (GAME_TERMS_COMMUNITY if rel.startswith('community/') else GAME_TERMS):
        s = s.replace(a, b)
    s = re.sub('(?<![先伸脫破])手把', '手柄', s)  # a controller, not 手 + 把 (伸手把…, 先手把…)
    # A Simplified source title keeps its 么: read as a Traditional character, OpenCC turns it into 幺.
    return re.sub('(?<=[怎什那这多要])幺', '么', cc.convert(s))


def page(src, rel):
    text = open(src, encoding='utf-8').read()
    m = re.match(r'---\n(.*?)\n---\n(.*)', text, re.S)
    lines, body = m.group(1).split('\n'), m.group(2)

    title = json.loads(next(l for l in lines if l.startswith('title:'))[6:].strip())
    start = next((k for k, l in enumerate(lines) if l.startswith('aliases:')), None)
    aliases, end = [], None
    if start is not None:
        end = start + 1
        while end < len(lines) and lines[end].startswith('  - '):
            aliases.append(json.loads(lines[end][4:]))
            end += 1
    # The Simplified name is an alias of the zh-tw page: it becomes the title, and the
    # Traditional title takes its place among the aliases.
    simplified = conv(title, rel)
    if simplified != title:
        if simplified not in aliases:
            sys.exit(f'{rel}: add the alias "{simplified}" to the zh-tw page')
        aliases = [title if a == simplified else a for a in aliases]
        title = simplified

    out = []
    for k, l in enumerate(lines):
        if l.startswith('title:'):
            out.append('title: ' + json.dumps(title, ensure_ascii=False))
        elif start is not None and start < k < end:
            out.append('  - ' + json.dumps(aliases[k - start - 1], ensure_ascii=False))
        elif l.lstrip().startswith('url:'):
            out.append(l)
        else:
            out.append(conv(l, rel))
    front = '\n'.join(out)

    body, intro_section = intro_cn(rel, body)
    body, record_section = record_cn(rel, body)
    body, videos_section = videos_cn(rel, body)
    if '```' in body:
        sys.exit(f'{rel}: code blocks are not handled; keep them unconverted before using them')
    # A table whose header names both scripts holds names in each script: its rows stay
    # as written and only the header is converted. In other tables, a column of Traditional
    # Chinese, Japanese or other-language names, and the value of a row labelled with one of
    # those languages, stay as written: converting them would turn 朱鳶 into 朱鸢 in Japanese.
    out_lines, keep, keep_cols = [], False, set()
    for l in body.split('\n'):
        if not l.startswith('|'):
            keep, keep_cols = False, set()
            out_lines.append(conv(l, rel))
            continue
        cells = CELL.split(l)[1:-1]
        if not out_lines or not out_lines[-1].startswith('|'):
            keep = '繁體中文' in l and ('簡體中文' in l or '简体中文' in l)
            keep_cols = {i for i, c in enumerate(cells) if c.strip() in KEEP_COLUMNS}
            # 日本語 names the language in its own script, as English and 한국어 do beside it.
            out_lines.append('|' + '|'.join(c if c.strip() == '日本語' else conv(c, rel) for c in cells) + '|')
            continue
        if keep:
            out_lines.append(l)
            continue
        row = cells[0].strip() in KEEP_ROWS
        out_lines.append('|' + '|'.join(c if i in keep_cols or (row and i > 0) else conv(c, rel)
                                        for i, c in enumerate(cells)) + '|')
    body = '\n'.join(out_lines)
    for a, b in FIXES.get(rel, []):
        if a not in front + body:
            sys.exit(f'{rel}: FIXES entry no longer matches: {a}')
        front, body = front.replace(a, b), body.replace(a, b)
    body = body.replace('/zh-tw/', '/zh-cn/')
    if intro_section:
        body = body.replace('\0INTRO\0\n', intro_section)
    if record_section:
        body = body.replace('\0RECORD\0\n', record_section)
    body = hoyowiki_cn(rel, body)
    if videos_section:
        body = body.replace('\0VIDEOS\0\n', videos_section)

    dst = os.path.join(root, 'zh-cn', rel)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    # Japanese is never converted: every table cell of the zh-tw page that holds kana is still there.
    for cell in sorted({c.strip() for l in text.split('\n') if l.startswith('|') for c in CELL.split(l)[1:-1] if KANA.search(c)}):
        if cell not in body:
            sys.exit(f'{rel}: the Japanese cell "{cell}" was converted; add its column to KEEP_COLUMNS or its row to KEEP_ROWS')
    open(dst, 'w', encoding='utf-8').write('---\n' + front + '\n---\n' + body)


base = os.path.join(root, 'zh-tw')
files = sorted(glob.glob(base + '/**/*.md', recursive=True))
for f in files:
    page(f, os.path.relpath(f, base))
print(len(files), 'pages written to', os.path.join(root, 'zh-cn'))
