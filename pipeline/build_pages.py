# Writes the pages generated from records/ into src/content/docs/: the home page, the agent
# list and one page per agent, the W-Engine and Drive Disc tables, and the version pages, in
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
PINS = load('pins.json')
ENKA = PINS['enka']
WENG_BY_ID = {w['id']: w for w in WENG}
AGENT_BY_ID = {a['id']: a for a in AGENTS}
VERSION_BY = {v['version']: v for v in VERSIONS}
LATEST = VERSIONS[-1]['version']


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


def notice_url(nid):
    return f'{OFFICIAL}/en-us/news/{nid}'


AGENTS_URL = f'{OFFICIAL}/en-us/main/character'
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
    'base_atk': {EN: 'Base ATK (Lv. 1)', ZH: '基礎攻擊力（1 級）', JA: '基礎攻撃力（Lv.1）', KO: '기본 공격력(Lv.1)'},
    'secondary': {EN: 'Advanced stat (Lv. 1)', ZH: '高級屬性（1 級）', JA: '上級ステータス（Lv.1）', KO: '고급 스탯(Lv.1)'},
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


def prop_name(pid, lang):
    n = LOCS[{EN: 'en', ZH: 'zh-tw', JA: 'ja', KO: 'ko'}[lang]][PROPS[str(pid)]['Name']]
    n = n.replace('\xa0', ' ')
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


def src_notice(nid, lang):
    title = nt.load(nid, EDITION[lang]).get('sTitle', '').strip()
    return {'title': title, 'url': notice_url(nid)}


def src_enka(lang):
    v = ENKA['game_version']
    return {'title': {EN: f'EnkaNetwork/API-docs, game data store (game version {v})',
                      ZH: f'EnkaNetwork/API-docs 遊戲資料（遊戲版本 {v}）',
                      JA: f'EnkaNetwork/API-docs ゲームデータ（ゲームバージョン {v}）',
                      KO: f'EnkaNetwork/API-docs 게임 데이터 (게임 버전 {v})'}[lang], 'url': ENKA_URL}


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
    return {EN: 'Lv. 60 values are at promotion 6 with all six core skill enhancements, before W-Engine and Drive Discs.',
            ZH: '60 級數值為突破 6 次、核心技強化 6 次，不含音擎與驅動光碟。',
            JA: 'Lv.60の値は突破6回・コアスキル強化6回で、音動機とドライバディスクを含まない。',
            KO: 'Lv.60 수치는 돌파 6회, 핵심 스킬 강화 6회 기준이며 W-엔진과 디스크는 포함하지 않는다.'}[lang]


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
    sources = [src_agents(lang)]
    notices = []
    if rel['notice']:
        notices.append(rel['notice'])
    vnote = VERSION_BY.get(rel['version'], {}).get('notice')
    if vnote and vnote not in notices and rel['version'] != '1.0':
        notices.append(vnote)
    for b in agent_banners(a):
        if b['notice'] not in notices:
            notices.append(b['notice'])
    sources += [src_notice(x, lang) for x in notices]
    sources.append(src_enka(lang))
    if a['rarity'] == 'S':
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
        (L['attribute'][lang], attr(a, lang) + (f" ({term('attribute', a['attribute'], lang)})" if a['attribute_form'] and lang == EN else
                                               (f"（{term('attribute', a['attribute'], lang)}）" if a['attribute_form'] and lang in (ZH, JA) else
                                                (f" ({term('attribute', a['attribute'], lang)})" if a['attribute_form'] else '')))),
        (L['specialty'][lang], term('specialty', a['specialty'], lang)),
    ]
    if a['faction']:
        rows.append((L['faction'][lang], a['faction'][lang]))
    if a['full_name'].get(lang) and a['full_name'][lang] != n:
        rows.append((L['full_name'][lang], a['full_name'][lang]))
    sw = WENG_BY_ID.get(a['signature_w_engine'])
    if sw:
        rows.append((L['signature'][lang], link(lang, sw['name'][lang], 'w-engines')))
    rows.append((L['added'][lang], vlink(lang, rel['version'])))
    rows += voice_rows(a, lang)
    body += [f"## {L['profile'][lang]}", '', table([L['item'][lang], L['value'][lang]], rows), '']
    srows = []
    for key, pid in STAT_ROWS:
        lv1, lv60 = a['stats']['lv1'].get(key), a['stats']['lv60'].get(key)
        if lv1 is None:
            continue
        srows.append((prop_name(pid, lang), prop_value(pid, lv1), prop_value(pid, lv60)))
    body += [f"## {L['stats'][lang]}", '', stats_intro(lang), '',
             table([L['stat'][lang], 'Lv. 1' if lang == EN else 'Lv.1', 'Lv. 60' if lang == EN else 'Lv.60'], srows), '']
    crow = channel_rows(a, lang)
    if crow:
        body += [f"## {L['channels'][lang]}", '',
                 table([L['channel'][lang], L['version'][lang], L['featured'][lang], L['start'][lang], L['end'][lang]], crow), '']
    body += [f"## {L['names'][lang]}", '', table([L['language'][lang], L['name'][lang]], name_rows(a['name'], lang)), '']
    write(lang, f"agents/{a['slug']}", frontmatter(fm) + '\n' + '\n'.join(body))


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
                     term('specialty', a['specialty'], lang), a['release']['version']))
    title, aliases = names_of({EN: 'Agent list', ZH: '代理人列表', JA: 'エージェント一覧', KO: '에이전트 목록'}, lang)
    fm = {'title': title, 'description': d, 'appliesTo': applies(lang), 'caveat': caveat, 'lastVerified': TODAY,
          'aliases': aliases, 'sources': [src_agents(lang), src_enka(lang)]}
    body = [table([L['name'][lang], L['rank'][lang], L['attribute'][lang], L['specialty'][lang], L['version'][lang]], rows), '']
    write(lang, 'agents/index', frontmatter(fm) + '\n' + '\n'.join(body))


# --- W-Engines and Drive Discs ---------------------------------------------------------

SPEC_ORDER = ['Attack', 'Stun', 'Anomaly', 'Support', 'Defense', 'Rupture', 'Armorer']


def w_engines(lang):
    counts = {r: sum(w['rarity'] == r for w in WENG) for r in 'SAB'}
    d = {EN: f'The {len(WENG)} released W-Engines: {counts["S"]} S-Rank, {counts["A"]} A-Rank and {counts["B"]} B-Rank.',
         ZH: f'已上線的 {len(WENG)} 把音擎：S 級 {counts["S"]} 把、A 級 {counts["A"]} 把、B 級 {counts["B"]} 把。',
         JA: f'実装済みの音動機{len(WENG)}個。S級{counts["S"]}個、A級{counts["A"]}個、B級{counts["B"]}個。',
         KO: f'추가된 W-엔진 {len(WENG)}개. S급 {counts["S"]}개, A급 {counts["A"]}개, B급 {counts["B"]}개.'}[lang]
    check_desc('w-engines', lang, d)
    caveat = {EN: 'Base ATK and the advanced stat are Lv. 1 values; both grow with W-Engine level.',
              ZH: '基礎攻擊力與高級屬性為 1 級數值，兩者都隨音擎等級成長。',
              JA: '基礎攻撃力と上級ステータスはLv.1の値で、どちらも音動機のレベルに応じて上がる。',
              KO: '기본 공격력과 고급 스탯은 Lv.1 수치이며, 둘 다 W-엔진 레벨에 따라 오른다.'}[lang]
    body = []
    for sp in SPEC_ORDER:
        ws = sorted([w for w in WENG if w['specialty'] == sp], key=lambda w: ('SAB'.index(w['rarity']), w['id']))
        if not ws:
            continue
        rows = []
        for w in ws:
            sig = AGENT_BY_ID.get(w['signature_of']) if w.get('signature_of') else None
            sec = w['secondary']
            rows.append((w['name'][lang], w['rarity'], w['base_atk'],
                         f"{prop_name(sec['property'], lang)} {prop_value(sec['property'], sec['value'])}",
                         link(lang, sig['name'][lang], f"agents/{sig['slug']}") if sig else '—',
                         w['release']['version']))
        body += [f"## {term('specialty', sp, lang)}", '',
                 table([L['name'][lang], L['rank'][lang], L['base_atk'][lang], L['secondary'][lang], L['signature_of'][lang], L['version'][lang]], rows), '']
    title, aliases = names_of({EN: 'W-Engine list', ZH: '音擎列表', JA: '音動機一覧', KO: 'W-엔진 목록'}, lang)
    fm = {'title': title, 'description': d, 'appliesTo': applies(lang), 'caveat': caveat, 'lastVerified': TODAY,
          'aliases': aliases, 'sources': [src_enka(lang), src_gacha(lang)]}
    write(lang, 'w-engines', frontmatter(fm) + '\n' + '\n'.join(body))


def drive_discs(lang):
    d = {EN: f'There are {len(DISCS)} Drive Disc sets; each raises one stat when 2 of its pieces are equipped.',
         ZH: f'驅動光碟共 {len(DISCS)} 套，每套裝備 2 件時提升一項屬性。',
         JA: f'ドライバディスクは{len(DISCS)}セットあり、どのセットも2つ装備すると1つのステータスが上がる。',
         KO: f'디스크는 {len(DISCS)}세트이며, 각 세트는 2개를 장착하면 스탯 하나가 오른다.'}[lang]
    check_desc('drive-discs', lang, d)
    caveat = {EN: 'Each set also has a 4-piece effect, which works only with 4 pieces of the set equipped.',
              ZH: '每套另有 4 件套效果，需同時裝備 4 件才生效。',
              JA: '各セットには4セット効果もあり、4つ装備したときに発動する。',
              KO: '각 세트에는 4세트 효과도 있으며, 4개를 장착해야 발동한다.'}[lang]
    rows = []
    for x in sorted(DISCS, key=lambda x: x['id']):
        bonus = ', '.join(f"{prop_name(p['property'], lang)} +{prop_value(p['property'], p['value'])}" for p in x['set_bonus_2']) or L['no_stat'][lang]
        rows.append((x['name'][lang], bonus))
    title, aliases = names_of({EN: 'Drive Disc list', ZH: '驅動光碟列表', JA: 'ドライバディスク一覧', KO: '디스크 목록'}, lang)
    fm = {'title': title, 'description': d, 'appliesTo': applies(lang), 'caveat': caveat, 'lastVerified': TODAY,
          'aliases': aliases, 'sources': [src_enka(lang)]}
    body = [table([L['name'][lang], L['bonus2'][lang]], rows), '']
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
         {EN: f'{len(AGENTS)} agents ({s} S-Rank)', ZH: f'{len(AGENTS)} 名（S 級 {s} 名）', JA: f'{len(AGENTS)}人（S級{s}人）', KO: f'{len(AGENTS)}명(S급 {s}명)'}[lang]),
        (link(lang, {EN: 'W-Engine list', ZH: '音擎列表', JA: '音動機一覧', KO: 'W-엔진 목록'}[lang], 'w-engines'),
         {EN: f'{len(WENG)} W-Engines', ZH: f'{len(WENG)} 把', JA: f'{len(WENG)}個', KO: f'{len(WENG)}개'}[lang]),
        (link(lang, {EN: 'Drive Disc list', ZH: '驅動光碟列表', JA: 'ドライバディスク一覧', KO: '디스크 목록'}[lang], 'drive-discs'),
         {EN: f'{len(DISCS)} sets', ZH: f'{len(DISCS)} 套', JA: f'{len(DISCS)}セット', KO: f'{len(DISCS)}세트'}[lang]),
        (link(lang, {EN: 'Version list', ZH: '版本列表', JA: 'バージョン一覧', KO: '버전 목록'}[lang], 'versions'),
         {EN: f'{len(VERSIONS)} versions, 1.0 to {LATEST}', ZH: f'{len(VERSIONS)} 個，1.0 至 {LATEST}', JA: f'{len(VERSIONS)}バージョン、1.0〜{LATEST}', KO: f'{len(VERSIONS)}개, 1.0~{LATEST}'}[lang]),
        (link(lang, {EN: 'Attributes and specialties', ZH: '屬性與特性', JA: '属性と特性', KO: '속성과 특성'}[lang], 'systems/attributes'),
         {EN: f'{len(TERMS["attribute"])} attributes, {len(TERMS["specialty"])} specialties', ZH: f'{len(TERMS["attribute"])} 種屬性、{len(TERMS["specialty"])} 種特性',
          JA: f'{len(TERMS["attribute"])}属性・{len(TERMS["specialty"])}特性', KO: f'{len(TERMS["attribute"])}개 속성, {len(TERMS["specialty"])}개 특성'}[lang]),
        (link(lang, {EN: 'Factions', ZH: '陣營', JA: '陣営', KO: '진영'}[lang], 'systems/factions'),
         {EN: f'{len({a["faction"]["en"] for a in AGENTS if a["faction"]})} factions', ZH: f'{len({a["faction"]["en"] for a in AGENTS if a["faction"]})} 個',
          JA: f'{len({a["faction"]["en"] for a in AGENTS if a["faction"]})}陣営', KO: f'{len({a["faction"]["en"] for a in AGENTS if a["faction"]})}개'}[lang]),
    ]
    for page, label in EXTRA_HOME:
        if os.path.exists(os.path.join(DOCS, page + '.md')) or os.path.exists(os.path.join(DOCS, page, 'index.md')):
            sections.append((link(lang, label[lang], page), ''))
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


# Hand-written pages the home page links when they exist (English path).
EXTRA_HOME = [
    ('systems/signal-search', {EN: 'Signal Search', ZH: '調頻', JA: '変調', KO: '변조'}),
    ('systems/servers-and-time', {EN: 'Servers and time', ZH: '伺服器與時間', JA: 'サーバーと時間', KO: '서버와 시간'}),
    ('community', {EN: 'Community guides', ZH: '社群攻略', JA: 'コミュニティ攻略', KO: '커뮤니티 공략'}),
]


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
        for v in VERSIONS:
            version_page(v, lang)
        versions_index(lang)
        factions_page(lang)
        attributes_page(lang)
        home(lang)
    order = [a['slug'] for a in AGENTS]  # release order
    with open(os.path.join(ROOT, 'src', 'agent-order.json'), 'w', encoding='utf8') as f:
        json.dump(order, f, indent=1)
        f.write('\n')
    print(f'pages: {len(AGENTS)} agents, {len(VERSIONS)} versions, W-Engines, Drive Discs, in {len(LANGS)} languages')


if __name__ == '__main__':
    main()
