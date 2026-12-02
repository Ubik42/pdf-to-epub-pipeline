"""Convert a finished EPUB (our own reflowable EPUBs) into the default html-book reading edition.

Fast route for books that already have a checked EPUB: content is taken as-is from the EPUB,
no re-reading or re-translation. Book CSS is kept but scoped under `.book`, so the reader
shell (templates/html-book) stays intact.

  python scripts/epub_to_html.py --epub <file.epub> --out work/<id>/exports/html-front [--title 书名]

Output: the EPUB tree is unpacked into --out, every spine document gets a sibling .html page
(relative image/CSS/link paths keep working), plus index.html with cover and full contents.
"""
import argparse
import html
import json
import os
import posixpath
import re
import shutil
import zipfile
from pathlib import Path
from urllib.parse import unquote, urlsplit

import tinycss2
from lxml import etree
from lxml import html as LH

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = ROOT / 'templates' / 'html-book'
NS = {'opf': 'http://www.idpf.org/2007/opf', 'dc': 'http://purl.org/dc/elements/1.1/',
      'c': 'urn:oasis:names:tc:opendocument:xmlns:container', 'x': 'http://www.w3.org/1999/xhtml',
      'ncx': 'http://www.daisy.org/z3986/2005/ncx/', 'epub': 'http://www.idpf.org/2007/ops'}
DOC_EXT = ('.xhtml', '.html', '.htm')


# ---------- CSS scoping ----------
def scope_selector(sel):
    sel = sel.strip()
    if not sel:
        return sel
    m = re.match(r'^(html|body|:root)\b(.*)$', sel)
    if m:
        rest = re.sub(r'^\s*(body)\b', '', m.group(2))
        return '.book' + rest
    return '.book ' + sel


def scope_rules(rules):
    out = []
    for r in rules:
        if r.type == 'qualified-rule':
            prelude = tinycss2.serialize(r.prelude)
            sels = ', '.join(scope_selector(s) for s in prelude.split(','))
            out.append(f'{sels}{{{tinycss2.serialize(r.content)}}}')
        elif r.type == 'at-rule':
            kw = r.lower_at_keyword
            if kw in ('media', 'supports') and r.content is not None:
                inner = scope_rules(tinycss2.parse_rule_list(r.content, skip_comments=True, skip_whitespace=True))
                out.append(f'@{kw} {tinycss2.serialize(r.prelude).strip()}{{{inner}}}')
            elif kw == 'font-face':
                out.append(tinycss2.serialize([r]))
            # @page, @namespace, @import are not meaningful in the reader
    return '\n'.join(out)


def scope_css(text):
    return scope_rules(tinycss2.parse_stylesheet(text, skip_comments=True, skip_whitespace=True))


# ---------- EPUB structure ----------
def parse_xml(path):
    data = path.read_bytes()
    try:
        return etree.fromstring(data, etree.XMLParser(recover=True, huge_tree=True))
    except etree.XMLSyntaxError:
        return LH.fromstring(data)


def toc_from_nav(nav_path, out):
    root = parse_xml(nav_path)
    navs = root.xpath('//x:nav', namespaces=NS) or root.xpath('//nav')
    nav = next((n for n in navs if n.get(f'{{{NS["epub"]}}}type') == 'toc'), navs[0] if navs else None)
    if nav is None:
        return []
    base = nav_path.parent

    def walk(ol):
        items = []
        for li in ol.xpath('./x:li', namespaces=NS) or ol.xpath('./li'):
            a = (li.xpath('./x:a', namespaces=NS) or li.xpath('./a') or li.xpath('./x:span', namespaces=NS) or [None])[0]
            label = re.sub(r'\s+', ' ', a.xpath('string()')).strip() if a is not None else ''
            href = a.get('href') if a is not None else None
            sub = li.xpath('./x:ol', namespaces=NS) or li.xpath('./ol')
            items.append({'label': label, 'href': resolve(base, href, out) if href else None,
                          'children': walk(sub[0]) if sub else []})
        return items
    ol = nav.xpath('./x:ol', namespaces=NS) or nav.xpath('.//ol')
    return walk(ol[0]) if ol else []


def toc_from_ncx(ncx_path, out):
    root = parse_xml(ncx_path)
    base = ncx_path.parent

    def walk(parent):
        items = []
        for p in parent.xpath('./ncx:navPoint', namespaces=NS):
            label = re.sub(r'\s+', ' ', p.xpath('string(./ncx:navLabel)', namespaces=NS)).strip()
            src = p.xpath('string(./ncx:content/@src)', namespaces=NS)
            items.append({'label': label, 'href': resolve(base, src, out) if src else None, 'children': walk(p)})
        return items
    nm = root.xpath('//ncx:navMap', namespaces=NS)
    return walk(nm[0]) if nm else []


def resolve(base_dir, href, out):
    """Return 'path/relative/to/out#frag' for an href found in a file under base_dir."""
    parts = urlsplit(href)
    if parts.scheme or parts.netloc:
        return href
    target = (base_dir / unquote(parts.path)).resolve() if parts.path else None
    rel = target.relative_to(out.resolve()).as_posix() if target else ''
    return rel + (('#' + parts.fragment) if parts.fragment else '')


def to_page(rel):
    path, _, frag = rel.partition('#')
    for ext in DOC_EXT:
        if path.endswith(ext):
            path = path[: -len(ext)] + '.html'
            break
    return path + (('#' + frag) if frag else '')


def rel_link(from_page, target):
    """Relative URL from one output page to a target 'path#frag' (both relative to out)."""
    path, _, frag = target.partition('#')
    r = posixpath.relpath(path, posixpath.dirname(from_page) or '.') if path else ''
    return r + (('#' + frag) if frag else '')


# ---------- page building ----------
SHELL = '''<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<link rel="stylesheet" href="{assets}/reader.css">
{book_css}
<script>try{{var s=JSON.parse(localStorage.getItem('ppf-reader')||'{{}}');if(s.theme)document.documentElement.dataset.theme=s.theme;if(s.size)document.documentElement.style.setProperty('--fs',s.size+'px');}}catch(e){{}}</script>
</head>
<body class="{bodyclass}">
<a class="skip" href="#main">跳到正文</a>
<header class="bar">
  <button class="btn" id="toc-toggle" aria-expanded="false" aria-controls="sidebar" title="目录">目录</button>
  <a class="bar-title" href="{home}">{book}</a>
  <span class="bar-spacer"></span>
  <button class="btn" id="font-dec" title="缩小字号" aria-label="缩小字号">A−</button>
  <button class="btn" id="font-inc" title="放大字号" aria-label="放大字号">A+</button>
  <button class="btn" id="theme" title="切换主题">主题</button>
</header>
<nav id="sidebar" class="sidebar" aria-label="目录">{nav}</nav>
<div class="scrim" id="scrim" hidden></div>
<main id="main" class="page {mainclass}">
{content}
{pager}
</main>
<dialog id="lightbox" aria-label="图片查看">
  <div class="lb-bar"><button class="btn" id="lb-mode">原始尺寸</button><span class="bar-spacer"></span><button class="btn" id="lb-close">关闭</button></div>
  <div class="lb-stage"><img id="lb-img" alt=""></div>
  <p id="lb-cap"></p>
</dialog>
<script src="{assets}/reader.js"></script>
</body>
</html>
'''

EXTRA_CSS = '''
/* converted-EPUB defaults: keep the book's own inline styles */
.book i,.book em{font-style:italic;font-family:inherit;font-size:inherit}
.book img{max-width:100%;height:auto}
.book table{max-width:100%;overflow-x:auto;display:block}
.book math{font-size:1.05em}
.book svg{max-width:100%;height:auto}
:root[data-theme="dark"] .book img{background:#fff}
'''


def clean_body(body, page_rel, docs):
    for el in body.iter():
        if not isinstance(el.tag, str):
            continue
        if el.tag.startswith('{'):
            ns, local = el.tag[1:].split('}')
            if ns == NS['x']:
                el.tag = local
        for attr in list(el.attrib):
            if attr.startswith('{'):
                ns, local = attr[1:].split('}')
                val = el.attrib.pop(attr)
                if ns == 'http://www.w3.org/1999/xlink' and local == 'href':
                    el.set('xlink:href' if el.tag in ('image', 'use') else 'href', val)
        if el.tag == 'a' and el.get('href'):
            h = el.get('href')
            parts = urlsplit(h)
            if not parts.scheme and parts.path and parts.path.lower().endswith(DOC_EXT):
                target = posixpath.normpath(posixpath.join(posixpath.dirname(page_rel), unquote(parts.path)))
                kept_pages = {d['page'] for d in docs}
                if to_page(target) in kept_pages:
                    el.set('href', to_page(h))
                else:  # cover / nav documents are folded into the home page
                    el.set('href', posixpath.relpath('index.html', posixpath.dirname(page_rel) or '.'))
        if el.tag == 'img':
            el.set('loading', 'lazy')
            el.set('decoding', 'async')
    # Production controls from older EPUBs are not shown in HTML: footnote back-links
    # ("↩ 返回正文", aria-label 返回注号) and "本页注" jump paragraphs (the note itself stays).
    for el in list(body.iter('a')):
        text = re.sub(r'\s+', '', el.xpath('string()'))
        if (el.get('role') == 'doc-backlink' or '返回' in (el.get('aria-label') or '')
                or text in ('↩', '↩︎', '返回正文', '↩返回正文', '返回注号', '返回')):
            drop(el)
    for el in list(body.iter()):
        if isinstance(el.tag, str) and 'source-jump' in (el.get('class') or '').split():
            drop(el)
    etree.cleanup_namespaces(body)


def drop(el):
    parent = el.getparent()
    if parent is None:
        return
    tail = el.tail or ''
    prev = el.getprevious()
    if prev is not None:
        prev.tail = (prev.tail or '').rstrip() + tail if tail.strip() else (prev.tail or '').rstrip()
    else:
        parent.text = (parent.text or '').rstrip() + tail if tail.strip() else (parent.text or '').rstrip()
    parent.remove(el)


def serialize_children(el):
    out = [html.escape(el.text or '')]
    for c in el:
        s = etree.tostring(c, encoding='unicode', method='html', with_tail=True)
        out.append(re.sub(r'\s+xmlns(:\w+)?="[^"]*"', '', s))
    return ''.join(out)


def flatten(toc, level=1):
    for t in toc:
        yield level, t
        yield from flatten(t['children'], level + 1)


def is_cover_doc(root):
    text = re.sub(r'\s+', '', root.xpath('string(//*[local-name()="body"])'))
    imgs = root.xpath('//*[local-name()="img" or local-name()="image"]')
    return len(text) < 20 and len(imgs) == 1


def convert(epub, out, title=None, note=None, skip_title='原页对照'):
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    for child in out.iterdir():  # clear contents but keep the folder (it may be open in a shell)
        shutil.rmtree(child) if child.is_dir() else child.unlink()
    with zipfile.ZipFile(epub) as z:
        z.extractall(out)
    container = parse_xml(out / 'META-INF' / 'container.xml')
    opf_rel = container.xpath('string(//c:rootfile/@full-path)', namespaces=NS)
    opf_path = out / opf_rel
    opf = parse_xml(opf_path)
    base = opf_path.parent
    items = {i.get('id'): i for i in opf.xpath('//opf:manifest/opf:item', namespaces=NS)}
    book_title = title or opf.xpath('string(//dc:title)', namespaces=NS).strip()
    authors = [a.text.strip() for a in opf.xpath('//dc:creator', namespaces=NS) if a.text]
    lang = (opf.xpath('string(//dc:language)', namespaces=NS) or 'zh-CN').strip()
    cover = None
    for i in items.values():
        if 'cover-image' in (i.get('properties') or ''):
            cover = i
    if cover is None:
        cid = opf.xpath('string(//opf:meta[@name="cover"]/@content)', namespaces=NS)
        cover = items.get(cid)
    cover_rel = resolve(base, cover.get('href'), out) if cover is not None else None
    nav_item = next((i for i in items.values() if 'nav' in (i.get('properties') or '').split()), None)
    ncx_item = next((i for i in items.values() if i.get('media-type') == 'application/x-dtbncx+xml'), None)
    toc = []
    if nav_item is not None:
        toc = toc_from_nav(base / unquote(nav_item.get('href')), out)
    if not toc and ncx_item is not None:
        toc = toc_from_ncx(base / unquote(ncx_item.get('href')), out)
    nav_rel = resolve(base, nav_item.get('href'), out) if nav_item is not None else None

    docs = []
    for ref in opf.xpath('//opf:spine/opf:itemref', namespaces=NS):
        it = items.get(ref.get('idref'))
        if it is None:
            continue
        rel = resolve(base, it.get('href'), out)
        if rel == nav_rel:
            continue
        root = parse_xml(out / rel)
        if is_cover_doc(root) and not docs:
            continue
        doc_title = (root.xpath('string(//*[local-name()="title"])') or '')
        if skip_title and re.search(skip_title, doc_title):
            continue
        docs.append({'rel': rel, 'page': to_page(rel), 'root': root})

    kept = {d['rel'] for d in docs}

    def prune(items):
        res = []
        for t in items:
            t['children'] = prune(t['children'])
            target = (t['href'] or '').split('#')[0]
            if t['href'] and target and target not in kept and not t['children']:
                continue
            res.append(t)
        return res
    toc = prune(toc)
    flat = list(flatten(toc))
    for d in docs:
        own = [(lv, t) for lv, t in flat if t['href'] and t['href'].split('#')[0] == d['rel']]
        label = own[0][1]['label'] if own else ''
        if not label:
            label = (d['root'].xpath('string(//*[local-name()="title"])') or '').strip()
        if not label:
            h = d['root'].xpath('//*[local-name()="h1" or local-name()="h2"]')
            label = re.sub(r'\s+', ' ', h[0].xpath('string()')).strip() if h else Path(d['rel']).stem
        d['title'] = label[:80]
        min_lv = min((lv for lv, _ in own), default=1)
        d['heads'] = [(lv - min_lv, t) for lv, t in own[1:] if lv - min_lv <= 2]

    assets = out / 'assets'
    assets.mkdir()
    for f in ('reader.css', 'reader.js'):
        shutil.copy2(TEMPLATES / f, assets / f)
    (assets / 'reader.css').write_text((assets / 'reader.css').read_text(encoding='utf-8') + EXTRA_CSS, encoding='utf-8')

    scoped = {}

    def book_css_links(d):
        root = d['root']
        links, page_dir = [], posixpath.dirname(d['page'])
        doc_dir = (out / d['rel']).parent
        for l in root.xpath('//*[local-name()="link"]'):
            if 'stylesheet' not in (l.get('rel') or ''):
                continue
            src = (doc_dir / unquote(l.get('href'))).resolve()
            if not src.exists():
                continue
            if src not in scoped:
                dst = src.with_name(src.stem + '.scoped.css')
                dst.write_text(scope_css(src.read_text(encoding='utf-8', errors='replace')), encoding='utf-8')
                scoped[src] = dst
            links.append(f'<link rel="stylesheet" href="{posixpath.relpath(scoped[src].relative_to(out).as_posix(), page_dir or ".")}">')
        for s in root.xpath('//*[local-name()="style"]'):
            links.append(f'<style>{scope_css(s.text or "")}</style>')
        return '\n'.join(links)

    def nav_for(cur_page, current):
        rows = []
        for d in docs:
            is_cur = d is current
            href = rel_link(cur_page, d['page'])
            sub = ''
            if is_cur and d['heads']:
                sub = '<ol>' + ''.join(
                    f'<li style="padding-left:{lv * 0.8}em"><a href="{html.escape(rel_link(cur_page, to_page(t["href"])))}">{html.escape(t["label"])}</a></li>'
                    for lv, t in d['heads']) + '</ol>'
            rows.append(f'<li{" class=current" if is_cur else ""}><a href="{html.escape(href)}"'
                        f'{" aria-current=page" if is_cur else ""}>{html.escape(d["title"])}</a>{sub}</li>')
        return '<ol class="toc">' + ''.join(rows) + '</ol>'

    for i, d in enumerate(docs):
        root = d['root']
        body = root.xpath('//*[local-name()="body"]')[0]
        clean_body(body, d['page'], docs)
        cls = ' '.join(filter(None, ['book', body.get('class')]))
        content = f'<div class="{html.escape(cls)}">{serialize_children(body)}</div>'
        page_dir = posixpath.dirname(d['page']) or '.'
        prev = docs[i - 1] if i else None
        nxt = docs[i + 1] if i + 1 < len(docs) else None
        a = (f'<a class="prev" href="{html.escape(rel_link(d["page"], prev["page"]))}"><small>上一篇</small>{html.escape(prev["title"])}</a>'
             if prev else '<span></span>')
        b = (f'<a class="next" href="{html.escape(rel_link(d["page"], nxt["page"]))}"><small>下一篇</small>{html.escape(nxt["title"])}</a>'
             if nxt else '<span></span>')
        (out / d['page']).write_text(SHELL.format(
            lang=lang, title=html.escape(f'{d["title"]} · {book_title}'),
            assets=posixpath.relpath('assets', page_dir), book_css=book_css_links(d),
            bodyclass='converted', home=posixpath.relpath('index.html', page_dir), book=html.escape(book_title),
            nav=nav_for(d['page'], d), mainclass='', content=content,
            pager=f'<nav class="pager" aria-label="翻页">{a}{b}</nav>'), encoding='utf-8')

    def toc_tree(items, depth=1):
        if not items or depth > 3:
            return ''
        return '<ol>' + ''.join(
            f'<li>{(chr(60) + "a href=" + chr(34) + html.escape(to_page(t["href"])) + chr(34) + ">" + html.escape(t["label"]) + "</a>") if t["href"] else html.escape(t["label"])}'
            f'{toc_tree(t["children"], depth + 1)}</li>' for t in items) + '</ol>'
    full_toc = toc_tree(toc) if toc else '<ol>' + ''.join(
        f'<li><a href="{html.escape(d["page"])}">{html.escape(d["title"])}</a></li>' for d in docs) + '</ol>'
    cover_html = f'<img src="{html.escape(cover_rel)}" alt="封面">' if cover_rel else ''
    home = f'''<section class="home-hero">
  {cover_html}
  <div>
    <h1>{html.escape(book_title)}</h1>
    <p class="meta">{html.escape('；'.join(authors))}</p>
    <a class="start" href="{html.escape(docs[0]['page'])}">开始阅读</a>
  </div>
</section>
{f'<div class="note"><p>{html.escape(note)}</p></div>' if note else ''}
<section class="home-toc home-full-toc"><h2>目录</h2>{full_toc}</section>'''
    (out / 'index.html').write_text(SHELL.format(
        lang=lang, title=html.escape(book_title), assets='assets', book_css='', bodyclass='doc-home',
        home='index.html', book=html.escape(book_title), nav=nav_for('index.html', None), mainclass='',
        content=home, pager=''), encoding='utf-8')
    report = {'epub': str(epub), 'out': str(out), 'pages': len(docs), 'toc_entries': len(flat),
              'title': book_title, 'authors': authors, 'cover': cover_rel}
    print(json.dumps(report, ensure_ascii=False))
    return report


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--epub', required=True, type=Path)
    ap.add_argument('--out', required=True, type=Path)
    ap.add_argument('--title')
    ap.add_argument('--note')
    a = ap.parse_args()
    convert(a.epub.resolve(), a.out, a.title, a.note)
