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
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
from book_job import load_job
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


def parse_fragment(text):
    return etree.fromstring(f'<div xmlns="{XH}">{text}</div>')


def set_children(el, text, anchors):
    frag = parse_fragment(text)
    tail = el.tail
    for c in list(el):
        el.remove(c)
    el.text = frag.text
    for c in list(frag):
        el.append(c)
    el.tail = tail
    for a in reversed(anchors):
        span = etree.Element(q('span'))
        span.set('id', a)
        span.set('class', 'pb')
        span.tail = el.text
        el.text = None
        el.insert(0, span)


def load_translations():
    out, notes = {}, {}
    for p in sorted((WORK / 'editing' / 'imported').glob('*.json')):
        d = json.loads(p.read_text(encoding='utf-8'))
        notes[d['file']] = d.get('notes', [])
        for r in d['records']:
            out[r['id']] = r
    return out, notes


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


def chapter_label(tree):
    num = tree.find(f".//{q('span')}[@class='chnum']")
    return (num.xpath('string()').strip() if num is not None else '')


def build(allow_partial):
    units = json.loads((WORK / 'extraction' / 'units.json').read_text(encoding='utf-8'))
    tr, notes = load_translations()
    src_root = WORK / 'extraction' / 'epub' / 'OEBPS'
    out = WORK / 'exports' / 'html-front'
    if out.exists():
        shutil.rmtree(out)
    (out / 'assets').mkdir(parents=True)
    shutil.copytree(src_root / 'images', out / 'images')
    for f in TEMPLATES.glob('*'):
        if f.suffix in ('.css', '.js'):
            shutil.copy2(f, out / 'assets' / f.name)
    by_file = {}
    for u in units['units']:
        by_file.setdefault(u['file'], []).append(u)
    pages, missing = [], {}
    for entry in units['spine']:
        name = entry['file']
        if entry['role'] == 'skip':
            continue
        us = by_file.get(name, [])
        todo = [u for u in us if u['kind'] not in ('doi', 'copyright') and u['id'] not in tr]
        if todo:
            missing[name] = len(todo)
            if not allow_partial or len(todo) == len([u for u in us if u['kind'] not in ('doi', 'copyright')]):
                continue
        tree = etree.parse(str(src_root / name))
        targets = [(u, tree.xpath(u['path'])[0]) for u in us]
        label = chapter_label(tree)
        prev_el = prev_id = None
        for u, el in targets:
            if u['kind'] == 'doi':
                el.getparent().remove(el)
                continue
            r = tr.get(u['id'])
            if r is None:
                continue
            if r['action'] == 'merged_with_previous':
                if u['kind'] == 'index-term' and prev_el is not None:
                    # Wrapped index line: the second line carries the locators, so keep it
                    # and move the merged term text into it, dropping the first line's entry.
                    set_children(el, tr[prev_id]['translation'], [])
                    li = prev_el.getparent()
                    li.getparent().remove(li)
                else:
                    if prev_el is not None:
                        for a in u['anchors']:  # keep index targets of the merged half
                            span = etree.SubElement(prev_el, q('span'))
                            span.set('id', a)
                            span.set('class', 'pb')
                    el.getparent().remove(el)
                continue
            prev_el, prev_id = el, u['id']
            set_children(el, r['translation'], u['anchors'])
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


def nav_html(pages, current):
    items = []
    for p in pages:
        if p['file'] in ('title.xhtml',):
            continue
        cls = ' class="current"' if p is current else ''
        lab = f'<span class="toc-num">{html.escape(p["label"])}</span>' if p['label'] else ''
        sub = ''
        if p is current and p['heads']:
            sub = '<ol>' + ''.join(f'<li><a href="#{h["id"]}">{html.escape(h["text"])}</a></li>'
                                   for h in p['heads']) + '</ol>'
        items.append(f'<li{cls}><a href="{p["page"]}"'
                     f'{" aria-current=\"page\"" if p is current else ""}>{lab}{html.escape(p["title"])}</a>{sub}</li>')
    return '<ol class="toc">' + ''.join(items) + '</ol>'


SHELL = '''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<link rel="stylesheet" href="assets/reader.css">
<script>try{{var s=JSON.parse(localStorage.getItem('ppf-reader')||'{{}}');if(s.theme)document.documentElement.dataset.theme=s.theme;if(s.size)document.documentElement.style.setProperty('--fs',s.size+'px');}}catch(e){{}}</script>
</head>
<body class="{bodyclass}">
<a class="skip" href="#main">跳到正文</a>
<header class="bar">
  <button class="btn" id="toc-toggle" aria-expanded="false" aria-controls="sidebar" title="目录">目录</button>
  <a class="bar-title" href="index.html">{book}</a>
  <span class="bar-spacer"></span>
  <button class="btn" id="font-dec" title="缩小字号" aria-label="缩小字号">A−</button>
  <button class="btn" id="font-inc" title="放大字号" aria-label="放大字号">A+</button>
  <button class="btn" id="theme" title="切换主题">主题</button>
</header>
<nav id="sidebar" class="sidebar" aria-label="目录">{nav}</nav>
<div class="scrim" id="scrim" hidden></div>
<main id="main" class="page">
{content}
{pager}
</main>
<dialog id="lightbox" aria-label="图片查看">
  <div class="lb-bar"><button class="btn" id="lb-mode">原始尺寸</button><span class="bar-spacer"></span><button class="btn" id="lb-close">关闭</button></div>
  <div class="lb-stage"><img id="lb-img" alt=""></div>
  <p id="lb-cap"></p>
</dialog>
<script src="assets/reader.js"></script>
</body>
</html>
'''


def pager(pages, i):
    prev = pages[i - 1] if i > 0 else None
    nxt = pages[i + 1] if i + 1 < len(pages) else None
    a = f'<a class="prev" href="{prev["page"]}"><small>上一篇</small>{html.escape(prev["title"])}</a>' if prev else '<span></span>'
    b = f'<a class="next" href="{nxt["page"]}"><small>下一篇</small>{html.escape(nxt["title"])}</a>' if nxt else '<span></span>'
    return f'<nav class="pager" aria-label="翻页">{a}{b}</nav>'


def write_pages(out, pages):
    readable = [p for p in pages if p['file'] != 'title.xhtml']
    for i, p in enumerate(readable):
        body_class = 'doc-' + p['page'].rsplit('.', 1)[0].lower()
        if p['kind'] == 'preserve':
            body_class += ' doc-original'
        (out / p['page']).write_text(SHELL.format(
            title=html.escape(f'{p["title"]} · {BOOK_TITLE}'), book=BOOK_TITLE, bodyclass=body_class,
            nav=nav_html(pages, p), content=p['content'], pager=pager(readable, i)), encoding='utf-8')
    first = readable[0]['page'] if readable else 'index.html'
    toc = nav_html(pages, None)
    intro = (WORK / 'editing' / 'front.html').read_text(encoding='utf-8')
    home = intro.replace('{{toc}}', toc).replace('{{first}}', first)
    (out / 'index.html').write_text(SHELL.format(
        title=BOOK_TITLE, book=BOOK_TITLE, bodyclass='doc-home', nav=toc, content=home, pager=''), encoding='utf-8')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--allow-partial', action='store_true')
    build(ap.parse_args().allow_partial)
