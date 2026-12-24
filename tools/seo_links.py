# -*- coding: utf-8 -*-
"""Search titles and cross-links of the static pages (SEO, owner 24.12.2026).

SURA_TR: how the sura is called in Hebrew when its Arabic name is written in Hebrew letters („סורת אל־אח׳לאס“) – people search
for that name at least as often as for its translation („הטוהר“). None where SURA_HE already is the Arabic name (יוסף, מרים).
graph(): which suras, portions, books and topics quote each other, computed from data/, so every page links to its neighbours."""
import re, math, html, collections

E = html.escape

SURA_TR = [None] + '''אל־פאתחה|אל־בקרה|אאל עמראן|אל־נסאא|אל־מאאדה|אל־אנעאם|אל־אעראף|אל־אנפאל|אל־תובה|-|-|-|אל־רעד|-|-|אל־נחל|אל־אסראא|אל־כהף|-|-|אל־אנביאא|אל־חג׳|אל־מואמנון|אל־נור|אל־פרקאן|אל־שעראא|אל־נמל|אל־קצץ|אל־ענכבות|אל־רום|-|אל־סג׳דה|אל־אחזאב|-|פאטר|-|אל־צאפאת|-|אל־זמר|ע׳אפר|פֻצלת|אל־שורא|אל־זח׳רף|אל־דח׳אן|אל־ג׳את׳יה|אל־אחקאף|-|אל־פתח|אל־חג׳ראת|-|אל־ד׳אריאת|אל־טור|אל־נג׳ם|אל־קמר|אל־רחמן|אל־ואקעה|אל־חדיד|אל־מג׳אדלה|אל־חשר|אל־ממתחנה|אל־צף|אל־ג׳מעה|אל־מנאפקון|אל־תע׳אבן|אל־טלאק|אל־תחרים|אל־מלכ|אל־קלם|אל־חאקה|אל־מעארג׳|-|אל־ג׳ן|אל־מזמל|אל־מדת׳ר|אל־קיאמה|אל־אנסאן|אל־מרסלאת|אל־נבא|אל־נאזעאת|עבס|אל־תכויר|אל־אנפטאר|אל־מטפפין|אל־אנשקאק|אל־ברוג׳|אל־טארק|אל־אעלא|אל־ע׳אשיה|אל־פג׳ר|אל־בלד|אל־שמס|אל־ליל|אל־צ׳חא|אל־שרח|אל־תין|אל־עלק|אל־קדר|אל־בינה|אל־זלזלה|אל־עאדיאת|אל־קארעה|אל־תכאת׳ר|אל־עצר|אל־המזה|אל־פיל|-|אל־מאעון|אל־כות׳ר|אל־כאפרון|אל־נצר|אל־מסד|אל־אח׳לאס|אל־פלק|אל־נאס'''.split('|')
assert len(SURA_TR) == 115

TORAH = ('בראשית', 'שמות', 'ויקרא', 'במדבר', 'דברים')
GEM = dict(zip('אבגדהוזחטיכלמנסעפצקרשת', list(range(1, 11)) + list(range(20, 101, 10)) + [200, 300, 400]))
GEM.update({'ך': 20, 'ם': 40, 'ן': 50, 'ף': 80, 'ץ': 90})


def sura_name(n, he):
    """('אל־אח׳לאס (הטוהר)') – the name for titles; without the translation where there is none."""
    tr = SURA_TR[n]
    return he if tr in (None, '-') else f'{tr} ({he})'


def _num(s):
    s = re.sub(r'[׳״"\']', '', s)
    return sum(GEM[c] for c in s) if s and all(c in GEM for c in s) else None


def trim(t, n):
    """At most n characters, ending at a sentence, else at a clause, else at a word – never with „…“."""
    t = re.sub(r'\s+', ' ', t or '').strip()
    if len(t) <= n:
        return t.rstrip(' .')
    for pat in (r'[.!?؟](?=\s)', r'(?:[,،:;؛]| [–—])(?=\s)'):
        ends = [m.start() for m in re.finditer(pat, t[:n + 1]) if m.start() >= n * 0.3]
        for e in reversed(ends):
            s = t[:e].rstrip()
            if all(s.count(a) == s.count(b) for a, b in ('()', '«»', '„“')) and s.count('״') % 2 == 0:
                return s
    s = t[:n].rsplit(' ', 1)[0]
    for a, b in ('()', '«»', '„“'):          # do not stop inside a bracket or a quotation
        if s.count(a) > s.count(b):
            s = s[:s.rindex(a)]
    return s.rstrip(' ,،:;؛–—-.')


def bible_refs(ref, books):
    """„בראשית מד, יח–לד; מה, ד“ → [(book, chapter, verse)] (the first verse of each part)"""
    out, book = [], None
    for part in re.split(r'\s*;\s*', re.sub(r'\([^)]*\)', '', ref or '')):
        b = next((x for x in books if part.startswith(x + ' ')), None)
        if b:
            book, part = b, part[len(b) + 1:]
        m = re.match(r"([א-ת׳״\"']+)(?:\s*,\s*([א-ת׳״\"']+))?", part)
        c = _num(m.group(1)) if m and book else None
        if c:
            out.append((book, c, (_num(m.group(2)) if m.group(2) else None) or 1))
    return out


def graph(J, meta, topics):
    """{route: {'a'|'b'|'n'|'c': [route, …]}} – the strongest links first."""
    nakh = [b['book'] for b in meta['nakh']]
    books = sorted(list(TORAH) + nakh, key=len, reverse=True)
    par = meta['parashot']

    def where(book, c, v):
        if book in nakh:
            return f'n/{nakh.index(book) + 1}'
        return next((f"b/{p['i']}" for p in par if p['book'] == book and tuple(p['from']) <= (c, v) <= tuple(p['to'])), None)

    W = collections.defaultdict(collections.Counter)     # route -> Counter(route)

    def tie(r1, r2):
        if r1 and r2 and r1 != r2:
            W[r1][r2] += 1; W[r2][r1] += 1

    qs = lambda s: {int(n) for n in re.findall(r'(?<![\d:])(\d{1,3}):\d', s or '') if 1 <= int(n) <= 114}
    for route, f in [(f"b/{p['i']}", f"torah/{p['i']:02d}.json") for p in par] + [(f'n/{k}', f'nakh/{k:02d}.json') for k in range(1, len(nakh) + 1)]:
        d = J(f)
        for x in d['parallels']:
            if 'קוראן' in (x.get('type') or ''):
                for n in qs(x.get('src')):
                    tie(route, f'a/{n}')
        for x in d.get('fromQuran') or []:      # the same rows as in the sura files: counted once, here
            if x.get('su'):
                tie(route, f"a/{int(x['su'])}")
    keys = {}                                             # topic -> what it quotes, for topic-to-topic likeness
    for t in topics:
        route, k = f"c/{t['code']}", collections.Counter()
        for s in J(f"topics/{t['code']}.json").get('sources') or []:
            if s.get('kind') == 'קוראן':
                for n, v in re.findall(r'(\d{1,3}):(\d+)', s.get('ref') or ''):
                    tie(route, f'a/{int(n)}'); k[f'q{n}:{v}'] += 1; k[f'q{n}'] += .3
                whole = re.match(r'קוראן (\d{1,3})(?![\d:])', s.get('ref') or '')      # a whole sura: „קוראן 112“
                if whole and 1 <= int(whole.group(1)) <= 114:
                    tie(route, f'a/{int(whole.group(1))}'); k[f'q{whole.group(1)}'] += 1
            elif s.get('kind') == 'מקרא':
                for b, c, v in bible_refs(s.get('ref'), books):
                    tie(route, where(b, c, v)); k[f'{b}{c}:{v}'] += 1; k[f'{b}{c}'] += .5
            elif s.get('ref'):
                k[s['ref']] += 1
        keys[route] = k
    df = collections.Counter(x for k in keys.values() for x in k)
    vec = {r: {x: c * math.log(len(keys) / df[x]) for x, c in k.items() if df[x] > 1} for r, k in keys.items()}
    norm = {r: math.sqrt(sum(c * c for c in v.values())) or 1 for r, v in vec.items()}
    grp = {f"c/{t['code']}": t.get('group') for t in topics}
    size = {f"c/{t['code']}": t.get('nsources') or 1 for t in topics}
    total = {r: sum(c.values()) for r, c in W.items()}
    out = {}
    for r in set(W) | set(vec):
        g = out[r] = {}
        for sec in 'abnc':
            near = [(n, c) for n, c in W[r].items() if n[0] == sec]
            if sum(c > 1 for _, c in near) >= 3:      # a single shared quotation is not enough where there are better links
                near = [(n, c) for n, c in near if c > 1]
            # many shared quotations first, with some preference for a page that is mostly about this one
            near.sort(key=lambda nc: (-nc[1] / (size.get(nc[0]) or total[nc[0]]) ** .3, nc[0]))
            g[sec] = [n for n, _ in near]
        if r[0] == 'c':
            sim = {o: sum(c * v.get(x, 0) for x, c in vec[r].items()) / norm[r] / norm[o] + (.03 if grp[o] == grp[r] else 0) for o, v in vec.items() if o != r}
            g['c'] = [o for o in sorted(sim, key=lambda o: (-sim[o], o)) if sim[o] > .05]
    return out


HEAD = {'c': ('נושאים קשורים', 'موضوعات ذات صلة'), 'a': ('סורות קשורות', 'سور ذات صلة'),
        'b': ('פרשות קשורות', 'فصول ذات صلة من التوراة'), 'n': ('ספרים קשורים בנביאים ובכתובים', 'أسفار ذات صلة من الأنبياء والكتب')}


def block(route, G, names, up='../', skip=(), limit=6):
    """„See also“ navigation at the foot of a page: names = {route: (he, ar)}."""
    parts = []
    for sec in ('abnc' if route[0] == 'c' else 'cabn'):
        rs = [r for r in (G.get(route) or {}).get(sec, []) if r in names][:limit]
        if not rs or sec in skip:
            continue
        he, ar = HEAD[sec]
        parts.append(f'<h2>{E(he)} · <span lang="ar">{E(ar)}</span></h2><ul class="rel">' + ''.join(
            f'<li><a href="{up}{r}.html"><span class="l-he">{E(names[r][0])}</span> <span class="l-ar" lang="ar">{E(names[r][1])}</span></a></li>' for r in rs) + '</ul>')
    return f'<nav class="related" aria-label="דפים קשורים · صفحات ذات صلة">{"".join(parts)}</nav>' if parts else ''
