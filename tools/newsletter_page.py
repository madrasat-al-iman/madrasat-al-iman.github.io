"""פרסום גיליון שבועי שנשלח – דף עצמאי בארכיון האתר.

שימוש:
  python3 tools/newsletter_page.py <sent_body.html> <YYYY-MM-DD> "<כותרת בעברית>" "<العنوان بالعربية>"
  python3 tools/newsletter_page.py --langs newsletter/*.html   # מתג השפה (ערבית/עברית/שתיהן) לדפים קיימים; רץ גם בכל בנייה

הקלט: גוף ה־HTML של המייל כפי שנשלח בפועל (מתיקיית „נשלח“).
הפלט: newsletter/<date>.html, שורה ב־newsletter/index.json (החדש ראשון, בלי כפילות), ושורה ב־sitemap.xml.
הדף לא יכיל שום כתובת מייל: כל כתובת נמחקת, ושורות ההסרה במייל מוחלפות בקישור להרשמה ולארכיון.
"""
import datetime
import html, json, os, re, sys, urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
E = html.escape


def site_url():
    try:
        return json.load(open(os.path.join(ROOT, 'site.json'), encoding='utf-8'))['url'].rstrip('/') + '/'
    except Exception:
        return 'https://madrasat-al-iman.github.io/'


def clean(body):
    # Gmail sometimes wraps links: https://www.google.com/url?q=<target>&source=gmail...
    def unwrap(m):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(html.unescape(m.group(1))).query).get('q')
        return 'href="' + E(q[0]) + '"' if q else m.group(0)
    body = re.sub(r'href="(https://www\.google\.com/url\?[^"]+)"', unwrap, body)
    # mailto links and any e-mail address
    body = re.sub(r'<a[^>]+href="mailto:[^"]*"[^>]*>(.*?)</a>', r'\1', body, flags=re.S)
    body = re.sub(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}', '', body)
    # quoted reply / gmail signature wrappers, if any
    body = re.sub(r'<div class="gmail_quote.*$', '', body, flags=re.S)
    # unsubscribe lines are for e-mail readers only
    body = re.sub(r'وصلتك هذه النشرة[^<]*<br\s*/?>', '', body)
    body = re.sub(r'קיבלת את הגיליון[^<]*<br\s*/?>', '', body)
    return body.strip()

AR, HE = re.compile('[؀-ۿ]'), re.compile('[֐-׿]')
SEP = re.compile(r'(\s+[·—]\s+)')
SWITCH = '<link rel="stylesheet" href="../assets/newsletter.css"><script src="../assets/newsletter.js" defer></script><meta name="nl-langs" content="1">'


def _mark_text(t):
    """Bilingual text outside any lang="…" element → spans per language, separators marked (for the language switch)."""
    if not (AR.search(t) or HE.search(t)) and not SEP.fullmatch(t):
        return t
    parts = SEP.split(t)
    ar_digits = any(re.fullmatch(r'\s*[٠-٩]+\s*', p) for p in parts)
    out = []
    for k, p in enumerate(parts):
        if k % 2:
            out.append(f'<span class="nl-sep">{p}</span>')
        elif AR.search(p) and not HE.search(p):
            out.append(f'<span data-l="ar">{p}</span>')
        elif HE.search(p) and not AR.search(p):
            out.append(f'<span data-l="he">{p}</span>')
        elif ar_digits and re.fullmatch(r'\s*\d+\s*', p):
            out.append(f'<span data-l="he">{p}</span>')
        else:
            out.append(p)
    return ''.join(out)


def langify(page):
    """Adds the Arabic / Hebrew / both switch to an archived newsletter page (idempotent)."""
    if 'name="nl-langs"' in page:
        return page
    head, body = page.split('<body', 1)
    out, stack = [], []
    for m in re.finditer(r'<!--.*?-->|<[^>]+>|[^<]+', '<body' + body, re.S):
        x = m.group(0)
        if x.startswith('<!--'):
            out.append(x); continue
        if x.startswith('</'):
            tag = x[2:-1].strip().lower()
            while stack:
                t, _ = stack.pop()
                if t == tag:
                    break
            out.append(x); continue
        if x.startswith('<'):
            tag = re.match(r'<\s*([a-zA-Z0-9]+)', x)
            if tag and not x.endswith('/>') and tag.group(1).lower() not in ('br', 'img', 'meta', 'link', 'hr', 'input'):
                stack.append((tag.group(1).lower(), bool(re.search(r'\slang="', x))))
            out.append(x); continue
        inside = any(l for _, l in stack) or any(t in ('script', 'style', 'title') for t, _ in stack)
        out.append(x if inside else _mark_text(x))
    return head.replace('</head>', SWITCH + '\n</head>', 1) + ''.join(out)


def _clip(t, n=300):
    t = re.sub(r'\s+', ' ', t).strip()
    return t if len(t) <= n else t[:n].rsplit(' ', 1)[0] + '…'


def seo(page, date, title_he, title_ar):
    """SEO for an archived newsletter page (Gemini SEO-002/TECH-002, 9.12.2026; idempotent): description cut at a word
    boundary without the interface lines, Article JSON-LD, og:image size and an <h1> (visually hidden: the e-mail has its own heading)."""
    if 'name="nl-seo" content="3"' in page:
        return page
    site = site_url()
    url = f'{site}newsletter/{date}.html'
    d = '.'.join(reversed(date.split('-')))
    body = page.split('<body', 1)[1]
    text = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<(script|style)[^>]*>.*?</\1>|<[^>]+>', ' ', body, flags=re.S))).strip()
    k = text.find('לקריאה ולשיתוף באתר')
    rest = text[k + len('לקריאה ולשיתוף באתר'):] if k >= 0 else ''
    rest = re.sub(r'^[\s·\d٠-٩]+', '', rest)
    desc = _clip(f'{title_ar} · {title_he} – النشرة الأسبوعية · הגיליון השבועי, {d}. {rest}', 300)
    org = {"@type": "Organization", "name": "מדרשת האמונה · مدرسة الإيمان", "url": site,
           "logo": {"@type": "ImageObject", "url": f'{site}assets/logo-192.png', "width": 192, "height": 192}}
    # v2 (SEO-005, 17.12.2026): @graph with a BreadcrumbList (home → archive → issue), headline cut at a word boundary
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "Article", "headline": _clip(f'{title_ar} · {title_he}', 110), "inLanguage": ["ar", "he"],
         "datePublished": date, "url": url, "mainEntityOfPage": {"@type": "WebPage", "@id": url}, "description": desc,
         "image": {"@type": "ImageObject", "url": f'{site}assets/og-card.png', "width": 1200, "height": 630}, "author": org, "publisher": org},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "مدرسة الإيمان · מדרשת האמונה", "item": site},
            {"@type": "ListItem", "position": 2, "name": "النشرة الأسبوعية · הגיליון השבועי", "item": f'{site}newsletter/index.html'},
            {"@type": "ListItem", "position": 3, "name": f'{title_ar} · {title_he}', "item": url}]}]}
    # v3 (TECH-004, 21.12.2026): breadcrumb item 2 is the static archive newsletter/index.html
    tag = f'<meta name="nl-seo" content="3"><script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>'
    if re.search(r'name="nl-seo" content="[12]"', page):   # pages from v1/v2: only the JSON-LD changes
        return re.sub(r'<meta name="nl-seo" content="[12]"><script type="application/ld\+json">.*?</script>', lambda m: tag, page, count=1, flags=re.S)
    page = re.sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{E(desc)}">', page, count=1)
    page = re.sub(r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{E(desc)}">', page, count=1)
    page = page.replace('assets/og-card.png">', 'assets/og-card.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">', 1)
    page = page.replace('</head>', tag + '\n</head>', 1)
    h1 = (f'<h1 style="position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap">'
          f'<span lang="ar">{E(title_ar)}</span> · <span lang="he">{E(title_he)}</span> – {d}</h1>')
    page = re.sub(r'(<body[^>]*>)', r'\1\n' + h1.replace('\\', '\\\\'), page, count=1)
    return page


def related(page):
    """Links from an archived issue to the static pages of the portion, suras and topics it cites (24.12.2026): the issue's own links
    lead into the app (#/b/12/49:1), which search engines read as the home page. The names come from those pages' headings. Idempotent."""
    page = re.sub(r'<!--nl-rel-->.*?<!--/nl-rel-->\n?', '', page, flags=re.S)
    items = []
    for r in dict.fromkeys(f'{a}/{b}' for a, b in re.findall(r'href="[^"]*#/([abcnhx])/([A-Za-z]?[A-Za-z0-9]+)', page)):
        try:
            h1 = re.search(r'<h1>(.*?)</h1>', open(os.path.join(ROOT, r + '.html'), encoding='utf-8').read(), re.S).group(1)
        except (OSError, AttributeError):
            continue
        ar, he = re.search(r'lang="ar">(.*?)</span>', h1), re.search(r'class="l-he">(.*?)</span>', h1)
        if ar and he:
            items.append(f'<a href="../{r}.html" style="color:#1f2a44"><span data-l="ar">{ar.group(1)}</span><span class="nl-sep"> · </span><span data-l="he">{he.group(1)}</span></a>')
    items.append('<a href="index.html" style="color:#1f2a44"><span data-l="ar">كل أعداد النشرة</span><span class="nl-sep"> · </span><span data-l="he">כל הגיליונות</span></a>')
    block = ('<!--nl-rel--><nav dir="rtl" style="max-width:680px;margin:0 auto 16px;padding:0 18px;text-align:center;font-family:Arial,sans-serif;font-size:14px;line-height:1.9;color:#555">'
             '<b><span data-l="ar">المصادر في الموقع</span><span class="nl-sep"> · </span><span data-l="he">המקורות באתר</span></b><br>' + '<br>'.join(items) + '</nav><!--/nl-rel-->\n')
    k = page.rfind('<p dir="rtl" style="max-width:680px')
    return page[:k] + block + page[k:] if k >= 0 else page


def meta_fix(page):
    """TECH-008 (Gemini 27.12.2026; idempotent): the archive link goes to the static archive, twitter:image and og:image:alt."""
    page = re.sub(r'(<nav class="nlnav"[^>]*>(?:(?!</nav>).)*?)<a href="\.\./index\.html#/news">', r'\1<a href="index.html">', page, count=1, flags=re.S)
    if 'name="twitter:image"' not in page:
        page = re.sub(r'(<meta property="og:image" content="([^"]*)">)', lambda m: m.group(1) + f'<meta name="twitter:image" content="{m.group(2)}">', page, count=1)
    if 'og:image:alt' not in page:
        t = re.search(r'<meta property="og:title" content="([^"]*)">', page)
        if t:
            page = page.replace('<meta name="twitter:image"', f'<meta property="og:image:alt" content="{t.group(1)}"><meta name="twitter:image"', 1)
    return page


def seo_retrofit():
    idx = json.load(open(os.path.join(ROOT, 'newsletter', 'index.json'), encoding='utf-8'))
    for n in idx:
        p = os.path.join(ROOT, n['url'])
        if not os.path.exists(p):
            continue
        t = open(p, encoding='utf-8').read()
        u = meta_fix(related(seo(t, n['date'], n['title'], n['titleAr'])))
        if u != t:
            open(p, 'w', encoding='utf-8').write(u)
            print('seo:', p)


def main(src, date, title_he, title_ar):
    site = site_url()
    body = clean(open(src, encoding='utf-8').read())
    route = f'newsletter/{date}.html'
    url = site + route
    d = '.'.join(reversed(date.split('-')))
    t_full = f'{title_ar} · {title_he}'
    text = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', body))).strip()
    desc = text[:220]
    page = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(t_full)} | مدرسة الإيمان · מדרשת האמונה</title>
<meta name="description" content="{E(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="article"><meta property="og:site_name" content="מדרשת האמונה · مدرسة الإيمان">
<meta property="og:title" content="{E(t_full)}"><meta property="og:description" content="{E(desc)}">
<meta property="og:url" content="{url}"><meta property="og:image" content="{site}assets/og-card.png">
<meta property="og:locale" content="ar_AR"><meta property="og:locale:alternate" content="he_IL"><meta name="twitter:card" content="summary_large_image">
<meta property="article:published_time" content="{date}">
<link rel="icon" href="../favicon.ico" sizes="16x16 32x32 48x48"><link rel="icon" type="image/png" sizes="192x192" href="../assets/icon-192.png"><link rel="apple-touch-icon" href="../assets/apple-touch-icon.png">
<link rel="stylesheet" href="../assets/fonts.css">
<style>body{{margin:0;background:#f7f3ea;color:#222}} .nlnav{{max-width:680px;margin:0 auto;padding:14px 18px 0;font-family:Arial,sans-serif;font-size:14px;display:flex;gap:14px;flex-wrap:wrap;justify-content:space-between}} .nlnav a{{color:#1f2a44}} img{{max-width:100%;height:auto}}</style>
</head><body>
<nav class="nlnav" dir="rtl"><a href="../index.html">مدرسة الإيمان · מדרשת האמונה</a><a href="../index.html#/news">أرشيف النشرات · ארכיון הגיליונות</a></nav>
{body}
<p dir="rtl" style="max-width:680px;margin:0 auto 30px;padding:0 18px;text-align:center;font-family:Arial,sans-serif;font-size:13px;color:#555">
<a href="../index.html#/news" style="color:#1f2a44;font-weight:bold">للاشتراك في النشرة الأسبوعية · להרשמה לגיליון השבועי</a> · {d}</p>
</body></html>
"""
    page = meta_fix(related(seo(langify(page), date, title_he, title_ar)))
    assert '@' not in re.sub(r'<style>.*?</style>|<script type="application/ld\+json">.*?</script>', '', page, flags=re.S), 'e-mail address left in page'
    assert not re.search(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}', page), 'e-mail address left in page'
    os.makedirs(os.path.join(ROOT, 'newsletter'), exist_ok=True)
    open(os.path.join(ROOT, route), 'w', encoding='utf-8').write(page)

    ip = os.path.join(ROOT, 'newsletter', 'index.json')
    try:
        idx = json.load(open(ip, encoding='utf-8'))
    except Exception:
        idx = []
    idx = [x for x in idx if x.get('date') != date]
    idx.append({'date': date, 'title': title_he, 'titleAr': title_ar, 'url': route})
    idx.sort(key=lambda x: x['date'], reverse=True)
    json.dump(idx, open(ip, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    sp = os.path.join(ROOT, 'sitemap.xml')
    if os.path.exists(sp):
        sm = open(sp, encoding='utf-8').read()
        if url not in sm:
            lastmod = min(date, datetime.date.today().isoformat())   # the issue's Shabbat may be in the future
            sm = sm.replace('</urlset>', f'  <url><loc>{url}</loc><lastmod>{lastmod}</lastmod></url>\n</urlset>')
            open(sp, 'w', encoding='utf-8').write(sm)
        tp = os.path.join(ROOT, 'sitemap.txt')
        if os.path.exists(tp) and url not in open(tp, encoding='utf-8').read():
            open(tp, 'a', encoding='utf-8').write(url + '\n')
    print(url)


def retrofit(paths):
    for p in paths:
        t = open(p, encoding='utf-8').read()
        n = langify(t)
        if n != t:
            open(p, 'w', encoding='utf-8').write(n)
            print('langs:', p)


if __name__ == '__main__':
    if sys.argv[1:2] == ['--langs']:
        retrofit(sys.argv[2:])
    elif sys.argv[1:2] == ['--seo']:
        seo_retrofit()
    else:
        main(*sys.argv[1:5])
