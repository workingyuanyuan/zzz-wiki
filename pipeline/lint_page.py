"""Check one page without a build.

Usage: python3 -I pipeline/lint_page.py <page.md> [...]
A page under a zh-tw/, zh-cn/, ja/ or ko/ folder is checked as Chinese, Japanese or Korean,
any other as English. Exit code 1 when a page has an error. Lines marked CHECK are dates the
script could not find in the records or the cited notices: resolve each one (fix it, or cite
the notice that has it).
"""
import datetime
import json
import os
import pathlib
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'pipeline'))
import notice_text as nt  # noqa: E402

REQUIRED = ['title', 'description', 'appliesTo', 'caveat', 'lastVerified', 'sources', 'aliases']
DOCS = pathlib.Path(ROOT, 'src', 'content', 'docs')
# Pages that exist in English, and hand-written pages planned but not yet written.
PAGES = {str(f.relative_to(DOCS).with_suffix('')) for f in DOCS.rglob('*.md')
         if f.relative_to(DOCS).parts[0] not in ('zh-tw', 'zh-cn', 'ja', 'ko')}
PAGES |= {'systems/signal-search', 'systems/servers-and-time', 'community/index',
          'bangboo', 'story', 'outfits', 'banners', 'modes', 'glossary'}  # written by pipeline/build_pages.py
MAX_DESC = {'en': 110, 'zh-tw': 70, 'zh-cn': 70, 'ja': 70, 'ko': 90}

def verified_date(value):
    """lastVerified as a date: YYYY-MM-DD, a real day, not later than tomorrow (pages are dated in
    the site's time zone, which can be a day ahead of this machine's)."""
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d\d-\d\d', value):
        return False
    try:
        day = datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return day <= datetime.date.today() + datetime.timedelta(days=1)



def frontmatter(text):
    m = re.match(r'---\n(.*?)\n---\n', text, flags=re.S)
    if not m:
        return None, text
    data, key = {}, None
    for line in m.group(1).split('\n'):
        if re.match(r'^[A-Za-z]+:', line):
            key, _, value = line.partition(':')
            value = value.strip()
            data[key] = value if value else []
        elif line.startswith('  - ') and isinstance(data.get(key), list):
            item = line[4:]
            if re.match(r'(title|url): ', item):
                k, _, v = item.partition(': ')
                data[key].append({k: v})
            else:
                data[key].append(item)
        elif line.startswith('    ') and isinstance(data.get(key), list) and data[key] and isinstance(data[key][-1], dict):
            k, _, v = line.strip().partition(': ')
            data[key][-1][k] = v
        else:
            data.setdefault('_bad', []).append(line)
    return data, text[m.end():]


def known_dates(nids):
    """Dates of the records and of the cited notices, each also as the day before (a UTC+8
    time read in a server behind it)."""
    dates = set()
    for v in json.load(open(os.path.join(ROOT, 'records', 'versions.json'), encoding='utf8')):
        if v['update']['at']:
            dates.add(v['update']['at'][:10])
    for b in json.load(open(os.path.join(ROOT, 'records', 'banners.json'), encoding='utf8')):
        for k in ('start', 'end'):
            if b.get(k) and b[k].get('at'):
                dates.add(b[k]['at'][:10])
    for r in json.load(open(os.path.join(ROOT, 'records', 'released.json'), encoding='utf8'))['entries']:
        if r.get('date'):
            dates.add(r['date'])
    for nid in nids:
        try:
            body = nt.text(nid)
        except (OSError, KeyError):
            continue
        for y, mo, d in re.findall(r'(20\d\d)[/年-](\d{1,2})[/月-](\d{1,2})', body):
            dates.add(f'{y}-{int(mo):02d}-{int(d):02d}')
    for d in list(dates):
        day = datetime.date.fromisoformat(d)
        dates.add((day - datetime.timedelta(days=1)).isoformat())
    return dates


def lint(path):
    errors, checks = [], []
    text = open(path, encoding='utf8').read()
    norm = path.replace(os.sep, '/')
    m = re.search(r'src/content/docs/(zh-tw|zh-cn|ja|ko)/', norm) or re.search(r'(?:^|/)(zh-tw|zh-cn|ja|ko)/', norm)
    lang = m.group(1) if m else 'en'
    fm, body = frontmatter(text)
    if fm is None:
        return ['no frontmatter'], []
    for key in REQUIRED:
        if not fm.get(key):
            errors.append(f'frontmatter: {key} is missing or empty')
    for line in fm.get('_bad', []):
        errors.append(f'frontmatter: cannot read line: {line}')
    for key in ('title', 'description', 'appliesTo', 'caveat'):
        value = fm.get(key) or ''
        if isinstance(value, str):
            bare = value.strip('"')
            if ': ' in bare and not value.startswith('"'):
                errors.append(f'frontmatter: {key} contains ": " and must be in double quotes')
            if re.search(r'[*`\[\]]|\]\(', bare):
                errors.append(f'frontmatter: {key} contains Markdown')
    desc = (fm.get('description') or '').strip('"') if isinstance(fm.get('description'), str) else ''
    limit = MAX_DESC[lang]
    if len(desc) > limit:
        errors.append(f'description is {len(desc)} characters, limit {limit}')
    if not verified_date(fm.get('lastVerified')):
        errors.append(f'lastVerified is not a date in YYYY-MM-DD up to today: {fm.get("lastVerified")}')
    cids = []
    for s in fm.get('sources') or []:
        if not isinstance(s, dict) or not s.get('title') or not s.get('url'):
            errors.append(f'sources: each entry needs title and url: {s}')
            continue
        m = re.search(r'zenless\.hoyoverse\.com/([a-z-]+)/news/(\d+)', s['url'])
        if m:
            if m.group(1) != 'en-us':
                errors.append(f'sources: use the en-us notice URL in every language: {s["url"]}')
            cids.append(m.group(2))

    if re.search(r'(?<!:)//', re.sub(r'https?://\S+', '', body)):
        errors.append('body contains "//" (the skin draws it; write the section name without it)')
    if re.search(r'^#\s', body, flags=re.M):
        errors.append('body has a level-1 heading; the title comes from the frontmatter')
    if re.search(r'^\s*\$ ', body, flags=re.M):
        errors.append('a command carries a "$" prompt')
    if ':::' in body or re.search(r'<[A-Za-z][^>]*>', body):
        errors.append('body contains a directive or HTML; pages are plain Markdown')
    header = None
    for line in body.split('\n'):
        if line.startswith('|'):
            cells = len(re.findall(r'(?<!\\)\|', line)) - 1
            if header is None:
                header = cells
            elif cells != header:
                errors.append(f'table row has {cells} cells, header has {header}: {line[:60]}')
        else:
            header = None
    for target in re.findall(r'\]\((/[^)\s]*)\)', body):
        if target.startswith('/art/'):
            continue
        t = target.split('#')[0]
        if not t.endswith('/'):
            errors.append(f'link must end with a slash: {target}')
        if lang != 'en' and not t.startswith(f'/{lang}/'):
            errors.append(f'link in a {lang} page must start with /{lang}/: {target}')
        if lang == 'en' and re.match(r'/(zh-tw|zh-cn|ja|ko)/', t):
            errors.append(f'link in an English page must not carry a language prefix: {target}')
        page = re.sub(r'^/(zh-tw|zh-cn|ja|ko)/', '/', t).strip('/')
        if (page or 'index') not in PAGES and (page + '/index') not in PAGES:
            errors.append(f'link to a page that is not planned: {target}')
    if re.search(r'\]\((?!/|https?://)', body):
        errors.append('a link is neither root-relative nor absolute')

    dates = known_dates(cids)
    for d in sorted(set(re.findall(r'20\d\d-\d\d-\d\d', body))):
        if d not in dates and d != fm.get('lastVerified'):
            checks.append(f'date {d} is not in the records or the cited notices')
    if body.lstrip().split('\n', 1)[0][:1] not in ('#', '|', '-', '*', '>', '!', '1'):
        errors.append('the body opens with a paragraph; the answer line is the only opening')
    return errors, checks


if __name__ == '__main__':
    bad = False
    for path in sys.argv[1:]:
        errors, checks = lint(path)
        for e in errors:
            print(f'ERROR {path}: {e}')
        for c in checks:
            print(f'CHECK {path}: {c}')
        if not errors and not checks:
            print(f'ok    {path}')
        bad = bad or bool(errors)
    sys.exit(1 if bad else 0)
