# Writes the pages generated from records/ into src/content/docs/: the home page, the agent
# list and one page per agent, the W-Engine, Drive Disc, Bangboo and outfit tables, the main
# story, the version pages, the banner history, the game modes and the glossary, in
# English (root), Traditional Chinese (zh-tw), Japanese (ja) and Korean (ko). Simplified Chinese
# is written from zh-tw by scripts/to-zh-cn.py; run it after this script.
#
#   uv run -q --with opencc-python-reimplemented python3 -I pipeline/build_pages.py && uv run -q --with opencc-python-reimplemented scripts/to-zh-cn.py
#
# Only released entries reach a page: records/agents.json and records/w-engines.json hold
# nothing else (pipeline/build_entities.py), and a version notice's list is filtered by them.
# The systems pages and the community section are written by hand.

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import intro  # noqa: E402
import news  # noqa: E402
import hoyowiki as hw  # noqa: E402
import notice_text as nt  # noqa: E402
from opencc import OpenCC  # noqa: E402

S2TW = OpenCC('s2tw')
TW2S = OpenCC('tw2s')


def cn(text):
    """The Simplified Chinese form of a zh-tw title, as scripts/to-zh-cn.py writes it."""
    return TW2S.convert(text.replace('驅動光碟', '驱动盘'))


def names_of(titles, lang, extra=()):
    """Title and aliases of a page: the same set of names in every language."""
    allnames = [titles[EN], titles[ZH], cn(titles[ZH]), titles[JA], titles[KO], *extra]
    return titles[lang], [n for n in dict.fromkeys(allnames) if n != titles[lang]]

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, 'src', 'content', 'docs')
TODAY = '2026-12-08'
EN, ZH, JA, KO = 'en', 'zh-tw', 'ja', 'ko'
LANGS = (EN, ZH, JA, KO)
FOLDER = {EN: '', ZH: 'zh-tw', JA: 'ja', KO: 'ko'}
PRE = {lang: ('/' + f if f else '') for lang, f in FOLDER.items()}
EDITION = {EN: 'en-us', ZH: 'zh-tw', JA: 'ja-jp', KO: 'ko-kr'}
MAX_DESC = {EN: 110, ZH: 70, JA: 70, KO: 90}
OFFICIAL = 'https://zenless.hoyoverse.com'


def load(name):
    with open(os.path.join(ROOT, 'records', name), encoding='utf8') as f:
        return json.load(f)


AGENTS = load('agents.json')
WENG = load('w-engines.json')
DISCS = load('drive-discs.json')
VERSIONS = load('versions.json')
BANNERS = load('banners.json')
TERMS = load('terms.json')
# Facts read from HoYoWiki (pipeline/hoyowiki.py): skill and Mindscape names, promotion materials, enemies.
HW = load('hoyowiki.json') if os.path.exists(os.path.join(ROOT, 'records', 'hoyowiki.json')) else None
HW_AGENTS = {int(k): v for k, v in HW['agents'].items()} if HW else {}
# The attributes whose chips the skill material page lists (hoyowiki.listed_attributes).
HW_ATTRS = hw.listed_attributes(hw.skill_material_facts({v['slug']: v for v in HW['agents'].values()}, AGENTS)) if HW else []
PINS = load('pins.json')
ENKA = PINS['enka']
WENG_BY_ID = {w['id']: w for w in WENG}
AGENT_BY_ID = {a['id']: a for a in AGENTS}
VERSION_BY = {v['version']: v for v in VERSIONS}
LATEST = VERSIONS[-1]['version']
# What the version notices add besides agents and W-Engines (pipeline/build_version_content.py).
VC = load('version-content.json')
VC_BY = {r['version']: r for r in VC['versions']}
PREREQ = VC['prerequisites']
BANGBOO = load('bangboo.json')['entries']
CHAPTERS = [dict(c, version='1.0') for c in VC['base_chapters']] + [dict(c, version=r['version'], notice=r['notice']) for r in VC['versions'] for c in r['chapters']]
CHAPTER_BY = {c['key']: c for c in CHAPTERS}
AGENT_STORIES = [dict(c, version=r['version'], notice=r['notice']) for r in VC['versions'] for c in r['agent_stories']]
OUTFITS = [dict(o, version=r['version'], notice=r['notice']) for r in VC['versions'] for o in r['outfits']]
MODES = [dict(m, version=r['version'], notice=r['notice']) for r in VC['versions'] for m in r['modes']]
MODE_BY = {m['key']: m for m in MODES}
DISC_ADDED = {d['id']: dict(d, version=r['version'], notice=r['notice']) for r in VC['versions'] for d in r['drive_discs']}
# The launch announcement dates the game but does not list its sets. HoYoWiki gives
# each set's release and stage. Never assign 1.0 by exclusion from later notices.
LAUNCH = load('launch-discs.json')
LAUNCH_DISCS = []
DISC_BY_ID = {x['id']: x for x in DISCS}
for stage in LAUNCH['stages']:
    for disc in stage['sets']:
        i = disc['id']
        if DISC_BY_ID[i]['name'][EN] != disc['name'] or i in DISC_ADDED:
            sys.exit(f"Drive Disc {i}: name mismatch or duplicate release")
        release = dict(disc, version=LAUNCH['version'], notice=VERSION_BY[LAUNCH['version']]['notice'],
                       drop={'mode': LAUNCH['mode'], 'stage': stage['name']})
        DISC_ADDED[i] = release
        LAUNCH_DISCS.append(release)
if (LAUNCH['version'] != '1.0' or len(LAUNCH['stages']) != 6 or any(len(s['sets']) != 2 for s in LAUNCH['stages'])
        or len({x['entry'] for x in LAUNCH_DISCS}) != 12):
    sys.exit('Expected 12 distinct HoYoWiki entries for the launch sets')
STABLE = {(s['kind'], s['id']): dict(s, version=r['version'], notice=r['notice']) for r in VC['versions'] for s in r['stable']}


def _enka(name):
    import glob
    path = glob.glob(os.path.join(ROOT, 'cache', 'enka', ENKA['commit'], name))[0]
    with open(path, encoding='utf8') as f:
        return json.load(f)


PROPS = _enka('property.json')
LOCS = _enka('locs.json')

# The permanent channel's S-Rank agents (official probability page, fetched on TODAY).
GACHA_DIR = os.path.join(ROOT, 'cache', 'gacha', TODAY)
with open(os.path.join(GACHA_DIR, '1001-en-us.json'), encoding='utf8') as f:
    _std = json.load(f)
    _std = _std.get('data', _std)
STANDARD_S = {i['origin_item_id'] for i in _std['items_avatar_star_5']}
STANDARD_S_WENG = {i['origin_item_id'] for i in _std['items_light_cone_star_5']}
GACHA_URL = 'https://operation-webstatic.hoyoverse.com/gacha_info/nap/prod_gf_jp/40a0441f75c73deef8b958d37ce56679d91cef/en-us.json'  # Star-Studded Cast, the stable channel
STANDARD_A = {i['origin_item_id'] for i in _std['items_avatar_star_4']}
BANGBOO_GACHA = 'https://operation-webstatic.hoyoverse.com/gacha_info/nap/prod_gf_jp/76efce75a40e18ad673844c3d8a171e80cbe65'  # An Outstanding Partner
LAUNCH_BANGBOO_NOTICE = 124563


def notice_url(nid):
    return f'{OFFICIAL}/en-us/news/{nid}'


AGENTS_URL = f'{OFFICIAL}/en-us/main/character'
# The other editions of the agent list: each language's page quotes the introduction its edition gives
# (zh-cn by scripts/to-zh-cn.py), and every language lists all five so the source lists stay the same.
AGENT_EDITIONS = [('zh-tw', {EN: 'Traditional Chinese', ZH: '繁體中文版', JA: '繁体字中国語版', KO: '중국어 번체판'}),
                  ('zh-cn', {EN: 'Simplified Chinese', ZH: '簡體中文版', JA: '簡体字中国語版', KO: '중국어 간체판'}),
                  ('ja-jp', {EN: 'Japanese', ZH: '日文版', JA: '日本語版', KO: '일본어판'}),
                  ('ko-kr', {EN: 'Korean', ZH: '韓文版', JA: '韓国語版', KO: '한국어판'})]
ENKA_URL = f"https://github.com/EnkaNetwork/API-docs/tree/{ENKA['commit']}/store/zzz"

# --- Words ------------------------------------------------------------------------------

L = {
    'agent': {EN: 'agent', ZH: '代理人', JA: 'エージェント', KO: '에이전트'},
    'rank': {EN: 'Rank', ZH: '等級', JA: 'ランク', KO: '등급'},
    'attribute': {EN: 'Attribute', ZH: '屬性', JA: '属性', KO: '속성'},
    'specialty': {EN: 'Specialty', ZH: '特性', JA: '特性', KO: '특성'},
    'faction': {EN: 'Faction', ZH: '陣營', JA: '陣営', KO: '진영'},
    'full_name': {EN: 'Full name', ZH: '全名', JA: 'フルネーム', KO: '전체 이름'},
    'signature': {EN: 'Signature W-Engine', ZH: '專屬音擎', JA: 'モチーフ音動機', KO: '전용 W-엔진'},
    'added': {EN: 'Added in', ZH: '加入版本', JA: '実装バージョン', KO: '추가 버전'},
    'voice_en': {EN: 'English voice', ZH: '英語配音', JA: '英語ボイス', KO: '영어 성우'},
    'voice_ja': {EN: 'Japanese voice', ZH: '日語配音', JA: '日本語ボイス', KO: '일본어 성우'},
    'voice_zh': {EN: 'Chinese voice', ZH: '中文配音', JA: '中国語ボイス', KO: '중국어 성우'},
    'voice_ko': {EN: 'Korean voice', ZH: '韓語配音', JA: '韓国語ボイス', KO: '한국어 성우'},
    'profile': {EN: 'Profile', ZH: '基本資料', JA: '基本情報', KO: '기본 정보'},
    'intro': {EN: 'Introduction', ZH: '代理人介紹', JA: 'エージェント紹介', KO: '에이전트 소개'},
    'birthday': {EN: 'Birthday', ZH: '生日', JA: '誕生日', KO: '생일'},
    'record': {EN: 'Agent Record', ZH: '代理人檔案', JA: 'エージェントファイル', KO: '에이전트 파일'},
    'videos': {EN: 'Official videos', ZH: '官方影片', JA: '公式動画', KO: '공식 영상'},
    'video': {EN: 'Video', ZH: '影片', JA: '動画', KO: '영상'},
    'posted': {EN: 'Posted (UTC+8)', ZH: '發布日期（UTC+8）', JA: '公開日（UTC+8）', KO: '게시일 (UTC+8)'},
    'stats': {EN: 'Base stats', ZH: '基礎屬性', JA: '基礎ステータス', KO: '기본 스탯'},
    'stat': {EN: 'Stat', ZH: '屬性', JA: 'ステータス', KO: '스탯'},
    'channels': {EN: 'Signal Search channels', ZH: '調頻頻道', JA: '変調チャンネル', KO: '변조 채널'},
    'channel': {EN: 'Channel', ZH: '頻道', JA: 'チャンネル', KO: '채널'},
    'version': {EN: 'Version', ZH: '版本', JA: 'バージョン', KO: '버전'},
    'start': {EN: 'Start', ZH: '開始', JA: '開始', KO: '시작'},
    'end': {EN: 'End', ZH: '結束', JA: '終了', KO: '종료'},
    'featured': {EN: 'Featured', ZH: '機率提升', JA: '確率アップ', KO: '확률 업'},
    'names': {EN: 'Names', ZH: '各語言名稱', JA: '各言語の名前', KO: '언어별 이름'},
    'language': {EN: 'Language', ZH: '語言', JA: '言語', KO: '언어'},
    'name': {EN: 'Name', ZH: '名稱', JA: '名前', KO: '이름'},
    'base_stat': {EN: '{} (Lv. 1 / 60)', ZH: '{}（1 / 60 級）', JA: '{}（Lv.1 / 60）', KO: '{}(Lv.1 / 60)'},
    'secondary': {EN: 'Advanced stat (Lv. 1 / 60)', ZH: '高級屬性（1 / 60 級）', JA: '上級ステータス（Lv.1 / 60）', KO: '고급 스탯(Lv.1 / 60)'},
    'signature_of': {EN: 'Signature of', ZH: '專屬代理人', JA: 'モチーフ', KO: '전용 에이전트'},
    'bonus2': {EN: '2-piece bonus', ZH: '2 件套效果', JA: '2セット効果', KO: '2세트 효과'},
    'no_stat': {EN: 'Not a stat bonus', ZH: '不是屬性加成', JA: 'ステータス上昇ではない', KO: '스탯 보너스가 아님'},
    'new_agents': {EN: 'New agents', ZH: '新代理人', JA: '新エージェント', KO: '신규 에이전트'},
    'new_weng': {EN: 'New W-Engines', ZH: '新音擎', JA: '新音動機', KO: '신규 W-엔진'},
    'update': {EN: 'Update', ZH: '更新', JA: 'アップデート', KO: '업데이트'},
    'item': {EN: 'Item', ZH: '項目', JA: '項目', KO: '항목'},
    'value': {EN: 'Value', ZH: '內容', JA: '内容', KO: '내용'},
    'title_v': {EN: 'Title', ZH: '版本名稱', JA: 'バージョン名', KO: '버전 이름'},
    'update_start': {EN: 'Update maintenance starts', ZH: '更新開始', JA: 'アップデート開始', KO: '업데이트 시작'},
    'version_end': {EN: 'Version ends', ZH: '版本結束', JA: 'バージョン終了', KO: '버전 종료'},
    'count': {EN: 'Count', ZH: '數量', JA: '数', KO: '수'},
    'section': {EN: 'Section', ZH: '分類', JA: '分類', KO: '분류'},
}
LANG_NAME = {
    EN: {EN: 'English', ZH: 'Traditional Chinese', 'zh-cn': 'Simplified Chinese', JA: 'Japanese', KO: 'Korean'},
    ZH: {EN: '英文', ZH: '繁體中文', 'zh-cn': '簡體中文', JA: '日文', KO: '韓文'},
    JA: {EN: '英語', ZH: '繁体字中国語', 'zh-cn': '簡体字中国語', JA: '日本語', KO: '韓国語'},
    KO: {EN: '영어', ZH: '중국어 번체', 'zh-cn': '중국어 간체', JA: '일본어', KO: '한국어'},
}
RANK = {EN: '{}-Rank', ZH: '{} 級', JA: '{}級', KO: '{}급'}
SPACE = {EN: ' ', ZH: '', JA: '', KO: ' '}


def rank(r, lang):
    return RANK[lang].format(r)


def term(group, key, lang):
    return TERMS[group][key][lang]


# A special form counts as its base attribute (the caveat of systems/attributes); the agent page's
# attribute row says so, since a reader asked "is she Ether?" answered no from "Auric Ink (Ether)".
FORM_COUNTS = {EN: ' (counts as {})', ZH: '（計為{}）', JA: '（{}として扱われる）', KO: ' ({} 속성으로 취급)'}


def attr(a, lang):
    """The attribute as the notices write it: a special form, else the plain attribute."""
    if a['attribute_form']:
        return term('attribute_form', a['attribute_form'], lang)
    return term('attribute', a['attribute'], lang)


def link(lang, text, page):
    return f'[{text}]({PRE[lang]}/{page}/)'


def vslug(version):
    return version.replace('.', '-')


def vlink(lang, version):
    text = {EN: f'Version {version}', ZH: f'{version} 版', JA: f'Ver.{version}', KO: f'{version} 버전'}[lang]
    return link(lang, text, f'versions/{vslug(version)}')


def prop_name(pid, lang, keep_percent=False):
    n = LOCS[{EN: 'en', ZH: 'zh-tw', JA: 'ja', KO: 'ko'}[lang]][PROPS[str(pid)]['Name']]
    n = n.replace('\xa0', ' ')
    if keep_percent:
        return n
    for cut in ('Percent ', '百分比', '（割合）', ' 백분율'):
        n = n.replace(cut, '')
    return n


def prop_value(pid, value):
    fmt = PROPS[str(pid)]['Format']
    if '%' in fmt:
        return f'{value / 100:g}%'
    if fmt == '{0:0.##}':
        return f'{value / 100:g}'
    return f'{value:g}'


def fmt_time(t, lang, version=None):
    """A banner start or end: the update instant (UTC+8) or a server-clock time."""
    if not t:
        return '—'
    if t.get('after_update'):
        v = version
        return {EN: f'After the {v} update ({t["at"][:10]})', ZH: f'{v} 版本更新後（{t["at"][:10]}）',
                JA: f'Ver.{v}アップデート後（{t["at"][:10]}）', KO: f'{v} 버전 업데이트 후({t["at"][:10]})'}[lang]
    at = t['at'][:16]
    return {EN: f'{at} server time', ZH: f'{at}（伺服器時間）', JA: f'{at}（サーバー時間）', KO: f'{at}(서버 시간)'}[lang]


def version_of(at):
    cur = VERSIONS[0]['version']
    for v in VERSIONS:
        if v['update']['at'][:10] <= at[:10]:
            cur = v['version']
    return cur


def quote(s):
    return json.dumps(s, ensure_ascii=False)


def frontmatter(fields):
    out = ['---']
    for k, v in fields.items():
        if v is None:
            continue
        if k in ('aliases',):
            out.append(f'{k}:')
            out.extend(f'  - {quote(x)}' for x in v)
        elif k in ('sources', 'art'):
            out.append(f'{k}:')
            for s in v:
                out.append(f'  - title: {quote(s["title"])}')
                out.append(f'    url: {s["url"]}')
        elif k in ('lastVerified', 'effectiveDate'):
            out.append(f'{k}: {v}')
        else:
            out.append(f'{k}: {quote(v)}')
    out.append('---')
    return '\n'.join(out) + '\n'


def table(head, rows):
    out = ['| ' + ' | '.join(head) + ' |', '| ' + ' | '.join('---' for _ in head) + ' |']
    out += ['| ' + ' | '.join(str(c).replace('|', '\\|') for c in r) + ' |' for r in rows]
    return '\n'.join(out)


def write(lang, page, text):
    path = os.path.join(DOCS, FOLDER[lang], page + '.md') if page != 'index' else os.path.join(DOCS, FOLDER[lang], 'index.md')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf8') as f:
        f.write(text)


def check_desc(page, lang, d):
    if len(d) > MAX_DESC[lang]:
        sys.exit(f'{lang}/{page}: description is {len(d)} characters (limit {MAX_DESC[lang]}): {d}')


# --- Source titles ---------------------------------------------------------------------

def src_agents(lang):
    return {'title': {EN: 'Official site, Agents (HoYoverse)', ZH: '官方網站 代理人（HoYoverse）',
                      JA: '公式サイト エージェント（HoYoverse）', KO: '공식 사이트 에이전트 (HoYoverse)'}[lang], 'url': AGENTS_URL}


def src_agent_editions(lang):
    return [{'title': {EN: f'Official site, Agents, {ed[EN]} edition (HoYoverse)', ZH: f'官方網站 代理人，{ed[ZH]}（HoYoverse）',
                       JA: f'公式サイト エージェント、{ed[JA]}（HoYoverse）', KO: f'공식 사이트 에이전트, {ed[KO]} (HoYoverse)'}[lang],
             'url': f'{OFFICIAL}/{code}/main/character'} for code, ed in AGENT_EDITIONS]


def src_notice(nid, lang):
    title = nt.load(nid, EDITION[lang]).get('sTitle', '').strip()
    return {'title': title, 'url': notice_url(nid)}


def src_hoyowiki(path, what, lang):
    """A HoYoWiki page in its five editions, whose agreement the facts rest on (read in a browser;
    pipeline/hoyowiki.py)."""
    names = {'en-us': {EN: 'English', ZH: '英文', JA: '英語', KO: '영어'}, 'zh-tw': {EN: 'Traditional Chinese', ZH: '繁體中文', JA: '繁体字中国語', KO: '번체 중국어'},
             'zh-cn': {EN: 'Simplified Chinese', ZH: '簡體中文', JA: '簡体字中国語', KO: '간체 중국어'}, 'ja-jp': {EN: 'Japanese', ZH: '日文', JA: '日本語', KO: '일본어'},
             'ko-kr': {EN: 'Korean', ZH: '韓文', JA: '韓国語', KO: '한국어'}}
    return [{'title': {EN: f'HoYoWiki, {what} ({names[ed][lang]} edition)', ZH: f'HoYoWiki：{what}（{names[ed][lang]}版）',
                       JA: f'HoYoWiki：{what}（{names[ed][lang]}版）', KO: f'HoYoWiki: {what} ({names[ed][lang]}판)'}[lang],
             'url': f'https://wiki.hoyolab.com/pc/zzz/{path}?lang={ed}'} for ed in names]


def src_post(post, lang):
    """A post of the official site's news channel, by the title its edition in this language gives."""
    return {'title': post['title'][lang], 'url': notice_url(post['id'])}


MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']


def birthday(b, lang):
    m, d = b['month'], b['day']
    return {EN: f'{MONTHS[m - 1]} {d}', ZH: f'{m} 月 {d} 日', JA: f'{m}月{d}日', KO: f'{m}월 {d}일'}[lang]


def src_enka(lang):
    v = ENKA['game_version']
    return {'title': {EN: f'EnkaNetwork/API-docs, game data store (game version {v})',
                      ZH: f'EnkaNetwork/API-docs 遊戲資料（遊戲版本 {v}）',
                      JA: f'EnkaNetwork/API-docs ゲームデータ（ゲームバージョン {v}）',
                      KO: f'EnkaNetwork/API-docs 게임 데이터 (게임 버전 {v})'}[lang], 'url': ENKA_URL}


API_MD_URL = f"https://github.com/EnkaNetwork/API-docs/blob/{ENKA['commit']}/docs/zzz/api.md"


def src_api_md(lang):
    return {'title': {EN: 'EnkaNetwork/API-docs, docs/zzz/api.md (Formulas)',
                      ZH: 'EnkaNetwork/API-docs docs/zzz/api.md（公式）',
                      JA: 'EnkaNetwork/API-docs docs/zzz/api.md（計算式）',
                      KO: 'EnkaNetwork/API-docs docs/zzz/api.md (공식)'}[lang], 'url': API_MD_URL}


def src_gacha(lang):
    return {'title': {EN: f'Official Signal Search details, Star-Studded Cast (read {TODAY})',
                      ZH: f'官方調頻詳情 熱門卡司（{TODAY} 讀取）',
                      JA: f'公式変調詳細「話題のキャスト」（{TODAY} 取得）',
                      KO: f'공식 변조 상세 「인기 출연진」 ({TODAY} 확인)'}[lang], 'url': GACHA_URL}


def applies(lang):
    return {EN: f'Zenless Zone Zero, global servers, version {LATEST}',
            ZH: f'《絕區零》國際服，{LATEST} 版',
            JA: f'『ゼンレスゾーンゼロ』グローバル版、Ver.{LATEST}',
            KO: f'《젠레스 존 제로》 글로벌 서버, {LATEST} 버전'}[lang]


# --- Agents ----------------------------------------------------------------------------

def zh_names(a):
    """The names a notice may give an agent: the short name or the full name of the official list."""
    return {a['name'][ZH], a['full_name'].get(ZH)} - {None}


def agent_by_zh(name):
    name = nt.NOTICE_SPELLING.get(name, name)
    return next((a for a in AGENTS if name in zh_names(a)), None)


def agent_banners(a):
    out = []
    for b in BANNERS:
        if b['kind'] == 'agent' and a['id'] in b['s_ids'] + b['a_ids']:
            out.append(b)
    return sorted(out, key=lambda b: (b['start'] or {}).get('at') or '')


def is_limited(a):
    return a['rarity'] == 'S' and a['id'] not in STANDARD_S


def describe_agent(a, lang):
    n = a['name'][lang]
    r = a['rarity']
    at = attr(a, lang)
    sp = term('specialty', a['specialty'], lang)
    fa = a['faction'][lang] if a['faction'] else None
    v = a['release']['version']
    if lang == EN:
        d = f'{n} is an {r}-Rank {at} {sp} agent'
        d += f' of {fa}' if fa else ''
        d += f', added in version {v}.'
        if len(d) > MAX_DESC[EN]:
            d = f'{n} is an {r}-Rank {at} {sp} agent, added in version {v}.'
    elif lang == ZH:
        d = f'{n}是 {r} 級{at}屬性{sp}代理人'
        d += f'，屬於{fa}' if fa else ''
        d += f'，{v} 版加入。'
    elif lang == JA:
        d = f'{n}は{r}級・{at}属性・{sp}のエージェント'
        d += f'で、{fa}所属' if fa else ''
        d += f'。Ver.{v}で実装。'
    else:
        d = f'{ko_topic(n)} {r}급 {at} 속성 {sp} 에이전트'
        d += f'로 {fa} 소속' if fa else ''
        d += f'이며 {v} 버전에 추가되었다.'
    return d


def agent_caveat(a, lang):
    n = a['name'][lang]
    if is_limited(a):
        return {EN: f'{n} is a limited S-Rank agent: limited S-Rank agents are never added to the Star-Studded Cast stable channel.',
                ZH: f'{n}是限定 S 級代理人：限定 S 級代理人不會進入「熱門卡司」常駐頻道。',
                JA: f'{n}は限定S級エージェントで、限定S級エージェントは常設チャンネル「話題のキャスト」に実装されない。',
                KO: f'{ko_topic(n)} 한정 S급 에이전트이며, 한정 S급 에이전트는 「인기 출연진」 일반 채널에 추가되지 않는다.'}[lang]
    if a['rarity'] == 'S':
        return {EN: f'{n} is in the Star-Studded Cast stable channel; the limited channels can also give {n} in place of their featured S-Rank agent.',
                ZH: f'{n}在「熱門卡司」常駐頻道中；限定頻道抽中非機率提升的 S 級代理人時，也可能是{n}。',
                JA: f'{n}は常設チャンネル「話題のキャスト」に含まれ、限定チャンネルで確率アップ対象外のS級エージェントとしても排出される。',
                KO: f'{ko_topic(n)} 「인기 출연진」 일반 채널에 포함되며, 한정 채널에서 확률 업 대상이 아닌 S급 에이전트로도 나올 수 있다.'}[lang]
    return {EN: f'Lv. 60 base stats include the six core skill enhancements; with fewer, ATK and the core skill stat are lower.',
            ZH: '60 級基礎屬性已含核心技六次強化；強化次數較少時，攻擊力與核心技加成的屬性較低。',
            JA: 'Lv.60の基礎ステータスはコアスキル6回強化を含み、強化回数が少ないと攻撃力とコアスキルで上がるステータスは低くなる。',
            KO: 'Lv.60 기본 스탯은 핵심 스킬 6회 강화를 포함하며, 강화 횟수가 적으면 공격력과 핵심 스킬 스탯이 낮다.'}[lang]


STAT_ROWS = [('hp', 11101), ('atk', 12101), ('def', 13101), ('impact', 12201), ('crit_rate', 20101),
             ('crit_dmg', 21101), ('anomaly_mastery', 31401), ('anomaly_proficiency', 31201), ('energy_regen', 30501)]


def voice_rows(a, lang):
    v = a['voice']
    def pick(ed, code):
        return next((x['name'] for x in v.get(ed) or [] if x['lang'] == code), None)
    en_ = pick(EN, 'EN')
    ja_ = pick(JA, '日') if lang != EN else pick(EN, 'JP')
    zh_ = pick(ZH, '中')
    if zh_ and lang == ZH:
        # The zh-tw edition of the official site writes these names in Simplified characters.
        zh_ = S2TW.convert(zh_)
    ko_ = pick(KO, '한국')
    rows = []
    for key, val in (('voice_en', en_), ('voice_ja', ja_), ('voice_zh', zh_), ('voice_ko', ko_)):
        if val:
            rows.append((L[key][lang], val))
    return rows


def stats_intro(lang):
    return {EN: 'Lv. 60 values are after all five promotions and the six core skill enhancements, before W-Engine and Drive Discs.',
            ZH: '60 級數值為突破 5 次、核心技強化 6 次後的數值，不含音擎與驅動光碟。',
            JA: 'Lv.60の値は突破5回・コアスキル強化6回の後のもので、音動機とドライバディスクを含まない。',
            KO: 'Lv.60 수치는 돌파 5회, 핵심 스킬 강화 6회 후 기준이며 W-엔진과 디스크는 포함하지 않는다.'}[lang]


def lv(n, lang):
    return f'Lv. {n}' if lang == EN else f'Lv.{n}'


def promotion_section(a, lang):
    """Base HP, ATK and DEF at the first and last level of each promotion, before core skill enhancements."""
    head = {EN: 'Stats by promotion', ZH: '各突破階段屬性', JA: '突破段階ごとのステータス', KO: '돌파 단계별 스탯'}[lang]
    intro = {EN: 'Base HP, ATK and DEF without core skill enhancements. Each promotion raises the stats at the same level.',
             ZH: '不含核心技強化的基礎生命值、攻擊力與防禦力。每次突破都在同一等級提升屬性。',
             JA: 'コアスキル強化を含まない基礎HP・攻撃力・防御力。突破するたびに同じレベルのままステータスが上がる。',
             KO: '핵심 스킬 강화를 포함하지 않은 기본 HP, 공격력, 방어력. 돌파할 때마다 같은 레벨에서 스탯이 오른다.'}[lang]
    col_level = {EN: 'Level', ZH: '等級', JA: 'レベル', KO: '레벨'}[lang]
    col_promo = {EN: 'Promotions', ZH: '突破次數', JA: '突破回数', KO: '돌파 횟수'}[lang]
    rows = []
    for r in a['by_promotion']:
        done = r['promotion'] - 1  # promotions completed
        rows.append((lv(r['level'], lang), done, r['hp'], r['atk'], r['def']))
    return [f'## {head}', '', intro, '',
            table([col_level, col_promo, prop_name(11101, lang), prop_name(12101, lang), prop_name(13101, lang)], rows), '']


def core_section(a, lang):
    """The stat each of the six core skill enhancements adds, and the total after it."""
    if not a['core']:
        return []
    head = {EN: 'Core skill enhancements', ZH: '核心技強化', JA: 'コアスキル強化', KO: '핵심 스킬 강화'}[lang]
    intro = {EN: 'Each of the six enhancements adds to one stat; the total is the bonus after that enhancement.',
             ZH: '六次強化各提升一項屬性；累計為該次強化後的加成總和。',
             JA: '6回の強化はそれぞれ1つのステータスを上げる。累計はその強化までの上昇量の合計。',
             KO: '6회의 강화는 각각 스탯 하나를 올린다. 누적은 그 강화까지 오른 값의 합계다.'}[lang]
    col_step = {EN: 'Enhancement', ZH: '強化', JA: '強化', KO: '강화'}[lang]
    col_add = {EN: 'Adds', ZH: '提升', JA: '上昇', KO: '상승'}[lang]
    col_total = {EN: 'Total', ZH: '累計', JA: '累計', KO: '누적'}[lang]
    pids = list(a['core'][-1]['total'])
    def fmt(pid, v):
        return f"{prop_name(pid, lang, keep_percent=True)} +{prop_value(pid, v)}"
    rows = []
    for st in a['core']:
        adds = SEP[lang].join(fmt(p, v) for p, v in st['adds'].items() if v)
        total = SEP[lang].join(fmt(p, st['total'][p]) for p in pids if st['total'].get(p))
        rows.append((st['step'], adds or '—', total or '—'))
    return [f'## {head}', '', intro, '', table([col_step, col_add, col_total], rows), '']


def channel_rows(a, lang):
    rows = []
    for b in agent_banners(a):
        ver = version_of((b['start'] or {}).get('at') or '2024-07-04')
        feat = rank('S', lang) if a['id'] in b['s_ids'] else rank('A', lang)
        rows.append((b['names'][lang], vlink(lang, ver), feat, fmt_time(b['start'], lang, ver), fmt_time(b['end'], lang, ver)))
    return rows


def name_rows(names, lang, zh_cn=None):
    rows = [(LANG_NAME[lang][EN], names[EN]), (LANG_NAME[lang][ZH], names[ZH])]
    rows.append((LANG_NAME[lang]['zh-cn'], zh_cn or names.get('zh-cn') or names[ZH]))
    rows += [(LANG_NAME[lang][JA], names[JA]), (LANG_NAME[lang][KO], names[KO])]
    return rows


def agent_aliases(a, lang):
    names = []
    for l in (EN, ZH, 'zh-cn', JA, KO):
        for src in (a['name'], a['full_name']):
            n = src.get(l)
            if n and n not in names:
                names.append(n)
    return [n for n in names if n != a['name'][lang]]


def agent_page(a, lang):
    n = a['name'][lang]
    d = describe_agent(a, lang)
    check_desc(f"agents/{a['slug']}", lang, d)
    rel = a['release']
    sources = [src_agents(lang)] + (src_agent_editions(lang) if a['intro'] else [])
    notices = []
    if rel['notice']:
        notices.append(rel['notice'])
    vnote = VERSION_BY.get(rel['version'], {}).get('notice')
    if vnote and vnote not in notices and rel['version'] != '1.0':
        notices.append(vnote)
    for b in agent_banners(a):
        if b['notice'] not in notices:
            notices.append(b['notice'])
    outfit_notices = [n for o in OUTFITS if o.get('agent') == a['id'] for n in [o['notice']] + [VERSION_BY[v]['notice'] for v in o.get('listed_again', [])]]
    for x in outfit_notices + ([STABLE[('agent', a['id'])]['notice']] if ('agent', a['id']) in STABLE else []):
        if x not in notices:
            notices.append(x)
    sources += [src_notice(x, lang) for x in notices]
    if a['birthday']:
        sources += [src_post(p, lang) for p in a['birthday']['posts'] + ([a['birthday']['alias_post']] if a['birthday']['alias_post'] else [])]
    sources += [src_post(v, lang) for v in a['videos']]
    if a['record']:
        sources.append(src_post(a['record'], lang))
    hwr = HW_AGENTS.get(a['id'])
    if hwr:
        sources += src_hoyowiki(f"entry/{hwr['entry']}", n, lang)
    sources.append(src_enka(lang))
    sources.append(src_api_md(lang))
    if a['rarity'] == 'S' or a['id'] in STANDARD_A:
        sources.append(src_gacha(lang))
    fm = {
        'title': n,
        'description': d,
        'appliesTo': applies(lang),
        'caveat': agent_caveat(a, lang),
        'lastVerified': TODAY,
        'aliases': agent_aliases(a, lang),
        'art': [{'title': {EN: 'Official site, Agents', ZH: '官方網站 代理人', JA: '公式サイト エージェント', KO: '공식 사이트 에이전트'}[lang], 'url': AGENTS_URL}],
        'sources': sources,
    }
    alt = {EN: f'{n}, official character art', ZH: f'{n}，官方立繪', JA: f'{n}、公式立ち絵', KO: f'{n}, 공식 일러스트'}[lang]
    body = [f"![{alt}](/art/agents/{a['slug']}.webp)", '']
    rows = [
        (L['rank'][lang], rank(a['rarity'], lang)),
        (L['attribute'][lang], attr(a, lang) + (FORM_COUNTS[lang].format(term('attribute', a['attribute'], lang)) if a['attribute_form'] else '')),
        (L['specialty'][lang], term('specialty', a['specialty'], lang)),
    ]
    if a['faction']:
        rows.append((L['faction'][lang], a['faction'][lang]))
    if a['full_name'].get(lang) and a['full_name'][lang] != n:
        rows.append((L['full_name'][lang], a['full_name'][lang]))
    if a['birthday']:
        rows.append((L['birthday'][lang], birthday(a['birthday'], lang)))
    sw = WENG_BY_ID.get(a['signature_w_engine'])
    if sw:
        rows.append((L['signature'][lang], link(lang, sw['name'][lang], 'w-engines')))
    rows.append((L['added'][lang], vlink(lang, rel['version'])))
    rows.append((W['obtained'][lang], agent_obtain(a, lang)))
    mine = [o for o in OUTFITS if o.get('agent') == a['id']]
    if mine:
        rows.append((W['outfits'][lang], link(lang, SEP[lang].join(o['names'][lang] for o in mine), 'outfits')))
    rows += voice_rows(a, lang)
    body += [f"## {L['profile'][lang]}", '', table([L['item'][lang], L['value'][lang]], rows), '']
    if a['intro']:
        body += intro_section(a, lang)
    if a['record']:
        body += [f"## {L['record'][lang]}", ''] + intro.quote(a['record']['html'][lang]) + ['']
    if a['videos']:
        body += [f"## {L['videos'][lang]}", ''] + news.video_table(a['videos'], lang, (L['video'][lang], L['posted'][lang])) + ['']
    srows = []
    for key, pid in STAT_ROWS:
        lv1, lv60 = a['stats']['lv1'].get(key), a['stats']['lv60'].get(key)
        if lv1 is None:
            continue
        srows.append((prop_name(pid, lang), prop_value(pid, lv1), prop_value(pid, lv60)))
    body += [f"## {L['stats'][lang]}", '', stats_intro(lang), '',
             table([L['stat'][lang], 'Lv. 1' if lang == EN else 'Lv.1', 'Lv. 60' if lang == EN else 'Lv.60'], srows), '']
    body += promotion_section(a, lang)
    if hwr:
        body += hw.materials_section(hwr, HW['promotion'], lang, lang, lambda x: lv(x, lang))
    body += core_section(a, lang)
    if hwr:
        body += hw.skill_sections(hwr, HW['items'], lang, lang, lambda x: lv(x, lang)) + hw.mindscape_section(hwr, lang, lang)
    crow = channel_rows(a, lang)
    if crow:
        body += [f"## {L['channels'][lang]}", '',
                 table([L['channel'][lang], L['version'][lang], L['featured'][lang], L['start'][lang], L['end'][lang]], crow), '']
    body += [f"## {L['names'][lang]}", '', table([L['language'][lang], L['name'][lang]], name_rows(a['name'], lang)), '']
    write(lang, f"agents/{a['slug']}", frontmatter(fm) + '\n' + '\n'.join(body))


def intro_section(a, lang):
    """The agent's line and introduction as the official site's edition in this language gives them."""
    src = a['intro'][lang]
    out = [f"## {L['intro'][lang]}", '']
    if src['line']:
        out += intro.quote(src['line']) + ['']
    return out + intro.quote(src['html']) + ['']


def agents_index(lang):
    s = sum(a['rarity'] == 'S' for a in AGENTS)
    ar = len(AGENTS) - s
    d = {EN: f'The {len(AGENTS)} released agents of Zenless Zone Zero: {s} S-Rank and {ar} A-Rank, versions 1.0 to {LATEST}.',
         ZH: f'《絕區零》已上線的 {len(AGENTS)} 名代理人：S 級 {s} 名、A 級 {ar} 名，1.0 至 {LATEST} 版。',
         JA: f'『ゼンレスゾーンゼロ』の実装済みエージェント{len(AGENTS)}人。S級{s}人、A級{ar}人、Ver.1.0〜{LATEST}。',
         KO: f'《젠레스 존 제로》에 추가된 에이전트 {len(AGENTS)}명. S급 {s}명, A급 {ar}명, 1.0~{LATEST} 버전.'}[lang]
    check_desc('agents', lang, d)
    caveat = {EN: "An agent whose banner is in a version's second half is released when that banner opens, not on the version's update day.",
              ZH: '調頻在版本下半期的代理人，在該調頻開啟時上線，而不是在版本更新當天。',
              JA: 'バージョン後半の変調で登場するエージェントは、その変調の開始時に実装され、バージョン更新日ではない。',
              KO: '버전 후반 변조로 등장하는 에이전트는 그 변조가 시작될 때 추가되며, 버전 업데이트 당일이 아니다.'}[lang]
    rows = []
    for a in sorted(AGENTS, key=lambda a: ([int(x) for x in a['release']['version'].split('.')], a['rarity'] != 'S', a['id'])):
        rows.append((link(lang, a['name'][lang], f"agents/{a['slug']}"), a['rarity'], attr(a, lang),
                     term('specialty', a['specialty'], lang), a['release']['version'], agent_obtain_short(a, lang)))
    title, aliases = names_of({EN: 'Agent list', ZH: '代理人列表', JA: 'エージェント一覧', KO: '에이전트 목록'}, lang)
    fm = {'title': title, 'description': d, 'appliesTo': applies(lang), 'caveat': caveat, 'lastVerified': TODAY,
          'aliases': aliases, 'sources': [src_agents(lang), src_enka(lang), src_gacha(lang)]
          + [src_notice(n, lang) for n in dict.fromkeys([st['notice'] for st in STABLE.values() if st['kind'] == 'agent']
                                                        + [VERSION_BY[a['release']['version']]['notice'] for a in AGENTS if 'free' in agent_obtain(a, EN).lower()])]}
    body = [table([L['name'][lang], L['rank'][lang], L['attribute'][lang], L['specialty'][lang], L['version'][lang], W['obtained'][lang]], rows), '']
    write(lang, 'agents/index', frontmatter(fm) + '\n' + '\n'.join(body))


# --- W-Engines and Drive Discs ---------------------------------------------------------

SPEC_ORDER = ['Attack', 'Stun', 'Anomaly', 'Support', 'Defense', 'Rupture', 'Armorer']


def w_base_stats():
    """The base stat of each specialty's W-Engines (its property id): one column header per table."""
    out = {}
    for w in WENG:
        out.setdefault(w['specialty'], set()).add(w['base']['property'])
    for sp, props in out.items():
        if sp not in SPEC_ORDER or len(props) != 1 or not props <= {12101, 13101}:
            sys.exit(f'W-Engines of {sp}: base stats {sorted(props)}; the W-Engine page has one column of Base ATK or Base DEF per known specialty')
    return {sp: props.pop() for sp, props in out.items()}


def w_engines(lang):
    counts = {r: sum(w['rarity'] == r for w in WENG) for r in 'SAB'}
    d = {EN: f'The {len(WENG)} released W-Engines: {counts["S"]} S-Rank, {counts["A"]} A-Rank and {counts["B"]} B-Rank.',
         ZH: f'已上線的 {len(WENG)} 把音擎：S 級 {counts["S"]} 把、A 級 {counts["A"]} 把、B 級 {counts["B"]} 把。',
         JA: f'実装済みの音動機{len(WENG)}個。S級{counts["S"]}個、A級{counts["A"]}個、B級{counts["B"]}個。',
         KO: f'추가된 W-엔진 {len(WENG)}개. S급 {counts["S"]}개, A급 {counts["A"]}개, B급 {counts["B"]}개.'}[lang]
    check_desc('w-engines', lang, d)
    base = w_base_stats()
    atk, def_ = prop_name(12101, lang), prop_name(13101, lang)
    on_def = SEP[lang].join(term('specialty', sp, lang) for sp in SPEC_ORDER if base.get(sp) == 13101)
    caveat = {EN: f'The base stat is {def_} on {on_def} W-Engines and {atk} on all others; Lv. 60 values (after the fifth modification) follow an approximate formula: the base stat is the Lv. 1 value × 14.87, the advanced stat the Lv. 1 value × 2.5.',
              ZH: f'{on_def}音擎的基礎屬性是{def_}，其他音擎是{atk}；60 級數值（第五次改造後）依近似公式：基礎屬性為 1 級值 × 14.87，高級屬性為 1 級值 × 2.5。',
              JA: f'{on_def}の音動機の基礎ステータスは{def_}、それ以外は{atk}。Lv.60の値（5回目の改造後）は近似式による：基礎ステータスはLv.1の値×14.87、上級ステータスはLv.1の値×2.5。',
              KO: f'{on_def} W-엔진의 기본 스탯은 {def_}, 그 외 W-엔진은 {atk}이다. Lv.60 수치(5번째 개조 후)는 근사 공식을 따른다: 기본 스탯은 Lv.1 값×14.87, 고급 스탯은 Lv.1 값×2.5.'}[lang]
    body = []
    for sp in SPEC_ORDER:
        ws = sorted([w for w in WENG if w['specialty'] == sp], key=lambda w: ('SAB'.index(w['rarity']), w['id']))
        if not ws:
            continue
        rows = []
        for w in ws:
            sig = AGENT_BY_ID.get(w['signature_of']) if w.get('signature_of') else None
            sec = w['secondary']
            rows.append((w['name'][lang], w['rarity'], f"{w['base']['value']} / {w['lv60']['base']}",
                         f"{prop_name(sec['property'], lang)} {prop_value(sec['property'], sec['value'])} / {prop_value(sec['property'], w['lv60']['secondary'])}",
                         link(lang, sig['name'][lang], f"agents/{sig['slug']}") if sig else '—',
                         w['release']['version'] or '—'))
        body += [f"## {term('specialty', sp, lang)}", '',
                 table([L['name'][lang], L['rank'][lang], L['base_stat'][lang].format(prop_name(base[sp], lang)), L['secondary'][lang], L['signature_of'][lang], L['version'][lang]], rows), '']
    # The Battle Pass's W-Engine choice, as the version notice that lists it names the pass and the reward.
    passes = [v for v in VERSIONS if v.get('pass_w_engines')]
    for v in passes:
        names = SEP[lang].join(WENG_BY_ID[i]['name'][lang] for i in v['pass_w_engines'])
        ver = vlink(lang, v['version'])
        body += [{EN: '## New Eridu City Fund', ZH: '## 麗都城募', JA: '## エリーファンド', KO: '## 리두 펀드'}[lang], '',
                 {EN: f"From {ver}, the Great Builder's Certificate of the New Eridu City Fund gives one W-Engine of the player's choice once City Fund Benefits are activated: {names}.",
                  ZH: f'自{ver}起，「麗都城募」的「偉大建設者憑證」在啟用城募贈禮後，可從以下音擎中任選一件獲得：{names}。',
                  JA: f'{ver}から、「エリーファンド」の「偉大なる建設者の証」では、ファンドギフトを開放すると次の音動機から1つを選んで獲得できる：{names}。',
                  KO: f'{ver}부터 「리두 펀드」의 「위대한 건설자의 증표」는 펀드 선물을 활성화하면 다음 W-엔진 중 1개를 선택하여 획득할 수 있다: {names}.'}[lang], '']
    title, aliases = names_of({EN: 'W-Engine list', ZH: '音擎列表', JA: '音動機一覧', KO: 'W-엔진 목록'}, lang)
    fm = {'title': title, 'description': d, 'appliesTo': applies(lang), 'caveat': caveat, 'lastVerified': TODAY,
          'aliases': aliases, 'sources': [src_enka(lang), src_api_md(lang), src_gacha(lang)] + [src_notice(v['notice'], lang) for v in passes]}
    write(lang, 'w-engines', frontmatter(fm) + '\n' + '\n'.join(body))


def launch_disc_sources(lang):
    return [{'title': f"{DISC_BY_ID[d['id']]['name'][lang]} ({ed})",
             'url': f"https://wiki.hoyolab.com/pc/zzz/entry/{d['entry']}?lang={ed}"}
            for d in LAUNCH_DISCS for ed in ('en-us', 'ja-jp', 'ko-kr', 'zh-cn')]


def drive_discs(lang):
    d = {EN: f'The {len(DISCS)} Drive Disc sets in Zenless Zone Zero have 2-piece and 4-piece effects.',
         ZH: f'《絕區零》共有 {len(DISCS)} 套驅動光碟，每套都有 2 件套與 4 件套效果。',
         JA: f'『ゼンレスゾーンゼロ』のドライバディスクは{len(DISCS)}種類あり、それぞれに2セット効果と4セット効果がある。',
         KO: f'《젠레스 존 제로》의 디스크 {len(DISCS)}종에는 각각 2세트 효과와 4세트 효과가 있다.'}[lang]
    check_desc('drive-discs', lang, d)
    caveat = {EN: 'Routine Cleanup was renamed Area Patrol in version 2.4.',
              ZH: '「定期清剿」在 2.4 版更名為「區域巡防」。',
              JA: 'Ver.2.4で「定期掃討」の名称が「区域防衛」に変更された。',
              KO: '2.4 버전에서 「정기 소탕」의 명칭이 「구역 순찰」로 변경됐다.'}[lang]
    rows = []
    for x in sorted(DISCS, key=lambda x: x['id']):
        bonus = ', '.join(f"{prop_name(p['property'], lang)} +{prop_value(p['property'], p['value'])}" for p in x['set_bonus_2']) or L['no_stat'][lang]
        add = DISC_ADDED.get(x['id'])
        rows.append((x['name'][lang].strip(), bonus, vlink(lang, add['version']) if add else '—', disc_drop(add, lang, renamed=True) if add else '—'))
    title, aliases = names_of({EN: 'Drive Disc list', ZH: '驅動光碟列表', JA: 'ドライバディスク一覧', KO: '디스크 목록'}, lang)
    notices = {x['notice'] for x in DISC_ADDED.values()} | {LAUNCH['renamed']['notice']}
    sources = [src_enka(lang)] + [src_notice(v['notice'], lang) for v in VERSIONS if v['notice'] in notices]
    fm = {'title': title, 'description': d, 'appliesTo': applies(lang), 'caveat': caveat, 'lastVerified': LAUNCH['read'],
          'aliases': aliases, 'sources': sources + launch_disc_sources(lang)}
    body = [table([L['name'][lang], L['bonus2'][lang], L['added'][lang], W['drops'][lang]], rows), '']
    write(lang, 'drive-discs', frontmatter(fm) + '\n' + '\n'.join(body))


# --- Versions --------------------------------------------------------------------------

def version_name(v, lang):
    t = v['title'][lang]
    m = re.search(r'[「"“]([^」"”]+)[」"”]', t)
    return m.group(1).rstrip('.') if m else None


def version_end(v):
    t = nt.text(v['notice'], 'zh-tw')
    m = re.search(r'版本結束時間為(\d{4})/(\d\d)/(\d\d) (\d\d:\d\d)', t)
    return f'{m.group(1)}-{m.group(2)}-{m.group(3)} {m.group(4)}' if m else None


def version_agents(v):
    """Released agents and W-Engines that the version notice adds, by their Traditional Chinese name."""
    new = v.get('new') or {}
    wnames = [e['name'] for e in new.get('w_engines', [])]
    ags = [a for a in (agent_by_zh(e['name']) for e in new.get('agents', [])) if a and a['release']['version'] == v['version']]
    ws = [w for n in wnames for w in WENG if w['name'][ZH] == n and w['release']['version'] == v['version']]
    return ags, ws


def version_banners(v):
    nxt = VERSIONS[VERSIONS.index(v) + 1]['update']['at'] if v is not VERSIONS[-1] else '9999'
    return [b for b in BANNERS if b['start'] and v['update']['at'][:10] <= b['start']['at'][:10] < nxt[:10]]


def version_page(v, lang):
    ver = v['version']
    name = version_name(v, lang)
    ags, ws = version_agents(v)
    date = v['update']['at'][:10]
    if ver == '1.0':
        ags = [a for a in AGENTS if a['release']['version'] == '1.0']
        ws = [w for w in WENG if w['release']['version'] == '1.0']
    s_names = [a['name'][lang] for a in ags if a['rarity'] == 'S']
    sep = {EN: ', ', ZH: '、', JA: '、', KO: ', '}[lang]
    if ver == '1.0':
        d = {EN: f'Version 1.0 is the worldwide launch version, released on {date}.',
             ZH: f'1.0 版是 {date} 全球上線的版本。',
             JA: f'Ver.1.0は{date}の全世界同時リリース版。',
             KO: f'1.0 버전은 {date} 글로벌 출시 버전이다.'}[lang]
    else:
        nm = {EN: f' "{name}"', ZH: f'「{name}」', JA: f'「{name}」', KO: f' 「{name}」'}[lang] if name else ''
        d = {EN: f'Version {ver}{nm} was released on {date}',
             ZH: f'{ver} 版{nm}於 {date} 更新',
             JA: f'Ver.{ver}{nm}は{date}に配信',
             KO: f'{ver} 버전{ko_topic(nm) if nm else "은"} {date}에 업데이트되었다'}[lang]
        if s_names:
            d += {EN: f' and added {" and ".join(s_names)}.', ZH: f'，新增{sep.join(s_names)}。',
                  JA: f'され、{sep.join(s_names)}が実装された。', KO: f'. 신규: {sep.join(s_names)}.'}[lang]
        else:
            d += {EN: '.', ZH: '。', JA: 'された。', KO: '.'}[lang]
        if len(d) > MAX_DESC[lang]:
            d = {EN: f'Version {ver}{nm} was released on {date}.', ZH: f'{ver} 版{nm}於 {date} 更新。',
                 JA: f'Ver.{ver}{nm}は{date}に配信された。', KO: f'{ver} 버전{ko_topic(nm) if nm else "은"} {date}에 업데이트되었다.'}[lang]
    check_desc(f'versions/{vslug(ver)}', lang, d)
    caveat = {EN: 'Signal Search end times are server time: each server reads them on its own clock, so they fall at different moments by region.',
              ZH: '調頻結束時間為伺服器時間：各伺服器依自己的時鐘計算，不同地區的實際時刻不同。',
              JA: '変調の終了時刻はサーバー時間で、各サーバーの時計で数えるため、地域によって実際の時刻が異なる。',
              KO: '변조 종료 시각은 서버 시간이며, 각 서버의 시계로 계산하므로 지역마다 실제 시각이 다르다.'}[lang]
    title, aliases = names_of({EN: f'Version {ver}', ZH: f'{ver} 版本', JA: f'Ver.{ver}', KO: f'{ver} 버전'}, lang,
                              [n for n in (version_name(v, EN), version_name(v, ZH), version_name(v, ZH) and cn(version_name(v, ZH)), version_name(v, JA), version_name(v, KO)) if n])
    banners = version_banners(v)
    sources = [src_notice(v['notice'], lang)]
    for b in banners:
        if notice_url(b['notice']) not in [s['url'] for s in sources]:
            sources.append(src_notice(b['notice'], lang))
    sources.append(src_enka(lang))
    fm = {'title': title, 'description': d, 'appliesTo': applies(lang),
          'caveat': caveat, 'lastVerified': TODAY, 'effectiveDate': date, 'aliases': aliases, 'sources': sources}
    rows = []
    if name:
        rows.append((L['title_v'][lang], name))
    rows.append((L['update_start'][lang], f"{v['update']['at'][:16]} (UTC+8)" if lang in (EN, KO) else f"{v['update']['at'][:16]}（UTC+8）"))
    end = version_end(v)
    if end:
        rows.append((L['version_end'][lang], f'{end} (UTC+8)' if lang in (EN, KO) else f'{end}（UTC+8）'))
    body = [table([L['item'][lang], L['value'][lang]], rows), '']
    if ags:
        arows = [(link(lang, a['name'][lang], f"agents/{a['slug']}"), a['rarity'], attr(a, lang), term('specialty', a['specialty'], lang)) for a in ags]
        body += [f"## {L['new_agents'][lang]}", '', table([L['name'][lang], L['rank'][lang], L['attribute'][lang], L['specialty'][lang]], arows), '']
    if ws:
        wrows = [(link(lang, w['name'][lang], 'w-engines'), w['rarity'], term('specialty', w['specialty'], lang)) for w in ws]
        body += [f"## {L['new_weng'][lang]}", '', table([L['name'][lang], L['rank'][lang], L['specialty'][lang]], wrows), '']
    if ver == LAUNCH['version']:
        sources.extend(launch_disc_sources(lang))
        fm['lastVerified'] = LAUNCH['read']
    body += version_extra(v, lang)
    if banners:
        brows = []
        for b in banners:
            feats = []
            for i in b['s_ids'] + b['a_ids']:
                a = AGENT_BY_ID.get(i) if b['kind'] == 'agent' else None
                w = WENG_BY_ID.get(i) if b['kind'] == 'w-engine' else None
                if a:
                    feats.append(link(lang, a['name'][lang], f"agents/{a['slug']}"))
                elif w:
                    feats.append(w['name'][lang])
            brows.append((b['names'][lang], sep.join(feats) or '—', fmt_time(b['start'], lang, ver), fmt_time(b['end'], lang, ver)))
        body += [f"## {L['channels'][lang]}", '', table([L['channel'][lang], L['featured'][lang], L['start'][lang], L['end'][lang]], brows), '']
    write(lang, f'versions/{vslug(ver)}', frontmatter(fm) + '\n' + '\n'.join(body))


def versions_index(lang):
    d = {EN: f'The {len(VERSIONS)} versions of Zenless Zone Zero, from 1.0 on 2024-07-04 to {LATEST} on {VERSIONS[-1]["update"]["at"][:10]}.',
         ZH: f'《絕區零》的 {len(VERSIONS)} 個版本：1.0（2024-07-04）至 {LATEST}（{VERSIONS[-1]["update"]["at"][:10]}）。',
         JA: f'『ゼンレスゾーンゼロ』の{len(VERSIONS)}バージョン。Ver.1.0（2024-07-04）〜{LATEST}（{VERSIONS[-1]["update"]["at"][:10]}）。',
         KO: f'《젠레스 존 제로》의 {len(VERSIONS)}개 버전. 1.0(2024-07-04)부터 {LATEST}({VERSIONS[-1]["update"]["at"][:10]})까지.'}[lang]
    check_desc('versions', lang, d)
    caveat = {EN: 'Dates are the day the update maintenance started (UTC+8); the update took about five hours.',
              ZH: '日期為更新維護開始當天（UTC+8）；更新約需 5 小時。',
              JA: '日付はアップデートのメンテナンス開始日（UTC+8）で、アップデートには約5時間かかる。',
              KO: '날짜는 업데이트 점검 시작일(UTC+8)이며, 업데이트에는 약 5시간이 걸린다.'}[lang]
    sep = {EN: ', ', ZH: '、', JA: '、', KO: ', '}[lang]
    rows = []
    for v in reversed(VERSIONS):
        ags, _ = version_agents(v)
        if v['version'] == '1.0':
            ags = []
        rows.append((vlink(lang, v['version']), version_name(v, lang) or '—', v['update']['at'][:10],
                     sep.join(a['name'][lang] for a in ags if a['rarity'] == 'S') or '—'))
    title, aliases = names_of({EN: 'Version list', ZH: '版本列表', JA: 'バージョン一覧', KO: '버전 목록'}, lang)
    fm = {'title': title, 'description': d, 'appliesTo': applies(lang), 'caveat': caveat, 'lastVerified': TODAY,
          'aliases': aliases, 'sources': [src_notice(v['notice'], lang) for v in VERSIONS]}
    head = [L['version'][lang], L['title_v'][lang], {EN: 'Date', ZH: '日期', JA: '日付', KO: '날짜'}[lang],
            {EN: 'New S-Rank agents', ZH: '新 S 級代理人', JA: '新S級エージェント', KO: '신규 S급 에이전트'}[lang]]
    body = [table(head, rows), '']
    write(lang, 'versions/index', frontmatter(fm) + '\n' + '\n'.join(body))


# --- Systems pages generated from the records ------------------------------------------

def factions_page(lang):
    groups = {}
    for a in AGENTS:
        if a['faction']:
            groups.setdefault(a['faction'][EN], []).append(a)
    order = sorted(groups, key=lambda k: (-len(groups[k]), min(x['id'] for x in groups[k])))
    d = {EN: f'The released agents belong to {len(groups)} factions.',
         ZH: f'已上線的代理人分屬 {len(groups)} 個陣營。',
         JA: f'実装済みのエージェントは{len(groups)}の陣営に所属する。',
         KO: f'추가된 에이전트는 {len(groups)}개 진영에 속한다.'}[lang]
    check_desc('systems/factions', lang, d)
    caveat = {EN: 'A faction here is the one the official agent list files the agent under; the story can tie an agent to others.',
              ZH: '此處的陣營是官方代理人列表歸類的陣營；劇情中代理人可能也與其他陣營有關。',
              JA: 'ここでの陣営は公式サイトのエージェント一覧での分類で、ストーリー上は他の陣営と関わることもある。',
              KO: '여기서 진영은 공식 사이트 에이전트 목록의 분류이며, 스토리에서는 다른 진영과 관련될 수도 있다.'}[lang]
    sep = {EN: ', ', ZH: '、', JA: '、', KO: ', '}[lang]
    rows = []
    for k in order:
        ags = sorted(groups[k], key=lambda a: a['id'])
        rows.append((ags[0]['faction'][lang], len(ags), sep.join(link(lang, a['name'][lang], f"agents/{a['slug']}") for a in ags)))
    title, aliases = names_of({EN: 'Factions', ZH: '陣營', JA: '陣営', KO: '진영'}, lang)
    fm = {'title': title, 'description': d, 'appliesTo': applies(lang), 'caveat': caveat, 'lastVerified': TODAY,
          'aliases': aliases,
          'sources': [src_agents(lang)]}
    body = [table([L['faction'][lang], L['count'][lang], {EN: 'Agents', ZH: '代理人', JA: 'エージェント', KO: '에이전트'}[lang]], rows), '']
    write(lang, 'systems/factions', frontmatter(fm) + '\n' + '\n'.join(body))


def attributes_page(lang):
    d = {EN: f'Agents have one of {len(TERMS["attribute"])} attributes and one of {len(TERMS["specialty"])} specialties; four agents have a special attribute form.',
         ZH: f'代理人各有 {len(TERMS["attribute"])} 種屬性與 {len(TERMS["specialty"])} 種特性之一；4 名代理人的屬性是特殊型態。',
         JA: f'エージェントは{len(TERMS["attribute"])}属性と{len(TERMS["specialty"])}特性のいずれかを持ち、4人は特殊な属性を持つ。',
         KO: f'에이전트는 {len(TERMS["attribute"])}개 속성과 {len(TERMS["specialty"])}개 특성 중 하나를 가지며, 4명은 특수 속성이다.'}[lang]
    check_desc('systems/attributes', lang, d)
    caveat = {EN: 'A special form counts as its base attribute: Frost is Ice, Auric Ink is Ether, Honed Edge is Physical and Genesis Flare is Fire.',
              ZH: '特殊型態計為其基礎屬性：烈霜為冰、玄墨為以太、凜刃為物理、燎源為火。',
              JA: '特殊な属性は基礎の属性として扱われる。霜烈は氷、玄墨はエーテル、凛刃は物理、燎源は炎。',
              KO: '특수 속성은 기본 속성으로 취급된다. 서리는 얼음, 현묵은 에테르, 서슬은 물리, 요원은 불이다.'}[lang]
    sep = {EN: ', ', ZH: '、', JA: '、', KO: ', '}[lang]
    arows = []
    for key, names in TERMS['attribute'].items():
        ags = [a for a in AGENTS if a['attribute'] == key]
        others = [names[l] for l in LANGS if l != lang]
        arows.append((names[lang], len(ags), ' / '.join(dict.fromkeys(others))))
    frows = []
    for key, names in TERMS['attribute_form'].items():
        a = next(x for x in AGENTS if x['attribute_form'] == key)
        frows.append((names[lang], term('attribute', names['base'], lang), link(lang, a['name'][lang], f"agents/{a['slug']}")))
    srows = []
    for key, names in TERMS['specialty'].items():
        ags = [a for a in AGENTS if a['specialty'] == key]
        others = [names[l] for l in LANGS if l != lang]
        srows.append((names[lang], len(ags), ' / '.join(dict.fromkeys(others))))
    other = {EN: 'Other languages', ZH: '其他語言', JA: '他言語', KO: '다른 언어'}[lang]
    nagents = {EN: 'Agents', ZH: '代理人數', JA: 'エージェント数', KO: '에이전트 수'}[lang]
    body = [f"## {L['attribute'][lang]}", '', table([L['attribute'][lang], nagents, other], arows), '',
            f"## {({EN: 'Special forms', ZH: '特殊屬性', JA: '特殊な属性', KO: '특수 속성'})[lang]}", '',
            table([L['name'][lang], {EN: 'Base attribute', ZH: '基礎屬性', JA: '基礎属性', KO: '기본 속성'}[lang], L['agent'][lang].capitalize() if lang == EN else L['agent'][lang]], frows), '',
            f"## {L['specialty'][lang]}", '', table([L['specialty'][lang], nagents, other], srows), '']
    title, aliases = names_of({EN: 'Attributes and specialties', ZH: '屬性與特性', JA: '属性と特性', KO: '속성과 특성'}, lang)
    fm = {'title': title, 'description': d, 'appliesTo': applies(lang), 'caveat': caveat, 'lastVerified': TODAY,
          'aliases': aliases,
          'sources': [src_notice(VERSIONS[-1]['notice'], lang), src_enka(lang)]}
    write(lang, 'systems/attributes', frontmatter(fm) + '\n' + '\n'.join(body))



# --- Bangboo, story, outfits and the other things a version notice adds ------------------

SEP = {EN: ', ', ZH: '、', JA: '、', KO: ', '}
LIST_SEP = {EN: '; ', ZH: '；', JA: '；', KO: '; '}
CN_NUM = '〇一二三四五六七八九十'
W = {
    'bangboo_h': {EN: 'New Bangboo', ZH: '新邦布', JA: '新ボンプ', KO: '신규 Bangboo'},
    'story_h': {EN: 'New main story', ZH: '新主線劇情', JA: '新メインストーリー', KO: '신규 메인 스토리'},
    'outfits_h': {EN: 'New outfits', ZH: '新時裝', JA: '新コスチューム', KO: '신규 코스튬'},
    'discs_h': {EN: 'New Drive Disc sets', ZH: '新驅動光碟', JA: '新ドライバディスク', KO: '신규 디스크'},
    'modes_h': {EN: 'New permanent modes', ZH: '新常駐玩法', JA: '新常設コンテンツ', KO: '신규 상시 콘텐츠'},
    'stable_h': {EN: 'Added to the stable channel', ZH: '加入常駐頻道', JA: '常設チャンネルに追加', KO: '일반 채널 추가'},
    'obtained': {EN: 'Obtained', ZH: '取得方式', JA: '入手方法', KO: '획득 방법'},
    'requires': {EN: 'Requirement', ZH: '開放條件', JA: '開放条件', KO: '오픈 조건'},
    'opens': {EN: 'Opens', ZH: '開放', JA: '開放', KO: '오픈'},
    'chapter': {EN: 'Chapter', ZH: '章節', JA: '章', KO: '장'},
    'title': {EN: 'Title', ZH: '標題', JA: 'タイトル', KO: '제목'},
    'character': {EN: 'Character', ZH: '角色', JA: 'キャラクター', KO: '캐릭터'},
    'outfit': {EN: 'Outfit', ZH: '時裝', JA: 'コスチューム', KO: '코스튬'},
    'outfits': {EN: 'Outfits', ZH: '時裝', JA: 'コスチューム', KO: '코스튬'},
    'price': {EN: 'Regular price', ZH: '原價', JA: '通常価格', KO: '정가'},
    'drops': {EN: 'Drops from', ZH: '掉落', JA: 'ドロップ', KO: '획득처'},
    'kind': {EN: 'Kind', ZH: '種類', JA: '種類', KO: '종류'},
    'from_version': {EN: 'From', ZH: '起始版本', JA: '開始バージョン', KO: '시작 버전'},
    'other_names': {EN: 'Other languages', ZH: '其他語言', JA: '他言語', KO: '다른 언어'},
    'agent_story': {EN: 'Agent stories', ZH: '代理人秘聞', JA: 'エージェント秘話', KO: '에이전트 비화'},
    'w_engine': {EN: 'W-Engine', ZH: '音擎', JA: '音動機', KO: 'W-엔진'},
}
BB_NAMES = ('en', 'zh-tw', 'zh-cn', 'ja', 'ko')


def season_label(n, lang):
    return {EN: f'Season {n}', ZH: f'第{CN_NUM[n]}季', JA: f'シーズン{n}', KO: f'시즌 {n}'}[lang]


def chapter_label(c, lang):
    """Chapter 4, Special Episode, Epilogue (A), Interlude, without the season (season_chapter adds it)."""
    k, n, part = c['kind'], c.get('number'), c.get('part')
    if k == 'chapter':
        return {EN: f'Chapter {n}', ZH: f'第{CN_NUM[n]}章', JA: f'第{CN_NUM[n]}章', KO: f'제{n}장'}[lang]
    if k == 'special':
        return {EN: 'Special Episode', ZH: '獨家視界', JA: '特別劇場', KO: '스페셜 에피소드'}[lang]
    if k == 'epilogue':
        p = {EN: f' ({part})', ZH: {'A': ' 上', 'B': ' 下'}.get(part, ''), JA: {'A': '（上）', 'B': '（下）'}.get(part, ''),
             KO: {'A': '(상)', 'B': '(하)'}.get(part, '')}[lang] if part else ''
        return {EN: 'Epilogue', ZH: '尾音', JA: 'アウトロ', KO: '에필로그'}[lang] + p
    if k == 'interlude':
        if n:
            return {EN: f'Chapter {n} Interlude', ZH: f'第{CN_NUM[n]}章間章', JA: f'第{CN_NUM[n]}章間章', KO: f'제{n}장 중간장'}[lang]
        return {EN: 'Interlude', ZH: '間章', JA: '間章', KO: '중간장'}[lang]
    if k == 'prologue':
        return {EN: 'Prologue', ZH: '序章', JA: '序章', KO: '프롤로그'}[lang]
    if k == 'intermission':
        return c['named'][lang]
    return ''


def quoted(text, lang):
    return {EN: f'"{text}"', ZH: f'「{text}」', JA: f'「{text}」', KO: f'「{text}」'}[lang]


def season_chapter(c, lang):
    """Season 2 Chapter 1; a special episode, the prologue and an intermission carry no season."""
    lab = chapter_label(c, lang)
    if c['kind'] in ('special', 'prologue', 'intermission') or not c.get('season'):
        return lab
    return f"{season_label(c['season'], lang)}{({EN: ' ', ZH: '·', JA: '・', KO: ' '})[lang]}{lab}"


def prereq_text(r, lang):
    """One requirement: a chapter of the records, a permanent mode, or a named prerequisite."""
    gap = SPACE[lang] if lang in (EN, KO) else ''
    if 'chapter' in r:
        c = CHAPTER_BY[r['chapter']]
        if not c.get('title'):
            return season_chapter(c, lang)
        return f"{season_chapter(c, lang)}{gap}{quoted(c['title'][lang], lang)}"
    if 'mode' in r:
        return MODE_BY[r['mode']]['names'][lang]
    p = PREREQ[r['prerequisite']]
    if p['kind'] in ('chapter', 'interlude'):
        return f"{season_chapter(p, lang)}{gap}{quoted(p['title'][lang], lang)}"
    return quoted(p['title'][lang], lang)


def requirement_text(reqs, lang, inter_knot=None):
    parts = []
    if inter_knot:
        parts.append({EN: f'Inter-Knot Lv. {inter_knot}', ZH: f'繩網等級 {inter_knot}', JA: f'インターノットレベル{inter_knot}', KO: f'로프넷 Lv.{inter_knot}'}[lang])
    for r in reqs:
        if 'in' in r:  # a place unlocked inside a story part
            place, where = quoted(PREREQ[r['prerequisite']]['title'][lang], lang), chapter_label(CHAPTER_BY[r['in']], lang)
            parts.append({EN: f'unlock {place} in {where}', ZH: f'在{where}解鎖{place}', JA: f'{where}で{place}を開放', KO: f'{where}에서 {place} 해제'}[lang])
    done = [prereq_text(r, lang) for r in reqs if 'in' not in r]
    if done:
        after = SEP[lang].join(done)
        parts.append({EN: f'clear {after}', ZH: f'完成{after}', JA: f'{after}をクリア', KO: f'{after} 완료'}[lang])
    t = {EN: ' and ', ZH: '且', JA: '、かつ', KO: ' 및 '}[lang].join(parts)
    return (t[:1].upper() + t[1:]) if lang == EN and t else (t or '—')


def opens_text(av, version, lang):
    """When a story or mode opens: with its version update, or at a written server time."""
    if av['clock'] == 'UTC+8':
        return {EN: f'With the update ({av["at"][:10]})', ZH: f'版本更新後（{av["at"][:10]}）',
                JA: f'アップデート後（{av["at"][:10]}）', KO: f'업데이트 후({av["at"][:10]})'}[lang]
    at = av['at'][:16]
    return {EN: f'{at} server time', ZH: f'{at}（伺服器時間）', JA: f'{at}（サーバー時間）', KO: f'{at}(서버 시간)'}[lang]


def bangboo_channel_name(lang):
    b = next(b for b in BANNERS if b['notice'] == LAUNCH_BANGBOO_NOTICE) if any(b['notice'] == LAUNCH_BANGBOO_NOTICE for b in BANNERS) else None
    names = b['names'] if b else {EN: 'An Outstanding Partner', ZH: '卓越搭檔', JA: '優秀なパートナー', KO: '뛰어난 파트너'}
    return names[lang]


def bangboo_obtain(b, lang, version=None):
    out = []
    for how in b['obtain']:
        if how == 'channel':
            out.append({EN: f'"{bangboo_channel_name(EN)}" channel', ZH: f'「{bangboo_channel_name(ZH)}」頻道',
                        JA: f'「{bangboo_channel_name(JA)}」チャンネル', KO: f'「{bangboo_channel_name(KO)}」 채널'}[lang])
        elif how == 'event':
            v = version or b['version']
            out.append({EN: f'free from an event in version {v}', ZH: f'{v} 版活動免費取得', JA: f'Ver.{v}のイベントで無料入手', KO: f'{v} 버전 이벤트에서 무료 획득'}[lang])
        elif how == 'mode':
            m = MODE_BY[b['mode']]
            out.append({EN: f'{m["names"][EN]} License Level reward', ZH: f'{m["names"][ZH]}資格證等級獎勵',
                        JA: f'{m["names"][JA]}の資格レベル報酬', KO: f'{m["names"][KO]} 자격증 레벨 보상'}[lang])
        elif how == 'potential-archive':
            vs = SEP[lang].join(x['version'] for x in b.get('potential_archive', []))
            out.append({EN: f'Potential Archive store (version {vs})', ZH: f'「潛能影集」商店（{vs} 版）',
                        JA: f'ショップ「ポテンシャルアルバム」（Ver.{vs}）', KO: f'「잠재력 앨범」 상점({vs} 버전)'}[lang])
    t = SEP[lang].join(out)
    return t[:1].upper() + t[1:]


def src_bangboo_channel(lang, edition='en-us'):
    t = {EN: f'Official Signal Search details, An Outstanding Partner (read {TODAY})',
         ZH: f'官方調頻詳情 卓越搭檔（{TODAY} 讀取）',
         JA: f'公式変調詳細「優秀なパートナー」（{TODAY} 取得）',
         KO: f'공식 변조 상세 「뛰어난 파트너」 ({TODAY} 확인)'}[lang]
    if edition == 'zh-cn':
        t += {EN: ', Simplified Chinese edition', ZH: '，簡體中文版', JA: '、簡体字中国語版', KO: ', 중국어 간체판'}[lang]
    return {'title': t, 'url': f'{BANGBOO_GACHA}/{edition}.json'}


def bangboo_page(lang):
    s_ = sum(b['rank'] == 'S' for b in BANGBOO)
    a_ = sum(b['rank'] == 'A' for b in BANGBOO)
    ch = sum('channel' in b['obtain'] for b in BANGBOO)
    d = {EN: f'The {len(BANGBOO)} Bangboo, {s_} of them S-Rank and {a_} A-Rank; {ch} come from the Bangboo channel.',
         ZH: f'{len(BANGBOO)} 隻邦布，其中 S 級 {s_} 隻、A 級 {a_} 隻；{ch} 隻來自邦布頻道。',
         JA: f'ボンプ{len(BANGBOO)}体。うちS級{s_}体、A級{a_}体で、{ch}体はボンプチャンネルから入手。',
         KO: f'Bangboo {len(BANGBOO)}종. 그중 S급 {s_}종, A급 {a_}종이며 {ch}종은 Bangboo 채널에서 획득.'}[lang]
    check_desc('bangboo', lang, d)
    caveat = {EN: 'The Bangboo channel is searched with Boopons, and its guaranteed count is kept apart from every other channel.',
              ZH: '邦布頻道使用邦布券調頻，保底次數與其他所有頻道分開計算。',
              JA: 'ボンプチャンネルはボンプ券で変調し、天井のカウントは他のすべてのチャンネルと別に数える。',
              KO: 'Bangboo 채널은 Bangboo 티켓으로 변조하며, 천장 횟수는 다른 모든 채널과 따로 계산된다.'}[lang]
    dated = {}
    for b in BANGBOO:
        if b['notice'] and b['notice'] != LAUNCH_BANGBOO_NOTICE:
            dated.setdefault(b['notice'], b['version'])
        for x in b.get('potential_archive', []):
            dated.setdefault(x['notice'], x['version'])
    notices = [LAUNCH_BANGBOO_NOTICE] + sorted(dated, key=lambda n: ([int(x) for x in dated[n].split('.')], n))
    sources = [src_bangboo_channel(lang), src_bangboo_channel(lang, 'zh-cn')] + [src_notice(n, lang) for n in notices]
    title, aliases = names_of({EN: 'Bangboo list', ZH: '邦布列表', JA: 'ボンプ一覧', KO: 'Bangboo 목록'}, lang)
    fm = {'title': title, 'description': d, 'appliesTo': applies(lang), 'caveat': caveat, 'lastVerified': TODAY,
          'aliases': aliases, 'sources': sources}
    vkey = lambda b: ([int(x) for x in b['version'].split('.')] if b['version'] else [99], b['id'] or 99999)
    body = []
    for r in ('S', 'A', None):
        rows = []
        for b in sorted([b for b in BANGBOO if b['rank'] == r], key=vkey):
            mine = b['names'][lang]
            others = [b['names'][l] for l in BB_NAMES if b['names'][l] != mine]
            rows.append((mine, vlink(lang, b['version']) if b['version'] else '—', bangboo_obtain(b, lang),
                         ' / '.join(dict.fromkeys(others))))
        if not rows:
            continue
        head = rank(r, lang) if r else {EN: 'Other Bangboo', ZH: '其他邦布', JA: 'その他のボンプ', KO: '기타 Bangboo'}[lang]
        body += [f"## {head}", '', table([L['name'][lang], L['added'][lang], W['obtained'][lang], W['other_names'][lang]], rows), '']
    write(lang, 'bangboo', frontmatter(fm) + '\n' + '\n'.join(body))


def story_page(lang):
    n = len(CHAPTERS)
    first, last = CHAPTERS[0]['version'], CHAPTERS[-1]['version']
    d = {EN: f'The {n} main story chapters, intermissions and episodes of versions {first} to {last}, and {len(AGENT_STORIES)} agent stories.',
         ZH: f'{first} 至 {last} 版的 {n} 個主線章節、幕間與篇章，以及 {len(AGENT_STORIES)} 篇代理人秘聞。',
         JA: f'Ver.{first}〜{last}のメインストーリー{n}編（章・幕間・特別劇場など）と、エージェント秘話{len(AGENT_STORIES)}本。',
         KO: f'{first}~{last} 버전의 메인 스토리 {n}편(장, 막간, 스페셜 에피소드 등)과 에이전트 비화 {len(AGENT_STORIES)}편.'}[lang]
    check_desc('story', lang, d)
    caveat = {EN: 'Chapter numbers start again in each season: Season 2 Chapter 1 follows the Season 1 epilogue.',
              ZH: '章節編號每季重新起算：第二季第一章接在第一季尾音之後。',
              JA: '章番号はシーズンごとに1から数え直し、シーズン2第一章はシーズン1のアウトロの後に続く。',
              KO: '장 번호는 시즌마다 다시 시작하며, 시즌 2 제1장은 시즌 1 에필로그 다음이다.'}[lang]
    notices = list(dict.fromkeys([c['notice'] for c in CHAPTERS + AGENT_STORIES] + [p['notice'] for p in PREREQ.values() if p['kind'] in ('chapter', 'interlude', 'story', 'agent-story')]))
    notices.sort(key=lambda x: next(v['version'] for v in VERSIONS if v['notice'] == x).split('.'))
    title, aliases = names_of({EN: 'Main story', ZH: '主線劇情', JA: 'メインストーリー', KO: '메인 스토리'}, lang,
                              ['Story chapters', '劇情章節', '剧情章节'])
    fm = {'title': title, 'description': d, 'appliesTo': applies(lang), 'caveat': caveat, 'lastVerified': TODAY,
          'aliases': aliases, 'sources': [src_notice(x, lang) for x in notices]}
    body = []
    for season in sorted({c['season'] for c in CHAPTERS}):
        rows = [(season_chapter(c, lang), c['title'][lang] if c.get('title') else '—', vlink(lang, c['version']), requirement_text(c.get('requires', []), lang))
                for c in CHAPTERS if c['season'] == season]
        body += [f"## {season_label(season, lang)}", '', table([W['chapter'][lang], W['title'][lang], L['version'][lang], W['requires'][lang]], rows), '']
    rows = []
    for st in AGENT_STORIES:
        a = AGENT_BY_ID[st['agent']]
        rows.append((link(lang, a['name'][lang], f"agents/{a['slug']}"), st['title'][lang], vlink(lang, st['version']),
                     opens_text(st['available'], st['version'], lang), requirement_text(st['requires'], lang)))
    body += [f"## {W['agent_story'][lang]}", '', table([L['agent'][lang].capitalize() if lang == EN else L['agent'][lang], W['title'][lang],
                                                        L['version'][lang], W['opens'][lang], W['requires'][lang]], rows), '']
    write(lang, 'story', frontmatter(fm) + '\n' + '\n'.join(body))


PROXY_NAMES = {'belle': {EN: 'Belle', ZH: '鈴', JA: 'リン', KO: '벨'}, 'wise': {EN: 'Wise', ZH: '哲', JA: 'アキラ', KO: '와이즈'}}


def outfit_owner(o, lang, linked=True):
    if 'agent' in o:
        a = AGENT_BY_ID[o['agent']]
        return link(lang, a['name'][lang], f"agents/{a['slug']}") if linked else a['name'][lang]
    return PROXY_NAMES[o['proxy']][lang]


def price_text(ob, lang):
    if not ob.get('price'):
        return None
    p = ob['price']
    return {EN: f'Monochrome ×{p:,}', ZH: f'{p} 菲林底片', JA: f'モノクローム×{p}', KO: f'모노크롬x{p:,}'}[lang]


def outfit_obtain(o, lang):
    out = []
    for ob in o['obtain']:
        k = ob['kind']
        if k == 'shop':
            t = {EN: 'Shop', ZH: '商城', JA: 'ストア', KO: '상점'}[lang]
            since = ob.get('since')
            if since and since.startswith('after '):
                v = since.split(' ', 1)[1]
                t += {EN: f' (after version {v})', ZH: f'（{v} 版結束後）', JA: f'（Ver.{v}終了後）', KO: f'({v} 버전 종료 후)'}[lang]
            elif since:
                t += {EN: f' (from version {since})', ZH: f'（{since} 版起）', JA: f'（Ver.{since}から）', KO: f'({since} 버전부터)'}[lang]
            if ob.get('set'):
                sn = ob['set'][lang]
                t = {EN: f'Shop, "{sn}" set', ZH: f'商城「{sn}」', JA: f'ストア「{sn}」', KO: f'상점 「{sn}」'}[lang] + t[len({EN: 'Shop', ZH: '商城', JA: 'ストア', KO: '상점'}[lang]):]
        elif k == 'with':
            t = {EN: f'Comes with {quoted(ob["outfit"][EN], EN)}', ZH: f'獲得{quoted(ob["outfit"][ZH], ZH)}時同時獲得',
                 JA: f'{quoted(ob["outfit"][JA], JA)}の獲得時に同時入手', KO: f'{quoted(ob["outfit"][KO], KO)} 획득 시 함께 획득'}[lang]
        elif k == 'story':
            t = {EN: 'Main story (free)', ZH: '主線劇情（免費）', JA: 'メインストーリー（無料）', KO: '메인 스토리(무료)'}[lang]
        elif k == 'event':
            t = {EN: 'Event (free)', ZH: '活動（免費）', JA: 'イベント（無料）', KO: '이벤트(무료)'}[lang]
        elif k == 'signal-search':
            t = {EN: 'Signal Search reward (Encrypted Master Tapes)', ZH: '調頻獎勵（加密母帶）',
                 JA: '変調報酬（暗号化マスターテープ）', KO: '변조 보상(암호화된 마스터 테이프)'}[lang]
        else:
            continue
        out.append(t)
    return SEP[lang].join(out) or '—'


def outfit_price(o, lang):
    return next((price_text(ob, lang) for ob in o['obtain'] if price_text(ob, lang)), '—')


def outfits_page(lang):
    first, last = OUTFITS[0]['version'], OUTFITS[-1]['version']
    d = {EN: f'The {len(OUTFITS)} agent and Proxy outfits added from version {first} to {last}.',
         ZH: f'{first} 至 {last} 版加入的 {len(OUTFITS)} 套代理人與繩匠時裝。',
         JA: f'Ver.{first}〜{last}で追加されたエージェントとプロキシのコスチューム{len(OUTFITS)}着。',
         KO: f'{first}~{last} 버전에 추가된 에이전트와 로프꾼 코스튬 {len(OUTFITS)}벌.'}[lang]
    check_desc('outfits', lang, d)
    caveat = {EN: 'A new shop outfit sells at a discount until a date its version notice gives; the price shown is the regular price after that.',
              ZH: '新上架商城的時裝在版本公告所寫的日期前折扣出售；表中價格是之後的原價。',
              JA: 'ストアの新コスチュームはバージョンのお知らせに記された日まで割引販売され、表の価格はその後の通常価格。',
              KO: '상점에 새로 나온 코스튬은 버전 공지에 적힌 날짜까지 할인 판매되며, 표의 가격은 그 이후의 정가다.'}[lang]
    notices = list(dict.fromkeys(o['notice'] for o in OUTFITS))
    for o in OUTFITS:
        for v in o.get('listed_again', []):
            if VERSION_BY[v]['notice'] not in notices:
                notices.append(VERSION_BY[v]['notice'])
    title, aliases = names_of({EN: 'Outfit list', ZH: '時裝列表', JA: 'コスチューム一覧', KO: '코스튬 목록'}, lang, ['Skins'])
    fm = {'title': title, 'description': d, 'appliesTo': applies(lang), 'caveat': caveat, 'lastVerified': TODAY,
          'aliases': aliases, 'sources': [src_notice(x, lang) for x in notices]}
    rows = [(outfit_owner(o, lang), o['names'][lang], vlink(lang, o['version']), outfit_obtain(o, lang), outfit_price(o, lang)) for o in OUTFITS]
    body = [table([W['character'][lang], W['outfit'][lang], L['version'][lang], W['obtained'][lang], W['price'][lang]], rows), '']
    write(lang, 'outfits', frontmatter(fm) + '\n' + '\n'.join(body))


def disc_drop(d, lang, renamed=False):
    mode = d['drop']['mode']
    if renamed and mode == LAUNCH['mode']:
        mode = LAUNCH['renamed']['mode']
    stage = d['drop']['stage']
    return f"{mode[lang]}{SPACE[lang] if lang in (EN, KO) else ''}{quoted(stage[lang], lang)}"


def version_disc_table(discs, lang):
    rows = [(link(lang, DISC_BY_ID[d['id']]['name'][lang].strip(), 'drive-discs'), disc_drop(d, lang)) for d in discs]
    return [f"## {W['discs_h'][lang]}", '', table([L['name'][lang], W['drops'][lang]], rows), '']


def version_extra(v, lang):
    """The sections of a version page written from records/version-content.json: only those with rows."""
    body = version_disc_table(LAUNCH_DISCS, lang) if v['version'] == LAUNCH['version'] else []
    r = VC_BY.get(v['version'])
    if not r:
        return body
    bb = {(b['id'], b['names']['en']): b for b in BANGBOO}
    if r['bangboo']:
        rows = []
        for b in r['bangboo']:
            rec = bb.get((b['id'], b['names']['en']))
            rows.append((b['names'][lang], b['rank'], bangboo_obtain(dict(rec or b, obtain=[b['obtain']], mode=b.get('mode')), lang, v['version'])))
        body += [f"## {W['bangboo_h'][lang]}", '', table([L['name'][lang], L['rank'][lang], W['obtained'][lang]], rows), '']
    if r['chapters']:
        rows = [(season_chapter(c, lang), c['title'][lang], requirement_text(c['requires'], lang)) for c in r['chapters']]
        body += [f"## {W['story_h'][lang]}", '', table([W['chapter'][lang], W['title'][lang], W['requires'][lang]], rows), '']
    if r['outfits']:
        rows = [(outfit_owner(o, lang), o['names'][lang], outfit_obtain(o, lang)) for o in r['outfits']]
        body += [f"## {W['outfits_h'][lang]}", '', table([W['character'][lang], W['outfit'][lang], W['obtained'][lang]], rows), '']
    if r['drive_discs']:
        body += version_disc_table(r['drive_discs'], lang)
    if r['modes']:
        rows = [(m['names'][lang], opens_text(m['available'], v['version'], lang),
                 requirement_text(m['requires']['after'], lang, m['requires']['inter_knot'])) for m in r['modes']]
        body += [f"## {W['modes_h'][lang]}", '', table([L['name'][lang], W['opens'][lang], W['requires'][lang]], rows), '']
    if r['stable']:
        # The version column only where an addition starts in another version than this page's.
        other = any(st['from_version'] != v['version'] for st in r['stable'])
        rows = []
        for st in r['stable']:
            if st['kind'] == 'agent':
                a = AGENT_BY_ID[st['id']]
                row = (link(lang, a['name'][lang], f"agents/{a['slug']}"), L['agent'][lang].capitalize() if lang == EN else L['agent'][lang])
            else:
                w = WENG_BY_ID[st['id']]
                row = (link(lang, w['name'][lang], 'w-engines'), W['w_engine'][lang])
            rows.append(row + ((vlink(lang, st['from_version']),) if other else ()))
        head = [L['name'][lang], W['kind'][lang]] + ([W['from_version'][lang]] if other else [])
        body += [f"## {W['stable_h'][lang]}", '', table(head, rows), '']
    return body


def agent_obtain(a, lang):
    """How an agent is obtained: the stable channel, exclusive channels, free from an event or the story."""
    out = []
    stable = (a['rarity'] == 'S' and a['id'] in STANDARD_S) or (a['rarity'] == 'A' and a['id'] in STANDARD_A)
    if stable:
        st = STABLE.get(('agent', a['id']))
        t = {EN: 'Star-Studded Cast (stable channel)', ZH: '「熱門卡司」常駐頻道', JA: '常設チャンネル「話題のキャスト」', KO: '「인기 출연진」 일반 채널'}[lang]
        if st:
            t += {EN: f' from version {st["from_version"]}', ZH: f'（{st["from_version"]} 版起）', JA: f'（Ver.{st["from_version"]}から）', KO: f'({st["from_version"]} 버전부터)'}[lang]
        out.append(t)
    if any(b['kind'] == 'agent' and b['names'][ZH] != '熱門卡司' for b in agent_banners(a)):
        out.append({EN: 'Exclusive Channels' + ('' if stable else ' (limited)'), ZH: '獨家頻道' + ('' if stable else '（限定）'),
                    JA: '独占チャンネル' + ('' if stable else '（限定）'), KO: '독점 채널' + ('' if stable else '(한정)')}[lang])
    v = VERSION_BY.get(a['release']['version'])
    for e in (v or {}).get('new', {}).get('agents', []):
        if e.get('id') != a['id']:
            continue
        for line in e.get('obtain') or []:
            if '頻道' in line:
                continue
            ver = a['release']['version']
            if '主線' in line:
                out.append({EN: f'free from the main story (version {ver})', ZH: f'主線劇情免費取得（{ver} 版）',
                            JA: f'メインストーリーで無料入手（Ver.{ver}）', KO: f'메인 스토리에서 무료 획득({ver} 버전)'}[lang])
            elif '活動' in line:
                out.append({EN: f'free from an event in version {ver}', ZH: f'{ver} 版活動免費取得',
                            JA: f'Ver.{ver}のイベントで無料入手', KO: f'{ver} 버전 이벤트에서 무료 획득'}[lang])
    t = SEP[lang].join(dict.fromkeys(out))
    return (t[:1].upper() + t[1:]) if t else '—'


def agent_obtain_short(a, lang):
    """The agent list's column: stable, limited, and free where a notice gives it away."""
    full = agent_obtain(a, EN)
    out = []
    if 'stable channel' in full:
        out.append({EN: 'Stable', ZH: '常駐', JA: '常設', KO: '일반'}[lang])
    elif 'limited' in full:
        out.append({EN: 'Limited', ZH: '限定', JA: '限定', KO: '한정'}[lang])
    if 'free' in full.lower():
        out.append({EN: 'Free', ZH: '免費', JA: '無料', KO: '무료'}[lang])
    return SEP[lang].join(out) or '—'


def ko_topic(word):
    """The word with its Korean topic particle: 은 after a final consonant, 는 after a vowel."""
    core = word.rstrip('」』)） "\'')
    last = core[-1:] if core else ''
    if '가' <= last <= '힣':
        return word + ('은' if (ord(last) - 0xAC00) % 28 else '는')
    if last.isdigit():
        return word + ('은' if last in '013678' else '는')
    if last.isascii() and last.isalpha():  # letters read by name: 엘, 엠, 엔, 알 end in a consonant
        return word + ('은' if last.upper() in 'LMNR' else '는')
    return word + '은(는)'

# --- Banner history, game modes, glossary ----------------------------------------------

GLOSSARY = load('glossary.json')['terms']
A_CHOICE = '[A機率提升]'  # a banner notice that lets the player choose the boosted A-Rank entries


def limited_channels():
    """Every limited channel (not the stable or Bangboo channel) of records/banners.json in start
    order, with its version; and a channel that a version notice names for a new S-Rank entry
    when no banner notice of that version lists it (its names from another run of that channel)."""
    rows = []
    for i, b in enumerate(BANNERS):
        if not b['start'] or b['notice'] in (LAUNCH_BANGBOO_NOTICE,) or b['names'][ZH] == '熱門卡司':
            continue
        rows.append(dict(b, version=version_of(b['start']['at']), order=(b['start']['at'], i)))
    for v in VERSIONS:
        listed = {x for b in version_banners(v) for x in b['s_ids']}
        for kind, key in (('agent', 'agents'), ('w-engine', 'w_engines')):
            for e in (v.get('new') or {}).get(key, []):
                if e.get('rank') != 'S' or e.get('id') in listed:
                    continue
                if (kind == 'agent' and e.get('id') not in AGENT_BY_ID) or (kind == 'w-engine' and e.get('id') not in WENG_BY_ID):
                    continue
                m = next((re.search(r'「([^」]+)」頻道', line) for line in e.get('obtain') or [] if '頻道' in line), None)
                same = next((b for b in BANNERS if m and b['kind'] == kind and b['names'][ZH] == m.group(1)), None)
                if same:
                    rows.append({'notice': v['notice'], 'names': same['names'], 'kind': kind, 'start': None, 'end': None,
                                 's_ids': [e['id']], 'a_ids': [], 'version': v['version'], 'order': (v['update']['at'], -1)})
    rows.sort(key=lambda b: b['order'])
    return rows


def entry_link(kind, i, lang):
    if kind == 'agent':
        a = AGENT_BY_ID.get(i)
        return link(lang, a['name'][lang], f"agents/{a['slug']}") if a else None
    w = WENG_BY_ID.get(i)
    return link(lang, w['name'][lang], 'w-engines') if w else None


def a_rank_cell(b, lang):
    names = [x for x in (entry_link(b['kind'], i, lang) for i in b['a_ids']) if x]
    choice = b['start'] is not None and A_CHOICE in nt.text(b['notice'])
    if choice and names:
        return {EN: 'Default: ', ZH: '預設：', JA: 'デフォルト：', KO: '기본: '}[lang] + SEP[lang].join(names)
    if choice:
        return {EN: "Player's choice", ZH: '繩匠自選', JA: 'プロキシが選択', KO: '로프꾼이 선택'}[lang]
    return SEP[lang].join(names) or '—'


def banners_page(lang):
    rows = limited_channels()
    na = sum(b['kind'] == 'agent' for b in rows)
    nw = len(rows) - na
    d = {EN: f'The {len(rows)} limited Signal Search channels of versions 1.0 to {LATEST}: {na} for agents and {nw} for W-Engines.',
         ZH: f'1.0 至 {LATEST} 版的 {len(rows)} 個限定調頻頻道：代理人 {na} 個、音擎 {nw} 個。',
         JA: f'Ver.1.0〜{LATEST}の限定変調チャンネル{len(rows)}個。エージェント{na}個、音動機{nw}個。',
         KO: f'1.0~{LATEST} 버전의 한정 변조 채널 {len(rows)}개. 에이전트 {na}개, W-엔진 {nw}개.'}[lang]
    check_desc('banners', lang, d)
    caveat = {EN: "A start at a version update is one moment on every server (UTC+8); every other start and end is server time, read on each server's own clock.",
              ZH: '在版本更新時開始的頻道，各伺服器同一時刻開啟（UTC+8）；其他開始與結束時間都是伺服器時間，依各伺服器自己的時鐘計算。',
              JA: 'バージョンアップデートで始まるチャンネルは全サーバー同時（UTC+8）に開始し、それ以外の開始・終了時刻はサーバー時間で、各サーバーの時計で数える。',
              KO: '버전 업데이트와 함께 시작하는 채널은 모든 서버에서 같은 시각(UTC+8)에 열리며, 그 밖의 시작·종료 시각은 서버 시간으로 각 서버의 시계로 계산한다.'}[lang]
    title, aliases = names_of({EN: 'Banner history', ZH: '調頻歷史', JA: '変調履歴', KO: '변조 기록'}, lang,
                              ['Signal Search channel history', 'Banners', '卡池歷史', '卡池历史', 'ガチャ履歴', '픽업 기록'])
    notices = list(dict.fromkeys(b['notice'] for b in rows))
    fm = {'title': title, 'description': d, 'appliesTo': applies(lang), 'caveat': caveat, 'lastVerified': TODAY,
          'aliases': aliases, 'sources': [src_notice(n, lang) for n in notices]}
    # Runs by agent: every limited channel that features the agent at S-Rank.
    runs = {}
    for b in rows:
        if b['kind'] != 'agent':
            continue
        for i in b['s_ids']:
            if i in AGENT_BY_ID:
                runs.setdefault(i, []).append(b)
    def run_text(b):
        day = b['start']['at'][:10] if b['start'] else '—'
        return f"{day} ({b['version']})" if lang in (EN, KO) else f"{day}（{b['version']}）"
    arows = [(link(lang, AGENT_BY_ID[i]['name'][lang], f"agents/{AGENT_BY_ID[i]['slug']}"), len(bs), SEP[lang].join(run_text(b) for b in bs))
             for i, bs in runs.items()]
    body = [f"## {({EN: 'Runs by agent', ZH: '各代理人調頻次數', JA: 'エージェント別の開催回数', KO: '에이전트별 개최 횟수'})[lang]}", '',
            table([L['agent'][lang].capitalize() if lang == EN else L['agent'][lang],
                   {EN: 'Runs', ZH: '次數', JA: '回数', KO: '횟수'}[lang],
                   {EN: 'Opened (version)', ZH: '開啟日期（版本）', JA: '開始日（バージョン）', KO: '시작일(버전)'}[lang]], arows), '']
    for v in VERSIONS:
        mine = [b for b in rows if b['version'] == v['version']]
        if not mine:
            continue
        brows = []
        for b in mine:
            s_ = SEP[lang].join(x for x in (entry_link(b['kind'], i, lang) for i in b['s_ids']) if x) or '—'
            brows.append((b['names'][lang], s_, a_rank_cell(b, lang), fmt_time(b['start'], lang, b['version']), fmt_time(b['end'], lang, b['version'])))
        head = {EN: f"Version {v['version']}", ZH: f"{v['version']} 版", JA: f"Ver.{v['version']}", KO: f"{v['version']} 버전"}[lang]
        body += [f'## {head}', '', table([L['channel'][lang], rank('S', lang), rank('A', lang), L['start'][lang], L['end'][lang]], brows), '']
    write(lang, 'banners', frontmatter(fm) + '\n' + '\n'.join(body))


def modes_page(lang):
    modes = sorted(MODES, key=lambda m: ([int(x) for x in m['version'].split('.')], m['available']['at']))
    first, last = modes[0]['version'], modes[-1]['version']
    d = {EN: f'Versions {first} to {last} added {len(modes)} permanent game modes.',
         ZH: f'{first} 至 {last} 版共加入 {len(modes)} 個常駐玩法。',
         JA: f'Ver.{first}〜{last}で常設コンテンツが{len(modes)}種追加された。',
         KO: f'{first}~{last} 버전에 상시 콘텐츠 {len(modes)}종이 추가되었다.'}[lang]
    check_desc('modes', lang, d)
    caveat = {EN: "A mode that opens days after its version update opens at a server time, which each server reads on its own clock.",
              ZH: '在版本更新數日後才開放的玩法，開放時間是伺服器時間，依各伺服器自己的時鐘計算。',
              JA: 'バージョンアップデートの数日後に開放されるコンテンツは、サーバー時間で開放され、各サーバーの時計で数える。',
              KO: '버전 업데이트 며칠 뒤에 열리는 콘텐츠는 서버 시간으로 열리며, 각 서버의 시계로 계산한다.'}[lang]
    title, aliases = names_of({EN: 'Game modes', ZH: '常駐玩法', JA: '常設コンテンツ', KO: '상시 콘텐츠'}, lang,
                              ['Permanent modes', '遊戲模式', '游戏模式'])
    notices = []
    for m in modes:
        notices.append(m['notice'])
        for r in m['requires']['after']:
            if 'chapter' in r:
                notices.append(CHAPTER_BY[r['chapter']]['notice'])
            elif 'mode' in r:
                notices.append(MODE_BY[r['mode']]['notice'])
            else:
                notices.append(PREREQ[r['prerequisite']]['notice'])
                if 'in' in r:
                    notices.append(CHAPTER_BY[r['in']]['notice'])
    notices = sorted(dict.fromkeys(notices), key=lambda x: next(v['version'] for v in VERSIONS if v['notice'] == x).split('.'))
    fm = {'title': title, 'description': d, 'appliesTo': applies(lang), 'caveat': caveat, 'lastVerified': TODAY,
          'aliases': aliases, 'sources': [src_notice(x, lang) for x in notices]}
    rows = []
    for m in modes:
        mine = m['names'][lang]
        others = [m['names'][l] for l in (EN, ZH, JA, KO) if m['names'][l] != mine]
        rows.append((mine, vlink(lang, m['version']), opens_text(m['available'], m['version'], lang),
                     requirement_text(m['requires']['after'], lang, m['requires']['inter_knot']), ' / '.join(dict.fromkeys(others))))
    body = [table([L['name'][lang], L['added'][lang], W['opens'][lang], W['requires'][lang], W['other_names'][lang]], rows), '']
    write(lang, 'modes', frontmatter(fm) + '\n' + '\n'.join(body))


def enemies_page(lang):
    es = HW['enemies']
    d = {EN: f'Zenless Zone Zero enemies by the attributes they are weak or resistant to: {len(es)} enemies.',
         ZH: f'《絕區零》敵人的弱點與抗性屬性，共 {len(es)} 種敵人。',
         JA: f'『ゼンレスゾーンゼロ』のエネミーの弱点属性と耐性属性、{len(es)}種。',
         KO: f'《젠레스 존 제로》 적의 약점 속성과 저항 속성, 적 {len(es)}종.'}[lang]
    check_desc('enemies', lang, d)
    # The variant prefixes as each edition writes them, from the enemy names ("Miasmic - Trinox").
    # A prefix with no name in the page's edition stays as the English edition writes it.
    def prefix(en):
        found = [x for x in es if x['name']['en'].startswith(en + ' - ')]
        e = next((x for x in found if x['name'][lang]), None)
        return re.split(r'\s*[·・\-–]\s*|\s+', e['name'][lang], maxsplit=1)[0] if e else (en if found else None)
    pre = [p for p in (prefix(x) for x in ('Miasmic', 'Ionized', 'Notorious', 'Integrated', 'Rewritten')) if p][:3]
    if len(pre) < 3:
        sys.exit('enemies: fewer than three variant prefixes for the caveat')
    caveat = {EN: f'A variant of an enemy ({pre[0]}, {pre[1]}, {pre[2]} and the like) is a separate entry and can differ in weaknesses and resistances.',
              ZH: f'同一敵人的變體（{pre[0]}、{pre[1]}、{pre[2]}等）是各自的條目，弱點與抗性可能不同。',
              JA: f'同じエネミーの派生（{pre[0]}、{pre[1]}、{pre[2]}など）は別の項目で、弱点と耐性が異なることがある。',
              KO: f'같은 적의 변종({pre[0]}, {pre[1]}, {pre[2]} 등)은 별도 항목이며 약점과 저항이 다를 수 있다.'}[lang]
    title, aliases = names_of({EN: 'Enemy list', ZH: '敵人列表', JA: 'エネミー一覧', KO: '적 목록'}, lang, ['Enemies', 'Bestiary', '敵人圖鑑', '敌人图鉴'])
    fm = {'title': title, 'description': d, 'appliesTo': applies(lang), 'caveat': caveat, 'lastVerified': HW['enemies_read'],
          'aliases': aliases, 'sources': src_hoyowiki('aggregate/13', {EN: 'Enemies', ZH: '敵人', JA: 'エネミー', KO: '적'}[lang], lang)}
    added = {e['version'] for e in es if 'version' in e}
    fm['sources'] += [src_notice(v['notice'], lang) for v in VERSIONS if v['version'] in added]
    body = hw.enemies_body(es, lang, lang, lambda x: term('attribute', x, lang))
    write(lang, 'enemies', frontmatter(fm) + '\n' + '\n'.join(body))



MATERIALS_TITLE = {EN: 'Promotion materials', ZH: '突破材料', JA: '突破素材', KO: '돌파 재료'}


def materials_page(lang):
    """Promotion materials by specialty (records/hoyowiki.json): the seals of each specialty, and the Denny
    and seals each promotion takes, which every specialty shares."""
    P = HW['promotion']
    amounts = {json.dumps([(s['level'], s['denny'], s['count']) for s in g['steps']]) for g in P.values()}
    cols = hw.seal_columns(P)
    if len(amounts) != 1 or not cols:
        sys.exit('materials: the specialties differ in levels, Denny or seal counts; the page assumes they share them')
    steps = next(iter(P.values()))['steps']
    n = len(P)
    d = {EN: f'Zenless Zone Zero agent promotion materials: Certification Seals of {n} specialties and Denny per promotion.',
         ZH: f'《絕區零》代理人突破材料：{n} 種特性的認證章與每次突破的丁尼。',
         JA: f'『ゼンレスゾーンゼロ』のエージェント突破素材：{n}特性の認証バッジと突破ごとのディニー。',
         KO: f'《젠레스 존 제로》 에이전트 돌파 재료: {n}개 특성의 휘장과 돌파별 데니.'}[lang]
    check_desc('materials', lang, d)
    caveat = {EN: 'The seals depend on the agent\'s specialty alone; rank and attribute change nothing, and every specialty takes the same Denny and seal counts.',
              ZH: '認證章只取決於代理人的特性，與 S 級或 A 級、屬性無關；每種特性所需的丁尼與認證章數量都相同。',
              JA: '認証バッジはエージェントの特性だけで決まり、ランクや属性は関係しない。ディニーと認証バッジの数はどの特性も同じ。',
              KO: '휘장은 에이전트의 특성으로만 정해지며 등급과 속성은 관계없다. 필요한 데니와 휘장 수는 모든 특성이 같다.'}[lang]
    title, aliases = names_of(MATERIALS_TITLE, lang, ['Ascension materials', 'Certification Seals', '代理人突破材料', '認證章', '认证章', '認証バッジ', '휘장'])
    what = {EN: 'Agents (each agent\'s entry)', ZH: '代理人（各代理人的條目）', JA: 'エージェント（各エージェントの項目）', KO: '에이전트 (각 에이전트 항목)'}[lang]
    fm = {'title': title, 'description': d, 'appliesTo': applies(lang), 'caveat': caveat, 'lastVerified': HW['read'],
          'aliases': aliases, 'sources': src_hoyowiki('aggregate/8', what, lang)}
    spec_order = list(TERMS['specialty'])
    seal = {EN: '{} seal', ZH: '{} 認證章', JA: '{}の認証バッジ', KO: '{} 휘장'}[lang]
    heads = [seal.format(hw.seal_head(c, lang, lambda x: lv(x, lang))) for c in cols]
    rows = []
    for i, s in enumerate(steps):
        rows.append([str(i + 1), lv(s['level'], lang), f"{s['denny']:,}"] + [f"{s['count']}" if s['level'] in c else '' for c in cols])
    total = {EN: 'Total', ZH: '合計', JA: '合計', KO: '합계'}[lang]
    rows.append([total, '', f"{sum(s['denny'] for s in steps):,}"] + [str(sum(s['count'] for s in steps if s['level'] in c)) for c in cols])
    body = [f"## {({EN: 'Seals by specialty', ZH: '各特性的認證章', JA: '特性ごとの認証バッジ', KO: '특성별 휘장'})[lang]}", '']
    body += hw.materials_by_specialty(P, spec_order, lang, lang, lambda x: term('specialty', x, lang), lambda x: lv(x, lang))
    body += [f"## {({EN: 'Denny and seals per promotion', ZH: '每次突破的丁尼與認證章', JA: '突破ごとのディニーと認証バッジ', KO: '돌파별 데니와 휘장'})[lang]}", '',
             table([{EN: 'Promotion', ZH: '突破', JA: '突破', KO: '돌파'}[lang],
                    {EN: 'Level', ZH: '等級', JA: 'レベル', KO: '레벨'}[lang], {EN: 'Denny', ZH: '丁尼', JA: 'ディニー', KO: '데니'}[lang]] + heads, rows), '']
    write(lang, 'materials', frontmatter(fm) + '\n' + '\n'.join(body))

SKILL_MATERIALS_TITLE = {EN: 'Skill materials', ZH: '技能材料', JA: 'スキル素材', KO: '스킬 재료'}


def skill_materials_page(lang):
    """Skill and core skill level-up materials (records/hoyowiki.json): each attribute's chips, the Denny,
    chips and items of each level, which every agent shares (hoyowiki.skill_material_facts stops when one
    differs), and each agent's core skill items."""
    by_slug = {v['slug']: v for v in HW['agents'].values()}
    facts = hw.skill_material_facts(by_slug, AGENTS)
    n = len(hw.listed_attributes(facts))
    d = {EN: f'Zenless Zone Zero skill materials: chips of {n} attributes, Denny per level and each agent\'s core skill items.',
         ZH: f'《絕區零》技能升級材料：{n} 種屬性的晶片、每級的丁尼與各代理人的核心技材料。',
         JA: f'『ゼンレスゾーンゼロ』のスキル素材：{n}属性のチップ、レベルごとのディニー、各エージェントのコアスキル素材。',
         KO: f'《젠레스 존 제로》 스킬 레벨업 재료: {n}개 속성의 칩, 레벨별 데니, 에이전트별 핵심 스킬 재료.'}[lang]
    check_desc('skill-materials', lang, d)
    caveat = {EN: 'The chips depend on the agent\'s attribute alone (a special attribute form takes its base attribute\'s chips); rank changes nothing, and each of the five skills takes the same Denny and chips.',
              ZH: '晶片只取決於代理人的屬性（特殊屬性用其基礎屬性的晶片），與 S 級或 A 級無關；五項技能每級所需的丁尼與晶片都相同。',
              JA: 'チップはエージェントの属性だけで決まり（特殊な属性は元の属性のチップを使う）、ランクは関係しない。5つのスキルはどれも同じディニーとチップを使う。',
              KO: '칩은 에이전트의 속성으로만 정해지며(특수 속성은 기본 속성의 칩을 쓴다) 등급과는 관계없다. 다섯 스킬은 레벨마다 같은 데니와 칩을 쓴다.'}[lang]
    title, aliases = names_of(SKILL_MATERIALS_TITLE, lang, ['Skill level-up materials', '技能升級素材', '技能升级素材', 'スキルレベルアップ素材', '스킬 레벨업 소재',
                                                             'Core Skill level-up materials', '核心技升級素材', '核心技升级素材', 'コアスキルレベルアップ素材', '핵심 스킬 레벨업 소재',
                                                             'Talent materials', 'Higher Dimensional Data', '高維資料', '高维数据', '高次元データ', '고차원 데이터'])
    what = {EN: 'Agents (each agent\'s entry)', ZH: '代理人（各代理人的條目）', JA: 'エージェント（各エージェントの項目）', KO: '에이전트 (각 에이전트 항목)'}[lang]
    fm = {'title': title, 'description': d, 'appliesTo': applies(lang), 'caveat': caveat, 'lastVerified': HW['read'],
          'aliases': aliases, 'sources': src_hoyowiki('aggregate/8', what, lang)}
    body = hw.skill_materials_body(facts, HW['items'], AGENTS, lang, lang, lambda x: term('attribute', x, lang),
                                   lambda a: link(lang, a['name'][lang], f"agents/{a['slug']}"), lambda x: lv(x, lang))
    write(lang, 'skill-materials', frontmatter(fm) + '\n' + '\n'.join(body))


GLOSSARY_GROUPS = [
    ('search', {EN: 'Signal Search and currencies', ZH: '調頻與貨幣', JA: '変調と通貨', KO: '변조와 재화'}),
    ('game', {EN: 'Agents, gear and the world', ZH: '代理人、裝備與世界', JA: 'エージェント・装備・世界', KO: '에이전트, 장비, 세계'}),
    ('stat', {EN: 'Stats', ZH: '屬性數值', JA: 'ステータス', KO: '스탯'}),
    ('attribute', {EN: 'Attributes', ZH: '屬性', JA: '属性', KO: '속성'}),
    ('attribute_form', {EN: 'Special attribute forms', ZH: '特殊屬性', JA: '特殊な属性', KO: '특수 속성'}),
    ('specialty', {EN: 'Specialties', ZH: '特性', JA: '特性', KO: '특성'}),
]


def src_gacha_detail(gtype, gid, name, edition, lang):
    t = {EN: f'Official Signal Search details, {name[EN]} (read {TODAY})', ZH: f'官方調頻詳情 {name[ZH]}（{TODAY} 讀取）',
         JA: f'公式変調詳細「{name[JA]}」（{TODAY} 取得）', KO: f'공식 변조 상세 「{name[KO]}」 ({TODAY} 확인)'}[lang]
    if edition == 'zh-cn':
        t += {EN: ', Simplified Chinese edition', ZH: '，簡體中文版', JA: '、簡体字中国語版', KO: ', 중국어 간체판'}[lang]
    return {'title': t, 'url': f'https://operation-webstatic.hoyoverse.com/gacha_info/nap/prod_gf_jp/{gid}/{edition}.json'}


def glossary_page(lang):
    n = len(GLOSSARY)
    d = {EN: f'The game\'s {n} basic terms, such as currencies and stats, have a different name in each language edition.',
         ZH: f'遊戲的貨幣、屬性數值等 {n} 個基本用語，在各語言版本中名稱不同。',
         JA: f'通貨やステータスなどゲームの基本用語{n}語は、言語版ごとに名前が異なる。',
         KO: f'재화와 스탯 등 게임의 기본 용어 {n}개는 언어판마다 이름이 다르다.'}[lang]
    check_desc('glossary', lang, d)
    caveat = {EN: 'The Simplified Chinese (mainland) edition uses words of its own: a channel is 频段 where the Traditional edition writes 頻道, as in 邦布频段 for 邦布頻道.',
              ZH: '簡體中文（中國大陸）版有自己的用詞：繁體中文版的「頻道」在簡體版是「频段」，如邦布頻道為「邦布频段」。',
              JA: '簡体字中国語（中国大陸）版には独自の用語があり、繁体字版の「頻道」は「频段」になる（邦布頻道は「邦布频段」）。',
              KO: '중국어 간체(중국 본토)판은 고유한 용어를 쓰며, 번체판의 「頻道」는 「频段」이 된다(邦布頻道는 「邦布频段」).'}[lang]
    title, aliases = names_of({EN: 'Glossary', ZH: '用語對照', JA: '用語集', KO: '용어집'}, lang,
                              ['Terms and currencies', '名詞對照', '名词对照', '용어 대조'])
    # Where the names were read: the notices, the Signal Search details, Enka's strings.
    reads = [r for t in GLOSSARY for r in t['read'].values() if r]
    notices = sorted({int(r.split(':')[1]) for r in reads if r.startswith('notice:')})
    sources = [src_notice(x, lang) for x in notices]
    gacha = sorted({(int(r.split(':')[1]), r.split(':')[2]) for r in reads if r.startswith('gacha:')})
    for gtype, ed in gacha:
        if gtype == 5001:
            sources.append(src_bangboo_channel(lang, ed))
        elif gtype == 1001:
            sources.append(src_gacha(lang))
    sources.append(src_enka(lang))
    fm = {'title': title, 'description': d, 'appliesTo': applies(lang), 'caveat': caveat, 'lastVerified': TODAY,
          'aliases': aliases, 'sources': list({s['url']: s for s in sources}.values())}
    head = [LANG_NAME[lang][EN], LANG_NAME[lang][ZH], LANG_NAME[lang]['zh-cn'], LANG_NAME[lang][JA], LANG_NAME[lang][KO]]
    body = []
    for group, label in GLOSSARY_GROUPS:
        rows = [tuple(t['names'][l] or '—' for l in ('en', 'zh-tw', 'zh-cn', 'ja', 'ko')) for t in GLOSSARY if t['group'] == group]
        if rows:
            body += [f'## {label[lang]}', '', table(head, rows), '']
    write(lang, 'glossary', frontmatter(fm) + '\n' + '\n'.join(body))


# --- Home page -------------------------------------------------------------------------

PRESS_URL = 'https://gamespress.com/HoYoverse-Confirms-Zenless-Zone-Zero-Releases-Globally-on-July-4-th'
HOME_ALIASES = ['Zenless Zone Zero', 'ZZZ', '絕區零', '绝区零', 'ゼンレスゾーンゼロ', 'ゼンゼロ', '젠레스 존 제로', '젠존제']


def home(lang):
    title = {EN: 'Zenless Zone Zero', ZH: '絕區零', JA: 'ゼンレスゾーンゼロ', KO: '젠레스 존 제로'}[lang]
    d = {EN: 'Zenless Zone Zero (ZZZ) is an urban fantasy action RPG by HoYoverse, released worldwide on 2024-07-04.',
         ZH: '《絕區零》（ZZZ）是 HoYoverse 的都市奇幻動作角色扮演遊戲，2024-07-04 全球上線。',
         JA: '『ゼンレスゾーンゼロ』（ZZZ）はHoYoverseの都市ファンタジーアクションRPGで、2024-07-04に全世界でリリース。',
         KO: '《젠레스 존 제로》(ZZZ)는 HoYoverse의 어반 판타지 액션 RPG로, 2024-07-04에 글로벌 출시되었다.'}[lang]
    check_desc('index', lang, d)
    caveat = {EN: 'Version updates start at 06:00 UTC+8 on every server at once, but Signal Search end times are each server\'s own clock.',
              ZH: '版本更新在各伺服器同時於 06:00（UTC+8）開始，但調頻結束時間依各伺服器自己的時鐘計算。',
              JA: 'バージョンアップデートは全サーバー同時に06:00（UTC+8）開始だが、変調の終了時刻は各サーバーの時計で数える。',
              KO: '버전 업데이트는 모든 서버에서 06:00(UTC+8)에 동시에 시작하지만, 변조 종료 시각은 각 서버의 시계로 계산한다.'}[lang]
    s = sum(a['rarity'] == 'S' for a in AGENTS)
    sep = {EN: ', ', ZH: '、', JA: '、', KO: ', '}[lang]
    new = [a for a in AGENTS if a['release']['version'] == LATEST]
    facts = [
        ({EN: 'Publisher', ZH: '發行', JA: '運営', KO: '배급'}[lang], 'HoYoverse'),
        ({EN: 'Worldwide release', ZH: '全球上線', JA: '全世界リリース', KO: '글로벌 출시'}[lang], '2024-07-04 10:00 (UTC+8)' if lang in (EN, KO) else '2024-07-04 10:00（UTC+8）'),
        ({EN: 'Platforms at release', ZH: '上線平台', JA: 'リリース時の機種', KO: '출시 플랫폼'}[lang], 'PlayStation 5, PC, iOS, Android'),
        ({EN: f'Platforms in version {LATEST}', ZH: f'{LATEST} 版平台', JA: f'Ver.{LATEST}の機種', KO: f'{LATEST} 버전 플랫폼'}[lang],
         'PlayStation 5, PC, iOS, Android, Xbox Series X\\|S'),
    ]
    sections = [
        (link(lang, {EN: 'Agent list', ZH: '代理人列表', JA: 'エージェント一覧', KO: '에이전트 목록'}[lang], 'agents'),
         {EN: f'{len(AGENTS)} released agents ({s} S-Rank)', ZH: f'已推出 {len(AGENTS)} 名（S 級 {s} 名）', JA: f'実装済み{len(AGENTS)}人（S級{s}人）', KO: f'출시 {len(AGENTS)}명(S급 {s}명)'}[lang]),
        (link(lang, {EN: 'W-Engine list', ZH: '音擎列表', JA: '音動機一覧', KO: 'W-엔진 목록'}[lang], 'w-engines'),
         {EN: f'{len(WENG)} W-Engines', ZH: f'{len(WENG)} 把', JA: f'{len(WENG)}個', KO: f'{len(WENG)}개'}[lang]),
        (link(lang, {EN: 'Drive Disc list', ZH: '驅動光碟列表', JA: 'ドライバディスク一覧', KO: '디스크 목록'}[lang], 'drive-discs'),
         {EN: f'{len(DISCS)} sets', ZH: f'{len(DISCS)} 套', JA: f'{len(DISCS)}セット', KO: f'{len(DISCS)}세트'}[lang]),
        (link(lang, {EN: 'Bangboo list', ZH: '邦布列表', JA: 'ボンプ一覧', KO: 'Bangboo 목록'}[lang], 'bangboo'),
         {EN: f'{len(BANGBOO)} Bangboo', ZH: f'{len(BANGBOO)} 隻', JA: f'{len(BANGBOO)}体', KO: f'{len(BANGBOO)}종'}[lang]),
        (link(lang, {EN: 'Outfit list', ZH: '時裝列表', JA: 'コスチューム一覧', KO: '코스튬 목록'}[lang], 'outfits'),
         {EN: f'{len(OUTFITS)} outfits', ZH: f'{len(OUTFITS)} 套', JA: f'{len(OUTFITS)}着', KO: f'{len(OUTFITS)}벌'}[lang]),
        (link(lang, {EN: 'Main story', ZH: '主線劇情', JA: 'メインストーリー', KO: '메인 스토리'}[lang], 'story'),
         {EN: f'{len(CHAPTERS)} chapters, intermissions and episodes', ZH: f'{len(CHAPTERS)} 個章節與幕間', JA: f'{len(CHAPTERS)}編', KO: f'{len(CHAPTERS)}편'}[lang]),
        (link(lang, {EN: 'Banner history', ZH: '調頻歷史', JA: '変調履歴', KO: '변조 기록'}[lang], 'banners'),
         {EN: f'{len(limited_channels())} limited channels', ZH: f'{len(limited_channels())} 個限定頻道', JA: f'限定チャンネル{len(limited_channels())}個', KO: f'한정 채널 {len(limited_channels())}개'}[lang]),
        (link(lang, {EN: 'Game modes', ZH: '常駐玩法', JA: '常設コンテンツ', KO: '상시 콘텐츠'}[lang], 'modes'),
         {EN: f'{len(MODES)} permanent modes', ZH: f'{len(MODES)} 個', JA: f'{len(MODES)}種', KO: f'{len(MODES)}종'}[lang]),
        (link(lang, {EN: 'Version list', ZH: '版本列表', JA: 'バージョン一覧', KO: '버전 목록'}[lang], 'versions'),
         {EN: f'{len(VERSIONS)} versions, 1.0 to {LATEST}', ZH: f'{len(VERSIONS)} 個，1.0 至 {LATEST}', JA: f'{len(VERSIONS)}バージョン、1.0〜{LATEST}', KO: f'{len(VERSIONS)}개, 1.0~{LATEST}'}[lang]),
        (link(lang, {EN: 'Attributes and specialties', ZH: '屬性與特性', JA: '属性と特性', KO: '속성과 특성'}[lang], 'systems/attributes'),
         {EN: f'{len(TERMS["attribute"])} attributes, {len(TERMS["specialty"])} specialties', ZH: f'{len(TERMS["attribute"])} 種屬性、{len(TERMS["specialty"])} 種特性',
          JA: f'{len(TERMS["attribute"])}属性・{len(TERMS["specialty"])}特性', KO: f'{len(TERMS["attribute"])}개 속성, {len(TERMS["specialty"])}개 특성'}[lang]),
        (link(lang, {EN: 'Factions', ZH: '陣營', JA: '陣営', KO: '진영'}[lang], 'systems/factions'),
         {EN: f'{len({a["faction"]["en"] for a in AGENTS if a["faction"]})} factions', ZH: f'{len({a["faction"]["en"] for a in AGENTS if a["faction"]})} 個',
          JA: f'{len({a["faction"]["en"] for a in AGENTS if a["faction"]})}陣営', KO: f'{len({a["faction"]["en"] for a in AGENTS if a["faction"]})}개'}[lang]),
        *([(link(lang, {EN: 'Enemy list', ZH: '敵人列表', JA: 'エネミー一覧', KO: '적 목록'}[lang], 'enemies'),
             {EN: f"{len(HW['enemies'])} enemies", ZH: f"{len(HW['enemies'])} 種", JA: f"{len(HW['enemies'])}種", KO: f"{len(HW['enemies'])}종"}[lang])] if HW else []),
        *([(link(lang, MATERIALS_TITLE[lang], 'materials'),
             {EN: f"{len(HW['promotion'])} specialties", ZH: f"{len(HW['promotion'])} 種特性", JA: f"{len(HW['promotion'])}特性", KO: f"{len(HW['promotion'])}개 특성"}[lang])] if HW else []),
        *([(link(lang, SKILL_MATERIALS_TITLE[lang], 'skill-materials'),
             {EN: f"{len(HW_ATTRS)} attributes", ZH: f"{len(HW_ATTRS)} 種屬性", JA: f"{len(HW_ATTRS)}属性", KO: f"{len(HW_ATTRS)}개 속성"}[lang])] if HW else []),
        (link(lang, {EN: 'Glossary', ZH: '用語對照', JA: '用語集', KO: '용어집'}[lang], 'glossary'),
         {EN: f'{len(GLOSSARY)} terms in five languages', ZH: f'{len(GLOSSARY)} 個用語，五種語言', JA: f'{len(GLOSSARY)}語、5言語', KO: f'{len(GLOSSARY)}개, 5개 언어'}[lang]),
    ]
    for page, label in EXTRA_HOME:
        if os.path.exists(os.path.join(DOCS, page + '.md')) or os.path.exists(os.path.join(DOCS, page, 'index.md')):
            sections.append((link(lang, label[lang] if label else page_title(page, lang), page), ''))
    alt = {EN: 'Zenless Zone Zero key visual', ZH: '《絕區零》主視覺', JA: '『ゼンレスゾーンゼロ』キービジュアル', KO: '《젠레스 존 제로》 키 비주얼'}[lang]
    fm = {'title': title, 'description': d, 'appliesTo': applies(lang), 'caveat': caveat, 'lastVerified': TODAY,
          'aliases': [x for x in HOME_ALIASES if x != title],
          'art': [{'title': {EN: 'Official site', ZH: '官方網站', JA: '公式サイト', KO: '공식 사이트'}[lang], 'url': f'{OFFICIAL}/en-us/'}],
          'sources': [{'title': {EN: 'HoYoverse press release, 2024-05-28 (GamesPress)', ZH: 'HoYoverse 新聞稿，2024-05-28（GamesPress）',
                                 JA: 'HoYoverse プレスリリース、2024-05-28（GamesPress）', KO: 'HoYoverse 보도자료, 2024-05-28 (GamesPress)'}[lang], 'url': PRESS_URL},
                      src_notice(124597, lang), src_notice(VERSIONS[-1]['notice'], lang), src_agents(lang), src_enka(lang)]}
    body = [f'![{alt}](/art/key-visual.webp)', '',
            table([L['item'][lang], L['value'][lang]], facts), '',
            f"## {({EN: 'Agents, gear, versions and systems', ZH: '代理人、裝備、版本與系統', JA: 'エージェント・装備・バージョン・システム', KO: '에이전트, 장비, 버전, 시스템'})[lang]}", '',
            table([L['section'][lang], L['count'][lang]], [r for r in sections]), '',
            f"## {({EN: f'Version {LATEST} agents', ZH: f'{LATEST} 版代理人', JA: f'Ver.{LATEST}のエージェント', KO: f'{LATEST} 버전 에이전트'})[lang]}", '',
            table([L['name'][lang], L['rank'][lang], L['attribute'][lang], L['specialty'][lang]],
                  [(link(lang, a['name'][lang], f"agents/{a['slug']}"), a['rarity'], attr(a, lang), term('specialty', a['specialty'], lang)) for a in new]), '']
    write(lang, 'index', frontmatter(fm) + '\n' + '\n'.join(body))


# Hand-written pages the home page links when they exist (English path); a label of None is the
# page's own title in that language.
EXTRA_HOME = [
    ('systems/signal-search', {EN: 'Signal Search', ZH: '調頻', JA: '変調', KO: '변조'}),
    ('systems/servers-and-time', {EN: 'Servers and time', ZH: '伺服器與時間', JA: 'サーバーと時間', KO: '서버와 시간'}),
    ('systems/controls', None),
    ('systems/combat', None),
    ('systems/drive-disc-stats', None),
    ('community', {EN: 'Community guides', ZH: '社群攻略', JA: 'コミュニティ攻略', KO: '커뮤니티 공략'}),
]


def page_title(page, lang):
    path = os.path.join(DOCS, FOLDER[lang], page + '.md')
    with open(path, encoding='utf8') as f:
        m = re.search(r'^title: (.+)$', f.read(), flags=re.M)
    return json.loads(m.group(1)) if m.group(1).startswith('"') else m.group(1)


def main():
    import shutil
    for lang in LANGS:
        for sub in ('agents', 'versions'):
            shutil.rmtree(os.path.join(DOCS, FOLDER[lang], sub), ignore_errors=True)
    for lang in LANGS:
        for a in AGENTS:
            agent_page(a, lang)
        agents_index(lang)
        w_engines(lang)
        drive_discs(lang)
        bangboo_page(lang)
        story_page(lang)
        outfits_page(lang)
        for v in VERSIONS:
            version_page(v, lang)
        versions_index(lang)
        factions_page(lang)
        attributes_page(lang)
        banners_page(lang)
        modes_page(lang)
        glossary_page(lang)
        if HW:
            enemies_page(lang)
            materials_page(lang)
            skill_materials_page(lang)
        home(lang)
    order = [a['slug'] for a in AGENTS]  # release order
    with open(os.path.join(ROOT, 'src', 'agent-order.json'), 'w', encoding='utf8') as f:
        json.dump(order, f, indent=1)
        f.write('\n')
    print(f'pages: {len(AGENTS)} agents, {len(VERSIONS)} versions, W-Engines, Drive Discs, Bangboo, story, outfits, banners, modes, glossary, in {len(LANGS)} languages')


if __name__ == '__main__':
    main()
