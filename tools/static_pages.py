# -*- coding: utf-8 -*-
"""
Static, readable pages for search engines and link previews: one page per topic, Torah portion, sura and Nakh book,
written from the JSON files in data/. Each page holds the full texts in Hebrew and Arabic and links to the
interactive page inside the site. Also writes sitemap.xml and robots.txt.

The public address of the site is read from site.json at the repository root ({"url": "https://…/"}).
"""
import os, re, json, html, datetime
import og_cards

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
E = html.escape



def write_sitemap_txt():
    """sitemap.txt: the same addresses as sitemap.xml, one per line (a second sitemap for Search Console, 13.12.2026)."""
    sm = open(os.path.join(ROOT, 'sitemap.xml'), encoding='utf-8').read()
    with open(os.path.join(ROOT, 'sitemap.txt'), 'w', encoding='utf-8') as f:
        f.write(''.join(u + '\n' for u in re.findall(r'<loc>([^<]+)</loc>', sm)))

def site_url():
    try:
        return json.load(open(os.path.join(ROOT, 'site.json'), encoding='utf-8'))['url'].rstrip('/') + '/'
    except (OSError, KeyError, ValueError):
        return 'https://madrasat-al-iman.github.io/'


def gem(n):
    """Hebrew numeral (chapters up to 199)"""
    if n in (15, 16): return {15: 'טו', 16: 'טז'}[n]
    out = ''
    for v, ch in ((100, 'ק'), (90, 'צ'), (80, 'פ'), (70, 'ע'), (60, 'ס'), (50, 'נ'), (40, 'מ'), (30, 'ל'), (20, 'כ'), (10, 'י'), (9, 'ט'), (8, 'ח'), (7, 'ז'), (6, 'ו'), (5, 'ה'), (4, 'ד'), (3, 'ג'), (2, 'ב'), (1, 'א')):
        while n >= v:
            if n in (15, 16): return out + {15: 'טו', 16: 'טז'}[n]
            out += ch; n -= v
    return out


def _dar(o):
    """Darussalam is the default Hebrew translation of the Quran (owner, 12.12.2026): the build stores its wording of each
    quotation next to ours (textHeDar / qHeDar / heDar); the static pages show it."""
    if isinstance(o, list):
        for x in o: _dar(x)
    elif isinstance(o, dict):
        for a, b in (('textHe', 'textHeDar'), ('qHe', 'qHeDar'), ('he', 'heDar')):
            if o.get(b): o[a] = o[b]
        for v in o.values():
            if isinstance(v, (dict, list)): _dar(v)
    return o


def J(p):
    d = _dar(json.load(open(os.path.join(DATA, p), encoding='utf-8')))
    m = re.match(r'quran/(\d{3})\.json$', p)
    if m and os.path.exists(os.path.join(DATA, 'dar', m.group(1) + '.json')):
        dar = json.load(open(os.path.join(DATA, 'dar', m.group(1) + '.json'), encoding='utf-8'))
        for v in d['verses']:
            v['he'] = dar.get(str(v['v'])) or v['he']
    return d


DAR_HE = ('<p class="small">התרגום העברי של הקוראן: עמותת דארוסלאם, מרכז דאר אלסלאם בירושלים – גרסה 1.0.3, מתוך '
          '<a href="https://quranenc.com/he/browse/hebrew_darussalam">QuranEnc.com</a></p>')
DAR_AR = ('<p class="small" lang="ar">الترجمة العبرية لمعاني القرآن الكريم: جمعية دار السلام، مركز دار السلام في القدس – الإصدار 1.0.3، '
          'عن <a href="https://quranenc.com/he/browse/hebrew_darussalam">QuranEnc.com</a></p>')


def clip(t, n):
    t = re.sub(r'\s+', ' ', t or '').strip()
    return t if len(t) <= n else t[:n].rsplit(' ', 1)[0] + '…'


def para(t, lang=None, cls=''):
    if not t:
        return ''
    attr = f' lang="{lang}" dir="rtl"' if lang else ''
    return f'<p class="{cls}"{attr}>' + E(t).replace('\n', '<br>') + '</p>'


def two(he, ar, cls=''):
    if not he and not ar:
        return ''
    return f'<div class="two {cls}"><div class="col-he">{para(he)}</div><div class="col-ar ar" lang="ar">{para(ar)}</div></div>'


def dating(keys, D):
    keys = [k for k in (keys or []) if k in D]
    if not keys:
        return ''
    he = ' · '.join(f'{E(re.split(r", | [(]", D[k][0])[0])} – {E(D[k][2])}' for k in keys)
    ar = ' · '.join(f'{E(re.split(r"، | [(]", D[k][1])[0])} – {E(D[k][3])}' for k in keys)
    return f'<div class="dt"><span class="l-he"><b>תיארוך משוער:</b> {he}</span><span class="l-ar" lang="ar"><b>التأريخ التقريبي:</b> {ar}</span></div>'


def ar_first(html):
    """Public order: Arabic before Hebrew in bilingual labels and headings."""
    html = re.sub(r'<span class="l-he">((?:(?!</span>).)*)</span>(\s?)<span class="l-ar" lang="ar">((?:(?!</span>).)*)</span>',
                  r'<span class="l-ar" lang="ar">\3</span>\2<span class="l-he">\1</span>', html)
    html = re.sub(r'>([^<>]+?) · <span lang="ar">([^<]+)</span>', r'><span lang="ar">\2</span> · \1', html)
    html = html.replace('מדרשת האמונה <span class="sep">·</span> <span lang="ar">مدرسة الإيمان</span>',
                        '<span lang="ar">مدرسة الإيمان</span> <span class="sep">·</span> מדרשת האמונה')
    html = html.replace('מדרשת האמונה · مدرسة الإيمان', 'مدرسة الإيمان · מדרשת האמונה')
    return html


def fold(body):
    """Parallels and sources open on click (the heading stays visible; the full text is in the page for search engines)."""
    body = re.sub(r'<section class="(card|src)"((?: id="[^"]*")?)><h3>(.*?)</h3>', r'<details class="\1 fold"\2><summary class="card-h"><div><h3>\3</h3></div></summary><div class="cb">', body)
    return body.replace('</section>', '</div></details>')


SEC_AR = {'נושאים לעיון': 'موضوعات للتأمل', 'הקוראן ותפסיר עם הספר': 'القرآن وتفسير أهل الكتاب', 'התורה ופירוש האסלאם': 'التوراة وتفسير الإسلام',
          'נביאים וכתובים': 'الأنبياء والكتب', 'חדית׳': 'الحديث', 'נספחים': 'ملاحق', 'הגיליון השבועי': 'النشرة الأسبوعية'}


def ar_issues(n):
    """Arabic count of newsletter issues: 3–10 take the plural (SEO-007, Gemini 21.12.2026)."""
    return {1: 'عدد واحد', 2: 'عددان'}.get(n) or (f'{n} أعداد' if 3 <= n <= 10 else f'{n} عددًا')


OG_REQ = []   # og cards per content page (VIS-A item 3, 24.12.2026; tools/og_cards.py)


def page(site, route, title, title_ar, desc, body, crumbs, seo=None):
    hef = route.startswith(('b/', 'n/'))
    if og_cards.wanted(route):
        OG_REQ.append((route, title, title_ar, hef))
    body = fold(body)
    html = _page(site, route, title, title_ar, desc, body, crumbs, seo, hef)
    return html if hef else ar_first(html)


def _page(site, route, title, title_ar, desc, body, crumbs, seo, hef):
    """seo: (Hebrew, Arabic) search-phrase title for <title>/og:title; the page heading stays title/title_ar."""
    st, st_ar = seo or (title, title_ar)
    url = f'{site}{route}.html'
    app_url = f'{site}#/{route[:-6] if route.endswith("/index") else route}'
    if route == 'newsletter/index':
        app_url = f'{site}#/news'      # the app's archive route (SEO-008, Gemini 21.12.2026)
    coll = route.endswith('/index')
    bi = lambda he, ar: (f'{he} · {ar}' if hef else f'{ar} · {he}') if ar else he
    # bilingual BreadcrumbList names (SEO-007, Gemini 21.12.2026)
    ld_crumbs = [(n if k == 0 else bi(n, SEC_AR.get(n) or (title_ar if k == len(crumbs) - 1 else '')), u) for k, (n, u) in enumerate(crumbs)]
    og = f'{site}assets/og/{og_cards.name(route)}' if og_cards.wanted(route) else f'{site}assets/og-card.png'
    img = {"@type": "ImageObject", "url": og, "width": 1200, "height": 630}
    desc = clip(desc, 300)          # meta/og/JSON-LD description up to 300 characters, cut at a word boundary (TECH-002, 9.12.2026)
    org = {"@type": "Organization", "name": "מדרשת האמונה · مدرسة الإيمان", "url": site,
           "logo": {"@type": "ImageObject", "url": f'{site}assets/logo-192.png', "width": 192, "height": 192}}
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage" if coll else "Article", ("name" if coll else "headline"): clip(f'{st} · {st_ar}', 110), "inLanguage": ["he", "ar"], "url": url,
         "description": desc, "isPartOf": {"@type": "WebSite", "name": "מדרשת האמונה · مدرسة الإيمان", "url": site},
         "image": img, "dateModified": datetime.date.today().isoformat(),
         "author": org, "publisher": org, "mainEntityOfPage": {"@type": "WebPage", "@id": url}},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": k + 1, "name": n, "item": u} for k, (n, u) in enumerate(ld_crumbs)]}]}
    depth = route.count('/')
    up = '../' * depth
    return f"""<!DOCTYPE html>
<html lang="he" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{(E(st) + " · " + E(st_ar)) if hef else (E(st_ar) + " · " + E(st))} | מדרשת האמונה · مدرسة الإيمان</title>
<meta name="description" content="{E(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="{'website' if coll else 'article'}"><meta property="og:site_name" content="מדרשת האמונה · مدرسة الإيمان">
<meta property="og:title" content="{(E(st) + " · " + E(st_ar)) if hef else (E(st_ar) + " · " + E(st))}"><meta property="og:description" content="{E(desc)}">
<meta property="og:url" content="{url}"><meta property="og:image" content="{og}"><meta name="twitter:image" content="{og}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:alt" content="מדרשת האמונה · مدرسة الإيمان">
<meta property="og:locale" content="he_IL"><meta property="og:locale:alternate" content="ar_AR"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{up}favicon.ico" sizes="16x16 32x32 48x48"><link rel="icon" type="image/png" sizes="192x192" href="{up}assets/icon-192.png"><link rel="apple-touch-icon" href="{up}assets/apple-touch-icon.png">
<link rel="stylesheet" href="{up}assets/fonts.css"><link rel="stylesheet" href="{up}assets/style.css">
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head><body class="static{" he-first" if hef else ""}">
<header class="top"><div class="brand"><a href="{up}index.html" class="logo"><img src="{up}assets/logo-96.png" class="logo-img" width="40" height="40" alt="">מדרשת האמונה <span class="sep">·</span> <span lang="ar">مدرسة الإيمان</span></a></div>
<nav class="tabs"><a href="{up}c/index.html"><span class="l-he">נושאים לעיון</span><span class="l-ar" lang="ar">موضوعات للتأمل</span></a><a href="{up}a/index.html"><span class="l-he">הקוראן ותפסיר עם הספר</span><span class="l-ar" lang="ar">القرآن وتفسير أهل الكتاب</span></a><a href="{up}b/index.html"><span class="l-he">התורה ופירוש האסלאם</span><span class="l-ar" lang="ar">التوراة وتفسير الإسلام</span></a><a href="{up}n/index.html"><span class="l-he">נביאים וכתובים</span><span class="l-ar" lang="ar">الأنبياء والكتب</span></a><a href="{up}h/index.html"><span class="l-he">חדית׳</span><span class="l-ar" lang="ar">الحديث</span></a><a href="{up}x/index.html"><span class="l-he">נספחים</span><span class="l-ar" lang="ar">ملاحق</span></a></nav></header>
<main class="page">
<div class="crumbs">{' · '.join(f'<a href="{E(u)}">{E(n)}</a>' for n, u in crumbs[:-1])}</div>
<h1><span class="l-he">{E(title)}</span><span class="l-ar" lang="ar">{E(title_ar)}</span></h1>
<p><a class="btn primary" href="{E(app_url)}"><span class="l-he">לתצוגה המלאה באתר (חיפוש, השמעה, שיתוף)</span><span class="l-ar" lang="ar">إلى العرض الكامل في الموقع</span></a></p>
{body}
<p><a class="btn" href="{E(app_url)}"><span class="l-he">לתצוגה המלאה באתר</span><span class="l-ar" lang="ar">إلى العرض الكامل في الموقع</span></a></p>
</main>
<footer class="foot">{((DAR_HE + DAR_AR) if hef else (DAR_AR + DAR_HE)) if route.startswith(('a/', 'b/', 'n/', 'c/')) and not route.endswith('/index') else ''}<p>מדרשת האמונה — מאגר דו־לשוני של מקבילות בין המקרא, חז״ל, הקוראן והחדית׳ · <span lang="ar">مدرسة الإيمان — قاعدة بيانات ثنائية اللغة للتوازيات</span></p><p><a href="https://docs.google.com/forms/d/e/1FAIpQLSe1PneLa7cO6eKE2X4e95ls7tM-3C8emGgp_rlZvDlTSaRG2w/viewform">הרשמה לגיליון השבועי · <span lang="ar">الاشتراك في النشرة الأسبوعية</span></a></p><p>צור קשר · <span lang="ar">تواصل معنا</span>: <a href="mailto:madrasataliman@gmail.com" dir="ltr">madrasataliman@gmail.com</a> · <a href="{up}index.html#/contact">כל דרכי הקשר ומאמרי אורח · <span lang="ar">كلّ طرق التواصل ومقالات الضيوف</span></a></p><p class="social-row"><span class="social"><a href="https://www.facebook.com/profile.php?id=61596889471323" target="_blank" rel="noopener" title="Facebook" aria-label="Facebook"><img src="{up}assets/icons/facebook.svg" width="20" height="20" alt="Facebook"></a><a href="https://www.instagram.com/madrasataliman/" target="_blank" rel="noopener" title="Instagram" aria-label="Instagram"><img src="{up}assets/icons/instagram.svg" width="20" height="20" alt="Instagram"></a><a href="https://x.com/madrasataliman" target="_blank" rel="noopener" title="X" aria-label="X"><img src="{up}assets/icons/x.svg" width="20" height="20" alt="X"></a><a href="https://t.me/madrasat_al_iman" target="_blank" rel="noopener" title="Telegram" aria-label="Telegram"><img src="{up}assets/icons/telegram.svg" width="20" height="20" alt="Telegram"></a><a href="https://whatsapp.com/channel/0029VbDmLGZLdQeVpyVroX2V" target="_blank" rel="noopener" title="WhatsApp" aria-label="WhatsApp"><img src="{up}assets/icons/whatsapp.svg" width="20" height="20" alt="WhatsApp"></a></span></p></footer>
</body></html>
"""


def build(sura_he, nakh_ar):
    site = site_url()
    meta = J('meta.json')
    D = meta.get('dating', {})
    home = ('מדרשת האמונה · مدرسة الإيمان', site)
    pages = []   # (route, html)

    # topics
    for t in J('themes.json')['topics']:
        d = J(f"topics/{t['code']}.json")
        body = [f'<h2>עיקר ההשוואה · <span lang="ar">خلاصة المقارنة</span></h2>', two(d.get('summary'), d.get('summaryAr')),
                dating((d.get('dt') or {}).get('summary'), D)]
        if d.get('sources'):
            body.append(f'<h2>המקורות במלואם · <span lang="ar">نصوص المصادر كاملة</span> ({len(d["sources"])})</h2>')
            for s in d['sources']:
                body.append(f'<section class="src"><h3><span class="l-he">{E(s.get("ref") or "")}</span> '
                            f'<span class="l-ar" lang="ar">{E(s.get("refAr") or "")}</span></h3>'
                            f'{two(s.get("he"), s.get("ar"))}{two(s.get("note"), s.get("noteAr"), "note")}{dating(s.get("dt"), D)}</section>')
        for k, he, ar in (('jewish', 'חז״ל ומקורות יהודיים', 'الحكماء والمصادر اليهودية'), ('nt', 'ברית חדשה וספרות חיצונית', 'العهد الجديد والأدب الخارجي'),
                          ('deepen', 'העמקת הדמיון והשוני', 'تعميق أوجه الشبه والاختلاف')):
            if d.get(k):
                body.append(f'<h2>{he} · <span lang="ar">{ar}</span></h2>{two(d.get(k), d.get(k + "Ar"))}{dating((d.get("dt") or {}).get(k), D)}')
        if d.get('question') or d.get('questionAr'):
            body.append(f'<h2>שאלות ללימוד משותף · <span lang="ar">أسئلة للدراسة المشتركة</span></h2>{two(d.get("question"), d.get("questionAr"))}')
        rel = [x.strip() for x in re.split(r';', d.get('related') or '') if re.match(r'\s*[NS]\d+', x)]
        if rel:
            body.append('<h2>נושאים קשורים · <span lang="ar">موضوعات ذات صلة</span></h2><ul class="rel">' + ''.join(
                f'<li><a href="{E(r.split()[0])}.html">{E(r)}</a></li>' for r in rel) + '</ul>')
        desc = clip(d.get('summary'), 160) + ' · ' + clip(d.get('summaryAr'), 110)
        route = f"c/{t['code']}"
        pages.append((route, page(site, route, d['title'], d.get('titleAr') or '', desc, '\n'.join(body),
                                  [home, ('נושאים לעיון', f'{site}c/index.html'), (d['title'], f'{site}{route}.html')],
                                  (f"{d['title']}: בין התורה לקוראן", f"{d['titleAr']}: بين التوراة والقرآن" if d.get('titleAr') else ''))))

    # Torah portions
    for p in meta['parashot']:
        d = J(f"torah/{p['i']:02d}.json")
        P = d['parasha']
        ar_name = re.sub(r'\s*\(.*?\)', '', P.get('nameAr') or '')
        by = {}
        for x in d['parallels']:
            by.setdefault((x['c'], x['v']), []).append(x)
        body = []
        for v in d['verses']:
            body.append(f'<div class="vrow" id="v-{v["c"]}-{v["v"]}"><div class="he"><span class="num">{v["c"]}:{v["v"]}</span>{E(v["he"])}</div><div class="ar" lang="ar">{E(v["ar"])}</div></div>')
            for x in by.get((v['c'], v['v']), []):
                body.append(f'<section class="card" id="p-{E(x.get("id") or "")}"><h3>{E(x.get("ref") or "")} ⇄ {E(x.get("src") or "")}</h3>'
                            f'{two(x.get("textHe"), x.get("textAr"))}{two(x.get("note"), x.get("noteAr"), "note")}{dating(x.get("dt"), D)}</section>')
        if d.get('bc2') and d['bc2'].get('he'):     # BC2 box (owner 25.11.2026)
            b2 = d['bc2']
            body.append('<section class="bc2"><h2><span class="l-he">נקודות דמיון ושוני</span><span class="l-ar" lang="ar">أوجه الشبه والاختلاف</span></h2><ul>'
                        + ''.join(f'<li>{two(h, (b2["ar"][k] if k < len(b2["ar"]) else ""))}</li>' for k, h in enumerate(b2['he'])) + '</ul>'
                        + (('<p><span class="l-he">נושאים קשורים:</span><span class="l-ar" lang="ar">موضوعات ذات صلة:</span> '
                            + ' · '.join(f'<a href="{site}c/{E(t["code"])}.html">{E(t["he"])} · <span lang="ar">{E(t["ar"])}</span></a>' for t in b2['topics']) + '</p>') if b2.get('topics') else '')
                        + '</section>')
        us = [u for u in d.get('units') or [] if u.get('name')]
        u0 = next((u for u in us if u.get('type') == 'סיפור'), us[0] if us else None)
        ctx_he = f" ({u0['name']})" if u0 else ''
        ctx_ar = f" ({u0['nameAr']})" if u0 and u0.get('nameAr') else ''
        uhe = '، '.join(u['name'] for u in us[:4]).replace('،', ',')
        uar = '، '.join(u['nameAr'] for u in us[:4] if u.get('nameAr'))
        chs = f"{P['book']} {gem(P['from'][0])}" + (f"–{gem(P['to'][0])}" if P['to'][0] != P['from'][0] else '')
        desc = (f"{chs} – פרשת {P['name']}: נוסח המסורה ותרגום ון־דייק, עם {len(d['parallels'])} מקבילות מן הקוראן ומן החדית׳"
                + (f" ({uhe})" if uhe else '') + f" · {P.get('bookAr') or ''} – برشا {ar_name}" + (f" ({uar})" if uar else ''))
        route = f"b/{p['i']}"
        pages.append((route, page(site, route, f"פרשת {P['name']}", f"برشا {ar_name}", desc, '\n'.join(body),
                                  [home, ('התורה ופירוש האסלאם', f'{site}b/index.html'), (f"פרשת {P['name']}", f'{site}{route}.html')],
                                  (f"פרשת {P['name']}{ctx_he} בקוראן ובחדית׳", f"برشا «{ar_name}»{ctx_ar} في القرآن والحديث"))))

    # suras
    for s in meta['suras']:
        d = J(f"quran/{s['n']:03d}.json")
        by = {}
        for x in d['parallels']:
            by.setdefault(int(x.get('b') or x.get('a') or 1), []).append(x)
        body = []
        for v in d['verses']:
            body.append(f'<div class="vrow" id="v-{v["v"]}"><div class="he"><span class="num">{v["v"]}</span>{E(v["he"] or "")}</div><div class="ar q-text" lang="ar">{E(v["ar"] or "")} ﴿{v["v"]}﴾</div></div>')
            for x in by.get(v['v'], []):
                body.append(f'<section class="card"><h3>{s["n"]}:{x.get("a")} ⇄ {E(x.get("ref") or "")}</h3>'
                            f'{two(x.get("srcHe"), x.get("srcAr"))}{two(x.get("note"), x.get("noteAr"), "note")}{dating(x.get("dt"), D)}</section>')
        he_name = sura_he[s['n']]
        cnt = {}
        for x in d['parallels']:
            b = ' '.join((x.get('ref') or '').replace(',', ' ').split()[:2])
            if b and not re.search(r'[A-Za-z\d]', b): cnt[b] = cnt.get(b, 0) + 1
        books = sorted(cnt, key=lambda b: -cnt[b])
        main = ('. מקבילות עיקריות: ' + ' · '.join(books[:3])) if books else ''
        desc = f"סורה {s['n']} ({he_name}) בערבית ובתרגום עברי, עם {s['parallels']} מקבילות מן המקרא ומספרות חז״ל{main} · سورة {d['name']} مع التوازيات من المقرا وأدب الحكماء"
        route = f"a/{s['n']}"
        pages.append((route, page(site, route, f"סורה {s['n']}: {he_name}", f"سورة {d['name']}", desc, '\n'.join(body),
                                  [home, ('הקוראן ותפסיר עם הספר', f'{site}a/index.html'), (f"סורה {s['n']}", f'{site}{route}.html')],
                                  (f"סורת {he_name} ({s['n']}) והמקבילות בתורה ובחז״ל", f"سورة {d['name']} في ضوء التوراة وأدب الحكماء"))))

    # Nakh books
    for k, b in enumerate(meta['nakh'], 1):
        d = J(f"nakh/{k:02d}.json")
        body = []
        for x in sorted(d['parallels'] + d.get('fromQuran', []), key=lambda x: (x['c'] or 0, x['v'] or 0)):
            src = x.get('src') or (f"קוראן {x['su']}:{x['a']}" if 'su' in x else '')
            body.append(f'<section class="card"><h3>{E(x.get("ref") or "")} ⇄ {E(src)}</h3>{two(x.get("bibleHe"), x.get("bibleAr"))}'
                        f'{two(x.get("textHe") or x.get("qHe"), x.get("textAr") or x.get("qAr"))}{two(x.get("note"), x.get("noteAr"), "note")}{dating(x.get("dt"), D)}</section>')
        desc = f"{b['book']}: {b['count']} מקבילות מן הקוראן ומן החדית׳, בנוסח המקור ובתרגום · {nakh_ar.get(b['book'], '')}: توازيات من القرآن والحديث"
        route = f"n/{k}"
        pages.append((route, page(site, route, b['book'], nakh_ar.get(b['book'], ''), desc, '\n'.join(body),
                                  [home, ('נביאים וכתובים', f'{site}n/index.html'), (b['book'], f'{site}{route}.html')],
                                  (f"{b['book']} בקוראן ובחדית׳", f"{nakh_ar.get(b['book'], '')} في القرآن والحديث"))))

    # translated hadith, one page per collection (only hadith that have a Hebrew translation)
    COLL_FULL = {'בוח׳ארי': ('צחיח אל־בוח׳ארי', 'صحيح البخاري'), 'מוסלם': ('צחיח מוסלם', 'صحيح مسلم'), 'תרמד׳י': ('סונן א־תרמד׳י', 'سنن الترمذي'),
                 'אבו דאוד': ('סונן אבו דאוד', 'سنن أبي داود'), 'נסאאי': ('סונן א־נסאאי', 'سنن النسائي'), 'אבן מאג׳ה': ('סונן אבן מאג׳ה', 'سنن ابن ماجه'),
                 'מאלכ': ('אל־מֻוַטַּא של מאלכ', 'موطأ مالك'), 'דארמי': ('סונן א־דארמי', 'سنن الدارمي')}
    for c in meta.get('hadith', []):
        if not c.get('translated'):
            continue
        d = J(f"hadith/{c['i']:02d}.json")
        he_full, ar_full = COLL_FULL.get(d['collection'], (d['collection'], ''))
        items = [x for x in d['items'] if x.get('he')]
        body = [f'<p><span class="l-he">{len(items)} חדית׳ מתוך {E(he_full)} שתורגמו לעברית במיזם, בנוסח הערבי המלא ובתרגום עברי חדש. '
                f'הנוסח הערבי לפי sunnah.com.</span> <span class="l-ar" lang="ar">{len(items)} حديثًا من {E(ar_full)} تُرجمت إلى العبرية في المشروع، بالنص العربي الكامل مع ترجمة عبرية جديدة. النص العربي حسب sunnah.com.</span></p>']
        for x in items:
            book = f' · {E(x["book"])}' if x.get('book') else ''
            book_ar = f' · {E(x["bookAr"])}' if x.get('bookAr') else ''
            body.append(f'<section class="card" id="h-{E(str(x["n"]))}"><h3><span class="l-he">{E(he_full)} {E(str(x["n"]))}{book}</span> '
                        f'<span class="l-ar" lang="ar">{E(ar_full)} {E(str(x["n"]))}{book_ar}</span></h3>{two(x.get("he"), x.get("ar"))}</section>')
        desc = (f"{len(items)} חדית׳ מתוך {he_full} בנוסח הערבי ובתרגום עברי חדש – מאגר המקבילות בין הקוראן, החדית׳, המקרא וספרות חז״ל"
                f" · {len(items)} حديثًا من {ar_full} بالنص العربي مع ترجمة عبرية جديدة")
        route = f"h/{c['i']}"
        pages.append((route, page(site, route, he_full, ar_full, desc, '\n'.join(body),
                                  [home, ('חדית׳', f'{site}h/index.html'), (he_full, f'{site}{route}.html')],
                                  (f"{he_full}: חדית׳ בתרגום עברי", f"{ar_full}: أحاديث مع ترجمة عبرية"))))

    # appendices (disputes, twin roots, pearls, historical crossroads)
    try:
        js = open(os.path.join(ROOT, 'assets', 'app.js'), encoding='utf-8').read()
        m = re.search(r'const HDR_AR = \{(.*?)\};', js, re.S)
        HDR_AR = dict(re.findall(r"'([^']+)': '([^']*)'", m.group(1))) if m else {}
        m = re.search(r'const APP_AR = \{(.*?)\};', js, re.S)
        APP_AR = dict(re.findall(r"(\w+): '([^']*)'", m.group(1))) if m else {}
    except OSError:
        HDR_AR, APP_AR = {}, {}
    AR_OF = {'משמעות ומראי מקום ביהדות': 'משמעות ביהדות – ערבית', 'משמעות ומראי מקום באסלאם': 'משמעות באסלאם – ערבית',
             'נקודת המפגש והמשמעות הרעיונית': 'נקודת המפגש – ערבית', 'העמדה הקלאסית ביהדות (ומראי מקום)': 'העמדה ביהדות – ערבית',
             'העמדה הקלאסית באסלאם (ומראי מקום)': 'העמדה באסלאם – ערבית', 'שורש הפער התיאולוגי / הפרשני': 'שורש הפער – ערבית',
             'מפתח ללימוד מכבד בחברותא': 'מפתח ללימוד – ערבית', 'המקור היהודי (עברית)': 'המקור היהודי – ערבית',
             'מוקד ההשפעה והדיאלוג ההדדי': 'מוקד ההשפעה – ערבית'}
    is_ar = lambda t: bool(re.search(r'[\u0600-\u06FF]', t or ''))
    APX_DESC = {'pearls': ('אמרות קצרות ומפתיעות שבהן חז״ל והחדית׳ אומרים כמעט אותו דבר, עם מראי מקום ובשתי השפות',
                           'أقوال قصيرة مدهشة يقول فيها الحكماء والحديث الشيءَ نفسه تقريبًا، مع المراجع وباللغتين'),
                'roots': ('מונחי יסוד בעברית ובערבית מאותו שורש שמי, ומשמעותם ביהדות ובאסלאם', 'مصطلحات أساسية بالعبرية والعربية من الجذر السامي نفسه ومعناها في اليهودية والإسلام'),
                'disputes': ('מחלוקות היסוד בין היהדות לאסלאם, בהגינות ובכבוד: העמדה הקלאסית של כל צד ומפתח ללימוד משותף',
                             'الخلافات الأساسية بين اليهودية والإسلام بإنصاف واحترام: الموقف الكلاسيكي لكل طرف ومفتاح للدراسة المشتركة'),
                'crossroads': ('צומתי מפגש היסטוריים בין יהודים למוסלמים: תקופות, מרכזים, דמויות וחיבורים',
                               'ملتقيات تاريخية بين اليهود والمسلمين: حقب ومراكز وشخصيات ومؤلفات')}
    apx = J('appendices.json')
    for slug, t in apx.items():
        H = t['headers']
        has_code = H[0] == 'קוד'
        st = 1 if has_code else 0
        arcol = lambda j: H.index(AR_OF.get(H[j], H[j] + ' – ערבית')) if AR_OF.get(H[j], H[j] + ' – ערבית') in H else -1
        t_ar = st + 1 if has_code and (is_ar(H[st + 1]) or H[st + 1] == 'המונח בערבית') else arcol(st)
        skip = {st, t_ar} | {j for j, h in enumerate(H) if h.endswith(' – ערבית') or is_ar(h) or 'אימות' in h}
        if has_code:
            skip.add(0)
        body = []
        for r in t['rows']:
            code = r[0] if has_code else ''
            head = (f'<span class="l-he">{E(code + " · " if code else "")}{E(r[st] or "")}</span> '
                    f'<span class="l-ar" lang="ar">{E(r[t_ar] or "") if t_ar >= 0 else ""}</span>')
            fields = []
            for j, h in enumerate(H):
                if j in skip or j >= len(r) or not r[j]:
                    continue
                a = arcol(j)
                lab = f'<p class="muted small"><b><span class="l-he">{E(h)}</span> <span class="l-ar" lang="ar">{E(HDR_AR.get(h, ""))}</span></b></p>'
                fields.append(lab + two(r[j], r[a] if 0 <= a < len(r) else ''))
            body.append(f'<section class="card"{f" id={chr(34)}{E(code)}{chr(34)}" if code else ""}><h3>{head}</h3>{"".join(fields)}</section>')
        dhe, dar = APX_DESC.get(slug, (t['title'], APP_AR.get(slug, '')))
        route = f'x/{slug}'
        title_ar = APP_AR.get(slug, '')
        pages.append((route, page(site, route, t['title'], title_ar, f'{dhe} ({len(t["rows"])}) · {dar}', '\n'.join(body),
                                  [home, ('נספחים', f'{site}x/index.html'), (t['title'], f'{site}{route}.html')],
                                  (f"{t['title']} – בין היהדות לאסלאם", f"{title_ar} – بين اليهودية والإسلام"))))

    # section index pages + prev/next between pages (TECH-001, Gemini 7.12.2026; Claude 9.12.2026)
    def pager(sec, keys, names):
        for n, (k, nm) in enumerate(zip(keys, names)):
            route = f'{sec}/{k}'
            i = next(j for j, (r, _) in enumerate(pages) if r == route)
            prv = f'<a rel="prev" href="{keys[n - 1]}.html">→ {E(names[n - 1])}</a>' if n > 0 else ''
            nxt = f'<a rel="next" href="{keys[n + 1]}.html">{E(names[n + 1])} ←</a>' if n + 1 < len(keys) else ''
            up_ = f'<a href="index.html">{E(SECN[sec][0])} · <span lang="ar">{E(SECN[sec][1])}</span></a>'
            nav = f'<nav class="pager" aria-label="ניווט · تنقّل"><p>{" · ".join(x for x in (prv, up_, nxt) if x)}</p></nav>\n'
            pages[i] = (route, pages[i][1].replace('\n</main>', '\n' + nav + '</main>', 1))
    SECN = {'c': ('נושאים לעיון', 'موضوعات للتأمل'), 'a': ('הקוראן ותפסיר עם הספר', 'القرآن وتفسير أهل الكتاب'),
            'b': ('התורה ופירוש האסלאם', 'التوراة وتفسير الإسلام'), 'n': ('נביאים וכתובים', 'الأنبياء والكتب'),
            'h': ('חדית׳', 'الحديث'), 'x': ('נספחים', 'ملاحق')}
    par = meta['parashot']
    pager('b', [str(p['i']) for p in par], [f"פרשת {p['name']}" for p in par])
    pager('a', [str(x['n']) for x in meta['suras']], [f"סורה {x['n']}: {sura_he[x['n']]}" for x in meta['suras']])
    pager('n', [str(k) for k, _ in enumerate(meta['nakh'], 1)], [b['book'] for b in meta['nakh']])
    # prev/next also in topics, hadith collections and appendices (SEO-008, Gemini 21.12.2026)
    have = {r for r, _ in pages}
    tps = [t for t in J('themes.json')['topics'] if f"c/{t['code']}" in have]
    gord = list(dict.fromkeys(t.get('group') or '' for t in tps))
    tps.sort(key=lambda t: gord.index(t.get('group') or ''))
    pager('c', [t['code'] for t in tps], [f"{t['code']} · {t['title']}" for t in tps])
    hs = [c for c in meta.get('hadith', []) if c.get('translated') and f"h/{c['i']}" in have]
    pager('h', [str(c['i']) for c in hs], [COLL_FULL.get(c['collection'], (c['collection'], ''))[0] for c in hs])
    xs = [k for k in apx if f'x/{k}' in have]
    pager('x', xs, [apx[k]['title'] for k in xs])
    li = lambda href, he, ar: f'<li><a href="{E(href)}"><span class="l-he">{E(he)}</span> <span class="l-ar" lang="ar">{E(ar)}</span></a></li>'
    topics = J('themes.json')['topics']
    groups = {}
    for t in topics:
        groups.setdefault(t.get('group') or '', []).append(t)
    LST = {
        'c': (''.join(f'<h2>{E(g)}</h2><ul class="rel">' + ''.join(li(f"{t['code']}.html", f"{t['code']} · {t['title']}", t.get('titleAr') or '') for t in ts) + '</ul>'
                      for g, ts in groups.items()), len(topics),
              f'{len(topics)} נושאים לעיון, ובכל אחד מקורות מן המקרא, חז״ל, הקוראן והחדית׳ במלואם, בעברית ובערבית',
              f'{len(topics)} موضوعًا للتأمل، في كلٍّ منها نصوص من المقرا وأدب الحكماء والقرآن والحديث كاملةً بالعبرية والعربية'),
        'b': (''.join(f'<h2>{E(bk)}</h2><ul class="rel">' + ''.join(li(f"{p['i']}.html", f"פרשת {p['name']} ({p['parallels']})", f"برشا {re.sub(r'[ ]*[(].*?[)]', '', p.get('nameAr') or '')}") for p in par if p['book'] == bk) + '</ul>'
                      for bk in dict.fromkeys(p['book'] for p in par)), len(par),
              f'{len(par)} פרשות השבוע, בנוסח המסורה ובתרגום ון־דייק, עם המקבילות מן הקוראן ומן החדית׳',
              f'{len(par)} برشا (الفصول الأسبوعية من التوراة) بالنص الماسوري وترجمة فان دايك، مع التوازيات من القرآن والحديث'),
        'a': ('<ul class="rel">' + ''.join(li(f"{x['n']}.html", f"סורה {x['n']}: {sura_he[x['n']]} ({x['parallels']})", f"سورة {x['name']}") for x in meta['suras']) + '</ul>', len(meta['suras']),
              'כל 114 הסורות בערבית ובתרגום עברי, עם המקבילות מן המקרא ומספרות חז״ל',
              'سور القرآن الـ114 بالعربية مع ترجمة عبرية، ومع التوازيات من المقرا وأدب الحكماء'),
        'n': ('<ul class="rel">' + ''.join(li(f"{k}.html", f"{b['book']} ({b['count']})", nakh_ar.get(b['book'], '')) for k, b in enumerate(meta['nakh'], 1)) + '</ul>', len(meta['nakh']),
              'ספרי הנביאים והכתובים, עם המקבילות מן הקוראן ומן החדית׳', 'أسفار الأنبياء والكتب، مع التوازيات من القرآن والحديث'),
        'h': ('<ul class="rel">' + ''.join(li(f"{c['i']}.html", COLL_FULL.get(c['collection'], (c['collection'], ''))[0] + f" ({c['translated']})", COLL_FULL.get(c['collection'], ('', ''))[1])
                                          for c in meta.get('hadith', []) if c.get('translated')) + '</ul>', sum(1 for c in meta.get('hadith', []) if c.get('translated')),
              'אוספי החדית׳ שתורגמו לעברית במיזם, בנוסח הערבי המלא ובתרגום עברי חדש', 'مجموعات الحديث التي تُرجمت إلى العبرية في المشروع، بالنص العربي الكامل مع ترجمة عبرية جديدة'),
        'x': ('<ul class="rel">' + ''.join(li(f"{slug}.html", f"{t['title']} ({len(t['rows'])})", APP_AR.get(slug, '')) for slug, t in apx.items()) + '</ul>', len(apx),
              'נספחים: מחלוקות יסוד, שורשים תאומים, פנינים מקבילות וצומתי מפגש היסטוריים', 'ملاحق: الخلافات الأساسية، والجذور التوأم، ولآلئ متوازية، وملتقيات تاريخية'),
    }
    for sec in 'cabnhx':
        body, cnt, dhe, dar = LST[sec]
        he, ar = SECN[sec]
        route = f'{sec}/index'
        pages.append((route, page(site, route, he, ar, f'{dhe} · {dar}', f'<p><span class="l-he">{E(dhe)}.</span> <span class="l-ar" lang="ar">{E(dar)}.</span></p>\n' + body,
                                  [home, (he, f'{site}{route}.html')], (he, ar))))

    # newsletter archive as a static section page (TECH-004, Gemini 20.12.2026): crawlers ignore #/news
    try:
        nl = sorted(json.load(open(os.path.join(ROOT, 'newsletter', 'index.json'), encoding='utf-8')), key=lambda n: n['date'], reverse=True)
    except (OSError, ValueError):
        nl = []
    if nl:
        he, ar = 'הגיליון השבועי', 'النشرة الأسبوعية'
        dhe, dar = f'ארכיון הגיליון השבועי – {len(nl)} גיליונות', f'أرشيف النشرة الأسبوعية – {ar_issues(len(nl))}'
        body = '<ul class="rel">' + ''.join(li(os.path.basename(n['url']), f"{'.'.join(reversed(n['date'].split('-')))} · {n.get('title') or ''}", n.get('titleAr') or '') for n in nl) + '</ul>'
        route = 'newsletter/index'
        pages.append((route, page(site, route, he, ar, f'{dhe} · {dar}', f'<p><span class="l-he">{E(dhe)}.</span> <span class="l-ar" lang="ar">{E(dar)}.</span></p>\n' + body,
                                  [home, (he, f'{site}{route}.html')], (he, ar))))

    today = datetime.date.today().isoformat()
    old_mod = {}
    try:
        old_mod = dict(re.findall(r'<loc>([^<]+)</loc><lastmod>([^<]+)</lastmod>', open(os.path.join(ROOT, 'sitemap.xml'), encoding='utf-8').read()))
    except OSError:
        pass
    have = og_cards.ensure(OG_REQ)          # pages whose card could not be rendered keep the site-wide card
    for i, (route, h) in enumerate(pages):
        if og_cards.wanted(route) and route not in have:
            pages[i] = (route, h.replace(f'assets/og/{og_cards.name(route)}', 'assets/og-card.png'))
    nodate = lambda t: re.sub(r'"dateModified": "[^"]*"', '', t)
    mods = {}
    for route, h in pages:
        p = os.path.join(ROOT, route + '.html')
        os.makedirs(os.path.dirname(p), exist_ok=True)
        try:
            old = open(p, encoding='utf-8').read()
        except OSError:
            old = None
        prev = old_mod.get(f'{site}{route}.html')
        if old is not None and prev and nodate(old) == nodate(h):
            mods[route] = prev          # unchanged: keep the file and its date
            continue
        mods[route] = today
        with open(p, 'w', encoding='utf-8') as f:
            f.write(h)
    with open(os.path.join(ROOT, 'sitemap.xml'), 'w', encoding='utf-8') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        f.write(f'  <url><loc>{site}</loc><lastmod>{today}</lastmod></url>\n')
        f.write(''.join(f'  <url><loc>{site}{r}.html</loc><lastmod>{mods[r]}</lastmod></url>\n' for r, _ in pages))
        try:    # archived weekly newsletters (tools/newsletter_page.py)
            for n in json.load(open(os.path.join(ROOT, 'newsletter', 'index.json'), encoding='utf-8')):
                f.write(f'  <url><loc>{site}{n["url"]}</loc><lastmod>{min(n["date"], today)}</lastmod></url>\n')  # no future lastmod
        except (OSError, ValueError, KeyError):
            pass
        f.write('</urlset>\n')
    write_sitemap_txt()
    with open(os.path.join(ROOT, 'robots.txt'), 'w', encoding='utf-8') as f:
        f.write(f'User-agent: *\nAllow: /\nSitemap: {site}sitemap.xml\nSitemap: {site}sitemap.txt\n')
    return len(pages)
