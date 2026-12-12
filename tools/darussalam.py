# -*- coding: utf-8 -*-
"""Hebrew translation of the Quran by the Darussalam Association (Dar al-Salam Center, Jerusalem), via QuranEnc.com
(hebrew_darussalam, version 1.0.3, 22.8.2023). The site's default Hebrew translation of the Quran (owner, 12.12.2026).

QuranEnc's terms forbid changing, adding or deleting: the only thing removed is the verse number printed at the start
of each verse ("255 ", "23. ", "45"). No other change - semicolons, spelling and names stay as they are.

Source copy: $CORPORA/darussalam/hebrew_darussalam_v1.0.3.json (from github.com/risan/quran-json,
data/quranenc/hebrew_darussalam.json; QuranEnc itself is blocked from the cloud).

  build(corpora)          writes data/dar/<sura>.json  ({"<verse>": "<text>"}) and returns the verse dict
  convert(text, refs, qhe, dar)
                          given a Hebrew quotation of Quran verses in the site's own translation ("… (9) … (10)",
                          segments joined by "✦" and labelled "4:100: …"), returns the same quotation in Darussalam's
                          words, or None when it cannot be matched safely. A partial verse becomes the whole verse.
"""
import os, re, json, unicodedata

VERSION = '1.0.3'
FILE = f'darussalam/hebrew_darussalam_v{VERSION}.json'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NUM = re.compile(r'^\s*\d+\s*(?:[.,!]\s*)*')


def load(corpora):
    d = json.load(open(os.path.join(corpora, FILE), encoding='utf-8'))
    out = {}
    for su, lst in d.items():
        for x in lst:
            out[(int(x['chapter']), int(x['verse']))] = NUM.sub('', x['text'], count=1).strip()
    assert len(out) == 6236, len(out)
    return out


def build(corpora):
    dar = load(corpora)
    os.makedirs(os.path.join(ROOT, 'data', 'dar'), exist_ok=True)
    for su in range(1, 115):
        vs = {str(v): t for (s, v), t in sorted(dar.items()) if s == su}
        with open(os.path.join(ROOT, 'data', 'dar', f'{su:03d}.json'), 'w', encoding='utf-8') as f:
            json.dump(vs, f, ensure_ascii=False, separators=(',', ':'))
    return dar


LBL = re.compile(r'^\s*(?:קוראן\s+)?(\d{1,3}):(\d{1,3})(?:\s*[–-]\s*(\d{1,3}))?:\s+')
MARK = re.compile(r'\((\d{1,3})\)')


def toks(t):
    t = unicodedata.normalize('NFKD', t or '')
    t = re.sub(r'[֑-ׇ]', '', t)
    t = re.sub(r'\(\d+\)', ' ', t)
    return re.findall(r'[א-ת]+', t)


def _seg(seg, su, a, b, qhe, dar):
    lead = re.match(r'^\s*', seg).group(0)
    body = seg.strip()
    m = LBL.match(body)
    label = ''
    if m:
        su, a, b = int(m.group(1)), int(m.group(2)), int(m.group(3) or m.group(2))
        label, body = body[:m.end()], body[m.end():]
    if not su:
        return None
    marks = [int(x) for x in MARK.findall(body)]
    if marks:
        vs = sorted(set(marks))
        if a and not all(a - 1 <= v <= (b or a) + 1 for v in vs):
            return None
        withnum = True
    else:
        if not a or (b or a) - a > 12:
            return None
        vs = list(range(a, (b or a) + 1))
        withnum = len(vs) > 1
    if not all((su, v) in dar and (su, v) in qhe for v in vs):
        return None
    st, ours = toks(body), set(toks(' '.join(qhe[(su, v)] for v in vs)))
    if len(st) < 2 or sum(w in ours for w in st) / len(st) < 0.7:
        return None
    out = ' '.join(f'{dar[(su, v)]} ({v})' if withnum else dar[(su, v)] for v in vs)
    return lead + label + out


def convert(text, refs, qhe, dar):
    """refs: list of (sura, a, b) for the whole quotation (used when a segment has no label of its own)"""
    if not text:
        return None
    segs = text.split('✦')
    su = a = b = None
    if refs and (len(segs) == 1 or len({r[0] for r in refs}) == 1):
        su, a, b = refs[0][0], refs[0][1], refs[0][2]
        if len(refs) > 1 and len({r[0] for r in refs}) == 1 and len(segs) == 1:
            a, b = min(r[1] for r in refs), max(r[2] for r in refs)
    out, changed = [], False
    for sg in segs:
        r = _seg(sg, su, a, b, qhe, dar)
        if r is None:
            out.append(sg)
        else:
            out.append(r + (' ' if sg.endswith(' ') else ''))
            changed = True
    return '✦'.join(out) if changed else None
