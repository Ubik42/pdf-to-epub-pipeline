"""Merge imported translations back into the extracted source XHTML trees.

Shared by build_html.py (HTML reading edition) and sbp_from_epub.py (SBP source).
Inputs: extraction/units.json, extraction/epub/<package dir>/*.xhtml, editing/imported/*.json.
"""
import json

from lxml import etree

XH = 'http://www.w3.org/1999/xhtml'
EP = 'http://www.idpf.org/2007/ops'


def q(tag):
    return f'{{{XH}}}{tag}'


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


def load_translations(work):
    out, notes = {}, {}
    for p in sorted((work / 'editing' / 'imported').glob('*.json')):
        d = json.loads(p.read_text(encoding='utf-8'))
        notes[d['file']] = d.get('notes', [])
        for r in d['records']:
            out[r['id']] = r
    return out, notes


def chapter_label(tree):
    num = tree.find(f".//{q('span')}[@class='chnum']")
    return (num.xpath('string()').strip() if num is not None else '')


def opf_root(work):
    """Directory of the extracted EPUB's package document (OEBPS/, EPUB/, OPS/ ...), from container.xml."""
    base = work / 'extraction' / 'epub'
    c = base / 'META-INF' / 'container.xml'
    if c.exists():
        rf = etree.parse(str(c)).find('.//{urn:oasis:names:tc:opendocument:xmlns:container}rootfile')
        if rf is not None:
            return (base / rf.get('full-path')).parent
    return base / 'OEBPS'


def translated_documents(work, allow_partial=False):
    """Return (units, docs, missing). docs: [{'entry', 'name', 'tree', 'label'}] in spine order."""
    units = json.loads((work / 'extraction' / 'units.json').read_text(encoding='utf-8'))
    tr, _ = load_translations(work)
    src_root = opf_root(work)
    by_file = {}
    for u in units['units']:
        by_file.setdefault(u['file'], []).append(u)
    docs, missing = [], {}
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
        docs.append({'entry': entry, 'name': name, 'tree': tree, 'label': label})
    return units, docs, missing
