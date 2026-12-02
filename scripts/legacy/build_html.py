"""Build the default static HTML reading edition (templates/html-book) for an EPUB/XHTML-sourced book.

Usage: python scripts/build_html.py --job jobs/<id>.toml [--allow-partial]
Book home text: work/<id>/editing/front.html ({{toc}} and {{first}} placeholders).

Inputs: archived source EPUB (extracted), extraction/units.json, editing/imported/*.json.
Output: exports/html-front/ (index.html, one page per spine document, assets/, images/).
Only documents with imported translations are built unless --allow-partial is given.
"""
import argparse
import copy
import hashlib
import html
import json
import re
import shutil
import sys
from pathlib import Path

from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # current shared modules (book_job, epub_translation, html_shell)
ROOT = Path(__file__).resolve().parents[2]
from book_job import load_job
from epub_translation import translated_documents
import html_shell as H
JOB, WORK = load_job()
TEMPLATES = ROOT / 'templates' / 'html-book'
XH = 'http://www.w3.org/1999/xhtml'
EP = 'http://www.idpf.org/2007/ops'
BOOK_TITLE = JOB.get('short_title') or JOB['title'].split('（')[0]
FIXED_TITLES = {'title.xhtml': '书名页', 'copyright.xhtml': '版权页（原文）', 'ack.xhtml': '致谢',
                'contributors.xhtml': '作者简介', 'abbreviation.xhtml': '术语表', 'Index.xhtml': '索引'}


def q(tag):
    return f'{{{XH}}}{tag}'


def page_name(xhtml):
    stem = xhtml.rsplit('.', 1)[0]
    # The book's Index.xhtml would collide with the home index.html on case-insensitive disks.
    return 'book-index.html' if stem.lower() == 'index' else stem + '.html'


def clean_tree(body):
    for el in list(body.iter()):
        if not isinstance(el.tag, str):
            continue
        etype = el.get(f'{{{EP}}}type')
        if etype == 'pagebreak':
            for attr in list(el.attrib):
                if attr != 'id':
                    del el.attrib[attr]
            el.set('class', 'pb')
            el.text = None
        if etype == 'backlink':
            el.tag = q('span')
            for attr in list(el.attrib):
                del el.attrib[attr]
            el.set('class', 'fn-num')
        if el.tag == q('span') and el.get('class') == 'line-break':
            parent = el.getparent()
            prev = el.getprevious()
            if el.tail:
                if prev is not None:
                    prev.tail = (prev.tail or '') + el.tail
                else:
                    parent.text = (parent.text or '') + el.tail
            parent.remove(el)
            continue
        for attr in list(el.attrib):
            if attr.startswith(f'{{{EP}}}') or attr in ('role', 'aria-label'):
                del el.attrib[attr]
        href = el.get('href')
        if href and not href.startswith(('http:', 'https:', 'mailto:', '#')):
            el.set('href', re.sub(r'([\w-]+\.xhtml)', lambda m: page_name(m.group(1)), href))
        if el.tag == q('img'):
            el.set('loading', 'lazy')
            el.set('decoding', 'async')


def serialize(el):
    s = etree.tostring(el, encoding='unicode', method='html')
    return re.sub(r'\s+xmlns(:\w+)?="[^"]*"', '', s)


def build(allow_partial):
    units, docs, missing = translated_documents(WORK, allow_partial)
    src_root = WORK / 'extraction' / 'epub' / 'OEBPS'
    out = WORK / 'exports' / 'html-front'
    if out.exists():
        shutil.rmtree(out)
    (out / 'assets').mkdir(parents=True)
    shutil.copytree(src_root / 'images', out / 'images')
    for f in TEMPLATES.glob('*'):
        if f.suffix in ('.css', '.js'):
            shutil.copy2(f, out / 'assets' / f.name)
    pages = []
    for doc in docs:
        entry, name, tree, label = doc['entry'], doc['name'], doc['tree'], doc['label']
        body = tree.find(q('body'))
        num = body.find(f".//{q('span')}[@class='chnum']")
        if num is not None and label:
            num.text = label if label[-1].isalpha() else f'第 {label} 章'
        clean_tree(body)
        if name == 'Index.xhtml':
            for i_el in body.iter(q('i')):
                t = (i_el.text or '').strip().lower()
                if t in ('see', 'see also'):
                    i_el.text = '见' if t == 'see' else '另见'
        h1 = body.find(f'.//{q("h1")}')
        title = FIXED_TITLES.get(name)
        if title is None and h1 is not None:
            t = h1.find(f".//{q('span')}[@class='chtitle']")
            title = (t if t is not None else h1).xpath('string()').strip()
        heads = []
        for h in body.iter(q('h2')):
            if h.get('id'):
                num = h.find(f".//{q('span')}[@class='secnum']")
                label = h.xpath('string()').strip()
                if num is not None and num.text:
                    label = num.text.strip() + ' ' + label[len(num.text.strip()):].strip()
                heads.append({'id': h.get('id'), 'text': label})
        content = ''.join(serialize(c) for c in body)
        pages.append({'file': name, 'page': page_name(name), 'label': label, 'title': title,
                      'heads': heads, 'content': content, 'kind': entry['role']})
    write_pages(out, pages)
    report = {'pages': [p['page'] for p in pages], 'missing_units_by_file': missing,
              'images': len(list((out / 'images').glob('*'))),
              'source_epub_sha256': units['book_source_sha256']}
    h = hashlib.sha256()
    for p in sorted(out.rglob('*.html')):
        h.update(p.read_bytes())
    report['html_sha256'] = h.hexdigest()
    (WORK / 'review' / 'html-front').mkdir(parents=True, exist_ok=True)
    (WORK / 'review' / 'html-front' / 'build-report.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('missing_units_by_file', 'images', 'html_sha256')}, ensure_ascii=False))
    print(len(pages), 'pages built')


def write_pages(out, pages):
    intro = (WORK / 'editing' / 'front.html').read_text(encoding='utf-8')
    H.write_pages(out, pages, BOOK_TITLE, intro)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--allow-partial', action='store_true')
    build(ap.parse_args().allow_partial)
