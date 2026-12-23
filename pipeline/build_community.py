"""Write the community section (社群攻略, /community/) from records/community/: one guide page per
agent a guide is about, the tier list page, and the index, in en, zh-tw, ja and ko.

  python3 -I pipeline/build_community.py
  python3 -I pipeline/build_community.py --check <claims.json> [<sources.json>]   # validate one claims file (with sources not yet recorded), write nothing

Run it after pipeline/build_pages.py and before scripts/to-zh-cn.py, which writes the zh-cn pages
from the zh-tw ones as for every other page. The claims carry no zh-cn text.

records/community/sources.json holds one record per guide (a Bilibili video): creator, platform,
title and address as published, publication and reading dates, the video's length in seconds
(`seconds`: a claim's `at` must fall inside it, or the build stops), the game version and server
the creator played, and the subject: the agent the guide is about, or `tier-list`. A tier list also
carries its scale (the creator's tiers, best first) and its conditions in each language.
records/community/claims.json holds one record per rating or piece of advice, with the second of the
video it rests on (`at`) or the id of the creator's comment (`reply`, the pinned comment included);
a page links each source once per section, the anchors stay in the records. Kinds and fields:
`_about` of claims.json.

Every name inside a claim is the Simplified Chinese name of a thing the site's records hold and
resolves here, or the build stops: agents against records/agents.json, W-Engines against
records/w-engines.json, Drive Disc sets against records/drive-discs.json. In Korean, a particle right
after a placeholder (은/는, 이/가, 을/를, 과/와, 으로/로) is set to fit the name it becomes.

The site never merges or ranks: every claim is shown under its creator's name, tiers keep the
creator's scale, and rows follow the order of the agent list (agents/index.md). Each subject shows
only the guides of the newest game version that covers it; older claims stay in the records
(../COMMUNITY.md).
"""

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, 'src', 'content', 'docs')
REC = os.path.join(ROOT, 'records')
LANGS = ('en', 'zh-tw', 'ja', 'ko')
TEXT_LANGS = set(LANGS)
PREFIX = {'en': '', 'zh-tw': 'zh-tw/', 'ja': 'ja/', 'ko': 'ko/'}
CJK = ('zh-tw', 'ja')  # written without spaces around joiners and brackets
GUIDE_KINDS = ('pull', 'gain', 'rotation', 'reason', 'tip')
KINDS = GUIDE_KINDS + ('team', 'build', 'tier')
TOPICS = ('gear', 'teams', 'play')  # and 'team:<key>'; pull claims have none
VIDEO = ('Bilibili', 'YouTube')
TOPIC_PAGES = ('tier-list',)  # subjects of a source that are not an agent

# The columns of a tier chart (the creator's grouping of agents, not the game's specialties).
ROLES = {
    'damage': {'en': 'Damage', 'zh-tw': '輸出類', 'ja': 'アタッカー', 'ko': '딜러'},
    'stun': {'en': 'Stun', 'zh-tw': '擊破', 'ja': '撃破', 'ko': '격파'},
    'support': {'en': 'Support', 'zh-tw': '輔助', 'ja': 'サポート', 'ko': '서포터'},
    'defense': {'en': 'Defense', 'zh-tw': '防護', 'ja': '防護', 'ko': '방어'},
}
# The game's term for an agent's Mindscape Cinema (official notices in each edition).
MINDSCAPE = {'en': 'Mindscape Cinema {n}', 'zh-tw': '意象影畫 {n}', 'ja': '心象映画{n}', 'ko': '형상 시네마 {n}'}

T = {
    'en': dict(
        section='Community guides', agents='Agents', topics='Topics', sources='Sources',
        creator='Creator', video='Guide', published='Published', server='Server', version='Version', subject='Subject',
        cn='CN server', sep=', ', or_=' or ', paren='{a} ({b})',
        idx_desc='Zenless Zone Zero player guides: a tier list and advice on {n} agent{s} from {v} guide{vs} on {platforms}.',
        idx_caveat='Every rating and recommendation is a named creator\'s, for the game version and server the creator played, not game data.',
        applies='{versions}, {server}; {n} guide{s} by {creators} ({platforms}, published {dates}; read {read})',
        src_title='{title} ({platform}, {creator}, {date})',
        title='{name} guide', desc='{platforms} creators\' advice on {name}: {topics}.',
        caveat='Every figure is the creator\'s own estimate under the conditions in its row, for the game version and server the creator played.',
        pull='Pulls and Mindscape Cinema', gear='W-Engines and Drive Discs', teams='Teams and rotations', play='Skills and play',
        advice='Advice ({who})', item='Item', gain='Gain ({who})', cond='Conditions',
        members='Members', rotation='Rotation', reason='Reason', tip='Tip', note='Note',
        wengine='W-Engines ({who})', disc4='4-piece set', disc2='2-piece set',
        tier_title='Tier list', tier_desc='Zenless Zone Zero tier list{s} for version {v}: {creators} rated {n} agents.',
        tier_caveat='A tier means something only within its own list: {scales}. Each creator states other conditions.',
        tier_scale='{who} uses {k} tiers ({a} to {b})',
        tiers='Tiers by agent', agent='Agent', column='Column ({who})', tier='Tier ({who})',
        conditions='Conditions of each list', scale='Tiers (best first)',
        tier_topic='Tier list', tier_about='{who}\'s tier list of version {v}, {n} agents'),
    'zh-tw': dict(
        section='社群攻略', agents='代理人', topics='主題', sources='來源',
        creator='創作者', video='攻略', published='發布日期', server='伺服器', version='遊戲版本', subject='對象',
        cn='國服', sep='、', or_='或', paren='{a}（{b}）',
        idx_desc='《絕區零》玩家攻略：{platforms} 上 {v} 份攻略的強度榜與對 {n} 名代理人的建議。',
        idx_caveat='每項評價與建議都是具名創作者對其所玩版本與伺服器的看法，不是遊戲資料。',
        applies='{versions}，{server}；{creators}的 {n} 份攻略（{platforms}，{dates} 發布，{read} 讀取）',
        src_title='{title}（{platform}，{creator}，{date}）',
        title='{name}攻略', desc='{platforms} 攻略創作者對{name}的建議：{topics}。',
        caveat='每項數字都是創作者在該列條件下、於其所玩版本與伺服器的估算。',
        pull='抽取與意象影畫', gear='音擎與驅動光碟', teams='配隊與出招順序', play='技能與操作',
        advice='建議（{who}）', item='項目', gain='提升（{who}）', cond='條件',
        members='成員', rotation='出招順序', reason='理由', tip='技巧', note='備註',
        wengine='音擎（{who}）', disc4='4 件套', disc2='2 件套',
        tier_title='強度榜', tier_desc='《絕區零》{v} 版強度榜：{creators}為 {n} 名代理人排的梯度。',
        tier_caveat='梯度只在各自的榜內有意義：{scales}。各榜的評估條件也不同。',
        tier_scale='{who}分 {k} 級（{a} 到 {b}）',
        tiers='各代理人的梯度', agent='代理人', column='分欄（{who}）', tier='梯度（{who}）',
        conditions='各榜的評估條件', scale='梯度（高到低）',
        tier_topic='強度榜', tier_about='{who}的 {v} 版強度榜，{n} 名代理人'),
    'ja': dict(
        section='コミュニティ攻略', agents='エージェント', topics='トピック', sources='出典',
        creator='投稿者', video='攻略（中国語）', published='投稿日', server='サーバー', version='ゲームバージョン', subject='対象',
        cn='中国サーバー', sep='、', or_='または', paren='{a}（{b}）',
        idx_desc='『ゼンレスゾーンゼロ』の攻略：{platforms}の攻略 {v} 件のティア表とエージェント {n} 人への助言。',
        idx_caveat='どの評価と推奨も、名前のある投稿者がプレイしたバージョンとサーバーでの見解であり、ゲームデータではない。',
        applies='{versions}、{server}；{creators}の攻略 {n} 件（{platforms}、{dates} 投稿、{read} 確認）',
        src_title='{title}（{platform}、{creator}、{date}）',
        title='{name}攻略', desc='{platforms}の攻略投稿者による{name}への助言：{topics}。',
        caveat='どの数値も、投稿者がその行の条件で、プレイしたバージョンとサーバーについて見積もった値である。',
        pull='入手と心象映画', gear='音動機とドライバディスク', teams='編成とスキル回し', play='スキルと操作',
        advice='推奨（{who}）', item='項目', gain='効果（{who}）', cond='条件',
        members='メンバー', rotation='スキル回し', reason='理由', tip='コツ', note='注記',
        wengine='音動機（{who}）', disc4='4セット', disc2='2セット',
        tier_title='ティア表', tier_desc='『ゼンレスゾーンゼロ』Ver.{v}のティア表：{creators}がエージェント {n} 人に付けた段階。',
        tier_caveat='段階はそれぞれの表の中でのみ意味を持つ：{scales}。表ごとに評価の条件も異なる。',
        tier_scale='{who}は {k} 段階（{a}〜{b}）',
        tiers='エージェントごとの段階', agent='エージェント', column='区分（{who}）', tier='段階（{who}）',
        conditions='各表の評価条件', scale='段階（高い順）',
        tier_topic='ティア表', tier_about='{who}のVer.{v}のティア表、エージェント {n} 人'),
    'ko': dict(
        section='커뮤니티 공략', agents='에이전트', topics='주제', sources='출처',
        creator='제작자', video='공략(중국어)', published='게시일', server='서버', version='게임 버전', subject='대상',
        cn='중국 서버', sep=', ', or_=' 또는 ', paren='{a}({b})',
        idx_desc='젠레스 존 제로 플레이어 공략: {platforms} 공략 {v}건의 티어표와 에이전트 {n}명에 대한 조언.',
        idx_caveat='모든 평가와 추천은 이름이 밝혀진 제작자가 자신이 플레이한 버전과 서버에서 내린 판단이며 게임 데이터가 아니다.',
        applies='{versions}, {server}; {creators}의 공략 {n}건({platforms}, {dates} 게시, {read} 확인)',
        src_title='{title} ({platform}, {creator}, {date})',
        title='{name} 공략', desc='{platforms} 공략 제작자의 {name} 조언: {topics}.',
        caveat='모든 수치는 제작자가 해당 행의 조건에서, 자신이 플레이한 버전과 서버를 기준으로 추정한 값이다.',
        pull='획득과 형상 시네마', gear='W-엔진과 디스크', teams='파티와 스킬 순서', play='스킬과 조작',
        advice='추천({who})', item='항목', gain='효과({who})', cond='조건',
        members='멤버', rotation='스킬 순서', reason='이유', tip='팁', note='비고',
        wengine='W-엔진({who})', disc4='4세트', disc2='2세트',
        tier_title='티어표', tier_desc='젠레스 존 제로 {v} 버전 티어표: {creators}의 에이전트 {n}명 등급.',
        tier_caveat='등급은 각 표 안에서만 의미가 있다: {scales}. 표마다 평가 조건도 다르다.',
        tier_scale='{who}의 {k}단계({a}~{b})',
        tiers='에이전트별 등급', agent='에이전트', column='구분({who})', tier='등급({who})',
        conditions='각 표의 평가 조건', scale='등급(높은 순)',
        tier_topic='티어표', tier_about='{who}의 {v} 버전 티어표, 에이전트 {n}명'),
}
# Words of a guide page's description, for the sections the page has.
DESC_TOPIC = {
    'pull': {'en': 'pulls and Mindscape Cinema', 'zh-tw': '抽取與意象影畫', 'ja': '入手と心象映画', 'ko': '획득과 형상 시네마'},
    'gear': {'en': 'W-Engines and Drive Discs', 'zh-tw': '音擎與驅動光碟', 'ja': '音動機とドライバディスク', 'ko': 'W-엔진과 디스크'},
    'teams': {'en': 'teams', 'zh-tw': '配隊與出招順序', 'ja': '編成とスキル回し', 'ko': '파티와 스킬 순서'},
    'play': {'en': 'play', 'zh-tw': '技能與操作', 'ja': 'スキルと操作', 'ko': '스킬과 조작'},
}
DESC_TOPIC_SHORT = {
    'pull': {'en': 'pulls', 'zh-tw': '抽取', 'ja': '入手', 'ko': '획득'},
    'gear': {'en': 'W-Engines and Drive Discs', 'zh-tw': '音擎與驅動光碟', 'ja': '音動機とドライバディスク', 'ko': 'W-엔진과 디스크'},
    'teams': {'en': 'teams', 'zh-tw': '配隊', 'ja': '編成', 'ko': '파티'},
    'play': {'en': 'play', 'zh-tw': '操作', 'ja': '操作', 'ko': '조작'},
}
DESC_MAX = {'en': 110, 'zh-tw': 70, 'ja': 70, 'ko': 70}
VERSION_WORD = {'en': 'Version {v}', 'zh-tw': '{v} 版', 'ja': 'Ver.{v}', 'ko': '{v} 버전'}
DATES = {'en': ('{a}', '{a} to {b}'), 'zh-tw': ('{a}', '{a} 至 {b}'), 'ja': ('{a}', '{a}〜{b}'), 'ko': ('{a}', '{a}~{b}')}
# Title and aliases name the same set of strings in every language: every language's title, the
# Simplified Chinese title, and these.
INDEX_ALIASES = ['社群攻略', 'ZZZ guides', '絕區零攻略', '绝区零攻略']
TIER_ALIASES = ['强度榜', '节奏榜', '角色強度榜', 'ZZZ tier list', '絕區零強度榜', '绝区零强度榜']
TITLE_CN = {'section': '社群攻略', 'tier_title': '强度榜'}
CREATORS = {  # creators' names as their channels write them; zh-tw converts the characters only
    '梦轩dada': {'zh-tw': '夢軒dada'},
    '老袜不是老袜': {'zh-tw': '老襪不是老襪'},
}

# Korean particles that depend on whether the word before ends in a consonant: (after one, after a vowel).
KO_JOSA = {p: pair for pair in (('은', '는'), ('이', '가'), ('을', '를'), ('과', '와')) for p in pair}


def creator(name, lang):
    return CREATORS.get(name, {}).get(lang, name)


def die(msg):
    raise SystemExit(f'records/community: {msg}')


def load(rel):
    return json.load(open(os.path.join(REC, rel), encoding='utf-8'))


def norm(s):
    return re.sub(r'[\s·・.「」『』]', '', s)


def agent_order():
    """The order of the agent list (agents/index.md)."""
    order = []
    for line in open(os.path.join(DOCS, 'agents', 'index.md'), encoding='utf-8'):
        m = re.match(r'\| \[[^\]]+\]\(/agents/([a-z0-9-]+)/\)', line)
        if m and m.group(1) not in order:
            order.append(m.group(1))
    return order


class Names:
    """The site's names of agents, W-Engines and Drive Disc sets, by any of their names."""

    def __init__(self):
        self.agents = {a['slug']: a for a in load('agents.json')}
        self.agent_by = {}
        for a in self.agents.values():
            for key in (a['slug'], *a['name'].values(), *(a.get('full_name') or {}).values()):
                self.agent_by[norm(key)] = a['slug']
        self.wengines = self._table(load('w-engines.json'))
        self.discs = self._table(load('drive-discs.json'))

    @staticmethod
    def _table(rows):
        by = {}
        for r in rows:
            for key in r['name'].values():
                by[norm(key)] = r['name']
        return by

    def agent(self, name):
        slug = self.agent_by.get(norm(name))
        if not slug:
            die(f'unknown agent {name!r}')
        return slug

    def agent_name(self, name, lang):
        return self.agents[self.agent(name)]['name'][lang]

    def wengine(self, name):
        n = self.wengines.get(norm(name))
        if not n:
            die(f'unknown W-Engine {name!r}')
        return n

    def disc(self, name):
        n = self.discs.get(norm(re.sub(r'套$', '', name)))
        if not n:
            die(f'unknown Drive Disc set {name!r}')
        return n


def check_langs(c, key):
    if key in c and set(c[key]) != TEXT_LANGS:
        die(f"{key} needs exactly {sorted(TEXT_LANGS)} (zh-cn comes from scripts/to-zh-cn.py): {json.dumps(c, ensure_ascii=False)[:120]}")


def validate(claims, sources, names, fill):
    for c in claims:
        s = sources.get(c.get('source'))
        if not s:
            die(f"unknown source {c.get('source')!r}")
        if sum(k in c for k in ('at', 'reply')) != 1:
            die(f'a claim needs one of at, reply: {json.dumps(c, ensure_ascii=False)[:120]}')
        if 'at' in c and not isinstance(c['at'], int):
            die(f"at is a whole number of seconds: {c['at']!r}")
        if 'at' in c:  # a time in the video needs the video's length, and falls inside it
            if not isinstance(s.get('seconds'), int) or s['seconds'] <= 0:
                die(f"source {s['id']} has claims with at but no seconds (the video's duration)")
            if not 0 <= c['at'] < s['seconds']:
                die(f"at {c['at']} is outside {s['id']}, which lasts {s['seconds']} s: {json.dumps(c, ensure_ascii=False)[:120]}")
        kind = c.get('kind')
        if kind not in KINDS:
            die(f'unknown kind {kind!r}')
        if (kind == 'tier') != (s['subject'] == 'tier-list'):
            die(f"tier claims belong to a tier-list source and only there: {json.dumps(c, ensure_ascii=False)[:120]}")
        for key in ('text', 'value', 'cond', 'note', 'label'):
            if c.get(key) is not None and not (kind == 'tier' and key == 'value'):
                check_langs(c, key)
        keys = {t['key'] for t in claims if t['kind'] == 'team' and t['source'] == c['source']}
        if kind == 'tier':
            names.agent(c['agent'])
            if c.get('role') not in ROLES:
                die(f"tier of {c['agent']}: role is one of {sorted(ROLES)}")
            if c.get('value') not in s.get('scale', []):
                die(f"tier of {c['agent']}: {c.get('value')!r} is not on the scale of {s['id']}")
        elif kind == 'team':
            if not c.get('key'):
                die('a team needs a key (the creator\'s name for it)')
            c['slugs'] = [[names.agent(n) for n in slot] for slot in c['members']]
        elif kind == 'build':
            for w in c.get('wengines', []):
                names.wengine(w)
            for g in c.get('disc4', []) + c.get('disc2', []):
                names.disc(g)
        elif kind == 'gain':
            item = c.get('item', {})
            if 'weng' in item:
                names.wengine(item['weng'])
            elif not isinstance(item.get('mindscape'), int):
                die(f'a gain needs an item (mindscape n or weng X): {c}')
            if 'value' not in c:
                die(f'a gain needs a value: {c}')
        elif kind == 'rotation':
            if c.get('team') not in keys:
                die(f"rotation: {c.get('team')!r} names no team of {c['source']}")
            if 'text' not in c:
                die('a rotation needs text')
        if kind in ('reason', 'tip'):
            topic = c.get('topic', '')
            if topic not in TOPICS and not (topic.startswith('team:') and topic[5:] in keys):
                die(f'unknown topic {topic!r} (one of {TOPICS} or team:<key of a team of the source>)')
        if kind in ('pull', 'reason', 'tip') and 'text' not in c:
            die(f'{kind} needs text')
        for lang in LANGS:  # every placeholder resolves in every language
            for key in ('text', 'value', 'cond', 'note', 'label'):
                if c.get(key) and kind != 'tier':
                    fill(c[key][lang], lang)


def yaml_str(s):
    return json.dumps(s, ensure_ascii=False)


def table(head, rows):
    out = ['| ' + ' | '.join(head) + ' |', '| ' + ' | '.join('---' for _ in head) + ' |']
    out += ['| ' + ' | '.join(str(x).replace('|', '／').replace('\n', ' ') for x in r) + ' |' for r in rows]
    return '\n'.join(out) + '\n'


# The default keys that open every guide page, so that one page is enough to go from an order of
# skills to the keys. The facts are those of systems/controls.md, where every key and its sources
# are; a change there is made here too.
KEY_SOURCES = [  # their titles in each language are read from the controls page's source list
    'https://primagames.com/tips/zenless-zone-zero-complete-controls-for-pc-controller', 'https://gamewith.net/zenless-zone-zero/45972',
    'https://gamewith.net/zenless-zone-zero/46150', 'https://gamewith.net/zenless-zone-zero/46189',
    'https://www.gameskinny.com/tips/zenless-zone-zero-combat-basics-and-controls/', 'https://zenless.hoyoverse.com/en-us/news/166000',
    'https://www.bilibili.com/video/BV1q3Ys6mEYi/']
KEYS = {
    'en': dict(title='Default keys', head=['Device', 'Basic Attack', 'Special Attack, EX Special Attack', 'Ultimate', 'Dodge', 'Next, previous agent', 'Chain Attack: left, right'],
               tap='Left click', dodge='Left Shift or right click', swap='Space, C', chain='Q or left click, E or right click', sep=', ',
               notes=[
                   'To switch to an agent, press Space (next) or C (previous) until that agent is on the field.',
                   'E gives the EX Special Attack when the agent has enough Energy (Adrenaline for Rupture agents), and Q works at 3,000 Decibels.',
                   'When the enemy flashes gold, Space brings in the next agent with a Perfect Assist; after it or a Perfect Dodge, left click counters. A Defensive Assist cannot answer a red flash: dodge ([Controls](/systems/controls/)).',
                   'Middle click cancels the choice of a Chain Attack.',
                   'A2 and A3 are the second and third hit of the Basic Attack combo, and EEE is E three times.']),
    'zh-tw': dict(title='預設按鍵', head=['裝置', '普通攻擊', '特殊技、強化特殊技', '終結技', '閃避', '下一位、上一位代理人', '連攜技：左、右'],
                  tap='滑鼠左鍵', dodge='左 Shift 或滑鼠右鍵', swap='空白鍵、C', chain='Q 或滑鼠左鍵、E 或滑鼠右鍵', sep='、',
                  notes=[
                      '切換到某位代理人，是按空白鍵（下一位）或 C（上一位），直到該代理人上場。',
                      '能量（命破代理人是閃能）足夠時按 E 是強化特殊技；喧響值達到 3,000 時可以按 Q。',
                      '敵人出現金色閃光時，按空白鍵讓下一位代理人以極限支援入場；極限支援或極限閃避成功後，按滑鼠左鍵反擊。紅色閃光無法用招架支援應對，要閃避（[操作方法](/zh-tw/systems/controls/)）。',
                      '滑鼠中鍵取消連攜技的選擇。',
                      'A2、A3 是普通攻擊的第二、第三段；EEE 是按三次 E。']),
    'ja': dict(title='初期設定のキー', head=['機器', '通常攻撃', '特殊スキル、強化特殊スキル', '終結スキル', '回避', '次、前のエージェント', '連携スキル：左、右'],
               tap='左クリック', dodge='左Shiftまたは右クリック', swap='スペース、C', chain='Qまたは左クリック、Eまたは右クリック', sep='、',
               notes=[
                   'あるエージェントに交代するには、そのエージェントが場に出るまでスペース（次）かC（前）を押す。',
                   'エネルギー（命破のエージェントはアドレナリン）が足りていればEは強化特殊スキルになり、Qはデシベル値3,000で使える。',
                   '敵に金色の閃光が出たら、スペースで次のエージェントが極限支援で登場する。極限支援か極限回避に成功した後は左クリックで反撃する。赤色の閃光はパリィ支援で対応できないので回避する（[操作方法](/ja/systems/controls/)）。',
                   'マウス中ボタンで連携スキルの選択を取り消す。',
                   'A2、A3は通常攻撃の2段目、3段目、EEEはEを3回押すこと。']),
    'ko': dict(title='기본 조작키', head=['기기', '일반 공격', '특수 스킬, 강화 특수 스킬', '궁극기', '회피', '다음, 이전 에이전트', '콤보 스킬: 왼쪽, 오른쪽'],
               tap='좌클릭', dodge='왼쪽 Shift 또는 우클릭', swap='스페이스 바, C', chain='Q 또는 좌클릭, E 또는 우클릭', sep=', ',
               notes=[
                   '어떤 에이전트로 교체하려면 그 에이전트가 필드에 나올 때까지 스페이스 바(다음)나 C(이전)를 누른다.',
                   '에너지(명파 에이전트는 기운)가 충분하면 E는 강화 특수 스킬이 되고, Q는 데시벨 3,000에서 쓸 수 있다.',
                   '적에게 금빛 알림이 뜨면 스페이스 바로 다음 에이전트가 극한 지원으로 등장한다. 극한 지원이나 극한 회피에 성공한 뒤에는 좌클릭으로 반격한다. 붉은빛 알림은 패링 지원으로 대응할 수 없으므로 회피한다([조작법](/ko/systems/controls/)).',
                   '마우스 가운데 버튼은 콤보 스킬의 선택을 취소한다.',
                   'A2, A3는 일반 공격의 2단계, 3단계이고, EEE는 E를 세 번 누르는 것이다.']),
}


def key_section(lang):
    """The default keys of the actions a guide names: one row per device."""
    k = KEYS[lang]
    rows = [['PC', k['tap'], 'E', 'Q', k['dodge'], k['swap'], k['chain']],
            ['PlayStation', '□', '△', 'R2', '✕', k['sep'].join(('R1', 'L1')), k['sep'].join(('L1', 'R1'))],
            ['Xbox', 'X', 'Y', 'RT', 'A', k['sep'].join(('RB', 'LB')), k['sep'].join(('LB', 'RB'))]]
    return [f"## {k['title']}", '', table(k['head'], rows), *[f'- {x}' for x in k['notes']], '']


def key_sources(lang):
    """[(title, url)] of KEY_SOURCES as the controls page of that language lists them."""
    text = open(os.path.join(DOCS, PREFIX[lang] + 'systems/controls.md'), encoding='utf-8').read()
    found = {u: json.loads(t) for t, u in re.findall(r'^  - title: (".+")\n    url: (\S+)$', text, re.M)}
    return [(found[u], u) for u in KEY_SOURCES]


def main():
    sources = {s['id']: s for s in load('community/sources.json')['sources']}
    path = os.path.join(REC, 'community', 'claims.json')
    claims = json.load(open(path, encoding='utf-8'))['claims'] if os.path.exists(path) else []
    check = sys.argv[1:2] == ['--check']
    if check:
        if len(sys.argv) not in (3, 4):
            raise SystemExit('usage: build_community.py --check <claims.json> [<sources.json>]')
        data = json.load(open(sys.argv[2], encoding='utf-8'))
        claims = data['claims'] if isinstance(data, dict) else data
        if len(sys.argv) == 4:  # sources not yet in records/community/sources.json (a batch in staging)
            extra = json.load(open(sys.argv[3], encoding='utf-8'))
            sources.update({s['id']: s for s in (extra['sources'] if isinstance(extra, dict) else extra)})
    names = Names()
    order = agent_order()

    def fill(text, lang):
        """{agent:X}, {weng:X}, {disc:X} and {ms:n} in a claim's sentence -> that name in the page's language."""
        def one(m):
            kind, arg = m.group(1), m.group(2)
            if kind == 'agent':
                return names.agent_name(arg, lang)
            if kind == 'weng':
                return names.wengine(arg)[lang]
            if kind == 'disc':
                return names.disc(arg)[lang]
            if not arg.isdigit():
                die(f'{{ms:…}} needs a number: {arg!r}')
            return MINDSCAPE[lang].format(n=arg)
        pat = r'\{(agent|weng|disc|ms):([^}]+)\}'
        if lang == 'zh-tw':  # "意象影畫 1" ends in a digit: a space before the Han word or name that follows
            text = re.sub(r'(\{ms:\d+\})(?=[\u4e00-\u9fff「]|\{(?:agent|weng|disc):)', r'\1 ', text)
        if lang == 'ko':  # a particle right after a name follows the Korean name's last syllable
            def josa(m):
                name = one(m)
                p = m.group(3)
                last = name.rstrip(')）]」』\'" ')[-1:]
                if '0' <= last <= '9':  # a number read in Korean: 0 영, 1 일, 3 삼, 6 육, 7 칠, 8 팔 end in a consonant
                    jong = 0 if last in '2459' else 1
                elif '가' <= last <= '힣':
                    jong = (ord(last) - 0xAC00) % 28
                else:
                    return name + p
                if p in ('로', '으로'):
                    return name + ('로' if jong in (0, 8) else '으로')  # 8: ㄹ
                pair = KO_JOSA[p]
                return name + (pair[0] if jong else pair[1])
            text = re.sub(pat + r'(은|는|이|가|을|를|과|와|으로|로)(?![가-힣])', josa, text)
        out = re.sub(pat, one, text)
        if re.search(r'[{}]', out):
            die(f'a brace left in {text!r}')
        return out

    validate(claims, sources, names, fill)
    if check:
        print(f'claims valid: {len(claims)} in {sys.argv[2]}')
        return

    def vkey(s):
        return tuple(int(x) for x in s['version'].split('.'))

    for x in sources.values():
        if x['subject'] not in order and x['subject'] not in TOPIC_PAGES:
            die(f"{x['id']}: subject {x['subject']!r} is neither an agent nor one of {TOPIC_PAGES}")
    rank = order + list(TOPIC_PAGES)
    subjects = [s for s in rank if any(sources[c['source']]['subject'] == s for c in claims)]

    def newest(subj):
        srcs = [s for s in sources.values() if s['subject'] == subj and any(c['source'] == s['id'] for c in claims)]
        top = max(map(vkey, srcs))
        return sorted((s for s in srcs if vkey(s) == top), key=lambda s: s['published'], reverse=True)

    guide_pages = []
    for lang in LANGS:
        t, p = T[lang], PREFIX[lang]
        shown_srcs = {}

        def who(s):
            return creator(s['creator'], lang)

        def agent_link(slug):
            return f"[{names.agents[slug]['name'][lang]}](/{p}agents/{slug}/)"

        def paren(a, b):
            return t['paren'].format(a=a, b=b)

        def platforms(srcs):
            ps = sorted({x['platform'] for x in srcs})
            return ' and '.join(ps) if lang == 'en' and len(ps) == 2 else t['sep'].join(ps)

        def applies(srcs):
            vs = sorted({s['version'] for s in srcs}, key=lambda v: tuple(map(int, v.split('.'))))
            dates = sorted(s['published'] for s in srcs)
            one, two = DATES[lang]
            # The index spans every version: a range keeps its hidden note short, so all its links stay in the first 5,000 characters.
            versions = (VERSION_WORD[lang].format(v=f'{vs[0]}–{vs[-1]}') if len(vs) > 3
                        else t['sep'].join(VERSION_WORD[lang].format(v=v) for v in vs))
            return t['applies'].format(
                versions=versions,
                server=t['sep'].join(t[x] for x in sorted({s['server'] for s in srcs})),
                n=len(srcs), s='' if len(srcs) == 1 else 's', platforms=platforms(srcs),
                creators=t['sep'].join(dict.fromkeys(who(s) for s in srcs)),
                dates=(one.format(a=dates[0]) if dates[0] == dates[-1] else two.format(a=dates[0], b=dates[-1])),
                read=t['sep'].join(sorted({s['read'] for s in srcs})))

        def front(title, desc, appl, caveat, srcs, aliases, keys=False):
            fm = ['---', f'title: {yaml_str(title)}', f'description: {yaml_str(desc)}', 'aliases:']
            fm += [f'  - {yaml_str(a)}' for a in aliases if a != title]
            fm += [f'appliesTo: {yaml_str(appl)}', f"lastVerified: {max(s['read'] for s in srcs)}", f'caveat: {yaml_str(caveat)}', 'sources:']
            for s in srcs:
                fm += [f"  - title: {yaml_str(t['src_title'].format(title=s['title'], platform=s['platform'], creator=who(s), date=s['published']))}", f"    url: {s['url']}"]
            for title_, url in key_sources(lang) if keys else []:
                if url not in {s['url'] for s in srcs}:
                    fm += [f'  - title: {yaml_str(title_)}', f'    url: {url}']
            return fm + ['---', '']

        def write(rel, fm, body):
            out = os.path.join(DOCS, p + 'community', rel)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            open(out, 'w', encoding='utf-8').write('\n'.join(fm + [body.rstrip('\n'), '']))

        def anchor(s, c):
            """Where a claim is shown: the video at the second, or the creator's comment under it."""
            if 'reply' in c:
                return f"{s['url']}#reply{c['reply']}"
            return f"{s['url']}?t={c['at']}"

        # ---- the guide pages of the agents
        for subj in [x for x in subjects if x not in TOPIC_PAGES]:
            srcs = newest(subj)
            ids = {s['id'] for s in srcs}
            cs = [c for c in claims if c['source'] in ids]

            def text(c):
                return fill(c['text'][lang], lang)

            def label(c):
                return {'reason': t['reason'], 'tip': t['tip'], 'pull': t['tip'], 'rotation': t['rotation']}[c['kind']]

            def item_label(item):
                if 'mindscape' in item:
                    return MINDSCAPE[lang].format(n=item['mindscape'])
                return names.wengine(item['weng'])[lang]

            def at(c):
                # A claim from a comment (`reply`) comes after those from the video.
                return (1 if 'reply' in c else 0, c.get('at', 0))

            # Each part of a page (h2) holds every guide's advice on it, newest guide first; a guide's
            # first table in a part links it (../COMMUNITY.md: each section links each source once).
            def part_pull(s, mine, head):
                out = []
                pulls = sorted([c for c in mine if c['kind'] == 'pull'], key=at)
                gains = sorted([c for c in mine if c['kind'] == 'gain' and 'mindscape' in c['item']], key=lambda c: c['item']['mindscape'])
                if pulls:
                    out += [table([t['advice'].format(who=head())], [[text(c)] for c in pulls])]
                if gains:
                    out += [table([t['item'], t['gain'].format(who=head()), t['cond']],
                                  [[item_label(c['item']), fill(c['value'][lang], lang), fill(c['cond'][lang], lang) if c.get('cond') else '—'] for c in gains])]
                return out

            def part_tips(topic):
                def part(s, mine, head):
                    rows = sorted([c for c in mine if c.get('topic') == topic], key=at)
                    return [table(['', head()], [[label(c), text(c)] for c in rows])] if rows else []
                return part

            def part_gear(s, mine, head):
                out = []
                for b in sorted([c for c in mine if c['kind'] == 'build'], key=at):
                    rows = [[t['wengine'].format(who=head()), t['sep'].join(names.wengine(w)[lang] for w in b.get('wengines', [])) or '—']]
                    rows += [[t['disc4'], t['or_'].join(names.disc(g)[lang] for g in b.get('disc4', [])) or '—'],
                             [t['disc2'], t['or_'].join(names.disc(g)[lang] for g in b.get('disc2', [])) or '—']]
                    if b.get('note'):
                        rows.append([t['note'], fill(b['note'][lang], lang)])
                    out += [table(rows[0], rows[1:])]
                gains = sorted([c for c in mine if c['kind'] == 'gain' and 'weng' in c['item']], key=at)
                if gains:
                    out += [table([t['item'], t['gain'].format(who=head()), t['cond']],
                                  [[item_label(c['item']), fill(c['value'][lang], lang), fill(c['cond'][lang], lang) if c.get('cond') else '—'] for c in gains])]
                out += part_tips('gear')(s, mine, head)
                return out

            def part_teams(s, mine, head):
                out = part_tips('teams')(s, mine, head)
                for tm in sorted([c for c in mine if c['kind'] == 'team'], key=at):
                    key = tm['key']
                    rows = [[t['members'], ' + '.join(t['or_'].join(agent_link(x) for x in slot) for slot in tm['slugs'])]]
                    if tm.get('note'):
                        rows.append([t['note'], fill(tm['note'][lang], lang)])
                    rest = sorted([c for c in mine if c.get('team') == key and c['kind'] == 'rotation'], key=at)
                    rest += sorted([c for c in mine if c.get('topic') == 'team:' + key], key=at)
                    rows += [[label(c), text(c)] for c in rest]
                    heading = fill(tm['label'][lang], lang) if tm.get('label') else t['sep'].join(names.agents[x[0]]['name'][lang] for x in tm['slugs'])
                    out += [f'### {heading}', '', table(['', head()], rows)]
                return out

            parts = [('pull', part_pull), ('gear', part_gear), ('teams', part_teams), ('play', part_tips('play'))]
            body = []
            for key, part in parts:
                got = []
                for s in srcs:
                    linked = []

                    def head(s=s, linked=linked):
                        """The source's name for a table header: a link the first time in a part (h2)."""
                        if linked:
                            return who(s)
                        linked.append(True)
                        return f"[{who(s)}]({s['url']})"
                    got += part(s, [c for c in cs if c['source'] == s['id']], head)
                if got:
                    body += [f"## {t[key]}", ''] + got
            shown = [k for k, _ in parts if f"## {t[k]}" in body]
            agent = names.agents[subj]
            name = agent['name'][lang]
            titles = [T[x]['title'].format(name=agent['name'][x]) for x in LANGS] + [T['zh-tw']['title'].format(name=agent['name']['zh-cn'])]
            desc = t['desc'].format(name=name, platforms=platforms(srcs), topics=t['sep'].join(DESC_TOPIC[k][lang] for k in shown))
            if len(desc) > DESC_MAX[lang]:  # a long name: the topics' short words (root AGENTS.md, description)
                desc = t['desc'].format(name=name, platforms=platforms(srcs), topics=t['sep'].join(DESC_TOPIC_SHORT[k][lang] for k in shown))
            fm = front(t['title'].format(name=name), desc, applies(srcs), t['caveat'], srcs, list(dict.fromkeys(titles)), keys=True)
            write(f'{subj}.md', fm, '\n'.join(key_section(lang) + body))
            for s in srcs:
                shown_srcs[s['id']] = s
            if subj not in guide_pages:
                guide_pages.append(subj)

        # ---- the tier list: one column per list, rows in the agent list's order
        tier_srcs = newest('tier-list') if 'tier-list' in subjects else []
        if tier_srcs:
            tiers = [c for c in claims if c['kind'] == 'tier' and c['source'] in {s['id'] for s in tier_srcs}]
            rated = [x for x in order if any(names.agent(c['agent']) == x for c in tiers)]
            by = {}
            for c in tiers:
                by.setdefault((c['source'], names.agent(c['agent'])), []).append(c)
            heads = []
            for s in tier_srcs:
                first = next(c for c in tiers if c['source'] == s['id'])
                heads += [t['tier'].format(who=f"[{who(s)}]({anchor(s, first)})"), t['column'].format(who=who(s))]
            rows = []
            for slug in rated:
                row = [agent_link(slug)]
                for s in tier_srcs:
                    mine = by.get((s['id'], slug), [])
                    row += [t['sep'].join(dict.fromkeys(c['value'] for c in mine)) or '—',
                            t['sep'].join(paren(ROLES[c['role']][lang], c['value']) if len({x['value'] for x in mine}) > 1 else ROLES[c['role']][lang] for c in mine) or '—']
                rows.append(row)
            cond_rows = [[f"[{who(s)}]({anchor(s, next(c for c in tiers if c['source'] == s['id']))})", s['conditions'][lang], t['sep'].join(s['scale'])] for s in tier_srcs]
            body = [f"## {t['tiers']}", '', table([t['agent'], *heads], rows),
                    f"## {t['conditions']}", '', table([t['creator'], t['cond'], t['scale']], cond_rows)]
            v = max(s['version'] for s in tier_srcs)
            desc = t['tier_desc'].format(s='' if len(tier_srcs) == 1 else 's', v=v, creators=t['sep'].join(dict.fromkeys(who(s) for s in tier_srcs)), n=len(rated))
            scales = t['sep'].join(t['tier_scale'].format(who=who(s), k=len(s['scale']), a=s['scale'][0], b=s['scale'][-1]) for s in tier_srcs)
            # One list: its own caveat (what its tiers weigh); several: each keeps its scale.
            caveat = tier_srcs[0]['caveat'][lang] if len(tier_srcs) == 1 else t['tier_caveat'].format(scales=scales)
            titles = [T[x]['tier_title'] for x in LANGS] + [TITLE_CN['tier_title']] + TIER_ALIASES
            fm = front(t['tier_title'], desc, applies(tier_srcs), caveat, tier_srcs, list(dict.fromkeys(titles)))
            write('tier-list.md', fm, '\n'.join(body))
            for s in tier_srcs:
                shown_srcs[s['id']] = s
            if 'tier-list' not in guide_pages:
                guide_pages.append('tier-list')

        # ---- index: the tier list, the guide pages in the agent list's order, then the sources shown
        srcs = sorted(shown_srcs.values(), key=lambda s: (rank.index(s['subject']), s['published']))

        def subj_link(subj):
            if subj in TOPIC_PAGES:
                return f"[{t['tier_title']}](/{p}community/{subj}/)"
            return agent_link(subj)
        rows = [[who(s), f"[{s['title']}]({s['url']})", s['published'], t[s['server']], VERSION_WORD[lang].format(v=s['version']), subj_link(s['subject'])] for s in srcs]
        agents = [x for x in guide_pages if x not in TOPIC_PAGES]
        body = []
        if tier_srcs:
            body += [f"## {t['topics']}", '', f"- [{t['tier_title']}](/{p}community/tier-list/)", '']
        body += [f"## {t['agents']}", '', *[f"- [{names.agents[x]['name'][lang]}](/{p}community/{x}/)" for x in agents], '',
                 f"## {t['sources']}", '', table([t['creator'], t['video'], t['published'], t['server'], t['version'], t['subject']], rows)]
        n = len(agents)
        desc = t['idx_desc'].format(n=n, s='' if n == 1 else 's', v=len(srcs), vs='' if len(srcs) == 1 else 's', platforms=platforms(srcs))
        titles = [T[x]['section'] for x in LANGS] + INDEX_ALIASES
        fm = front(t['section'], desc, applies(srcs), t['idx_caveat'], srcs, list(dict.fromkeys(titles)))
        write('index.md', fm, '\n'.join(body))
    # The sidebar lists the pages after the index (astro.config.mjs reads this file): the tier list, then the agents.
    sidebar = [x for x in guide_pages if x in TOPIC_PAGES] + [x for x in guide_pages if x not in TOPIC_PAGES]
    open(os.path.join(ROOT, 'src', 'community-guides.json'), 'w', encoding='utf-8').write(json.dumps(sidebar) + '\n')
    print('community pages written:', len(LANGS), 'languages,', len(sidebar), 'pages besides the index,', len(claims), 'claims')


if __name__ == '__main__':
    main()
