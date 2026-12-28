"""og:image card (1200x630) for every content page: parasha, sura, book of the Prophets and Writings, topic (VIS-A item 3, 24.12.2026).
A card holds only the page's titles (both languages, in the page's language order), its section and the site's mark,
so it is small (plain JPEG) and stays the same until a title changes. Cards are kept under assets/og/ with an index
(assets/og/index.json: route -> hash of the card's text); only new or changed cards are rendered, with Playwright
(tools/og_render.js, Node). If Node or Playwright is missing, nothing is rendered and the pages keep the site-wide og-card.png."""
import os, json, hashlib, html
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, 'assets', 'og')
SEC = {'a': ('القرآن وتفسير أهل الكتاب', 'הקוראן ותפסיר עם הספר'), 'b': ('التوراة وتفسير الإسلام', 'התורה ופירוש האסלאם'),
       'n': ('الأنبياء والكتب', 'נביאים וכתובים'), 'c': ('موضوعات للتأمل', 'נושאים לעיון'),
       'h': ('الحديث', 'חדית׳'), 'x': ('ملاحق', 'נספחים')}   # h/, x/ and the section index pages: SEO-010, Gemini 28.12.2026
WANT = tuple(SEC)

def wanted(route):
    return route.split('/')[0] in WANT and route.count('/') == 1

def name(route):
    return route.replace('/', '-') + '.jpg'

def _card(route, he, ar, hef):
    sar, she = SEC[route.split('/')[0]]
    F = 'file://' + os.path.join(ROOT, 'assets', 'fonts') + '/'
    E = html.escape
    fit = lambda s, big: big if len(s) <= 26 else (big * 0.8 if len(s) <= 40 else big * 0.64)
    tar = f'<div class="ar" style="font-size:{fit(ar, 80):.0f}px">{E(ar)}</div>' if ar else ''
    the = f'<div class="he" style="font-size:{fit(he, 72):.0f}px">{E(he)}</div>'
    titles = (the + tar) if hef else (tar + the)
    sec = f'{E(she)} · {E(sar)}' if hef else f'{E(sar)} · {E(she)}'
    return f'''<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{{font-family:"Amiri";font-weight:700;src:url({F}amiri-arabic-700-normal.woff2)}}
@font-face{{font-family:"Amiri";font-weight:400;src:url({F}amiri-arabic-400-normal.woff2)}}
@font-face{{font-family:"FRL";font-weight:700;src:url({F}frank-ruhl-libre-hebrew-700-normal.woff2)}}
@font-face{{font-family:"FRL";font-weight:400;src:url({F}frank-ruhl-libre-hebrew-400-normal.woff2)}}
html,body{{margin:0}}
.c{{width:1200px;height:630px;background:radial-gradient(circle at 50% 35%,#2c4580 0%,#1b2a55 62%,#152145 100%);position:relative;overflow:hidden;color:#f3e6c4;text-align:center;direction:rtl}}
.fr{{position:absolute;inset:20px;border:2px solid rgba(214,180,106,.6);border-radius:14px}}
.sec{{position:absolute;top:52px;left:0;right:0;font-family:"Amiri","FRL";font-size:32px;color:#d6b46a}}
.t{{position:absolute;top:120px;bottom:130px;left:80px;right:80px;display:flex;flex-direction:column;justify-content:center;gap:18px}}
.ar{{font-family:"Amiri";font-weight:700;line-height:1.35}}
.he{{font-family:"FRL";font-weight:700;line-height:1.25}}
.sep{{width:160px;height:2px;background:rgba(214,180,106,.6);margin:0 auto;position:absolute;bottom:118px;left:520px}}
.ft{{position:absolute;bottom:40px;left:0;right:0;font-family:"Amiri","FRL";font-weight:700;font-size:34px;color:#d6b46a;display:flex;align-items:center;justify-content:center;gap:16px}}
.ft img{{width:60px;height:60px}}
</style></head><body><div class="c"><div class="fr"></div><div class="sec">{sec}</div><div class="t">{titles}</div><div class="sep"></div>
<div class="ft"><img src="file://{os.path.join(ROOT, 'assets', 'logo-192.png')}"><span>مدرسة الإيمان · מדרשת האמונה</span></div></div></body></html>'''

def ensure(reqs):
    """reqs: [(route, title_he, title_ar, hef)]. Renders new/changed cards; returns the set of routes that have a card."""
    os.makedirs(DIR, exist_ok=True)
    ip = os.path.join(DIR, 'index.json')
    idx = json.load(open(ip, encoding='utf-8')) if os.path.exists(ip) else {}
    todo, have = [], set()
    for route, he, ar, hef in reqs:
        if not wanted(route): continue
        doc = _card(route, he, ar, hef)
        h = hashlib.sha1(f'{he}|{ar}|{hef}|v1'.encode()).hexdigest()[:12]
        if idx.get(route) == h and os.path.exists(os.path.join(DIR, name(route))): have.add(route)
        else: todo.append((route, doc, h))
    if todo:
        import subprocess, tempfile, shutil
        if not shutil.which('node'):
            print('og cards: node missing –', len(todo), 'cards not rendered'); return have
        tmp = tempfile.mkdtemp(); jobs = []
        for k, (route, doc, h) in enumerate(todo):
            src = os.path.join(tmp, f'{k}.html'); open(src, 'w', encoding='utf-8').write(doc)
            jobs.append([src, os.path.join(DIR, name(route))])
        jp = os.path.join(tmp, 'jobs.json'); json.dump(jobs, open(jp, 'w'))
        env = dict(os.environ); env.setdefault('NODE_PATH', subprocess.run(['npm', 'root', '-g'], capture_output=True, text=True).stdout.strip())
        r = subprocess.run(['node', os.path.join(ROOT, 'tools', 'og_render.js'), jp], capture_output=True, text=True, env=env, cwd=tmp)
        if r.returncode:
            print('og cards: render failed –', r.stderr[-400:]); shutil.rmtree(tmp, ignore_errors=True); return have
        for route, doc, h in todo:
            if os.path.exists(os.path.join(DIR, name(route))): idx[route] = h; have.add(route)
        shutil.rmtree(tmp, ignore_errors=True)
        json.dump(idx, open(ip, 'w', encoding='utf-8'), ensure_ascii=False, indent=0, sort_keys=True)
        print('og cards rendered:', len(todo))
    return have
