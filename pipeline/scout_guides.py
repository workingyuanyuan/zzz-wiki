"""Find player guides on Bilibili, YouTube and NGA and read what comes with them, for the community section.

  pnpm scout watch [--days N]
      Every guide published in the last N days (default: `days` of records/community/watch.json)
      by the places that file names, that is neither a source (records/community/sources.json, its
      mirrors included) nor a decided candidate (records/community/seen.json). One line each:
        new: <platform>: <id>: <date>  <creator>  <title>  <url>  [watched creator]
      and `error: <place>: <reason>` for a place that could not be read. The places:
        bilibili.creators   each creator's uploads (needs BILIBILI_COOKIES: the uploads list answers
                            -352 to anonymous requests; without it, a keyword search for the creator)
        bilibili.keywords   keyword search, newest first; a video by a creator not watched is listed
                            once it reaches `search_floor` (views and seconds), so shorts and
                            little-watched videos wait without being recorded
        youtube.channels    the channel's RSS feed (its 15 newest uploads)
        nga.boards          threads started in a board whose subject holds one of the board's words, once
                            they have `min_replies` replies (until then they wait, unrecorded)
        nga.threads         a named thread whose opening post was edited, or that has a new post by
                            its author, after the newest `read` of a source from it and the newest
                            decision on it in seen.json (an author who updates one post card by card)
      A candidate younger than `min_age_days` waits (a pinned chart, corrections and the YouTube
      upload follow a video by a day or two). Creator uploads, feeds and threads count only where the title holds one of `match` (creators
      post other games too). Exit 0: nothing new. 1: new candidates. 2: a place could not be read
      (candidates from the other places are still printed).
  pnpm scout seen <id or URL> --published YYYY-MM-DD --reason "<why not taken>" [--creator NAME] [--title T]
      Records a decided candidate in seen.json, so `watch` stops listing it; drops entries
      published more than twice `days` ago, which `watch` would not list anyway.
  pnpm scout hold <id or URL> --published YYYY-MM-DD --reason "<what it waits on>" [--creator NAME] [--title T]
      Records a candidate that waits on a decision or on a change to the site's scripts, marked
      "held": `watch` stops listing it as new and prints it as `held: <id>: <date>  <creator>  <title>:
      <reason>`, so the agent is not started again for it every day.
  pnpm scout release <id or URL>
      Deletes the candidate's entry from seen.json, so `watch` lists it again: a hold whose
      question was settled, or a decline whose reason no longer holds.
  pnpm scout search <keyword> [<keyword> ...] [--since YYYY-MM-DD] [--pages N]
      Newest videos for each keyword, one line each: date, BV id, length, views, creator, title.
      Videos already in records/community/sources.json are marked "*".
  pnpm scout read <BV id or URL> [--out DIR]
      Writes DIR/<BV>/video.json (title, creator, date, description, tags) and comments.json
      (the creator's pinned comment, every reply the creator wrote under any thread, the
      most-liked comments), and downloads the pictures of the creator's comments to DIR/<BV>/.
      Prints a summary. DIR defaults to $TMPDIR/scout; nothing it writes is committed.

Where a guide's tier chart or one-image summary (一圖流) is, it is usually the creator's pinned
comment, and corrections or extra results ("298 萬 with a fourth teammate") are the creator's
replies under viewers' questions. The pinned comment comes only from the WBI-signed endpoint
/x/v2/reply/wbi/main (its top.upper); the plain /x/v2/reply/main leaves it out.

Anonymous requests work. A cookie file in Netscape format, named by the environment variable
BILIBILI_COOKIES, is used when set (more comments per page; the uploads list of a creator).
Requests are paced 3 s apart. Exit 0 on success, 2 when Bilibili refuses.
"""

import hashlib
import html
import http.cookiejar
import json
import os
import re
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CST = timezone(timedelta(hours=8))  # Bilibili dates are China Standard Time
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36'
MIXIN = [46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35, 27, 43, 5, 49, 33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41,
         13, 37, 48, 7, 16, 24, 55, 40, 61, 26, 17, 0, 1, 60, 51, 30, 4, 22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11, 36, 20, 34, 44, 52]

jar = http.cookiejar.MozillaCookieJar()
if os.environ.get('BILIBILI_COOKIES'):
    try:
        jar.load(os.environ['BILIBILI_COOKIES'], ignore_discard=True, ignore_expires=True)
    except OSError as e:
        print(f'error: BILIBILI_COOKIES: {e}', file=sys.stderr)
        sys.exit(2)
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
_last = [0.0]
_mixin = []


def fetch(url, referer='https://www.bilibili.com/', raw=False):
    if not any(c.name == 'buvid3' for c in jar) and url != 'https://www.bilibili.com/':
        fetch('https://www.bilibili.com/', raw=True)  # an anonymous visitor needs buvid3 first, or the API answers 412
    for attempt in range(4):
        wait = 3 - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        req = urllib.request.Request(url, headers={'User-Agent': UA, 'Referer': referer, 'Origin': 'https://www.bilibili.com'})
        try:
            body = opener.open(req, timeout=30).read()
        except urllib.error.HTTPError as e:
            if e.code in (412, 429, 567) and attempt < 3:
                time.sleep(10 * (attempt + 1))
                continue
            raise SystemExit(f'scout: Bilibili refused {url.split("?")[0]}: HTTP {e.code}') from None
        if raw:
            return body
        d = json.loads(body)
        if d.get('code') == -412 and attempt < 3:
            time.sleep(10 * (attempt + 1))
            continue
        if d.get('code') != 0:
            print(f'scout: {url.split("?")[0]}: {d.get("code")} {d.get("message")}', file=sys.stderr)
            sys.exit(2)
        return d['data']
    sys.exit(2)


def signed(params):
    """WBI signature. Values are percent-encoded with %20, not '+', or the server answers -403."""
    if not _mixin:
        img = fetch('https://api.bilibili.com/x/web-interface/nav', raw=True)
        img = json.loads(img)['data']['wbi_img']
        raw = ''.join(u.rsplit('/', 1)[1].split('.')[0] for u in (img['img_url'], img['sub_url']))
        _mixin.append(''.join(raw[i] for i in MIXIN)[:32])
    p = {k: re.sub(r"[!'()*]", '', str(v)) for k, v in {**params, 'wts': int(time.time())}.items()}
    q = urllib.parse.urlencode(sorted(p.items()), quote_via=urllib.parse.quote)
    return q + '&w_rid=' + hashlib.md5((q + _mixin[0]).encode()).hexdigest()


def day(ts):
    return datetime.fromtimestamp(ts, CST).strftime('%Y-%m-%d')


def known_videos():
    f = ROOT / 'records' / 'community' / 'sources.json'
    if not f.exists():
        return set()
    return {m.group(0) for s in json.loads(f.read_text(encoding='utf-8'))['sources'] for m in [re.search(r'BV\w{10}', s['url'])] if m}


def search(words, since=None, pages=1):
    known = known_videos()
    seen = set()
    for word in words:
        print(f'# {word}')
        for page in range(1, pages + 1):
            data = fetch('https://api.bilibili.com/x/web-interface/wbi/search/type?' + signed(
                {'search_type': 'video', 'keyword': word, 'order': 'pubdate', 'page': page}))
            for v in data.get('result') or []:
                if v['bvid'] in seen or (since and day(v['pubdate']) < since):
                    continue
                seen.add(v['bvid'])
                title = re.sub(r'<[^>]+>', '', v['title'])
                mark = '*' if v['bvid'] in known else ' '
                print(f"{mark} {day(v['pubdate'])}  {v['bvid']}  {v['duration']:>6}  {v['play']:>7}  {v['author']}  {title}")


def bvid_of(arg):
    m = re.search(r'BV\w{10}', arg)
    if not m:
        raise SystemExit(f'scout: no BV id in {arg}')
    return m.group(0)


def comment(r):
    c = r['content']
    return {'rpid': r['rpid'], 'creator': r['member']['uname'], 'mid': int(r['member']['mid']), 'date': day(r['ctime']),
            'likes': r['like'], 'text': c['message'], 'pictures': [p['img_src'] for p in c.get('pictures') or []],
            'replies': r.get('rcount', 0)}


def read(arg, out):
    bv = bvid_of(arg)
    page = f'https://www.bilibili.com/video/{bv}/'
    v = fetch(f'https://api.bilibili.com/x/web-interface/view?bvid={bv}', referer=page)
    mid = v['owner']['mid']
    tags = [t['tag_name'] for t in fetch(f'https://api.bilibili.com/x/tag/archive/tags?bvid={bv}', referer=page) or []]
    video = {'bvid': bv, 'aid': v['aid'], 'url': page, 'title': v['title'], 'creator': v['owner']['name'], 'mid': mid,
             'published': day(v['pubdate']), 'seconds': v['duration'], 'views': v['stat']['view'], 'description': v['desc'],
             'tags': tags, 'parts': [{'page': p['page'], 'title': p['part'], 'seconds': p['duration']} for p in v.get('pages') or []]}
    # Top-level comments by heat, then every thread with replies is opened for the creator's answers.
    pinned, top, threads, offset = None, [], [], ''
    for _ in range(10):
        d = fetch('https://api.bilibili.com/x/v2/reply/wbi/main?' + signed(
            {'oid': v['aid'], 'type': 1, 'mode': 3, 'pagination_str': json.dumps({'offset': offset}, separators=(',', ':')),
             'plat': 1, 'seek_rpid': '', 'web_location': 1315875}), referer=page)
        up = (d.get('top') or {}).get('upper')
        if up and not pinned:
            pinned = comment(up)
        for r in d.get('replies') or []:
            top.append(comment(r))
        offset = d['cursor'].get('pagination_reply', {}).get('next_offset', '')
        if d['cursor'].get('is_end') or not offset:
            break
    by_creator = [c for c in top if c['mid'] == mid]
    for c in [c for c in top if c['replies']]:
        for pn in range(1, 6):
            d = fetch(f"https://api.bilibili.com/x/v2/reply/reply?oid={v['aid']}&type=1&root={c['rpid']}&ps=20&pn={pn}", referer=page)
            rs = d.get('replies') or []
            for r in rs:
                if int(r['member']['mid']) == mid:
                    by_creator.append({**comment(r), 'under': {'rpid': c['rpid'], 'creator': c['creator'], 'text': c['text']}})
            if len(rs) < 20:
                break
    folder = Path(out) / bv
    folder.mkdir(parents=True, exist_ok=True)
    pics = []
    for c in ([pinned] if pinned else []) + by_creator:
        for i, src in enumerate(c['pictures']):
            name = f"{c['rpid']}-{i + 1}{Path(urllib.parse.urlparse(src).path).suffix or '.jpg'}"
            (folder / name).write_bytes(fetch(src.replace('http://', 'https://'), referer=page, raw=True))
            pics.append(str(folder / name))
    comments = {'pinned': pinned, 'by_creator': by_creator,
                'most_liked': sorted((c for c in top if c['mid'] != mid), key=lambda c: -c['likes'])[:15], 'top_level_read': len(top)}
    (folder / 'video.json').write_text(json.dumps(video, ensure_ascii=False, indent=1), encoding='utf-8')
    (folder / 'comments.json').write_text(json.dumps(comments, ensure_ascii=False, indent=1), encoding='utf-8')

    print(f"{video['title']}\n{video['creator']}  {video['published']}  {video['seconds']} s  {video['views']} views  {page}")
    print(f"tags: {'、'.join(tags)}\n\ndescription:\n{video['description']}\n")
    print('pinned:', f"{pinned['text']}  {pinned['pictures']}" if pinned else 'none')
    print(f'\nthe creator under viewers\' comments ({len(by_creator)}):')
    for c in by_creator:
        under = f"  [under {c['under']['creator']}: {c['under']['text'][:60]}]" if c.get('under') else ''
        print(f"- {c['text']}{under}")
    print(f"\npictures saved: {pics or 'none'}\nwritten: {folder}")


COMMUNITY = ROOT / 'records' / 'community'


def ids_in(url):
    """The ids `watch` and `seen` use: BV id, yt:<video id>, nga:<thread id>."""
    url = url or ''
    out = set(re.findall(r'BV\w{10}', url))
    out |= {'yt:' + m for m in re.findall(r'(?:youtube\.com/watch\?(?:[^#]*&)?v=|youtu\.be/|youtube\.com/(?:shorts|live)/)([\w-]{11})', url)}
    out |= {'nga:' + m for m in re.findall(r'nga\.cn/read\.php\?(?:[^#]*&)?tid=(\d+)', url)}
    return out


def load(name, key):
    f = COMMUNITY / name
    return json.loads(f.read_text(encoding='utf-8')).get(key, []) if f.exists() else []


_nga = {}


def nga(path):
    """One NGA page as JSON (lite=js). A guest needs the guestJs value that the first answer carries."""
    url = 'https://bbs.nga.cn/' + path + '&lite=js'
    for attempt in range(3):
        wait = 3 - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        cookie = '; '.join(f'{k}={v}' for k, v in _nga.items())
        req = urllib.request.Request(url, headers={'User-Agent': UA, 'Referer': 'https://bbs.nga.cn/', 'Cookie': cookie})
        try:
            body = urllib.request.urlopen(req, timeout=30).read()
        except urllib.error.HTTPError as e:
            body = e.read()
        text = body.decode('gbk', errors='replace')
        m = re.search(r'guestJs=(\d+_\w+)', text)
        if '访客不能直接访问' in text or (m and 'guestJs' not in _nga):
            if not m:
                raise RuntimeError('NGA gave no guestJs value')
            _nga.update(guestJs=m.group(1), ngaPassportUid='guest0')
            continue
        start = text.find('{')
        try:
            return json.loads(re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', ' ', text[start:].rstrip().rstrip(';')), strict=False)['data']
        except (ValueError, KeyError) as e:
            if attempt == 2:
                raise RuntimeError(f'NGA answer did not parse: {e}') from None
    raise RuntimeError('NGA refused the guest')


def watch(days=None):
    import xml.etree.ElementTree as ET
    w = json.loads((COMMUNITY / 'watch.json').read_text(encoding='utf-8'))
    days = int(days or w.get('days', 45))
    since = (datetime.now(CST) - timedelta(days=days)).strftime('%Y-%m-%d')
    match = w.get('match') or []
    # A guide's pinned chart, its creator's corrections and its YouTube upload come a day or two
    # after the video: a candidate younger than `min_age_days` waits, unrecorded.
    until = (datetime.now(CST) - timedelta(days=int(w.get('min_age_days', 0)))).strftime('%Y-%m-%d')
    # A board is read newest first, up to ten pages, back to `since` (a thread passes the reply floor
    # late); ten pages that do not reach a few days before `until` leave candidates unread: an error.
    recent = max(since, (datetime.now(CST) - timedelta(days=int(w.get('min_age_days', 0)) + 3)).strftime('%Y-%m-%d'))
    sources = load('sources.json', 'sources')
    seen = load('seen.json', 'seen')
    known = set().union(*(ids_in(s.get('url')) | ids_in((s.get('mirror') or {}).get('url')) for s in sources))
    decided, held_ids = {}, {s['id'] for s in seen if s.get('held')}
    for s in seen:
        decided[s['id']] = max(decided.get(s['id'], ''), s.get('decided', ''))
    creators = {int(c['mid']) for c in w.get('bilibili', {}).get('creators', [])}
    found, errors, login = {}, [], []

    def fits(title):
        return not match or any(m.lower() in title.lower() for m in match)

    def add(platform, vid, date, creator, title, url, mid=None, extra=''):
        if vid in known or vid in decided or vid in found or date < since or date > until:
            return
        mark = '  [watched creator]' if mid is not None and int(mid) in creators else ''
        found[vid] = (date, f'new: {platform}: {vid}: {date}  {creator}  {title}  {extra}{url}{mark}')

    def place(name, fn):
        try:
            fn()
        except (SystemExit, RuntimeError, OSError, ValueError, KeyError, ET.ParseError) as e:
            errors.append(f'error: {name}: {e or "refused"}')

    def bili(v, title, searched=False):
        length = str(v.get('duration') or v.get('length') or '0')
        seconds = sum(int(x) * 60 ** i for i, x in enumerate(reversed(length.split(':'))) if x.isdigit())
        views = v.get('play') if isinstance(v.get('play'), int) else 0
        floor = w.get('search_floor') or {}
        if searched and int(v['mid']) not in creators and (
                views < floor.get('views', 0) or seconds < floor.get('seconds', 0)):
            return  # a stranger's short or little-watched video; it is listed once it passes the floor
        add('Bilibili', v['bvid'], day(v.get('pubdate') or v.get('created')), v.get('author'), title,
            f"https://www.bilibili.com/video/{v['bvid']}/", v.get('mid'), f'({length}, {views} views)  ')

    def search_words(words, mid=None):
        views = (w.get('search_floor') or {}).get('views', 0)
        by_views = mid is None and views > 0
        q = {'search_type': 'video', 'order': 'pubdate'}
        if by_views:
            # Most played first within the window, down to the view floor: a video passes the floor late.
            start = datetime.strptime(since, '%Y-%m-%d').replace(tzinfo=CST)
            end = datetime.strptime(until, '%Y-%m-%d').replace(tzinfo=CST) + timedelta(days=1)
            q.update(order='click', pubtime_begin_s=int(start.timestamp()), pubtime_end_s=int(end.timestamp()) - 1)
        for word in words:
            for page in range(1, 16):
                data = fetch('https://api.bilibili.com/x/web-interface/wbi/search/type?' + signed(
                    {**q, 'keyword': word, 'page': page}))
                rows = data.get('result') or []
                for v in rows:
                    title = html.unescape(re.sub(r'<[^>]+>', '', v['title']))
                    if mid is None:
                        bili(v, title, searched=True)
                    elif int(v['mid']) == mid and fits(title):
                        bili(v, title)
                last = rows[-1] if rows else {}
                if not rows or (int(last.get('play') or 0) < views if by_views else day(last['pubdate']) < since):
                    break
            else:
                errors.append(f'error: bilibili search {word}: fifteen pages do not reach the end')

    def uploads(c):
        mid = int(c['mid'])
        if os.environ.get('BILIBILI_COOKIES') and not login:
            nav = json.loads(fetch('https://api.bilibili.com/x/web-interface/nav', raw=True))
            login.append(bool((nav.get('data') or {}).get('isLogin')))
            if not login[0]:
                errors.append('error: bilibili login: the cookie file is logged out (bili-qrlogin); creators are searched by name instead')
        if not (login and login[0]):
            return search_words([f"{c['name']} {m}" for m in match[:1]] or [c['name']], mid)
        for pn in (1, 2, 3):
            d = fetch('https://api.bilibili.com/x/space/wbi/arc/search?' + signed(
                {'mid': mid, 'ps': 30, 'pn': pn, 'order': 'pubdate', 'keyword': '', 'platform': 'web', 'web_location': 1550101,
                 'dm_img_list': '[]', 'dm_img_str': 'V2ViR0wgMS4wIChPcGVuR0wgRVMgMi4wIENocm9taXVtKQ',
                 'dm_cover_img_str': 'QU5HTEUgKEludGVsLCBJbnRlbChSKSBVSEQgR3JhcGhpY3MgNjMwICgweDAwMDAzRTlCKSBEaXJlY3QzRDExIHZzXzVfMCBwc181XzApLCBHb29nbGUgSW5jLilHb29nbGUgSW5jLg'}),
                referer=f'https://space.bilibili.com/{mid}/video')
            rows = (d.get('list') or {}).get('vlist') or []
            for v in rows:
                if fits(v['title']):
                    bili({**v, 'mid': mid}, v['title'])
            if len(rows) < 30 or day(rows[-1]['created']) < since:
                break

    def feed(ch):
        ns = {'a': 'http://www.w3.org/2005/Atom', 'yt': 'http://www.youtube.com/xml/schemas/2015'}
        req = urllib.request.Request(f"https://www.youtube.com/feeds/videos.xml?channel_id={ch['id']}", headers={'User-Agent': UA})
        root = ET.fromstring(urllib.request.urlopen(req, timeout=30).read())
        for e in root.findall('a:entry', ns):
            title = e.findtext('a:title', '', ns)
            if fits(title):
                vid = e.findtext('yt:videoId', '', ns)
                when = datetime.fromisoformat(e.findtext('a:published', '', ns).replace('Z', '+00:00'))
                add('YouTube', 'yt:' + vid, when.astimezone(CST).strftime('%Y-%m-%d'), ch['name'], title,
                    f'https://www.youtube.com/watch?v={vid}')

    def board(b):
        for page in range(1, 11):
            rows = list((nga(f"thread.php?fid={b['fid']}&order_by=postdatedesc&page={page}").get('__T') or {}).values())
            for t in rows:
                if any(word in t['subject'] for word in b.get('words') or ['']) and int(t.get('replies') or 0) >= b.get('min_replies', 0):
                    add('NGA', f"nga:{t['tid']}", day(int(t['postdate'])), t['author'], t['subject'],
                        f"https://bbs.nga.cn/read.php?tid={t['tid']}")
            if not rows or day(int(rows[-1]['postdate'])) < since:  # newest first, below any pinned thread
                break
        else:
            if day(int(rows[-1]['postdate'])) >= recent:
                errors.append(f"error: nga board {b['fid']}: ten pages reach no further back than {recent}")

    def thread(tid):
        vid = f'nga:{tid}'
        if vid in held_ids:
            return
        # Times to the minute (UTC+8): a source's `read` is a day, so an edit on that day is listed once more.
        last = max([s.get('read', '') for s in sources if vid in ids_in(s.get('url'))] + [decided.get(vid, '')])
        d = nga(f'read.php?tid={tid}')
        t, posts = d['__T'], list((d.get('__R') or {}).values())
        author = int(t['authorid'])
        stamps = [datetime.fromtimestamp(int(m), CST).strftime('%Y-%m-%d %H:%M')
                  for m in re.findall(r'\[E(\d+)', (posts[0].get('alterinfo') or '') if posts else '')]
        # The author's posts on every page from the newest back to the first that starts before the window.
        def by_author(rows):
            return [p['postdate'] for p in rows if int(p.get('authorid', 0)) == author and p.get('postdate')]
        stamps += by_author(posts)
        for page in range(int(t.get('replies', 0)) // 20 + 1, 1, -1):
            posts = list((nga(f'read.php?tid={tid}&page={page}').get('__R') or {}).values())
            stamps += by_author(posts)
            if not posts or posts[0].get('postdate', '')[:10] < since:
                break
        newest = max((s for s in stamps if s[:10] <= until), default='')  # a post too young to list waits
        if newest > last and since <= newest[:10] <= until:
            found[vid] = (newest[:10], f"new: NGA: {vid}: {newest[:10]}  {t['author']}  {t['subject']} (edited or a new post by its author at {newest}, after {last or 'never read'})  https://bbs.nga.cn/read.php?tid={tid}")

    bl, yt, ng = w.get('bilibili', {}), w.get('youtube', {}), w.get('nga', {})
    for c in bl.get('creators', []):
        place(f"bilibili creator {c['name']}", lambda c=c: uploads(c))
    if bl.get('keywords'):
        place('bilibili search', lambda: search_words(bl['keywords']))
    for ch in yt.get('channels', []):
        place(f"youtube {ch['name']}", lambda ch=ch: feed(ch))
    for b in ng.get('boards', []):
        place(f"nga board {b['fid']}", lambda b=b: board(b))
    for tid in ng.get('threads', []):
        place(f'nga thread {tid}', lambda tid=tid: thread(tid))
    for _, line in sorted(found.values(), reverse=True):
        print(line)
    held = [s for s in seen if s.get('held')]
    for s in held:
        print(f"held: {s['id']}: {s['published']}  {s.get('creator', '')}  {s.get('title', '')}: {s['reason']}")
    for line in errors:
        print(line)
    print(f'{len(found)} new since {since}, {len(held)} held, {len(errors)} places not read')
    return 2 if errors else 1 if found else 0


def one_id(arg, command):
    ids = ids_in(arg) or ({arg} if re.fullmatch(r'BV\w{10}|yt:[\w-]{11}|nga:\d+', arg) else set())
    if len(ids) != 1:
        raise SystemExit(f'scout {command}: one id or URL is needed')
    return ids.pop()


def write_seen(data, rows):
    data = {'_about': SEEN_ABOUT, 'seen': sorted(rows, key=lambda s: (s['published'], s['id']))}
    f = COMMUNITY / 'seen.json'
    tmp = f.with_name(f'.seen.{os.getpid()}.json')  # replaced whole, so a stopped write leaves the old file
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    os.replace(tmp, f)


def mark_seen(arg, opts, held=False):
    command = 'hold' if held else 'seen'
    vid = one_id(arg, command)
    if not opts.get('published') or not opts.get('reason'):
        raise SystemExit(f'scout {command}: --published and --reason are needed')
    f = COMMUNITY / 'seen.json'
    data = json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}
    days = json.loads((COMMUNITY / 'watch.json').read_text(encoding='utf-8')).get('days', 45)
    keep = (datetime.now(CST) - timedelta(days=2 * days)).strftime('%Y-%m-%d')
    entry = {'id': vid, 'published': opts['published'], 'decided': datetime.now(CST).strftime('%Y-%m-%d %H:%M'),
             'creator': opts.get('creator', ''), 'title': opts.get('title', ''), 'reason': opts['reason']}
    if held:
        entry['held'] = True
    write_seen(data, [s for s in data.get('seen', []) if (s['published'] >= keep or s.get('held')) and s['id'] != vid] + [entry])
    print(f"{command}: {vid}: {entry['reason']}")


def release(arg):
    vid = one_id(arg, 'release')
    f = COMMUNITY / 'seen.json'
    data = json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}
    rows = data.get('seen', [])
    if not any(s['id'] == vid for s in rows):
        raise SystemExit(f'scout release: {vid} is not in seen.json')
    write_seen(data, [s for s in rows if s['id'] != vid])
    print(f'released: {vid}')
    days = json.loads((COMMUNITY / 'watch.json').read_text(encoding='utf-8')).get('days', 45)
    published = next(s['published'] for s in rows if s['id'] == vid)
    if published[:10] < (datetime.now(CST) - timedelta(days=days)).strftime('%Y-%m-%d'):
        print(f'scout release: {vid} ({published}) is older than the watch window of {days} days and will not be listed again: take or decline it in this session')


SEEN_ABOUT = ('Candidates that `pnpm scout watch` listed and the agent decided not to take, or holds ("held": true) until '
              'a decision or a change to the scripts, so the watch stops listing them as new: id (BV id, yt:<video id>, '
              'nga:<thread id>), publication date (for a thread, the edit or post that was read), the date of the decision, '
              'creator, title and the reason. Written by `pnpm scout seen` and `pnpm scout hold`, which drop entries published '
              'more than twice the watch window ago unless held; `pnpm scout release` deletes one.')


def main(argv):
    if argv[:1] == ['watch']:
        opts = dict(zip(argv[1::2], argv[2::2]))
        return watch(opts.get('--days'))
    if len(argv) < 2 or argv[0] not in ('search', 'read', 'seen', 'hold', 'release'):
        print(__doc__)
        return 2
    if argv[0] in ('seen', 'hold'):
        opts = dict((k[2:], v) for k, v in zip(argv[2::2], argv[3::2]))
        mark_seen(argv[1], opts, held=argv[0] == 'hold')
        return 0
    if argv[0] == 'release':
        release(argv[1])
        return 0
    opts = {}
    args = []
    it = iter(argv[1:])
    for a in it:
        if a.startswith('--'):
            opts[a[2:]] = next(it)
        else:
            args.append(a)
    if argv[0] == 'search':
        search(args, opts.get('since'), int(opts.get('pages', 1)))
    else:
        for a in args:
            read(a, opts.get('out', Path(tempfile.gettempdir()) / 'scout'))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
