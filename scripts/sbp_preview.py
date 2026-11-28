"""Preview build: SBP source -> html-book reading pages, for checking the SBP pilot.

Usage: python scripts/sbp_preview.py --job jobs/<id>.toml [--source DIR] [--out DIR]
Default: work/<id>/source -> work/<id>/temp/sbp-preview. Shell, nav and pager come from build_html.py;
content styling comes only from templates/sbp-theme/sbp.css (semantic selectors).
This is a preview builder for migration step 3, not yet the delivery builder.
"""
import argparse
import html
import shutil
import tomllib
from pathlib import Path

from lxml import etree

import build_html as B  # consumes --job
import sbp_lint as L

XH = L.XH
EP_TYPE = L.EP_TYPE
DPUB_ROLE = {'chapter': 'doc-chapter', 'introduction': 'doc-introduction', 'acknowledgments': 'doc-acknowledgments',
             'glossary': 'doc-glossary', 'index': 'doc-index', 'footnote': 'doc-footnote', 'endnote': 'doc-endnote',
             'noteref': 'doc-noteref', 'pagebreak': 'doc-pagebreak', 'sidebar': 'complementary',
             'subtitle': 'doc-subtitle', 'credit': 'doc-credit', 'epigraph': 'doc-epigraph', 'part': 'doc-part',
             'preface': 'doc-preface', 'foreword': 'doc-foreword', 'appendix': 'doc-appendix',
             'bibliography': 'doc-bibliography', 'endnotes': 'doc-endnotes', 'afterword': 'doc-afterword'}


def q(t):
    return f'{{{XH}}}{t}'


def page_of(fn):
    return fn.rsplit('.', 1)[0] + '.html'


def prepare(top):
    n = 0
    for el in top.iter():
        if not isinstance(el.tag, str):
            continue
        for t in L.types(el):
            if t in DPUB_ROLE and not el.get('role'):
                el.set('role', DPUB_ROLE[t])
        if 'pagebreak' in L.types(el):
            el.set('aria-label', el.get('title'))
            del el.attrib['title']
        href = el.get('href')
        if href and '.xhtml' in href and not href.startswith(('http:', 'https:')):
            el.set('href', href.replace('.xhtml', '.html'))
        if L.local(el) == 'img':
            el.set('loading', 'lazy')
            el.set('decoding', 'async')
    for sec in top.iter(q('section')):
        h = L.Linter.own_heading(sec)
        if h is not None and not h.get('id'):
            n += 1
            h.set('id', f'sbp-h{n}')


def serialize(el):
    import re
    s = etree.tostring(el, encoding='unicode', method='html')
    return re.sub(r'\s+xmlns(:\w+)?="[^"]*"', '', s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--source', type=Path)
    ap.add_argument('--out', type=Path)
    a = ap.parse_args()
    src = a.source or B.WORK / 'source'
    out = a.out or B.WORK / 'temp' / 'sbp-preview'
    meta = tomllib.loads((src / 'book.toml').read_text(encoding='utf-8'))
    out.mkdir(parents=True, exist_ok=True)
    for p in out.iterdir():
        shutil.rmtree(p) if p.is_dir() else p.unlink()
    (out / 'assets').mkdir()
    shutil.copytree(src / 'images', out / 'images')
    delivered = B.WORK / 'exports' / 'html-front' / 'assets'
    for f in ('reader.css', 'reader.js'):
        shutil.copy2(delivered / f if (delivered / f).exists() else B.TEMPLATES / f, out / 'assets' / f)
    shutil.copy2(B.ROOT / 'templates' / 'sbp-theme' / 'sbp.css', out / 'assets' / 'sbp.css')
    pages = []
    for fn in meta['book']['spine']:
        tree = etree.parse(str(src / fn))
        top = tree.find(f'{q("body")}/{q("section")}')
        prepare(top)
        h1 = top.find(f'.//{q("h1")}')
        num = h1.find(f'.//{q("span")}[@class="sbp-num"]') if h1 is not None else None
        label = num.xpath('string()').strip() if num is not None else ''
        title = tree.findtext(f'.//{q("title")}') or fn
        if num is not None:
            title = h1.xpath('string()').strip()[len(label):].strip()
        heads = []
        for sec in top.findall(q('section')):
            h = L.Linter.own_heading(sec)
            if h is not None:
                heads.append({'id': h.get('id'), 'text': ' '.join(h.xpath('string()').split())})
        kind = 'preserve' if 'sbp-original' in (top.get('class') or '') else 'translate'
        pages.append({'file': fn.replace('book-index', 'Index') if fn == 'book-index.xhtml' else fn,
                      'page': page_of(fn), 'label': label, 'title': title, 'heads': heads,
                      'content': serialize(top), 'kind': kind})
    B.write_pages(out, pages)
    for p in out.glob('*.html'):  # add the SBP theme after reader.css
        s = p.read_text(encoding='utf-8')
        p.write_text(s.replace('<link rel="stylesheet" href="assets/reader.css">',
                               '<link rel="stylesheet" href="assets/reader.css">\n'
                               '<link rel="stylesheet" href="assets/sbp.css">'), encoding='utf-8')
    print(len(pages), 'pages ->', out)


if __name__ == '__main__':
    main()
