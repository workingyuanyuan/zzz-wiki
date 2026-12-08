# Downloads the official art the pages show into cache/art/ and writes public/art/ as WebP:
# each agent's full-figure art from the official agent list (records/agents.json, art.url)
# and the home page's key visual (the official site's first-screen key visual, content id 102026,
# which does not change with the versions).
#
#   python3 -I pipeline/fetch_art.py
import json
import os
import subprocess
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'
KEY_VISUAL = 'https://fastcdn.hoyoverse.com/content-v2/nap/102026/37198ce9c5ee13abb2c49f1bd1c3ca97_7846165079824928446.png'


def get(url, path):
    if os.path.exists(path):
        return
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Referer': 'https://zenless.hoyoverse.com/'})
    with urllib.request.urlopen(req, timeout=60) as r, open(path + '.part', 'wb') as f:
        f.write(r.read())
    os.replace(path + '.part', path)
    time.sleep(1)


def webp(src, dst, height):
    subprocess.run(['magick', src, '-resize', f'x{height}>', '-quality', '82', dst], check=True)


def main():
    agents = json.load(open(os.path.join(ROOT, 'records', 'agents.json'), encoding='utf8'))
    for a in agents:
        src = os.path.join(ROOT, 'cache', 'art', f"{a['slug']}.png")
        get(a['art']['url'], src)
        webp(src, os.path.join(ROOT, 'public', 'art', 'agents', f"{a['slug']}.webp"), 1100)
    src = os.path.join(ROOT, 'cache', 'art', 'key-visual.png')
    get(KEY_VISUAL, src)
    subprocess.run(['magick', src, '-resize', '1600x>', '-quality', '85', os.path.join(ROOT, 'public', 'art', 'key-visual.webp')], check=True)
    print(f'art: {len(agents)} agents and the key visual')


if __name__ == '__main__':
    main()
