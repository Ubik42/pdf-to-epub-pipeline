"""Text coverage check: every text block of the input EPUB must appear in the SBP source.

Usage: python scripts/sbp_coverage.py <input.epub> <sbp_source_dir> [--skip GLOB ...] [--strip REGEX] [--show 15]

Compares normalised text (whitespace removed, half-width CJK-context punctuation folded to full width,
"..." folded to "……", kana note markers kept) of each block element (p, h1–h6, li, dt, dd, td, th,
figcaption, caption) in the input spine documents against the whole SBP output. Blocks the map removes on
purpose (boilerplate, ads, editor notes) will be reported as missing: review them and list the documents with
--skip. Exit code 1 when any non-skipped block is missing.
"""
import argparse
import fnmatch
import html
import json
import re
import sys
import zipfile
from pathlib import Path

from lxml import etree

BLOCK = re.compile(r'<(p|h[1-6]|li|dt|dd|td|th|figcaption|caption)\b[^>]*>(.*?)</\1>', re.S)
FOLD = str.maketrans({',': '，', ';': '；', ':': '：', '?': '？', '!': '！', '(': '（', ')': '）',
                      '　': '', ' ': ''})


STRIP = None


def norm(t):
    t = html.unescape(re.sub(r'<[^>]+>', '', t))
    if STRIP:
        t = STRIP.sub('', t)
    t = re.sub(r'\s+', '', t).translate(FOLD)
    return t.replace('...', '……').replace('。。。', '……')


def spine(z):
    c = etree.fromstring(z.read('META-INF/container.xml'))
    opf_path = c.xpath('//*[local-name()="rootfile"]/@full-path')[0]
    opf = etree.fromstring(z.read(opf_path))
    base = opf_path.rsplit('/', 1)[0] + '/' if '/' in opf_path else ''
    items = {i.get('id'): i.get('href') for i in opf.iter('{http://www.idpf.org/2007/opf}item')}
    out = []
    for r in opf.iter('{http://www.idpf.org/2007/opf}itemref'):
        href = items.get(r.get('idref'))
        if href:
            out.append(re.sub(r'[^/]+/\.\./', '', base + href))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('epub', type=Path)
    ap.add_argument('source', type=Path)
    ap.add_argument('--skip', nargs='*', default=[])
    ap.add_argument('--show', type=int, default=15)
    ap.add_argument('--json', type=Path)
    ap.add_argument('--strip', help='regex of characters the map removes on purpose (e.g. decorative bars)')
    a = ap.parse_args()
    global STRIP
    STRIP = re.compile(a.strip) if a.strip else None
    out = norm(''.join(p.read_text(encoding='utf-8') for p in sorted(a.source.glob('*.xhtml'))))
    total, missing, skipped = 0, [], 0
    with zipfile.ZipFile(a.epub) as z:
        names = set(z.namelist())
        for doc in spine(z):
            if doc not in names:
                continue
            s = z.read(doc).decode('utf-8', 'replace')
            body = s[s.find('<body'):] if '<body' in s.lower() else s
            for _, inner in BLOCK.findall(body):
                t = norm(inner)
                if not t:
                    continue
                if any(fnmatch.fnmatch(doc, g) for g in a.skip):
                    skipped += 1
                    continue
                total += 1
                if t not in out:
                    missing.append({'doc': doc, 'text': t[:80]})
    print(f'blocks {total}, missing {len(missing)}, skipped {skipped}')
    for m in missing[:a.show]:
        print(f"  {m['doc']}: {m['text']}")
    if a.json:
        a.json.write_text(json.dumps({'blocks': total, 'skipped': skipped, 'missing': missing},
                                     ensure_ascii=False, indent=1), encoding='utf-8')
    return 1 if missing else 0


if __name__ == '__main__':
    sys.exit(main())
