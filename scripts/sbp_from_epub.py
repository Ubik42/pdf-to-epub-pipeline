"""Convert a translated publisher-EPUB book into an SBP source directory. Spec: docs/drafts/SBP_SPEC.md.

Usage: python scripts/sbp_from_epub.py --job jobs/<id>.toml [--map jobs/<id>.sbp-map.toml] [--out DIR]

Pipeline: merge translations (epub_translation) -> book map (AI-authored class/role decisions)
-> generic normalization (pagebreaks, notes, vocabulary filter, sectioning, CJK spacing) -> write
work/<id>/source/ (book.toml, *.xhtml, images/) and review/sbp/convert-report.json.
Run scripts/sbp_lint.py on the output afterwards.
"""
import argparse
import fnmatch
import json
import re
import shutil
import tomllib
from collections import Counter
from pathlib import Path

from lxml import etree

from book_job import load_job
from epub_translation import translated_documents, XH, EP
import sbp_lint as L

JOB, WORK = load_job()
ROOT = Path(__file__).resolve().parents[1]
EP_TYPE = L.EP_TYPE
FIXED_TITLES = {'title.xhtml': '书名页', 'copyright.xhtml': 'Copyright', 'ack.xhtml': '致谢',
                'contributors.xhtml': '作者简介', 'abbreviation.xhtml': '术语表', 'Index.xhtml': '索引'}
STATS = {'rules': Counter(), 'dropped_class': Counter(), 'dropped_attr': Counter(), 'dropped_type': Counter(),
         'unwrapped': Counter(), 'headings_renumbered': Counter(), 'sections_added': 0,
         'zh_spaces_removed': 0, 'pagebreaks': 0, 'noterefs_inferred': 0}


def q(tag):
    return f'{{{XH}}}{tag}'


def local(el):
    return L.local(el)


def sbp_name(name):
    stem = name.rsplit('.', 1)[0].lower()
    if stem in L.RESERVED:
        stem = 'book-' + stem
    return stem + '.xhtml'


def unwrap(el):
    parent = el.getparent()
    idx = parent.index(el)
    prev = el.getprevious()
    text = el.text or ''
    if prev is not None:
        prev.tail = (prev.tail or '') + text
    else:
        parent.text = (parent.text or '') + text
    kids = list(el)
    for i, c in enumerate(kids):
        parent.insert(idx + i, c)
    last = kids[-1] if kids else el.getprevious()
    if el.tail:
        if last is not None and last is not el:
            last.tail = (last.tail or '') + el.tail
        else:
            parent.text = (parent.text or '') + el.tail
    parent.remove(el)


def drop(el):
    parent = el.getparent()
    if el.tail:
        prev = el.getprevious()
        if prev is not None:
            prev.tail = (prev.tail or '') + el.tail
        else:
            parent.text = (parent.text or '') + el.tail
    parent.remove(el)


# ---------- book map ----------
def matches(rule, el, name, orig):
    if 'tag' in rule and local(el) != rule['tag']:
        return False
    if 'class' in rule and (el.get('class') or '') != rule['class']:
        return False
    if 'file' in rule and not fnmatch.fnmatch(name, rule['file']):
        return False
    if 'only_child' in rule:
        kids = [c for c in el if isinstance(c.tag, str)]
        if len(kids) != 1 or local(kids[0]) != rule['only_child'] or (el.text or '').strip() \
                or (kids[0].tail or '').strip():
            return False
    if 'parent' in rule:
        p = el.getparent()
        tag, _, cls = rule['parent'].partition('.')
        if p is None or local(p) != tag or (cls and (orig.get(p) or '') != cls):
            return False
    return True


def apply_map(body, rules, name):
    orig = {el: el.get('class') for el in body.iter() if isinstance(el.tag, str)}  # parent matches see source classes
    for el in list(body.iter()):
        if not isinstance(el.tag, str) or el.getparent() is None:
            continue
        for i, r in enumerate(rules):
            if not matches(r, el, name, orig):
                continue
            STATS['rules'][f"{i}:{r.get('tag', '*')}.{r.get('class', '')}"] += 1
            if r.get('flatten'):
                text = re.sub(r'\s+', ' ', el.xpath('string()')).strip()
                for c in list(el):
                    el.remove(c)
                el.text = text
            if 'rename' in r:
                el.tag = q(r['rename'])
            if 'set_class' in r:
                if r['set_class']:
                    el.set('class', r['set_class'])
                elif 'class' in el.attrib:
                    del el.attrib['class']
            if 'set_type' in r:
                if r['set_type']:
                    el.set(EP_TYPE, r['set_type'])
                elif EP_TYPE in el.attrib:
                    del el.attrib[EP_TYPE]
            if r.get('drop'):
                drop(el)
            elif r.get('unwrap'):
                unwrap(el)
            break


# ---------- generic normalization ----------
def page_title(el):
    m = re.search(r'page\s+(\S+?)\.?\s*$', el.get('aria-label') or '')
    if m:
        return m.group(1)
    return re.sub(r'^p', '', el.get('id') or '')


def type_ok(tag, t, is_top, doc_type):
    if doc_type == 'index' and t in L.INDEX_TYPES:
        return True
    if tag == 'section':
        return t in L.DOC_TYPES if is_top else t in ('subchapter', 'example')
    if tag == 'li':
        return t == 'endnote'
    return t in L.TYPES_BY_TAG.get(tag, set())


def normalize(body, top, doc_type, names):
    for el in list(body.iter()):
        if not isinstance(el.tag, str) or el.getparent() is None or L.ns(el) in L.FOREIGN_NS:
            continue
        if any(L.ns(a) in L.FOREIGN_NS for a in el.iterancestors()):
            continue
        tag = local(el)
        ts = L.types(el)
        if 'pagebreak' in ts or (tag == 'span' and el.get('class') == 'pb'):
            title = page_title(el)
            eid = el.get('id')
            tail = el.tail
            el.clear()
            el.tail = tail
            el.set('id', eid)
            el.set(EP_TYPE, 'pagebreak')
            el.set('title', title)
            STATS['pagebreaks'] += 1
            continue
        if tag == 'a' and 'backlink' in ts:
            STATS['unwrapped']['a[backlink]'] += 1
            unwrap(el)
            continue
        allowed = L.GLOBAL_ATTRS | L.ELEMENT_ATTRS.get(tag, set())
        for attr in list(el.attrib):
            if attr not in allowed or attr == 'style':
                STATS['dropped_attr'][f'{tag}@{etree.QName(attr).localname}'] += 1
                del el.attrib[attr]
        if ts:
            keep = [t for t in ts if type_ok(tag, t, el is top, doc_type)]
            for t in ts:
                if t not in keep:
                    STATS['dropped_type'][f'{tag}[{t}]'] += 1
            if keep:
                el.set(EP_TYPE, ' '.join(keep))
            else:
                del el.attrib[EP_TYPE]
        cls = (el.get('class') or '').split()
        if cls:
            keep = [c for c in cls if c in L.SBP_CLASSES or c.startswith('x-')]
            if len(keep) != len(cls):
                STATS['dropped_class'][f"{tag}.{' '.join(c for c in cls if c not in keep)}"] += 1
            if keep:
                el.set('class', ' '.join(keep))
            else:
                del el.attrib['class']
        href = el.get('href')
        if href and not re.match(r'^[a-z][a-z0-9+.-]*:', href, re.I):
            el.set('href', re.sub(r'([\w-]+\.xhtml)', lambda m: names.get(m.group(1), sbp_name(m.group(1))), href))
    for el in reversed(list(body.iter())):
        if isinstance(el.tag, str) and local(el) in ('span', 'div') and not el.attrib and el.getparent() is not None:
            STATS['unwrapped'][local(el)] += 1
            unwrap(el)
    for el in body.iter(*(q(t) for t in ('h1', 'h2', 'h3', 'h4', 'dt'))):
        kids = [c for c in el if isinstance(c.tag, str)]
        if len(kids) == 1 and local(kids[0]) == 'b' and not (el.text or '').strip() \
                and not (kids[0].tail or '').strip():
            STATS['unwrapped'][f'{local(el)}>b'] += 1
            unwrap(kids[0])


def sectionize(sec):
    own = L.Linter.own_heading(sec)
    children = list(sec)
    i = 0
    while i < len(children):
        c = children[i]
        if isinstance(c.tag, str) and local(c) in L.HEADINGS and c is not own:
            level = L.HEADINGS[local(c)]
            run = [c]
            j = i + 1
            while j < len(children):
                d = children[j]
                if isinstance(d.tag, str):
                    if local(d) in L.HEADINGS and L.HEADINGS[local(d)] <= level:
                        break
                    if local(d) == 'section':
                        h = L.Linter.own_heading(d)
                        if h is None or L.HEADINGS[local(h)] <= level:
                            break
                run.append(d)
                j += 1
            new = etree.Element(q('section'))
            sec.insert(sec.index(c), new)
            for d in run:
                new.append(d)
            STATS['sections_added'] += 1
            children = list(sec)
            i = children.index(new) + 1
            continue
        i += 1
    for c in sec:
        if isinstance(c.tag, str) and local(c) == 'section':
            sectionize(c)


def unwrap_bare_sections(top):
    """Drop nested sections that have no heading and no type: publisher grouping without meaning."""
    for sec in reversed(list(top.iter(q('section')))):
        if sec is not top and not sec.attrib and L.Linter.own_heading(sec) is None:
            STATS['unwrapped']['section(无标题)'] += 1
            unwrap(sec)


def renumber_headings(sec, depth=1):
    """Heading level follows section depth (SBP-STR-002); fixes publisher level skips such as h1 -> h3."""
    h = L.Linter.own_heading(sec)
    if h is not None and depth <= 4 and local(h) != f'h{depth}':
        STATS['headings_renumbered'][f'{local(h)}->h{depth}'] += 1
        h.tag = q(f'h{depth}')
    for c in sec:
        if isinstance(c.tag, str) and local(c) == 'section':
            renumber_headings(c, depth + 1)


def infer_notes(body):
    """Translated fragments lose epub:type; restore noteref and drop links back from notes."""
    by_id = {el.get('id'): el for el in body.iter() if isinstance(el.tag, str) and el.get('id')}
    notes = [el for el in by_id.values() if set(L.types(el)) & L.NOTE_TYPES]
    for a in list(body.iter(q('a'))):
        href = a.get('href') or ''
        if not href.startswith('#'):
            continue
        target = by_id.get(href[1:])
        inside = next((n for n in notes if n in a.iterancestors()), None)
        if target is not None and set(L.types(target)) & L.NOTE_TYPES and inside is None:
            a.set(EP_TYPE, 'noteref')
            STATS['noterefs_inferred'] += 1
    for n in notes:
        for a in list(n.iter(q('a'))):
            target = by_id.get((a.get('href') or '#')[1:])
            if target is not None and (target.get(EP_TYPE) == 'noteref'
                                       or (target.get('href') or '') == '#' + (n.get('id') or '')):
                STATS['unwrapped']['a(注释回链)'] += 1
                unwrap(a)


def text_segments(el, out):
    out.append((el, 'text'))
    for c in el:
        if isinstance(c.tag, str):
            tag = local(c)
            opaque = (tag in L.TEXT_EXCLUDE or tag in L.TEXT_BLOCKS
                      or tag in ('ul', 'ol', 'dl', 'table', 'blockquote', 'figure') or L.ns(c) in L.FOREIGN_NS
                      or (tag == 'a' and c.xpath('string()').strip().startswith(('http', 'www.'))))
            if opaque:
                out.append(None)
            else:
                text_segments(c, out)
        else:
            out.append(None)
        out.append((c, 'tail'))


def fix_zh_spaces(body):
    for el in body.iter(*(q(t) for t in L.TEXT_BLOCKS)):
        if not L.Linter.lang(el).startswith('zh'):
            continue
        segs = []
        text_segments(el, segs)
        parts, spans = [], []
        pos = 0
        for s in segs:
            t = '￼' if s is None else (getattr(s[0], s[1]) or '')
            parts.append(t)
            spans.append((pos, pos + len(t)))
            pos += len(t)
        full = ''.join(parts)
        kill = set()
        for m in L.ZH001.finditer(full):
            kill.update(range(m.start(), m.end()))
        if not kill:
            continue
        STATS['zh_spaces_removed'] += len(kill)
        for s, (a, b) in zip(segs, spans):
            if s is None or not any(a <= k < b for k in kill):
                continue
            old = getattr(s[0], s[1]) or ''
            setattr(s[0], s[1], ''.join(ch for k, ch in enumerate(old, a) if k not in kill))


# ---------- document ----------
def build_doc(doc, rules, names, lang):
    name, tree, label = doc['name'], doc['tree'], doc['label']
    body = tree.find(q('body'))
    num = body.find(f".//{q('span')}[@class='chnum']")
    if num is not None and label:
        for c in list(num):
            num.remove(c)
        num.text = label if label[-1].isalpha() else f'第{label}章'
    if name == 'Index.xhtml':
        for i_el in body.iter(q('i')):
            t = (i_el.text or '').strip().lower()
            if t in ('see', 'see also'):
                i_el.text = '见' if t == 'see' else '另见'
    apply_map(body, rules, name)
    kids = [c for c in body if isinstance(c.tag, str)]
    if len(kids) != 1 or local(kids[0]) != 'section':
        wrapper = etree.Element(q('section'))
        for c in list(body):
            wrapper.append(c)
        body.append(wrapper)
    top = [c for c in body if isinstance(c.tag, str)][0]
    doc_type = next((t for t in L.types(top) if t in L.DOC_TYPES), None)
    normalize(body, top, doc_type, names)
    infer_notes(body)
    unwrap_bare_sections(top)
    sectionize(top)
    renumber_headings(top)
    original = 'sbp-original' in (top.get('class') or '')
    doc_lang = 'en' if original else lang
    h1 = top.find(f'.//{q("h1")}')
    title = FIXED_TITLES.get(name) or (h1.xpath('string()').strip() if h1 is not None else name)
    html = etree.Element(q('html'), nsmap={None: XH, 'epub': EP})
    html.set('lang', doc_lang)
    html.set('{http://www.w3.org/XML/1998/namespace}lang', doc_lang)
    head = etree.SubElement(html, q('head'))
    etree.SubElement(head, q('meta')).set('charset', 'utf-8')
    etree.SubElement(head, q('title')).text = title
    new_body = etree.SubElement(html, q('body'))
    bt = [t for t in L.types(body) if t in L.TYPES_BY_TAG['body']]
    if bt:
        new_body.set(EP_TYPE, ' '.join(bt))
    new_body.text = '\n'
    new_body.append(top)
    top.tail = '\n'
    if not original:
        fix_zh_spaces(new_body)
    etree.cleanup_namespaces(html, top_nsmap={None: XH, 'epub': EP})
    return html, title


def toml_str(s):
    return json.dumps(s, ensure_ascii=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--map', type=Path)
    ap.add_argument('--out', type=Path)
    a = ap.parse_args()
    map_path = a.map or ROOT / 'jobs' / f"{JOB['id']}.sbp-map.toml"
    rules = tomllib.loads(map_path.read_text(encoding='utf-8')).get('rule', []) if map_path.exists() else []
    out = a.out or WORK / 'source'
    out.mkdir(parents=True, exist_ok=True)
    for p in out.iterdir():  # clear contents; the directory itself may be another process's cwd
        shutil.rmtree(p) if p.is_dir() else p.unlink()
    (out / 'images').mkdir()
    _, docs, missing = translated_documents(WORK)
    names = {d['name']: sbp_name(d['name']) for d in docs}
    lang = JOB.get('language', 'zh-CN')
    src_root = WORK / 'extraction' / 'epub' / 'OEBPS'
    spine = []
    for d in docs:
        html, _ = build_doc(d, rules, names, lang)
        for img in html.iter(q('img')):
            src = img.get('src')
            if src and (src_root / src).exists():
                dest = out / src
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_root / src, dest)
        fn = names[d['name']]
        (out / fn).write_bytes(etree.tostring(html, xml_declaration=True, encoding='utf-8',
                                              doctype='<!DOCTYPE html>'))
        spine.append(fn)
    author = JOB.get('author', '')
    role = 'edt' if '(editor)' in author else 'aut'
    author = author.replace('(editor)', '').strip()
    proc = JOB.get('processing', {})
    meta = [
        '[sbp]', 'version = "0.3"', 'level = 2', '',
        '[book]', f"title = {toml_str(JOB['title'])}",
        f"original_title = {toml_str(JOB.get('original_title', ''))}",
        f'language = {toml_str(lang)}',
        f'creators = [{{ name = {toml_str(author)}, role = "{role}" }}]',
        f"publisher = {toml_str(JOB.get('publisher', ''))}",
        f"identifier = {toml_str('urn:isbn:' + JOB['original_isbn']) if JOB.get('original_isbn') else '\"\"'}",
        f"source = {toml_str('原件：' + JOB['source'].get('kind', '') + '；译写：' + proc.get('translator', ''))}",
        f"privacy = {toml_str(JOB.get('privacy', ''))}",
        'spine = [' + ', '.join(toml_str(s) for s in spine) + ']', '',
    ]
    (out / 'book.toml').write_text('\n'.join(meta), encoding='utf-8')
    rep_dir = WORK / 'review' / 'sbp'
    rep_dir.mkdir(parents=True, exist_ok=True)
    report = {k: (dict(v.most_common()) if isinstance(v, Counter) else v) for k, v in STATS.items()}
    report['missing_units_by_file'] = missing
    report['map'] = str(map_path.relative_to(ROOT)) if map_path.is_relative_to(ROOT) else str(map_path)
    report['documents'] = spine
    (rep_dir / 'convert-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('sections_added', 'zh_spaces_removed', 'pagebreaks')}, ensure_ascii=False))
    print('dropped_class:', report['dropped_class'])
    print(len(spine), 'documents ->', out)


if __name__ == '__main__':
    main()
