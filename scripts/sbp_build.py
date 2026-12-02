"""Build reading editions from an SBP source directory. Spec: docs/SBP_SPEC.md.

Usage:
  python scripts/sbp_build.py <source_dir> --format html|epub|both [--out DIR] [--front FRONT.html] [--check]

HTML: templates/html-book shell (html_shell.py) + templates/sbp-theme/sbp.css; one page per document.
EPUB 3: OPF and nav generated from book.toml and headings; DPUB-ARIA roles from epub:type; CJK/Latin
boundaries get span.sbp-autospace (most EPUB engines lack text-autospace). --check runs epubcheck.
Default output (trial builds): <source>/../temp/sbp-html and <source>/../temp/<id>.epub. Delivered outputs are built by
sbp_deliver.py into exports/ (TASK_LAYOUT).
"""
import argparse
import datetime
import html
import json
import mimetypes
import re
import shutil
import subprocess
import tomllib
import uuid
import zipfile
from pathlib import Path

from lxml import etree

import html_shell as H
import sbp_lint as L

ROOT = Path(__file__).resolve().parents[1]
XH, EP_TYPE = L.XH, L.EP_TYPE
THEME = ROOT / 'templates' / 'sbp-theme'
SHELL_ASSETS = ROOT / 'templates' / 'html-book'
import os
import shutil as _sh
# epubcheck: config/local.toml via local_config (workbench), else $SBP_EPUBCHECK / $SBP_JAVA, else tools/, else PATH
try:
    from local_config import EPUBCHECK, JAVA
except ImportError:
    _local_jar = ROOT / 'tools' / 'epubcheck' / 'epubcheck-5.4.0' / 'epubcheck.jar'
    _local_java = ROOT / 'tools' / 'java' / 'jdk-21.0.12.1+1-jre' / 'bin' / 'java.exe'
    EPUBCHECK = Path(os.environ.get('SBP_EPUBCHECK') or _local_jar)
    JAVA = os.environ.get('SBP_JAVA') or (str(_local_java) if _local_java.exists() else (_sh.which('java') or 'java'))
DPUB_ROLE = {'chapter': 'doc-chapter', 'introduction': 'doc-introduction', 'acknowledgments': 'doc-acknowledgments',
             'glossary': 'doc-glossary', 'index': 'doc-index', 'footnote': 'doc-footnote',
             'noteref': 'doc-noteref', 'pagebreak': 'doc-pagebreak', 'subtitle': 'doc-subtitle',
             'credit': 'doc-credit', 'epigraph': 'doc-epigraph', 'part': 'doc-part', 'preface': 'doc-preface',
             'foreword': 'doc-foreword', 'appendix': 'doc-appendix', 'bibliography': 'doc-bibliography',
             'endnotes': 'doc-endnotes', 'afterword': 'doc-afterword', 'epilogue': 'doc-epilogue',
             'prologue': 'doc-prologue', 'conclusion': 'doc-conclusion', 'tip': 'doc-tip', 'example': 'doc-example',
             'pullquote': 'doc-pullquote', 'colophon': 'doc-colophon', 'dedication': 'doc-dedication'}
ROLE_ON = {'aside': {'doc-footnote', 'doc-tip', 'doc-pullquote', 'doc-example'},  # doc-endnote is deprecated
           'section': None, 'a': {'doc-noteref'}, 'span': {'doc-pagebreak', 'doc-subtitle', 'doc-credit'},
           'p': {'doc-subtitle', 'doc-credit'}, 'blockquote': {'doc-epigraph', 'doc-pullquote'},
           'div': {'doc-example'}}
SECTION_NO_ROLE = {'titlepage', 'halftitlepage', 'copyright-page', 'contributors'}
ROLE_NAME = {'aut': '著', 'edt': '编', 'trl': '译', 'ill': '绘', 'ctb': '参与'}
HAN = L.HAN
AUTOSPACE = re.compile(rf'(?<=[{HAN}])(?=[A-Za-z0-9])|(?<=[A-Za-z0-9%])(?=[{HAN}])')


def q(t):
    return f'{{{XH}}}{t}'


def load(src):
    meta = tomllib.loads((src / 'book.toml').read_text(encoding='utf-8'))
    book = meta['book']
    docs = []
    for fn in book['spine']:
        tree = etree.parse(str(src / fn))
        top = tree.find(f'{q("body")}/{q("section")}')
        docs.append({'file': fn, 'tree': tree, 'top': top, 'type': (L.types(top) or ['chapter'])[0],
                     'title': tree.findtext(f'.//{q("title")}') or fn})
    return meta, book, docs


def add_roles(top):
    for el in top.iter():
        if not isinstance(el.tag, str) or el.get('role'):
            continue
        tag = L.local(el)
        for t in L.types(el):
            role = DPUB_ROLE.get(t)
            allowed = ROLE_ON.get(tag, set())
            if not role:
                continue
            if tag == 'section' and t not in SECTION_NO_ROLE and role.startswith('doc-') and role not in (
                    'doc-footnote', 'doc-endnote', 'doc-noteref', 'doc-pagebreak'):
                el.set('role', role)
                break
            if allowed and role in allowed:
                el.set('role', role)
                break
        if 'pagebreak' in L.types(el):
            el.set('aria-label', el.get('title') or '')


def heading_index(top):
    """[(level, id, text)] for own headings of nested sections, ids added where missing."""
    out, n = [], 0
    for sec in top.iter(q('section')):
        if sec is top:
            continue
        h = L.Linter.own_heading(sec)
        if h is None:
            continue
        if not h.get('id'):
            n += 1
            h.set('id', f'sbp-h{n}')
        depth = sum(1 for a in sec.iterancestors() if L.local(a) == 'section')
        out.append((depth, h.get('id'), ' '.join(h.xpath('string()').split())))
    return out


def label_of(top):
    h = L.Linter.own_heading(top)
    num = h.find(f'.//{q("span")}[@class="sbp-num"]') if h is not None else None
    return num.xpath('string()').strip() if num is not None else ''


# ---------- HTML ----------
def serialize_html(el):
    el = etree.fromstring(etree.tostring(el))
    for e in el.iter():  # namespaced void elements would serialize as <br></br> (two breaks in browsers)
        if isinstance(e.tag, str) and L.ns(e) == XH:
            e.tag = L.local(e)
    s = etree.tostring(el, encoding='unicode', method='html')
    return re.sub(r'\s+xmlns(:\w+)?="[^"]*"', '', s)


def cover_name(book):
    """Published name of the cover: cover.<ext> beside the documents, so it never collides with figures."""
    return 'cover' + Path(book['cover']).suffix.lower()


def default_front(book, docs):
    creators = '、'.join(f"{c['name']}（{ROLE_NAME.get(c.get('role'), c.get('role', ''))}）" for c in book.get('creators', []))
    rows = [f'<p class="meta">{html.escape(creators)}</p>'] if creators else []
    for k, lab in (('edition', '版次'), ('date', '出版时间'), ('original_date', '原书出版'), ('publisher', '出版'), ('series', '丛书'), ('source', '来源')):
        if book.get(k):
            rows.append(f'<p class="meta">{lab}：{html.escape(str(book[k]))}</p>')
    if book.get('description'):
        rows.append(f'<p class="home-description">{html.escape(book["description"])}</p>')
    cover = (f'<p class="home-cover"><img src="{cover_name(book)}" alt="{html.escape(book["title"])} 封面"/></p>'
             if book.get('cover') else '')
    return ('<section class="home-intro">' + cover + '<h1>' + html.escape(book['title']) + '</h1>' + ''.join(rows) +
            '<p><a class="start" href="{{first}}">开始阅读</a></p></section>'
            '<section class="home-toc"><h2>目录</h2>{{toc}}</section>')


def build_html(src, meta, book, docs, out, front):
    out.mkdir(parents=True, exist_ok=True)
    for p in out.iterdir():
        shutil.rmtree(p) if p.is_dir() else p.unlink()
    (out / 'assets').mkdir()
    if (src / 'images').exists():
        shutil.copytree(src / 'images', out / 'images')
    if book.get('cover'):
        shutil.copy2(src / book['cover'], out / cover_name(book))
    for f in ('reader.css', 'reader.js'):
        shutil.copy2(SHELL_ASSETS / f, out / 'assets' / f)
    (out / 'assets' / 'sbp.css').write_text((THEME / 'sbp.css').read_text(encoding='utf-8') + theme_ext(book),
                                           encoding='utf-8')
    pages = []
    for d in docs:
        top = etree.fromstring(etree.tostring(d['top']))
        add_roles(top)
        heads = [{'id': i, 'text': t} for lvl, i, t in heading_index(top) if lvl == 1]
        for a in top.iter(q('a')):
            href = a.get('href') or ''
            if '.xhtml' in href and not re.match(r'^[a-z]+:', href):
                a.set('href', href.replace('.xhtml', '.html'))
        for img in top.iter(q('img')):
            img.set('loading', 'lazy')
            img.set('decoding', 'async')
        label = label_of(top)
        pages.append({'file': d['file'], 'page': d['file'].replace('.xhtml', '.html'), 'label': label,
                      'title': d['title'], 'heads': heads, 'content': serialize_html(top),
                      'kind': 'preserve' if 'sbp-original' in (top.get('class') or '') else 'translate',
                      'home_only': d['type'] == 'titlepage'})
    intro = front.read_text(encoding='utf-8') if front else default_front(book, docs)
    titlepage = next((p for p in pages if p['home_only']), None)
    if titlepage and not front:
        intro = titlepage['content'].replace('<section', '<section class="home-titlepage"', 1) + intro
    lang = book.get('language', 'zh-CN')
    styles = H.DEFAULT_STYLES + '\n<link rel="stylesheet" href="assets/sbp.css">'
    H.write_pages(out, pages, book['title'], intro, lang=lang, styles=styles)
    return out


# ---------- EPUB ----------
def insert_autospace(top):
    """Insert span.sbp-autospace (U+2005) at CJK/Latin boundaries, outside code and links to URLs."""
    def skip(el):
        return any(L.local(a) in L.TEXT_EXCLUDE or L.ns(a) in L.FOREIGN_NS for a in [el, *el.iterancestors()])

    count = 0
    for el in list(top.iter()):
        if not isinstance(el.tag, str) or skip(el) or not L.Linter.lang(el).startswith('zh'):
            continue
        for attr in ('text', 'tail'):
            if attr == 'tail' and (el is top or skip(el.getparent())):
                continue
            s = getattr(el, attr)
            if not s or not AUTOSPACE.search(s):
                continue
            parts = AUTOSPACE.split(s)
            setattr(el, attr, parts[0])
            anchor_parent, anchor_index = (el, 0) if attr == 'text' else (el.getparent(), el.getparent().index(el) + 1)
            prev = None
            for k, piece in enumerate(parts[1:]):
                sp = etree.Element(q('span'))
                sp.set('class', 'sbp-autospace')
                sp.text = ' '
                sp.tail = piece
                anchor_parent.insert(anchor_index + k, sp)
                count += 1
    return count


def theme_ext(book):
    """Theme extensions named in book.toml ([book] theme_ext = ["solfege"]): templates/sbp-theme/ext/<name>.css.
    They style a book's x- extension classes; the source itself never carries CSS (SBP 1)."""
    out = ''
    for name in (book or {}).get('theme_ext', []):
        f = THEME / 'ext' / f'{name}.css'
        if f.exists():
            out += f'\n/* ext: {name} */\n' + f.read_text(encoding='utf-8')
    return out


def epub_css(book=None):
    sbp = ((THEME / 'sbp.css').read_text(encoding='utf-8') + theme_ext(book)).replace('epub\\:type', 'epub|type')
    base = (THEME / 'epub-base.css').read_text(encoding='utf-8')
    return ('@namespace epub "http://www.idpf.org/2007/ops";\n' + base + '\n' + sbp +
            '\n/* EPUB：间距已由 span.sbp-autospace 提供 */\nhtml{text-autospace:no-autospace}\n')


def nav_doc(book, docs, lang):
    items = []
    for d in docs:
        sub = ''.join(f'<li><a href="{d["file"]}#{i}">{html.escape(t)}</a></li>' for lvl, i, t in d['heads'] if lvl == 1)
        label = (d['label'] + ' ') if d.get('label') and not d['title'].startswith(d['label']) else ''
        items.append(f'<li><a href="{d["file"]}">{html.escape(label + d["title"])}</a>' + (f'<ol>{sub}</ol>' if sub else '') + '</li>')
    pages = ''.join(f'<li><a href="{d["file"]}#{pid}">{html.escape(t)}</a></li>'
                    for d in docs for pid, t in d['pagebreaks'])
    body_start = next((d['file'] for d in docs if d['type'] not in ('titlepage', 'halftitlepage', 'copyright-page',
                                                                     'preface', 'foreword', 'introduction',
                                                                     'acknowledgments', 'contributors', 'dedication')),
                      docs[0]['file'])
    return f'''<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="{lang}" xml:lang="{lang}">
<head><meta charset="utf-8"/><title>{html.escape(book['title'])}</title><link rel="stylesheet" href="css/book.css"/></head>
<body>
<nav epub:type="toc" id="toc" role="doc-toc"><h1>目录</h1><ol>{''.join(items)}</ol></nav>
{f'<nav epub:type="page-list" id="page-list" role="doc-pagelist" hidden="hidden"><ol>{pages}</ol></nav>' if pages else ''}
<nav epub:type="landmarks" id="landmarks" hidden="hidden"><ol>
<li><a epub:type="bodymatter" href="{body_start}">正文</a></li>
</ol></nav>
</body>
</html>
'''


def opf(book, docs, images, ident, has_pages):
    now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    lang = book.get('language', 'und')
    creators = ''
    for i, c in enumerate(book.get('creators', []), 1):
        creators += (f'<dc:creator id="c{i}">{html.escape(c["name"])}</dc:creator>'
                     f'<meta refines="#c{i}" property="role" scheme="marc:relators">{c.get("role", "aut")}</meta>\n')
    extra = ''.join(f'<dc:{k}>{html.escape(str(book[k]))}</dc:{k}>\n' for k in ('publisher', 'date') if book.get(k))
    if book.get('source'):
        extra += f'<dc:source>{html.escape(book["source"])}</dc:source>\n'
    if book.get('description'):
        extra += f'<dc:description>{html.escape(book["description"])}</dc:description>\n'
    for subj in ([book['category']] if book.get('category') else []) + list(book.get('subjects', [])):
        extra += f'<dc:subject>{html.escape(subj)}</dc:subject>\n'
    if book.get('original_title'):
        extra += f'<meta property="dcterms:alternative">{html.escape(book["original_title"])}</meta>\n'
    if book.get('edition'):
        extra += f'<meta property="schema:bookEdition">{html.escape(str(book["edition"]))}</meta>\n'
    if book.get('series'):
        idx = str(book.get('series_index', ''))
        extra += (f'<meta property="belongs-to-collection" id="series">{html.escape(book["series"])}</meta>\n'
                  '<meta refines="#series" property="collection-type">series</meta>\n')
        if idx:
            extra += f'<meta refines="#series" property="group-position">{html.escape(idx)}</meta>\n'
        # EPUB 2 style series meta: Calibre and most library sites read this form
        extra += f'<meta name="calibre:series" content="{html.escape(book["series"])}"/>\n'
        if idx:
            extra += f'<meta name="calibre:series_index" content="{html.escape(idx)}"/>\n'
    if book.get('cover'):
        extra += '<meta name="cover" content="cover"/>\n'
    manifest = ['<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
                '<item id="css" href="css/book.css" media-type="text/css"/>']
    if book.get('cover'):
        manifest.append(f'<item id="cover" href="{cover_name(book)}" '
                        f'media-type="{mimetypes.guess_type(book["cover"])[0]}" properties="cover-image"/>')
    for i, d in enumerate(docs, 1):
        props = ' properties="mathml"' if d['math'] else ''
        manifest.append(f'<item id="d{i}" href="{d["file"]}" media-type="application/xhtml+xml"{props}/>')
    for i, img in enumerate(images, 1):
        mt = mimetypes.guess_type(img)[0] or 'application/octet-stream'
        manifest.append(f'<item id="i{i}" href="images/{img}" media-type="{mt}"/>')
    spine = ''.join(f'<itemref idref="d{i}"/>' for i in range(1, len(docs) + 1))
    features = ['structuralNavigation', 'tableOfContents', 'readingOrder'] + (['pageNavigation'] if has_pages else [])
    a11y = ''.join(f'<meta property="schema:accessibilityFeature">{f}</meta>' for f in features)
    modes = '<meta property="schema:accessMode">textual</meta>' + (
        '<meta property="schema:accessMode">visual</meta>' if images else '')
    return f'''<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="uid" xml:lang="{lang}">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:identifier id="uid">{html.escape(ident)}</dc:identifier>
<dc:title>{html.escape(book['title'])}</dc:title>
<dc:language>{lang}</dc:language>
{creators}{extra}<meta property="dcterms:modified">{now}</meta>
{modes}<meta property="schema:accessModeSufficient">textual</meta>
{a11y}<meta property="schema:accessibilityHazard">none</meta>
<meta property="schema:accessibilitySummary">Structured with the Semantic Book Profile (SBP): semantic sections, headings, notes and page markers.</meta>
</metadata>
<manifest>
{chr(10).join(manifest)}
</manifest>
<spine>{spine}</spine>
</package>
'''


def build_epub(src, meta, book, docs, out_file):
    lang = book.get('language', 'und')
    out_file.parent.mkdir(parents=True, exist_ok=True)
    images = sorted(p.name for p in (src / 'images').glob('*')) if (src / 'images').exists() else []
    edocs, spaces = [], 0
    for d in docs:
        tree = etree.fromstring(etree.tostring(d['tree']))
        top = tree.find(f'{q("body")}/{q("section")}')
        add_roles(top)
        heads = heading_index(top)
        if lang.startswith('zh') or tree.get('lang', '').startswith('zh'):
            spaces += insert_autospace(top)
        head = tree.find(q('head'))
        link = etree.SubElement(head, q('link'))
        link.set('rel', 'stylesheet')
        link.set('href', 'css/book.css')
        pbs = [(el.get('id'), el.get('title')) for el in top.iter(q('span')) if 'pagebreak' in L.types(el)]
        math = bool(tree.xpath('//*[local-name()="math"]'))
        edocs.append({**d, 'label': label_of(top), 'xml': etree.tostring(tree, xml_declaration=True, encoding='utf-8', doctype='<!DOCTYPE html>'),
                      'heads': heads, 'pagebreaks': pbs, 'math': math})
    ident = book.get('identifier') or f'urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, book["title"] + str(book.get("creators")))}'
    with zipfile.ZipFile(out_file, 'w') as z:
        z.writestr(zipfile.ZipInfo('mimetype'), 'application/epub+zip', compress_type=zipfile.ZIP_STORED)
        z.writestr('META-INF/container.xml', '<?xml version="1.0" encoding="utf-8"?>\n<container version="1.0" '
                   'xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path='
                   '"OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>',
                   compress_type=zipfile.ZIP_DEFLATED)
        z.writestr('OEBPS/content.opf', opf(book, edocs, images, ident, any(d['pagebreaks'] for d in edocs)),
                   compress_type=zipfile.ZIP_DEFLATED)
        z.writestr('OEBPS/nav.xhtml', nav_doc(book, edocs, lang), compress_type=zipfile.ZIP_DEFLATED)
        z.writestr('OEBPS/css/book.css', epub_css(book), compress_type=zipfile.ZIP_DEFLATED)
        for d in edocs:
            z.writestr(f'OEBPS/{d["file"]}', d['xml'], compress_type=zipfile.ZIP_DEFLATED)
        for img in images:
            z.write(src / 'images' / img, f'OEBPS/images/{img}', compress_type=zipfile.ZIP_DEFLATED)
        if book.get('cover'):
            z.write(src / book['cover'], f'OEBPS/{cover_name(book)}', compress_type=zipfile.ZIP_STORED)
    return out_file, spaces


def epubcheck(epub):
    if not EPUBCHECK.exists():
        return {'error': f'epubcheck.jar not found: set SBP_EPUBCHECK (looked at {EPUBCHECK})'}
    r = subprocess.run([str(JAVA), '-jar', str(EPUBCHECK), str(epub), '--json', '-'], capture_output=True)
    try:
        data = json.loads(r.stdout.decode('utf-8', 'replace'))
    except json.JSONDecodeError:
        return {'error': r.stderr.decode('utf-8', 'replace')[-800:]}
    msgs = [m for m in data.get('messages', []) if m['severity'] in ('FATAL', 'ERROR', 'WARNING')]
    return {'fatal': sum(m['severity'] == 'FATAL' for m in msgs), 'error': sum(m['severity'] == 'ERROR' for m in msgs),
            'warning': sum(m['severity'] == 'WARNING' for m in msgs),
            'messages': [f"{m['severity']} {m['ID']}: {m['message']} @ {m['locations'][0]['path'] if m.get('locations') else ''}"
                         for m in msgs[:20]]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('source', type=Path)
    ap.add_argument('--format', choices=('html', 'epub', 'both'), default='both')
    ap.add_argument('--out', type=Path, help='HTML output directory (default <work>/temp/sbp-html)')
    ap.add_argument('--epub', type=Path, help='EPUB output file (default <work>/temp/<id>.epub)')
    ap.add_argument('--front', type=Path)
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    src = a.source.resolve()
    meta, book, docs = load(src)
    work = src.parent
    if a.format in ('html', 'both'):
        out = build_html(src, meta, book, docs, a.out or work / 'temp' / 'sbp-html', a.front)
        print('html ->', out)
    if a.format in ('epub', 'both'):
        epub, spaces = build_epub(src, meta, book, docs, a.epub or work / 'temp' / f'{work.name}.epub')
        print('epub ->', epub, f'（autospace {spaces}）')
        if a.check:
            res = epubcheck(epub)
            print('epubcheck:', json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
