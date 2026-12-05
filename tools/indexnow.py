# -*- coding: utf-8 -*-
"""IndexNow (VIS-A, 5.12.2026): tells Bing/Yandex/Seznam/Naver (api.indexnow.org) which public pages changed.
The key is the <32 hex>.txt file at the site root (its content = the key).
  python3 tools/indexnow.py [--base REV] [--dry]
Changed pages = HTML files that differ between REV (default HEAD~1) and HEAD, plus the home page and sitemap.xml
when any data changed. Runs in GitHub Actions after each push (.github/workflows/indexnow.yml), because the
nightly cloud run cannot reach api.indexnow.org."""
import os, re, sys, json, glob, subprocess, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def site():
    return json.load(open(os.path.join(ROOT, 'site.json'), encoding='utf-8'))['url'].rstrip('/') + '/'
def key():
    ks = [os.path.basename(p)[:-4] for p in glob.glob(os.path.join(ROOT, '*.txt')) if re.fullmatch(r'[0-9a-f]{32}', os.path.basename(p)[:-4])]
    if len(ks) != 1: sys.exit(f'expected one key file, found {ks}')
    return ks[0]
def changed(base):
    out = subprocess.run(['git', '-C', ROOT, 'diff', '--name-only', base, 'HEAD'], capture_output=True, text=True, check=True).stdout.split()
    pages = [p for p in out if p.endswith('.html') and not p.startswith(('design/', 'tools/', '.github/')) and os.path.exists(os.path.join(ROOT, p))]
    if any(p.startswith('data/') for p in out): pages += ['', 'sitemap.xml']
    u = site(); urls = []
    for p in pages:
        p = '' if p == 'index.html' else p
        if u + p not in urls: urls.append(u + p)
    return urls
def main():
    a = sys.argv[1:]; base = a[a.index('--base') + 1] if '--base' in a else 'HEAD~1'
    urls = changed(base)
    print(len(urls), 'changed URLs'); [print(' ', x) for x in urls[:20]]
    if not urls or '--dry' in a: return
    k = key(); host = site().split('/')[2]
    for i in range(0, len(urls), 10000):
        body = json.dumps({'host': host, 'key': k, 'keyLocation': site() + k + '.txt', 'urlList': urls[i:i + 10000]}).encode()
        req = urllib.request.Request('https://api.indexnow.org/indexnow', data=body, headers={'Content-Type': 'application/json; charset=utf-8'})
        try:
            with urllib.request.urlopen(req, timeout=60) as r: print('IndexNow', r.status)
        except urllib.error.HTTPError as e: print('IndexNow HTTP', e.code, e.read()[:300]); sys.exit(1 if e.code not in (200, 202) else 0)
if __name__ == '__main__': main()
