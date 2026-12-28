#!/usr/bin/env python3
"""בדיקה טכנית זולה לאתר מדרשת האמונה (בלי רשת, בלי מודל). מקור: ג׳מיני (W2, 7.12.2026); הוכנס ונבדק בידי Claude, 9.12.2026.

שימוש: python3 tools/site_audit.py <תיקיית האתר> [--out site-audit.md]
בודק: מפת אתר מול קבצים, קישורים ועוגנים פנימיים שבורים, title/description/
canonical/og:image/h1/lang, כפילויות title ו-description, JSON-LD תקין, גודל עמודים, עמודים יתומים.
"""
import json, os, re, sys, subprocess, datetime
from collections import defaultdict
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse, unquote

BASE = "https://madrasat-al-iman.github.io/"
SECTIONS = ("", "a", "b", "c", "n", "x", "h", "newsletter", "guest", "catalog")


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = None; self._in_title = False
        self.meta = {}; self.canonical = None; self.lang = None
        self.ids = set(); self.hrefs = []; self.h1 = 0
        self.ld = []; self._in_ld = False; self._buf = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a: self.ids.add(a["id"])
        if "name" in a and tag == "a": self.ids.add(a["name"])
        if tag == "html": self.lang = a.get("lang")
        elif tag == "title": self._in_title = True; self._buf = []
        elif tag == "meta":
            k = a.get("name") or a.get("property")
            if k: self.meta[k] = a.get("content", "")
        elif tag == "link" and a.get("rel") == "canonical": self.canonical = a.get("href")
        elif tag == "a" and a.get("href"): self.hrefs.append(a["href"])
        elif tag == "h1": self.h1 += 1
        elif tag == "script" and a.get("type") == "application/ld+json":
            self._in_ld = True; self._buf = []

    def handle_endtag(self, tag):
        if tag == "title" and self._in_title:
            self.title = "".join(self._buf).strip(); self._in_title = False
        elif tag == "script" and self._in_ld:
            self.ld.append("".join(self._buf)); self._in_ld = False

    def handle_data(self, d):
        if self._in_title or self._in_ld: self._buf.append(d)


def main():
    root = sys.argv[1]
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else None
    pages = {}
    for sec in SECTIONS:
        d = os.path.join(root, sec)
        if not os.path.isdir(d): continue
        for f in os.listdir(d):
            if f.endswith(".html") and not f.startswith("google"):
                rel = (sec + "/" if sec else "") + f
                p = Page(); p.feed(open(os.path.join(d, f), encoding="utf-8").read())
                p.size = os.path.getsize(os.path.join(d, f)); pages[rel] = p

    sm = open(os.path.join(root, "sitemap.xml"), encoding="utf-8").read()
    sm_urls = re.findall(r"<loc>([^<]+)</loc>", sm)
    sm_rel = {u.replace(BASE, "") or "index.html" for u in sm_urls}
    issues = defaultdict(list)

    for r in sorted(sm_rel - set(pages)):
        issues["ב-sitemap ואין קובץ (404)"].append(r)
    for r in sorted(set(pages) - sm_rel):
        issues["עמוד שלא נמצא ב-sitemap"].append(r)

    titles, descs = defaultdict(list), defaultdict(list)
    for rel, p in pages.items():
        if not p.title: issues["בלי title"].append(rel)
        else: titles[p.title].append(rel)
        dsc = p.meta.get("description", "")
        if not dsc: issues["בלי meta description"].append(rel)
        else: descs[dsc].append(rel)
        if len(dsc) > 320: issues["description ארוך מ-320 תווים"].append(f"{rel} ({len(dsc)})")
        if not p.canonical: issues["בלי canonical"].append(rel)
        elif p.canonical.replace(BASE, "") not in (rel, rel.replace("index.html", "")):
            issues["canonical מצביע לכתובת אחרת"].append(f"{rel} → {p.canonical}")
        if not p.meta.get("og:image"): issues["בלי og:image"].append(rel)
        # local og:image / twitter:image must exist on disk (TECH-007, Gemini 27.12.2026)
        for k in ("og:image", "twitter:image"):
            u = p.meta.get(k, "")
            if u.startswith(BASE) and not os.path.exists(os.path.join(root, unquote(urlparse(u).path.lstrip("/")))):
                issues[f"{k} שאין לו קובץ"].append(f"{rel} → {u}")
        if not p.lang: issues["בלי lang ב-html"].append(rel)
        if p.h1 != 1: issues["מספר h1 שונה מ-1"].append(f"{rel} ({p.h1})")
        if "noindex" in p.meta.get("robots", ""): issues["noindex"].append(rel)
        for blob in p.ld:
            try: json.loads(blob)
            except Exception as e: issues["JSON-LD לא תקין"].append(f"{rel}: {e}")
            # local addresses in JSON-LD (image, logo) must exist on disk (TECH-003, Gemini 20.12.2026)
            for u in re.findall(r'"(?:url|contentUrl)": "(' + re.escape(BASE) + r'[^"#]+\.(?:png|jpe?g|svg|webp|ico))"', blob):
                if not os.path.exists(os.path.join(root, unquote(u[len(BASE):]))):
                    issues["כתובת תמונה ב-JSON-LD שאין לה קובץ"].append(f"{rel} → {u}")
        if p.size > 300_000: issues["עמוד מעל 300KB"].append(f"{rel} ({p.size // 1024}KB)")

        for h in p.hrefs:
            u = urlparse(urljoin(BASE + rel, h))
            if u.netloc != urlparse(BASE).netloc or u.scheme not in ("http", "https"): continue
            path = unquote(u.path.lstrip("/")) or "index.html"
            if path.endswith("/"): path += "index.html"
            target = os.path.join(root, path)
            if not os.path.exists(target):
                issues["קישור פנימי שבור"].append(f"{rel} → {h}")
            elif u.fragment and path in pages and u.fragment not in pages[path].ids \
                    and not u.fragment.startswith(("/", "!", "q=", "s=")):
                issues["עוגן (#) שלא קיים בעמוד היעד"].append(f"{rel} → {h}")

    # internal linking: a page that no other HTML page links to (only the sitemap) = orphan page
    inbound = defaultdict(int)
    for rel, p in pages.items():
        seen = set()
        for h in p.hrefs:
            u = urlparse(urljoin(BASE + rel, h))
            if u.netloc != urlparse(BASE).netloc: continue
            q = unquote(u.path.lstrip("/")) or "index.html"
            if q != rel and q in pages: seen.add(q)
        for q in seen: inbound[q] += 1
    by_sec = defaultdict(lambda: [0, 0])
    for rel in pages:
        if rel == "index.html" or rel.startswith("guest/"): continue   # newsletter/ is checked too (TECH-007, 27.12.2026)
        sec = rel.split("/")[0]; by_sec[sec][1] += 1
        if inbound[rel] == 0:
            by_sec[sec][0] += 1; issues["עמוד יתום (אין אליו קישור מעמוד HTML אחר)"].append(rel)
    home_links = sum(1 for q in pages if q != "index.html" and inbound[q] and any(
        (unquote(urlparse(urljoin(BASE, h)).path.lstrip("/")) == q) for h in pages["index.html"].hrefs)) \
        if "index.html" in pages else 0

    for t, rs in titles.items():
        if len(rs) > 1: issues["title כפול"].append(f"{len(rs)} עמודים: {', '.join(rs[:5])}")
    for t, rs in descs.items():
        if len(rs) > 1: issues["description כפול"].append(f"{len(rs)} עמודים: {', '.join(rs[:5])}")

    try:
        commit = subprocess.run(["git", "-C", root, "log", "-1", "--format=%h %cd", "--date=format:%Y-%m-%d %H:%M"],
                                capture_output=True, text=True, timeout=10).stdout.strip() or "לא ידוע"
    except Exception:
        commit = "לא ידוע"
    lines = [f"# בדיקה טכנית – {len(pages)} עמודי HTML, {len(sm_urls)} כתובות ב-sitemap", "",
             f"נוצר: {datetime.datetime.now():%Y-%m-%d %H:%M} · commit האתר: {commit}", "",
             f"קישורים מדף הבית לדפים סטטיים: {home_links}",
             "עמודים יתומים לפי מדור: " + " · ".join(f"{s}: {o}/{n}" for s, (o, n) in sorted(by_sec.items())), ""]
    if not issues: lines.append("לא נמצאו בעיות.")
    for k, v in sorted(issues.items(), key=lambda kv: -len(kv[1])):
        lines.append(f"## {k} – {len(v)}")
        lines += [f"- {x}" for x in v[:25]]
        if len(v) > 25: lines.append(f"- …ועוד {len(v) - 25}")
        lines.append("")
    text = "\n".join(lines)
    if out: open(out, "w", encoding="utf-8").write(text)
    print(text)


if __name__ == "__main__":
    main()
