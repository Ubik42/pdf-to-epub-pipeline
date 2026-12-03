"""SBP conversion library. Spec: docs/SBP_SPEC.md.

Front ends: sbp_from_epub.py (any EPUB) and sbp_from_job.py (this project's translated publisher EPUBs).

Stages per input document:
  book map (AI-authored decisions, jobs/<id>.sbp-map.toml)
  -> generic normalization (pagebreaks, notes, vocabulary filter, legacy tags, wrappers)
  -> sectioning and splitting (one top-level section per output document)
  -> heading renumbering, CJK spacing
then, across the book: link rewriting, image collection, book.toml, convert report.

Map file:
  [[rule]]  element rules. Match: tag, class (exact string), id, parent ("tag" or "tag.class"),
            file (glob on the package path), only_child (tag), text (regex on the element's text).
            Actions: rename, set_class, set_type ("" removes), unwrap, drop, flatten.
  [[doc]]   document rules, applied after splitting. Match: file (glob), heading (regex on the heading
            text), index (1-based position in output order). Set: type, skip, title, lang.
"""
import fnmatch
import json
import posixpath
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path

from lxml import etree

import sbp_lint as L

XH = L.XH
EP = L.EP
EP_TYPE = L.EP_TYPE
XML_LANG = L.XML_LANG
LEGACY_UNWRAP = {'center', 'font', 'big', 'u', 'strike', 'blink', 'nobr', 'o:p', 'article', 'main', 'hgroup'}
LEGACY_RENAME = {'tt': 'code', 'h5': 'h4', 'h6': 'h4'}
BLOCK_CHILDREN = L.BLOCK | L.STRUCT


def load_map(path):
    """Read a map file; `include = ["shared/x.sbp-map.toml"]` (relative to the file) is merged in first."""
    import tomllib
    path = Path(path)
    if not path.exists():
        return {}
    conf = tomllib.loads(path.read_text(encoding='utf-8'))
    merged = {}
    for inc in conf.get('include', []):
        sub = load_map(path.parent / inc)
        for k, v in sub.items():
            if isinstance(v, list):
                merged.setdefault(k, []).extend(v)
            elif isinstance(v, dict):
                merged.setdefault(k, {}).update(v)
            else:
                merged[k] = v
    for k, v in conf.items():
        if k == 'include':
            continue
        if isinstance(v, list):
            merged.setdefault(k, []).extend(v)
        elif isinstance(v, dict):
            merged.setdefault(k, {}).update(v)
        else:
            merged[k] = v
    return merged


def new_stats():
    return {'rules': Counter(), 'dropped_class': Counter(), 'dropped_attr': Counter(), 'dropped_type': Counter(),
            'dropped_element': Counter(), 'unwrapped': Counter(), 'renamed': Counter(),
            'headings_renumbered': Counter(), 'sections_added': 0, 'documents_split': 0,
            'reflow': Counter(), 'replacements': Counter(), 'br_split': Counter(),
            'zh_spaces_removed': 0, 'zh_punct_fixed': 0, 'pagebreaks': 0, 'noterefs_inferred': 0, 'links_rewritten': 0,
            'links_unresolved': [], 'skipped_documents': [], 'merged_continuations': [],
            'pagebreaks_demoted': Counter(), 'alt_cleaned': 0, 'split_merged': 0, 'endnotes_collected': 0,
            'notes_from_markers': 0, 'notes_unmatched': [], 'index_entries': 0, 'list_items': 0,
            'lists_numbered': 0, 'lists_labeled': 0, 'inserted': Counter(), 'alt_placeholder_cleared': 0}


STATS = new_stats()


def q(tag):
    return f'{{{XH}}}{tag}'


def local(el):
    return L.local(el)


def text_of(el):
    return ' '.join(el.xpath('string()').split())


# ---------- tree helpers ----------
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


def in_foreign(el):
    return L.ns(el) in L.FOREIGN_NS or any(L.ns(a) in L.FOREIGN_NS for a in el.iterancestors())


# ---------- plain-text-derived sources ----------
def display_width(s):
    import unicodedata
    return sum(2 if unicodedata.east_asian_width(ch) in 'WF' else 1 for ch in s)


def reflow(body, conf):
    """Rejoin hard-wrapped lines (one element per line) into paragraphs.

    A paragraph ends at a line clearly shorter than the wrap width, or before a line whose original style
    marks a paragraph start (conf['start_style'], e.g. 'margin-top'). Leading indentation is removed.
    """
    tags = set(conf.get('line_tags', ['p']))
    lines = [el for el in body.iter() if isinstance(el.tag, str) and local(el) in tags
             and not any(local(c) in BLOCK_CHILDREN for c in el)]
    if not lines:
        return
    widths = sorted(display_width(el.xpath('string()').strip()) for el in lines)
    wrap = conf.get('wrap_width') or widths[int(len(widths) * 0.9)]
    slack = conf.get('slack', 4)
    start_style = conf.get('start_style')
    keep = re.compile(conf['standalone']) if conf.get('standalone') else None
    current, prev_short = None, True
    for el in lines:
        text = el.xpath('string()').strip()
        if not text:
            drop(el)
            prev_short = True
            continue
        starts = (current is None or prev_short or el.getparent() is not current.getparent()
                  or (start_style and start_style in (el.get('style') or ''))
                  or (keep is not None and keep.search(text)))
        if el.text:
            el.text = el.text.lstrip(' \t　\n')
        if starts:
            current = el
            el.tag = q('p')
            STATS['reflow']['paragraphs'] += 1
        else:
            last = current[-1] if len(current) else None
            if last is not None:
                last.tail = (last.tail or '') + (el.text or '')
            else:
                current.text = (current.text or '') + (el.text or '')
            for c in list(el):
                current.append(c)
            drop(el)
            STATS['reflow']['lines_joined'] += 1
        prev_short = display_width(text) < wrap - slack or (keep is not None and keep.search(text))


def apply_replacements(body, reps):
    for r in reps:
        rx = re.compile(r['pattern'])
        for el in body.iter():
            if not isinstance(el.tag, str):
                continue
            for attr in ('text', 'tail'):
                v = getattr(el, attr)
                if v and rx.search(v):
                    new, n = rx.subn(r.get('with', ''), v)
                    setattr(el, attr, new)
                    STATS['replacements'][r.get('note', r['pattern'])] += n


# ---------- book map ----------
def matches(rule, el, name, orig):
    if 'tag' in rule and local(el) != rule['tag']:
        return False
    if 'class' in rule and (orig.get(el) or '') != rule['class']:
        return False
    if 'id' in rule and el.get('id') != rule['id']:
        return False
    if 'src' in rule and not re.search(rule['src'], el.get('src') or '', re.I):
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
    if 'contains' in rule and el.find(f".//{q(rule['contains'])}") is None:
        return False
    if 'not_contains' in rule and el.find(f".//{q(rule['not_contains'])}") is not None:
        return False
    if 'text' in rule and not re.search(rule['text'], text_of(el)):
        return False
    return True


def apply_map(body, rules, name):
    orig = {el: el.get('class') for el in body.iter() if isinstance(el.tag, str)}  # match on source classes
    redo = []
    _apply_rules(list(body.iter()), rules, name, orig, redo)
    if redo:  # a paragraph that received a merged continuation is matched again (e.g. merge, then split_term)
        _apply_rules(redo, [r if not r.get('merge_into_previous') else {**r, 'tag': '\0'} for r in rules],
                     name, orig, [])


def _apply_rules(elements, rules, name, orig, redo):
    for el in elements:
        if not isinstance(el.tag, str) or el.getparent() is None:
            continue
        for i, r in enumerate(rules):
            if not matches(r, el, name, orig):
                continue
            STATS['rules'][f"{i}:{r.get('tag', '*')}.{r.get('class', r.get('id', ''))}"] += 1
            if r.get('flatten'):
                text = text_of(el)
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
            if 'set_alt' in r:  # image description written by the assistant from the picture itself
                for im in ([el] if local(el) == 'img' else list(el.iter(q('img')))):
                    im.set('alt', r['set_alt'])
                    STATS['rules'][f'{i}:set_alt'] += 1
            if r.get('sub'):
                rx, rep = re.compile(r['sub'][0]), r['sub'][1]
                for d in el.iter():
                    for attr in ('text', 'tail'):
                        v = getattr(d, attr) if (d is not el or attr == 'text') else None
                        if v and rx.search(v):
                            setattr(d, attr, rx.sub(rep, v))
                STATS['rules'][f'{i}:sub'] += 1
            if r.get('sub_prefix') and el.text:
                el.text = re.sub(r['sub_prefix'], '', el.text, count=1)
            if r.get('sub_suffix'):
                last = el
                while len(last) and not (last[-1].tail or '').strip():
                    last = last[-1]
                if len(last) and (last[-1].tail or '').strip():
                    last[-1].tail = re.sub(r['sub_suffix'], '', last[-1].tail, count=1)
                elif last.text:
                    last.text = re.sub(r['sub_suffix'], '', last.text, count=1)
            if r.get('math_display_block'):
                for m in el.iter('{http://www.w3.org/1998/Math/MathML}math'):
                    m.set('display', 'block')
                STATS['rules'][f'{i}:math-block'] += 1
            if r.get('section_type'):
                el.set('class', ((el.get('class') or '') + ' x-sbp-section-' + r['section_type']).strip())
            if r.get('note_from_marker'):
                note_from_marker(el)
                break
            if r.get('merge_into_previous'):
                prev = el.getprevious()
                moved = []
                while prev is not None and (not isinstance(prev.tag, str) or 'pagebreak' in L.types(prev)
                                            or local(prev) in FLOATING):
                    if not isinstance(prev.tag, str) or 'pagebreak' in L.types(prev):
                        moved.append(prev)  # floats (figures, boxes) stay where they are
                    prev = prev.getprevious()
                if prev is not None and local(prev) == local(el):
                    for m in reversed(moved):  # page markers between the halves go to the end of the first half
                        if isinstance(m.tag, str):
                            m.tail = None
                            prev.append(m)
                    last = prev[-1] if len(prev) else None
                    if last is not None:
                        last.tail = (last.tail or '') + (el.text or '')
                    else:
                        prev.text = (prev.text or '') + (el.text or '')
                    for c in list(el):
                        prev.append(c)
                    drop(el)
                    STATS['rules'][f'{i}:merged'] += 1
                    if prev not in redo:
                        redo.append(prev)
                break
            if r.get('figure_from_previous'):
                label = re.compile(r.get('label_pattern', r'^\(?[a-z0-9]\)?$'))
                prev = el.getprevious()
                while prev is not None and isinstance(prev.tag, str) and 'pagebreak' in L.types(prev):
                    prev = prev.getprevious()
                if prev is not None and local(prev) == 'figure' and prev.find(q('figcaption')) is None:
                    el.tag = q('figcaption')
                    prev.tail, el.tail = el.tail, prev.tail
                    prev.append(el)
                    STATS['rules'][f'{i}:figure'] += 1
                    break
                take, prev = [], el.getprevious()
                while prev is not None and isinstance(prev.tag, str) and (
                        (prev.xpath('.//*[local-name()="img"]') and not prev.xpath('string()').strip())
                        or label.match(prev.xpath('string()').strip())
                        or 'pagebreak' in L.types(prev)):
                    take.append(prev)
                    prev = prev.getprevious()
                if take and any(t.xpath('.//*[local-name()="img"]') for t in take):
                    fig = etree.Element(q('figure'))
                    el.addprevious(fig)
                    for t in reversed(take):
                        fig.append(t)
                    el.tag = q('figcaption')
                    fig.tail, el.tail = el.tail, None
                    fig.append(el)
                    for t in list(fig):
                        if local(t) == 'p' and t.xpath('.//*[local-name()="img"]') and not t.xpath('string()').strip():
                            unwrap(t)
                    STATS['rules'][f'{i}:figure'] += 1
                break
            if r.get('table_caption'):
                nxt = el.getnext()
                extra = None
                if nxt is not None and local(nxt) == 'p' and nxt.getnext() is not None and (
                        local(nxt.getnext()) == 'table' or nxt.getnext().xpath('.//*[local-name()="table"]')):
                    extra, nxt = nxt, nxt.getnext()
                table = None
                if nxt is not None and local(nxt) == 'table':
                    table = nxt
                elif nxt is not None and nxt.xpath('.//*[local-name()="table"]'):
                    table = nxt.xpath('.//*[local-name()="table"]')[0]
                if table is None:  # caption printed after the table
                    prev = el.getprevious()
                    if prev is not None and local(prev) == 'table' and prev.find(q('caption')) is None:
                        table = prev
                if table is not None:
                    cap = etree.Element(q('caption'))
                    lab = etree.SubElement(cap, q('span'))
                    lab.set('class', 'sbp-label')
                    lab.text = text_of(el)
                    if extra is not None:
                        lab.tail = text_of(extra)
                        drop(extra)
                    table.insert(0, cap)
                    drop(el)
                    STATS['rules'][f'{i}:caption'] += 1
                break
            if r.get('split_term'):
                txt = re.sub(r'\s+', ' ', el.xpath('string()')).strip()
                m = re.match(r'^(.{1,40}?)\s*[' + r['split_term'] + r']\s*(.+)$', txt)
                if m:
                    dl = etree.Element(q('dl'))
                    etree.SubElement(dl, q('dt')).text = m.group(1)
                    etree.SubElement(dl, q('dd')).text = m.group(2)
                    dl.tail = el.tail
                    el.addprevious(dl)
                    el.getparent().remove(el)
                    STATS['rules'][f'{i}:term'] += 1
                break
            if r.get('wrap_code'):
                wrap_code(el, re.compile(r['wrap_code']))
            if r.get('index_level'):
                el.set('data-sbp-index-level', str(int(r['index_level'])))  # nested by build_index_lists()
            if r.get('list_level'):  # flat numbered or bulleted paragraphs → nested ol/ul (build_lists)
                el.set('data-sbp-list', f"{r.get('list', 'ol')}|{int(r['list_level'])}")
                if r.get('list_marker'):
                    el.set('data-sbp-list-marker', r['list_marker'])
            if r.get('list_continue'):  # a continuation line: goes into the previous list item
                el.set('data-sbp-list', 'cont|0')
            if r.get('split_at'):
                # one source element holds two (e.g. a credit line merged with the next epigraph):
                # cut its plain text at the first match; the rest becomes a sibling described by split_rest
                txt = el.xpath('string()')
                m = re.search(r['split_at'], txt)
                if m and m.start() > 0:
                    rest = r.get('split_rest', {})
                    twin = etree.Element(q(rest.get('tag', local(el))))
                    if rest.get('class'):
                        twin.set('class', rest['class'])
                    if rest.get('type'):
                        twin.set(EP_TYPE, rest['type'])
                    twin.text = txt[m.start():].strip()
                    for c in list(el):
                        el.remove(c)
                    el.text = txt[:m.start()].rstrip()
                    twin.tail, el.tail = el.tail, None
                    if rest.get('wrap'):  # e.g. the rest is a quotation: blockquote[epigraph] > p
                        box = etree.Element(q(rest['wrap']))
                        if rest.get('wrap_type'):
                            box.set(EP_TYPE, rest['wrap_type'])
                        box.tail, twin.tail = twin.tail, None
                        box.append(twin)
                        twin = box
                    if rest.get('place') == 'after_parent' and el.getparent() is not None and el.getparent().getparent() is not None:
                        el.getparent().addnext(twin)  # el already sits in a wrapper made by an earlier rule
                    else:
                        el.addnext(twin)
                    for _ in range(rest.get('take_next', 0)):  # pull the following element(s) into the new wrapper
                        nxt = twin.getnext()
                        while nxt is not None and not isinstance(nxt.tag, str):
                            nxt = nxt.getnext()
                        if nxt is None:
                            break
                        tail, nxt.tail = nxt.tail, None
                        twin.append(nxt)
                        twin.tail = (twin.tail or '') + (tail or '')
                    STATS['rules'][f'{i}:split_at'] += 1
            if r.get('wrap'):
                # wrap this element and the next N element siblings (wrap_next, default 0) in a new container
                box = etree.Element(q(r['wrap']))
                if r.get('wrap_type'):
                    box.set(EP_TYPE, r['wrap_type'])
                if r.get('wrap_class'):
                    box.set('class', r['wrap_class'])
                group, nxt = [el], el.getnext()
                while nxt is not None and len(group) <= r.get('wrap_next', 0):
                    if isinstance(nxt.tag, str):
                        group.append(nxt)
                    nxt = nxt.getnext()
                el.addprevious(box)
                box.tail, group[-1].tail = group[-1].tail, None
                for g in group:
                    box.append(g)
                STATS['rules'][f'{i}:wrap'] += 1
            if r.get('break_before'):
                # a scene break the original shows only as extra space above a paragraph (p.noindent_topspace)
                prev = el.getprevious()
                if prev is not None and local(prev) not in ('hr', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'header'):
                    hr = etree.Element(q('hr'))
                    el.addprevious(hr)
                    STATS['rules'][f'{i}:break_before'] += 1
            if r.get('caption_for_next'):
                # a label before its figure ("例1-1"): becomes the figcaption of the next figure,
                # or wraps the next image-only block into a figure
                nxt = el.getnext()
                while nxt is not None and not isinstance(nxt.tag, str):
                    nxt = nxt.getnext()
                want = r['caption_for_next']
                want = [want] if isinstance(want, str) else want
                skip = r.get('caption_skip', [])  # "tag.class" (source class) allowed between label and figure
                while nxt is not None and (not isinstance(nxt.tag, str)
                                           or f"{local(nxt)}.{orig.get(nxt) or ''}" in skip):
                    nxt = nxt.getnext()
                if nxt is not None and local(nxt) in want:
                    if local(nxt) != 'figure':
                        fig = etree.Element(q('figure'))
                        nxt.addprevious(fig)
                        fig.tail, nxt.tail = nxt.tail, None
                        fig.append(nxt)
                        if local(nxt) in ('p', 'div') and nxt.find(q('img')) is not None and not has_direct_text(nxt):
                            unwrap(nxt)
                        nxt = fig
                    tail = el.tail
                    el.getparent().remove(el)
                    el.tag, el.tail = q('figcaption'), None
                    for k in list(el.attrib):
                        if k != 'id':
                            del el.attrib[k]
                    kids = [k for k in el if isinstance(k.tag, str)]
                    if len(kids) == 1 and local(kids[0]) in ('p', 'div') and not (el.text or '').strip():
                        unwrap(kids[0])  # div.caption > p: the caption text itself
                    nxt.insert(0, el)
                    prev = nxt.getprevious()
                    if tail and tail.strip():
                        if prev is not None:
                            prev.tail = (prev.tail or '') + tail
                        else:
                            nxt.getparent().text = (nxt.getparent().text or '') + tail
                    STATS['rules'][f'{i}:caption_for_next'] += 1
                break
            if r.get('figure_caption_next'):
                nxt = el.getnext()
                fig = etree.Element(q('figure'))
                el.addprevious(fig)
                fig.tail = el.tail
                el.tail = None
                fig.append(el)
                if nxt is not None and isinstance(nxt.tag, str) and local(nxt) == r['figure_caption_next']:
                    nxt.tag = q('figcaption')
                    tail, nxt.tail = nxt.tail, None
                    fig.append(nxt)
                    fig.tail = (fig.tail or '') + (tail or '')
                if local(el) in ('div', 'p', 'span'):
                    unwrap(el)
                break
            if r.get('join_br'):
                for br in list(el.iter(q('br'))):  # a stray line break inside a sentence
                    tail = br.tail or ''
                    prev = br.getprevious()
                    if prev is not None:
                        prev.tail = (prev.tail or '').rstrip() + ' ' + tail.lstrip()
                    else:
                        br.getparent().text = (br.getparent().text or '').rstrip() + ' ' + tail.lstrip()
                    br.getparent().remove(br)
                    STATS['rules'][f'{i}:join_br'] += 1
                break
            if r.get('split_br'):
                for c in list(el):  # a br nested in an inline wrapper (span.script): lift the wrapper first
                    if local(c) != 'br' and any(True for _ in c.iter(q('br'))):
                        idx, prev = el.index(c), c.getprevious()
                        if prev is not None:
                            prev.tail = (prev.tail or '') + (c.text or '')
                        else:
                            el.text = (el.text or '') + (c.text or '')
                        kids = list(c)
                        if kids:
                            kids[-1].tail = (kids[-1].tail or '') + (c.tail or '')
                        elif prev is not None:
                            prev.tail += c.tail or ''
                        else:
                            el.text += c.tail or ''
                        el.remove(c)
                        for j, k in enumerate(kids):
                            el.insert(idx + j, k)
                pieces, cur = [], [el.text or '']
                for c in list(el):
                    if local(c) == 'br':
                        pieces.append(cur)
                        cur = [c.tail or '']
                    else:
                        cur.append(c)
                pieces.append(cur)
                for piece in pieces:
                    p = etree.Element(el.tag, {k: v for k, v in el.attrib.items() if k != 'id'})
                    p.text = piece[0].lstrip()
                    for c in piece[1:]:
                        p.append(c)
                    if p.xpath('string()').strip() or len(p):
                        el.addprevious(p)
                        STATS['rules'][f'{i}:split_br'] += 1
                for c in list(el):
                    el.remove(c)
                el.text = ''
                drop(el)
                break
            if r.get('drop_until'):
                stop = re.compile(r['drop_until'])
                sib = el.getnext()
                while sib is not None and not (isinstance(sib.tag, str) and stop.search(text_of(sib))):
                    nxt = sib.getnext()
                    drop(sib)
                    STATS['rules'][f'{i}:drop_until'] += 1
                    sib = nxt
                drop(el)
            elif 'as_text' in r:
                # an image standing for a character (a checkbox square before a survey option): the character
                el.tail = r['as_text'] + (el.tail or '').lstrip()
                drop(el)
            elif r.get('drop'):
                drop(el)
            elif r.get('unwrap'):
                unwrap(el)
            if not r.get('continue'):  # continue = true: later matching rules also apply
                break


# ---------- generic normalization ----------
def page_title(el):
    """Printed page label of a page marker, or None when the marker counts PDF pages (SBP-CTL-004)."""
    t = (el.get('title') or '').strip()
    if t and L.PAGE_LABEL.match(t):
        return t
    for v in (el.get('aria-label'), t, (el.text or '').strip()):
        v = (v or '').strip()
        if not v:
            continue
        m = re.search(r'原书\s*第?\s*([0-9ivxlcdm]+[a-z]?)\s*页?\s*$', v, re.I)  # "PDF 19 · 原书 3"
        if m:
            return m.group(1)
        if L.PRODUCTION_INFO.search(v) or 'PDF' in v.upper():
            return None
        m = (re.search(r'第\s*([0-9ivxlcdm]+[a-z]?)\s*页', v, re.I)
             or re.search(r'(?:page|p\.)\s*([0-9ivxlcdm]+[a-z]?)\.?\s*$', v, re.I)
             or re.match(r'^([0-9ivxlcdm]+[a-z]?)$', v, re.I))
        if m:
            return m.group(1)
    m = re.match(r'^(?:page|pg|p)[-_]?([0-9ivxlcdm]+[a-z]?)$', el.get('id') or '', re.I)
    return m.group(1) if m else None


NESTED_SECTION_TYPES = ('subchapter', 'example', 'practice', 'practices', 'learning-objectives', 'summary')


def type_ok(tag, t, is_top, doc_type):
    if doc_type == 'index' and t in L.INDEX_TYPES:
        return True
    if tag == 'aside' and t == 'endnote':
        return True  # intermediate: collect_endnotes() moves these into the endnotes document
    if tag == 'section':
        return t in L.DOC_TYPES if is_top else t in NESTED_SECTION_TYPES
    if tag == 'li':
        return t == 'endnote'
    return t in L.TYPES_BY_TAG.get(tag, set())


def has_direct_text(el):
    if (el.text or '').strip():
        return True
    return any((c.tail or '').strip() for c in el)


def normalize(body, top, doc_type):
    for el in list(body.iter()):
        if not isinstance(el.tag, str) or el.getparent() is None or in_foreign(el):
            continue
        tag = local(el)
        if tag in LEGACY_RENAME:
            STATS['renamed'][f'{tag}->{LEGACY_RENAME[tag]}'] += 1
            el.tag = q(LEGACY_RENAME[tag])
            tag = LEGACY_RENAME[tag]
        ts = L.types(el)
        if 'pagebreak' in ts or (tag == 'span' and el.get('class') == 'pb'):
            title, eid, tail = page_title(el), el.get('id'), el.tail
            el.clear()
            el.tail = tail
            el.tag = q('span')
            if title is None:
                # not a printed page (e.g. PDF index): keep a plain anchor so links still resolve
                if eid:
                    el.set('id', eid)
                    STATS['pagebreaks_demoted']['非印刷页码→普通锚点'] += 1
                else:
                    drop(el)
                    STATS['pagebreaks_demoted']['非印刷页码→删除'] += 1
                continue
            if eid:
                el.set('id', eid)
            el.set(EP_TYPE, 'pagebreak')
            el.set('title', title)
            STATS['pagebreaks'] += 1
            continue
        if tag == 'a' and 'backlink' in ts:
            STATS['unwrapped']['a[backlink]'] += 1
            unwrap(el)
            continue
        if tag in ('script', 'style', 'link', 'meta', 'object', 'iframe', 'form', 'input', 'button', 'nav'):
            STATS['dropped_element'][tag] += 1
            drop(el)
            continue
        allowed = L.GLOBAL_ATTRS | L.ELEMENT_ATTRS.get(tag, set())
        for attr in list(el.attrib):
            if attr.startswith('data-sbp-'):
                continue  # converter-internal markers, consumed later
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
            elif EP_TYPE in el.attrib:
                del el.attrib[EP_TYPE]
        cls = (el.get('class') or '').split()
        if 'class' in el.attrib and not cls:
            del el.attrib['class']
        if cls:
            keep = [c for c in cls if c in L.SBP_CLASSES or c.startswith('x-')
                    or (tag == 'code' and L.CODE_LANG.match(c))]
            if len(keep) != len(cls):
                STATS['dropped_class'][f"{tag}.{' '.join(c for c in cls if c not in keep)}"] += 1
            if keep:
                el.set('class', ' '.join(keep))
            else:
                del el.attrib['class']
        if tag == 'a' and not el.get('href'):
            STATS['renamed']['a(无链接)->span'] += 1
            el.tag = q('span')
    for el in reversed(list(body.iter())):
        if not isinstance(el.tag, str) or el.getparent() is None or el is top or in_foreign(el):
            continue
        tag = local(el)
        if tag in LEGACY_UNWRAP or (tag in ('span', 'div') and not el.attrib):
            if tag == 'div' and has_direct_text(el) and not any(local(c) in BLOCK_CHILDREN for c in el):
                el.tag = q('p')  # a text-bearing div is a paragraph
                STATS['renamed']['div(文字)->p'] += 1
                continue
            STATS['unwrapped'][tag] += 1
            unwrap(el)
        elif tag == 'img':
            alt = el.get('alt')
            if alt is None:
                el.set('alt', '')
            elif L.PRODUCTION_INFO.search(alt):
                new = re.sub(r'[（(]?\s*[，,]?\s*(?:原)?PDF\s*第?\s*\d+\s*页\s*[）)]?', '', alt)
                new = L.PRODUCTION_INFO.sub('', new).strip(' ，,（）()')
                el.set('alt', new)
                STATS['alt_cleaned'] += 1
    for el in body.iter(*(q(t) for t in ('h1', 'h2', 'h3', 'h4', 'dt'))):
        kids = [c for c in el if isinstance(c.tag, str)]
        if len(kids) == 1 and local(kids[0]) in ('b', 'strong') and not (el.text or '').strip() \
                and not (kids[0].tail or '').strip():
            STATS['unwrapped'][f'{local(el)}>b'] += 1
            unwrap(kids[0])


def infer_notes(body):
    """Translated or legacy markup often loses epub:type; restore noteref and drop links back from notes."""
    for n in [el for el in body.iter() if isinstance(el.tag, str) and set(L.types(el)) & L.NOTE_TYPES]:
        if not n.get('id'):  # id on an empty anchor inside the note: move it to the note itself
            inner = next((d for d in n.iter() if d is not n and isinstance(d.tag, str) and d.get('id')
                          and not len(d) and not (d.text or '').strip()), None)
            if inner is not None:
                n.set('id', inner.get('id'))
                drop(inner)
                STATS['renamed']['注释 id 上移'] += 1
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


def unwrap_bare_sections(top):
    for sec in reversed(list(top.iter(q('section')))):
        if sec is not top and not sec.attrib and L.Linter.own_heading(sec) is None:
            STATS['unwrapped']['section(无标题)'] += 1
            unwrap(sec)


def sectionize(sec, top=False):
    own = L.Linter.own_heading(sec)
    if top and own is not None:
        # several headings at the top level: they are siblings (chapters in one file), not one title
        direct = [c for c in sec if isinstance(c.tag, str) and local(c) in L.HEADINGS]
        if direct:
            best = min(L.HEADINGS[local(c)] for c in direct)
            if sum(1 for c in direct if L.HEADINGS[local(c)] == best) >= 2 and L.HEADINGS[local(own)] == best:
                own = None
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


def renumber_headings(sec, depth=1):
    h = L.Linter.own_heading(sec)
    if h is not None and depth <= 4 and local(h) != f'h{depth}':
        STATS['headings_renumbered'][f'{local(h)}->h{depth}'] += 1
        h.tag = q(f'h{depth}')
    for c in sec:
        if isinstance(c.tag, str) and local(c) == 'section':
            renumber_headings(c, depth + 1)


def ignorable(el):
    if not isinstance(el.tag, str):
        return True
    return local(el) == 'hr' or (local(el) in ('p', 'div', 'br') and not el.xpath('string()').strip()
                                 and not el.xpath('.//*[local-name()="img"]'))


def split_top(top):
    """A top section without its own heading that only groups sections becomes several documents."""
    if L.Linter.own_heading(top) is not None:
        return [top]
    kids = [c for c in top if isinstance(c.tag, str)]
    secs = [c for c in kids if local(c) == 'section']
    if not secs:
        return [top]
    first = kids.index(secs[0])
    prelude = [c for c in kids[:first] if not ignorable(c)]
    rest = [c for c in kids[first:] if local(c) != 'section' and not ignorable(c)]
    if rest:
        return [top]  # content between chapters: leave for the book map / lint
    parts = []
    if prelude:
        pre = etree.Element(q('section'))
        for c in kids[:first]:
            pre.append(c)
        parts.append(pre)
    parts.extend(secs)
    STATS['documents_split'] += 1
    return parts


# ---------- CJK spacing ----------
def text_segments(el, out, own=None):
    own = own or L.Linter.lang(el)
    out.append((el, 'text'))
    for c in el:
        if isinstance(c.tag, str):
            tag = local(c)
            clang = c.get('lang') or c.get(XML_LANG)
            opaque = ((clang and clang[:2].lower() != own[:2]) or tag in L.TEXT_EXCLUDE or tag in L.TEXT_BLOCKS
                      or tag in ('ul', 'ol', 'dl', 'table', 'blockquote', 'figure') or L.ns(c) in L.FOREIGN_NS
                      or (tag == 'a' and c.xpath('string()').strip().startswith(('http', 'www.'))))
            if opaque:
                out.append(None)
            else:
                text_segments(c, out, own)
        else:
            out.append(None)
        out.append((c, 'tail'))


ZH_PUNCT_MAP = {',': '，', ';': '；', ':': '：', '?': '？', '!': '！', '(': '（', ')': '）'}
ZH_PUNCT_RX = re.compile(rf'(?<=[{L.HAN}])[,;:?!]|[,;:](?=[{L.HAN}])|[(](?=[{L.HAN}])|(?<=[{L.HAN}])[(]|[)](?=[{L.HAN}])|(?<=[{L.HAN}])[)]')
ZH_HALF_PAIR_RX = re.compile(r'（([^（）()]*)\)|\(([^（）()]*)）')  # a pair with mixed widths
ZH_ELLIPSIS_RX = re.compile(rf'(?<=[{L.HAN}，。！？”])(?:\.{{3,}}|。{{3,}}|…(?!…))')


def verbatim(el):
    return any('sbp-verbatim' in (a.get('class') or '').split() for a in [el, *el.iterancestors()])


def fix_pairs_across(el, segs):
    """A bracket pair split by inline elements (math, links) keeps one width: '（' … ')' → '（' … '）'."""
    stack = []
    for s in segs:
        if s is None:
            continue
        v = getattr(s[0], s[1]) or ''
        for k, ch in enumerate(v):
            if ch in '(（':
                stack.append((s, k, ch))
            elif ch in ')）' and stack:
                s0, k0, ch0 = stack.pop()
                if (ch0 == '（') != (ch == '）'):
                    if ch == ')':
                        cur = getattr(s[0], s[1])
                        setattr(s[0], s[1], cur[:k] + '）' + cur[k + 1:])
                    else:
                        cur = getattr(s0[0], s0[1])
                        setattr(s0[0], s0[1], cur[:k0] + '（' + cur[k0 + 1:])
                    STATS['zh_punct_fixed'] += 1


def fix_zh_punct(body):
    """GB/T 15834: full-width punctuation next to Chinese characters; …… for ellipses (SBP-ZH-002/004)."""
    for el in body.iter(*(q(t) for t in L.TEXT_BLOCKS)):
        if not L.Linter.lang(el).startswith('zh') or verbatim(el):
            continue
        segs = []
        text_segments(el, segs)
        for s in segs:
            if s is None:
                continue
            v = getattr(s[0], s[1])
            if not v:
                continue
            new, n = ZH_PUNCT_RX.subn(lambda m: ZH_PUNCT_MAP[m.group(0)], v)
            new, j = ZH_HALF_PAIR_RX.subn(lambda m: '（' + (m.group(1) if m.group(1) is not None else m.group(2)) + '）', new)
            n += j
            new, k = ZH_ELLIPSIS_RX.subn('……', new)
            if n or k:
                setattr(s[0], s[1], new)
                STATS['zh_punct_fixed'] += n + k
        fix_pairs_across(el, segs)


def split_br_blocks(body):
    """p with line breaks: ≥3 short lines (each ≤ 14 chars) become a list, otherwise one p per line."""
    for p in list(body.iter(q('p'))):
        if p.getparent() is None or p.find(q('br')) is None or any(
                'sbp-verse' in (a.get('class') or '') or local(a) in ('address', 'td', 'th') for a in p.iterancestors()):
            continue
        pieces, cur = [], [p.text or '']
        for c in list(p):
            if isinstance(c.tag, str) and local(c) == 'br':
                pieces.append(cur)
                cur = [c.tail or '']
            else:
                cur.append(c)
        pieces.append(cur)
        texts = [(pc[0] + ''.join(c.xpath('string()') + (c.tail or '') for c in pc[1:] if isinstance(c.tag, str))).strip()
                 for pc in pieces]
        keep = [(pc, t) for pc, t in zip(pieces, texts) if t or len(pc) > 1]
        as_list = len(keep) >= 3 and all(len(t) <= 14 for _, t in keep)
        container = etree.Element(q('ul')) if as_list else None
        for pc, t in keep:
            item = etree.Element(q('li') if as_list else q('p'))
            item.text = pc[0].strip()
            for c in pc[1:]:
                item.append(c)
            if as_list:
                container.append(item)
            else:
                p.addprevious(item)
        if as_list:
            p.addprevious(container)
        STATS['br_split']['列表' if as_list else '分段'] += 1
        p.getparent().remove(p)


BULLET = re.compile(r'^\s*[·•●▪◆\-–]\s*')


def bullets_to_list(body):
    """Runs of ≥2 sibling paragraphs that start with a bullet glyph become ul/li."""
    for parent in list(body.iter()):
        if not isinstance(parent.tag, str) or local(parent) in ('ul', 'ol', 'li'):
            continue
        run = []
        for c in list(parent) + [None]:
            if c is not None and isinstance(c.tag, str) and local(c) == 'p' and BULLET.match(c.text or ''):
                run.append(c)
                continue
            if c is not None and isinstance(c.tag, str) and 'pagebreak' in L.types(c) and run:
                run.append(c)
                continue
            items = [r for r in run if local(r) == 'p']
            if len(items) >= 2:
                while run and local(run[-1]) != 'p':
                    run.pop()
                ul = etree.Element(q('ul'))
                run[0].addprevious(ul)
                ul.tail = run[-1].tail
                for r in run:
                    if local(r) == 'p':
                        r.tag = q('li')
                        r.text = BULLET.sub('', r.text or '', count=1)
                    r.tail = None
                    ul.append(r)
                STATS['br_split']['项目符号列表'] += 1
            run = []


NUMBERED = re.compile(r'^\s*(?:[（(]\s*([0-9]{1,2}|[a-z])\s*[）)]|([0-9]{1,2})\s*[.．](?![0-9])\s*(?=\S))')


def numbered_value(m):
    tok = m.group(1) or m.group(2)
    return (('d', int(tok)) if tok.isdigit() else ('a', ord(tok) - 96)), bool(m.group(1))


def numbered_to_list(body):
    """Runs of ≥2 sibling paragraphs numbered 1. 2. 3. … (each one more than the last) become ol/li;
    number_list() turns the literal numbers into list numbering. Page markers inside a run stay in it."""
    made = 0
    for parent in list(body.iter()):
        if not isinstance(parent.tag, str) or local(parent) in ('ol', 'ul', 'li'):
            continue
        run, last = [], None
        for c in list(parent) + [None]:
            m = NUMBERED.match(c.text or '') if c is not None and isinstance(c.tag, str) and local(c) == 'p'                 and not c.get('data-sbp-list') else None
            v = numbered_value(m) if m else None   # ((kind, number), parenthesised)
            if v and (last is None and v[0][1] == 1 or last is not None and v[1] == last[1]
                      and v[0][0] == last[0][0] and v[0][1] == last[0][1] + 1):
                run.append(c)
                last = v
                continue
            if c is not None and isinstance(c.tag, str) and 'pagebreak' in L.types(c) and run:
                run.append(c)
                continue
            items = [r for r in run if local(r) == 'p']
            if len(items) >= 2:
                while local(run[-1]) != 'p':
                    run.pop()
                ol = etree.Element(q('ol'))
                run[0].addprevious(ol)
                ol.tail = run[-1].tail
                for r in run:
                    r.tail = None
                    if local(r) != 'p':  # a page marker between items goes to the end of the previous item
                        ol[-1].append(r)
                        continue
                    r.tag = q('li')
                    if not r.get('class', '').startswith('x-'):
                        r.attrib.pop('class', None)  # the paragraph's publisher class described the p, not the item
                    ol.append(r)
                number_list(ol, LIST_MARK)
                made += 1
            run, last = [], None
            if v and v[0][1] == 1:  # a "1." that broke the sequence starts the next run
                run, last = [c], v
    STATS['br_split']['编号列表'] += made


HEADING_NUM = re.compile(r'^\s*(第[0-9一二三四五六七八九十百零〇]+(?:部分|[章篇节部回卷编])|[0-9]+(?:\.[0-9]+)+|[0-9]+(?=\s)|'
                         r'[一二三四五六七八九十]+、|Chapter\s+[0-9IVXLC]+[.:]?|CHAPTER\s+[0-9IVXLC]+[.:]?)\s*')


CAPTION_LABEL = re.compile(r'^\s*((?:谱例|例|图|表|Figure|Fig\.|Table|Example)\s*[0-9A-Z]+(?:\s*[-—–.．·]\s*[0-9]+)*[a-z]?)(?=\s|[^0-9A-Za-z.．—–-])')
CAPTION_LABEL_ONLY = re.compile(r'^\s*((?:谱例|例|图|表|Figure|Fig\.|Table|Example)\s*[0-9A-Z]+(?:\s*[-—–.．·]\s*[0-9]+)*[a-z]?)\s*$')


def clear_placeholder_alt(top):
    """alt="原书插图" next to a real figcaption says nothing; an empty alt lets the caption speak (SBP 6)."""
    for im in top.iter(q('img')):
        alt = im.get('alt') or ''
        fig = next((a for a in im.iterancestors() if local(a) == 'figure'), None)
        if alt.strip() and L.ALT_PLACEHOLDER.match(alt) and fig is not None and fig.find(q('figcaption')) is not None:
            im.set('alt', '')
            STATS['alt_placeholder_cleared'] += 1


def label_captions(top):
    """Wrap a leading caption label ("例2—1", "图 1.1") in span.sbp-label; the theme spaces it from the title."""
    for c in top.iter(q('figcaption'), q('caption')):
        if c.find(f'.//{q("span")}[@class="sbp-label"]') is not None or not c.text:
            continue
        m = CAPTION_LABEL.match(c.text) or CAPTION_LABEL_ONLY.match(c.text)  # the caption may be the label alone
        if not m:
            continue
        lab = etree.Element(q('span'))
        lab.set('class', 'sbp-label')
        lab.text = m.group(1)
        lab.tail = c.text[m.end():].lstrip()
        c.text = None
        c.insert(0, lab)
        STATS['renamed']['图注标签→sbp-label'] += 1


def number_headings(top):
    """Wrap a leading heading number in span.sbp-num, so spacing between number and title is the theme's job."""
    for h in top.iter(q('h1'), q('h2'), q('h3'), q('h4')):
        if h.find(f'.//{q("span")}[@class="sbp-num"]') is not None:
            continue
        m = HEADING_NUM.match(h.text or '')
        if not m or not (h.text or '')[m.end():].strip() and not len(h):
            continue
        num = etree.Element(q('span'))
        num.set('class', 'sbp-num')
        num.text = m.group(1)
        num.tail = (h.text or '')[m.end():]
        h.text = None
        h.insert(0, num)
        STATS['renamed']['标题编号→sbp-num'] += 1


LAYOUT_WS = ' \u3000\t\r\n'


FLOATING = {'figure', 'aside', 'table'}
NOTE_MARKERS = '①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳*†‡§'
MARKER_SEQ = [0]


def _segments(el):
    """Text slots in document order, skipping MathML/SVG, code and links (a marker must not land there)."""
    if L.ns(el) in L.FOREIGN_NS or local(el) in L.TEXT_EXCLUDE or local(el) == 'a':
        return []
    out = [(el, 'text')]
    for c in el:
        if isinstance(c.tag, str):
            out.extend(_segments(c))
        out.append((c, 'tail'))
    return out


def note_from_marker(el):
    """A page footnote whose text starts with ①/*: make it an aside[footnote] and link the same marker in
    the closest preceding text."""
    block = el if local(el) in ('p', 'div') else next((a for a in el.iterancestors() if local(a) in ('p', 'div')), el)
    text = text_of(block)
    marker = text[:1]
    if marker not in NOTE_MARKERS:
        return
    MARKER_SEQ[0] += 1
    nid = f'fn-m{MARKER_SEQ[0]}'
    found = None
    math_marker = None
    sib = block.getprevious()
    while sib is not None and found is None and math_marker is None:
        if isinstance(sib.tag, str) and not set(L.types(sib)) & L.NOTE_TYPES:
            # OCR often writes the marker as LaTeX $^{①}$, which became a MathML formula holding only the marker
            maths = [m for m in sib.iter('{http://www.w3.org/1998/Math/MathML}math')
                     if ''.join(m.itertext()).strip() == marker]
            if maths:
                math_marker = maths[-1]
                break
            for node, attr in reversed(_segments(sib)):
                v = getattr(node, attr) or ''
                k = v.rfind(marker)
                if k >= 0:
                    found = (node, attr, k)
                    break
        sib = sib.getprevious()
    aside = etree.Element(q('aside'))
    aside.set(EP_TYPE, 'footnote')
    aside.set('id', nid)
    block.addprevious(aside)
    aside.tail, block.tail = block.tail, None
    if local(block) != 'p':
        block.tag = q('p')
    aside.append(block)
    if math_marker is not None:
        a = etree.Element(q('a'))
        a.set(EP_TYPE, 'noteref')
        a.set('href', '#' + nid)
        a.text = marker
        holder = math_marker
        par = holder.getparent()  # unwrap a span.math-inline-style wrapper that only holds this formula
        if par is not None and local(par) == 'span' and len(par) == 1 and not (par.text or '').strip():
            holder = par
        a.tail = holder.tail
        holder.addprevious(a)
        holder.getparent().remove(holder)
        STATS['notes_from_markers'] += 1
        STATS['renamed']['公式形式的注号→noteref'] += 1
        return
    if found is None:
        # the marker was lost from the text (OCR): attach the reference to the end of the preceding paragraph
        # and mark it sbp-inferred, so the guess stays visible to review (SBP-SRC-004)
        prev = aside.getprevious()
        while prev is not None and (not isinstance(prev.tag, str) or local(prev) not in ('p', 'li', 'dd')
                                    or set(L.types(prev)) & L.NOTE_TYPES):
            prev = prev.getprevious()
        STATS['notes_unmatched'].append(text[:30])
        if prev is None:
            return
        a = etree.SubElement(prev, q('a'))
        a.set(EP_TYPE, 'noteref')
        a.set('class', 'sbp-inferred')
        a.set('href', '#' + nid)
        a.text = marker
        return
    node, attr, k = found
    v = getattr(node, attr)
    a = etree.Element(q('a'))
    a.set(EP_TYPE, 'noteref')
    a.set('href', '#' + nid)
    a.text = marker
    a.tail = v[k + 1:]
    setattr(node, attr, v[:k])
    if attr == 'text':
        node.insert(0, a)
    else:
        parent = node.getparent()
        parent.insert(parent.index(node) + 1, a)
    STATS['notes_from_markers'] += 1


SENTENCE_END = L.SENTENCE_END


def merge_split_paragraphs(body):
    """Join a paragraph cut at a printed page break: it stops mid-sentence, a page marker follows, then the
    next paragraph continues (SBP-SRC-003)."""
    for p in list(body.iter(q('p'))):
        while p.getparent() is not None:
            t = text_of(p)
            if not t or len(t) < 20 or SENTENCE_END.search(t) or p.get('class'):
                break
            nxt, markers = p.getnext(), []
            ends_with_marker = len(p) and 'pagebreak' in L.types(p[-1]) and not (p[-1].tail or '').strip()
            while nxt is not None and (not isinstance(nxt.tag, str) or 'pagebreak' in L.types(nxt)):
                markers.append(nxt)
                nxt = nxt.getnext()
            if not (markers or ends_with_marker) or nxt is None or local(nxt) != 'p' or nxt.get('class') \
                    or set(L.types(nxt)):
                break
            for m in markers:
                if isinstance(m.tag, str):
                    m.tail = None
                    p.append(m)
                else:
                    m.getparent().remove(m)
            last = p[-1] if len(p) else None
            if last is not None:
                last.tail = (last.tail or '') + (nxt.text or '')
            else:
                p.text = (p.text or '') + (nxt.text or '')
            for c in list(nxt):
                p.append(c)
            drop(nxt)
            STATS['split_merged'] += 1


def apply_section_types(top):
    for h in list(top.iter(q('h1'), q('h2'), q('h3'), q('h4'))):
        cls = (h.get('class') or '').split()
        marks = [c for c in cls if c.startswith('x-sbp-section-')]
        if not marks:
            continue
        rest = [c for c in cls if c not in marks]
        if rest:
            h.set('class', ' '.join(rest))
        else:
            del h.attrib['class']
        sec = h.getparent() if local(h.getparent()) == 'section' else (
            h.getparent().getparent() if local(h.getparent()) == 'header' else None)
        if sec is not None and sec is not top:
            sec.set(EP_TYPE, marks[0][len('x-sbp-section-'):])
            STATS['renamed']['小节类型'] += 1


def wrap_code(el, rx):
    """Wrap regex matches in el's own text and its children's tails (not inside code) in <code>."""
    def split(text):
        parts, pos = [], 0
        for m in rx.finditer(text or ''):
            if m.end() > m.start():
                parts.append((text[pos:m.start()], m.group(0)))
                pos = m.end()
        return parts, (text or '')[pos:]

    for node in [el] + [d for d in el.iterdescendants() if isinstance(d.tag, str) and local(d) != 'code'
                        and not any(local(a) == 'code' for a in d.iterancestors() if a is not el)]:
        parts, rest = split(node.text)
        if parts:
            node.text = parts[0][0]
            at = 0
            for before, code in parts:
                c = etree.Element(q('code'))
                c.text = code
                if at:
                    node[at - 1].tail = before
                node.insert(at, c)
                at += 1
            node[at - 1].tail = rest
            STATS['rules']['wrap_code'] += len(parts)
        for child in list(node):
            if not isinstance(child.tag, str) or local(child) == 'code' and child.tail is None:
                continue
            parts, rest = split(child.tail)
            if not parts:
                continue
            child.tail = parts[0][0]
            anchor_el = child
            for k, (before, code) in enumerate(parts):
                c = etree.Element(q('code'))
                c.text = code
                if k:
                    anchor_el.tail = before
                anchor_el.addnext(c)
                anchor_el = c
            anchor_el.tail = rest
            STATS['rules']['wrap_code'] += len(parts)


LIST_MARK = re.compile(r'^\s*(?:[（(]\s*([0-9]+|[A-Za-z]|[ivxlcdmIVXLCDM]+)\s*[）)]|([0-9]+|[A-Za-z]|[ivxlcdmIVXLCDM]+)\s*[.．、)）](?![0-9]))\s*')
BULLET_MARK = re.compile(r'^\s*[·•●○◦▪■□\-–—*]\s*')
ROMAN = {'i': 1, 'v': 5, 'x': 10, 'l': 50, 'c': 100, 'd': 500, 'm': 1000}


def roman_value(t):
    t = t.lower()
    if not t or any(c not in ROMAN for c in t):
        return None
    total = 0
    for k, c in enumerate(t):
        v = ROMAN[c]
        total += -v if k + 1 < len(t) and ROMAN[t[k + 1]] > v else v
    return total


def list_numbering(tokens):
    """(type, values) when the markers form one regular sequence, else None."""
    if all(t.isdigit() for t in tokens):
        return '1', [int(t) for t in tokens]
    romans = [roman_value(t) for t in tokens]
    letters = [ord(t.lower()) - 96 if len(t) == 1 and t.isalpha() else None for t in tokens]
    for kind, vals in (('a', letters), ('i', romans)):
        if None in vals or any(b <= a for a, b in zip(vals, vals[1:])):
            continue
        if kind == 'i' and len(tokens) > 1 and all(len(t) == 1 for t in tokens) and vals != list(range(vals[0], vals[0] + len(vals))):
            continue  # "c. d. e." are letters, not roman numerals
        if kind == 'a' and any(len(t) > 1 for t in tokens):
            continue
        upper = all(t.isupper() for t in tokens)
        return (kind.upper() if upper else kind), vals
    return None


def number_list(lst, marker_rx):
    """Turn literal markers into ol numbering (type/start/value); irregular markers stay as span.sbp-num."""
    items = [li for li in lst if isinstance(li.tag, str) and local(li) == 'li']
    if not items:
        return
    if local(lst) == 'ul':
        for li in items:
            if li.text:
                li.text = BULLET_MARK.sub('', li.text, count=1)
        return
    found = [marker_rx.match(li.text or '') for li in items]
    tokens = [(m.group(1) or m.group(2)) if m and m.lastindex else None for m in found]
    seq = list_numbering(tokens) if all(tokens) else None
    if seq:
        kind, vals = seq
        if kind != '1':
            lst.set('type', kind)
        if vals[0] != 1:
            lst.set('start', str(vals[0]))
        for k, (li, m) in enumerate(zip(items, found)):
            li.text = li.text[m.end():]
            if k and vals[k] != vals[k - 1] + 1:
                li.set('value', str(vals[k]))
        STATS['lists_numbered'] += 1
        return
    lst.set('class', ((lst.get('class') or '') + ' sbp-labeled').strip())
    for li, m in zip(items, found):
        m = m or re.match(r'^\s*(\S{1,8}?[，、：:.．）)])\s*', li.text or '')
        if not m:
            continue
        num = etree.Element(q('span'))
        num.set('class', 'sbp-num')
        num.text = m.group(0).strip()
        num.tail = li.text[m.end():]
        li.text = None
        li.insert(0, num)
    STATS['lists_labeled'] += 1


def build_lists(body):
    """Runs of paragraphs marked by list_level (1 = top) become nested lists; list_continue lines join the last item."""
    LV, MK = 'data-sbp-list', 'data-sbp-list-marker'
    for first in list(body.iter()):
        if not isinstance(first.tag, str) or first.get(LV) is None or first.getparent() is None \
                or first.get(LV).startswith('cont'):
            continue
        prev = first.getprevious()
        while prev is not None and (not isinstance(prev.tag, str) or 'pagebreak' in L.types(prev)):
            prev = prev.getprevious()
        if prev is not None and prev.get(LV) is not None:
            continue  # not the start of a run
        run, el = [], first
        while el is not None and (not isinstance(el.tag, str) or el.get(LV) is not None
                                  or 'pagebreak' in L.types(el)):
            if isinstance(el.tag, str):
                run.append(el)
            el = el.getnext()
        while run and run[-1].get(LV) is None:
            run.pop()  # trailing page markers stay outside
        kind0, lv0 = first.get(LV).split('|')
        host = prev if prev is not None and local(prev) in ('ol', 'ul') and len(prev) and int(lv0) > 1 else None
        if host is not None:  # sub-items right after a list: nest them under its last item
            root = host
            root.tail = (root.tail or '') + (run[-1].tail or '')
            run[-1].tail = None
        else:
            root = etree.Element(q(kind0))
            first.addprevious(root)
            root.tail, run[-1].tail = run[-1].tail, None
        stack = [(1, root)]
        lists = [root] if host is None else []
        markers = {id(root): first.get(MK)}
        for e in run:
            spec = e.attrib.pop(LV, None)
            mk = e.attrib.pop(MK, None)
            if spec is None or spec.startswith('cont'):  # page marker or continuation: into the last item
                target = stack[-1][1][-1] if len(stack[-1][1]) else None
                if target is None:
                    stack[-1][1].append(e)
                    continue
                e.tail = None
                target.append(e)
                if local(e) == 'div' and not e.attrib:
                    unwrap(e)  # the continuation wrapper itself carries no meaning
                continue
            kind, lv = spec.split('|')
            lv = max(1, int(lv))
            while len(stack) > 1 and stack[-1][0] > lv:
                stack.pop()
            while stack[-1][0] < lv and len(stack[-1][1]):
                sub = etree.SubElement(stack[-1][1][-1], q(kind))
                stack.append((stack[-1][0] + 1, sub))
                lists.append(sub)
                markers[id(sub)] = mk
            e.tag = q('li')
            for k in ('class', EP_TYPE):
                if k in e.attrib and not (k == 'class' and e.get('class', '').startswith('x-')):
                    del e.attrib[k]
            e.tail = None
            stack[-1][1].append(e)
            STATS['list_items'] += 1
        for lst in lists:
            number_list(lst, re.compile(markers.get(id(lst))) if markers.get(id(lst)) else LIST_MARK)


def apply_inserts(body, inserts, name):
    """[[insert]]: add an element the original lost (an OCR-dropped heading). Needs basis; recorded as a structure correction."""
    for k, ins in enumerate(inserts):
        if 'file' in ins and not fnmatch.fnmatch(name, ins['file']):
            continue
        ref_id = ins.get('before') or ins.get('after') or ins.get('into')
        if ref_id == ':body':  # a document whose elements carry no ids (Calibre output): its body
            ref = body
        else:
            ref = next((e for e in body.iter() if isinstance(e.tag, str) and e.get('id') == ref_id), None)
        if ref is None:
            continue
        if ins.get('html'):
            # translated content the original carries only as an image (a handwritten letter): a fragment
            # of block elements inserted after (or before) the reference element, in order
            frag = etree.fromstring(f'<div xmlns="{XH}" xmlns:epub="http://www.idpf.org/2007/ops">'
                                    f'{ins["html"]}</div>')
            kids = [c for c in frag if isinstance(c.tag, str)]
            anchor = ref
            for j, c in enumerate(kids):
                c.tail = None
                if ins.get('into'):  # first children of the referenced element (a heading for a section)
                    ref.insert(j, c)
                    c.tail = '\n'
                elif ins.get('before'):
                    ref.addprevious(c)
                else:
                    anchor.addnext(c)
                    anchor = c
            STATS['inserted'][f'{k}'] += 1
            continue
        new = etree.Element(q(ins.get('tag', 'p')))
        new.text = ins.get('text', '')
        if ins.get('type'):
            new.set(EP_TYPE, ins['type'])
        if ins.get('class'):
            new.set('class', ins['class'])
        new.set('id', ins.get('id', f'{ref_id}-ins{k}'))
        if ins.get('before'):
            ref.addprevious(new)
            new.tail = ref.getparent().text if False else None
        else:
            new.tail, ref.tail = ref.tail, None
            ref.addnext(new)
        STATS['inserted'][f'{k}'] += 1


def build_index_lists(body):
    """Flat index paragraphs marked by index_level (1 = main entry, 2 = sub-entry …) become nested
    ul[index-entry-list] > li[index-entry] lists, as the SBP index profile requires."""
    LV = 'data-sbp-index-level'
    for first in list(body.iter()):
        if not isinstance(first.tag, str) or first.get(LV) is None or first.getparent() is None:
            continue
        prev = first.getprevious()
        if prev is not None and prev.get(LV) is not None:
            continue  # not the start of a run
        run, el = [], first
        while el is not None and isinstance(el.tag, str) and el.get(LV) is not None:
            run.append(el)
            el = el.getnext()
        root = etree.Element(q('ul'))
        root.set(EP_TYPE, 'index-entry-list')
        first.addprevious(root)
        root.tail, run[-1].tail = run[-1].tail, None
        stack = [(1, root)]  # (entry level the list holds, ul)
        for e in run:
            lv = max(1, int(e.attrib.pop(LV)))
            while len(stack) > 1 and stack[-1][0] > lv:
                stack.pop()
            while stack[-1][0] < lv and len(stack[-1][1]):
                sub = etree.SubElement(stack[-1][1][-1], q('ul'))  # nest under the last entry
                sub.set(EP_TYPE, 'index-entry-list')
                stack.append((stack[-1][0] + 1, sub))
            e.tag = q('li')
            e.set(EP_TYPE, 'index-entry')
            if 'class' in e.attrib:
                del e.attrib['class']
            e.tail = None
            stack[-1][1].append(e)
            STATS['index_entries'] += 1


def fix_index_separators(top):
    """Chinese index: locators are separated by '，' (an explicit separator, kept in the source)."""
    for a in top.iter(q('a')):
        if 'index-locator' in L.types(a) and a.tail and re.fullmatch(r'\s*,\s*', a.tail):
            a.tail = '，'
            STATS['zh_punct_fixed'] += 1


def strip_layout_whitespace(body):
    """Leading ideographic-space indentation and block-level <br> are layout, not content."""
    for el in body.iter(q('p'), q('li'), q('dd'), q('dt')):
        if el.text and el.text[:1] in LAYOUT_WS:
            new = el.text.lstrip(LAYOUT_WS)
            if new != el.text:
                el.text = new
                STATS['unwrapped']['段首缩进空格'] += 1
    for br in list(body.iter(q('br'))):
        par = br.getparent()
        if par is not None and local(par) in ('section', 'body', 'div', 'blockquote', 'aside', 'header'):
            drop(br)
            STATS['unwrapped']['块级 br'] += 1


def drop_empty_blocks(body):
    for el in reversed(list(body.iter(q('p'), q('div')))):
        if el.getparent() is not None and not el.xpath('string()').strip() and not len(
                el.xpath('.//*[local-name()="img" or local-name()="math" or local-name()="svg" or @id]')) \
                and not el.get('id'):
            STATS['unwrapped']['空段落'] += 1
            drop(el)


def fix_zh_spaces(body):
    for el in body.iter(*(q(t) for t in L.TEXT_BLOCKS)):
        if not L.Linter.lang(el).startswith('zh') or verbatim(el):
            continue
        segs = []
        text_segments(el, segs)
        parts, spans, pos = [], [], 0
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


# ---------- documents ----------
def doc_rule_for(doc_rules, unit, index):
    for r in doc_rules:
        if 'file' in r and not fnmatch.fnmatch(unit['orig'], r['file']):
            continue
        if 'heading' in r and not re.search(r['heading'], unit.get('heading_full') or unit['heading'] or ''):
            continue
        if 'index' in r and r['index'] != index:
            continue
        return r
    return {}


def prepare(orig, tree, rules, lang, pre_hook=None, conf=None):
    """Return a list of units {'orig', 'top', 'lang', 'body_type'} for one input document."""
    conf = conf or {}
    body = tree.find(q('body'))
    if body is None:
        return []
    if pre_hook:
        pre_hook(orig, body)
    if conf.get('reflow'):
        reflow(body, conf['reflow'])
    apply_replacements(body, conf.get('replace', []))
    apply_map(body, rules, orig)
    build_index_lists(body)
    apply_inserts(body, conf.get('insert', []), orig)
    opts = conf.get('options', {})
    if opts.get('code_pattern'):  # inline code written as plain text: protect it from Chinese punctuation fixes
        rx = re.compile(opts['code_pattern'])
        blocks = set(L.TEXT_BLOCKS)
        for el in list(body.iter(*(q(t) for t in L.TEXT_BLOCKS))):
            if not any(local(a) in blocks for a in el.iterancestors()):
                wrap_code(el, rx)
    if opts.get('split_br'):
        split_br_blocks(body)
    if opts.get('bullets_to_list'):
        bullets_to_list(body)
    if opts.get('numbered_to_list'):
        numbered_to_list(body)
    kids = [c for c in body if isinstance(c.tag, str)]
    if len(kids) != 1 or local(kids[0]) != 'section':
        wrapper = etree.Element(q('section'))
        wrapper.text = body.text
        body.text = None
        for c in list(body):
            wrapper.append(c)
        body.append(wrapper)
    top = [c for c in body if isinstance(c.tag, str)][0]
    doc_type = next((t for t in L.types(top) if t in L.DOC_TYPES), None)
    if doc_type is None:  # a [[doc]] rule by file name decides the type before normalize sees index markup
        doc_type = next((d['type'] for d in conf.get('doc', []) if d.get('type') and d.get('file')
                         and fnmatch.fnmatch(orig, d['file'])), None)
    normalize(body, top, doc_type)
    build_lists(body)  # after normalize: bare wrapper divs between the items are gone
    if conf.get('options', {}).get('merge_split_paragraphs', True):
        merge_split_paragraphs(body)
    number_headings(top)
    label_captions(top)
    clear_placeholder_alt(top)
    strip_layout_whitespace(body)
    drop_empty_blocks(body)
    infer_notes(body)
    unwrap_bare_sections(top)
    sectionize(top, top=True)
    apply_section_types(top)
    if doc_type == 'index' and (lang or '').startswith('zh'):
        fix_index_separators(top)
    root = tree.getroot()
    doc_lang = root.get('lang') or root.get(XML_LANG) or lang
    body_type = [t for t in L.types(body) if t in L.TYPES_BY_TAG['body']]
    units = []
    for i, part in enumerate(split_top(top)):
        units.append({'orig': orig, 'top': part, 'lang': part.get('lang') or doc_lang, 'body_type': body_type,
                      'prelude': i == 0, 'typed': bool([t for t in L.types(part) if t in L.DOC_TYPES])})
    return units


def tidy_breaks(top):
    """A thematic break (hr) only means something between two runs of text: drop it at the start or end of a
    section, right after a heading, and when it repeats."""
    for hr in list(top.iter(q('hr'))):
        prev = hr.getprevious()
        while prev is not None and (not isinstance(prev.tag, str) or 'pagebreak' in L.types(prev)):
            prev = prev.getprevious()
        nxt = hr.getnext()
        while nxt is not None and (not isinstance(nxt.tag, str) or 'pagebreak' in L.types(nxt)):
            nxt = nxt.getnext()
        if prev is None or nxt is None or local(prev) in L.HEADINGS or local(prev) in ('header', 'hr') \
                or local(nxt) in ('hr', 'section'):
            drop(hr)
            STATS['unwrapped']['无分隔意义的 hr'] += 1


def finish_unit(unit, doc_rule, default_type):
    top = unit['top']
    tidy_breaks(top)
    for k in ('lang', XML_LANG):
        if k in top.attrib:
            del top.attrib[k]
    types = [t for t in L.types(top) if t in L.DOC_TYPES]
    if doc_rule.get('type'):
        types = [doc_rule['type']]
    if not types:
        types = [default_type]
    top.set(EP_TYPE, ' '.join(types))
    unit['type'] = types[0]
    renumber_headings(top)
    if doc_rule.get('lang'):
        unit['lang'] = doc_rule['lang']
    unit['heading'] = heading_of(top)
    unit['title'] = doc_rule.get('title') or unit['heading'] or unit['type']


def collect_endnotes(kept):
    """aside[epub:type=endnote] anywhere in the book → one endnotes document with ol > li (SBP-NOTE-004)."""
    found = [(u, el) for u in kept for el in list(u['top'].iter(q('aside')))
             if 'endnote' in L.types(el)]
    if not found:
        return None
    lang = kept[0]['lang']
    sec = etree.Element(q('section'))
    sec.set(EP_TYPE, 'endnotes')
    h = etree.SubElement(sec, q('h1'))
    h.text = '注释' if lang.startswith('zh') else 'Notes'
    ol = etree.SubElement(sec, q('ol'))
    for u, aside in found:
        li = etree.SubElement(ol, q('li'))
        li.set(EP_TYPE, 'endnote')
        if aside.get('id'):
            li.set('id', aside.get('id'))
        li.text = aside.text
        for c in list(aside):
            li.append(c)
        drop(aside)
        STATS['endnotes_collected'] += 1
    unit = {'orig': found[0][0]['orig'], 'top': sec, 'lang': lang, 'body_type': ['backmatter'],
            'type': 'endnotes', 'heading': h.text, 'heading_full': h.text, 'title': h.text, 'order': 99_999}
    return unit


def heading_of(top):
    """Heading text without its number (span.sbp-num), used for titles and [[doc]] heading rules."""
    h = L.Linter.own_heading(top)
    if h is None:
        return ''
    h = etree.fromstring(etree.tostring(h))
    for n in h.iter(q('span')):
        if 'sbp-num' in (n.get('class') or '').split():
            n.text = ''
    return text_of(h)


def assemble(units, doc_rules, default_type='chapter', name_fn=None):
    """Apply [[doc]] rules, drop skipped units, name the rest. Returns kept units in order."""
    kept, held = [], []
    for i, u in enumerate(units, 1):
        u['heading'] = heading_of(u['top'])
        h0 = L.Linter.own_heading(u['top'])
        u['heading_full'] = text_of(h0) if h0 is not None else ''
        body_text = ''.join(c.xpath('string()') for c in u['top'] if isinstance(c.tag, str)
                            and c is not L.Linter.own_heading(u['top'])).strip()
        if not body_text and not u['top'].xpath('.//*[local-name()="img"]') \
                and not doc_rule_for(doc_rules, u, i).get('keep_empty'):
            STATS['skipped_documents'].append(f"{u['orig']}：空文档（{u['heading'][:20]}）")
            continue
        r = doc_rule_for(doc_rules, u, i)
        if r.get('skip'):
            STATS['skipped_documents'].append(f"{u['orig']}：{u['heading'][:30]}（映射表）")
            continue
        if not u['heading'] and kept and u.get('prelude') and not u.get('typed') and not r:
            # a file split in the middle of a chapter: continue the previous document
            tail = kept[-1]['top']
            while True:
                secs = [c for c in tail if isinstance(c.tag, str)]
                if secs and local(secs[-1]) == 'section':
                    tail = secs[-1]
                else:
                    break
            for c in list(u['top']):
                tail.append(c)
            STATS['merged_continuations'].append(f"{u['orig']} → {kept[-1]['orig']}")
            continue
        if r.get('merge_next'):
            held.append(u)
            continue
        if held and not r.get('skip'):
            h = L.Linter.own_heading(u['top'])
            anchor = h.getparent() if h is not None and local(h.getparent()) == 'header' else h
            pos = (u['top'].index(anchor) + 1) if anchor is not None else 0
            for hu in held:
                for c in reversed(list(hu['top'])):
                    u['top'].insert(pos, c)
                STATS['merged_continuations'].append(f"{hu['orig']}（前置片段）→ {u['heading'][:20]}")
            held = []
        if r.get('skip'):
            STATS['skipped_documents'].append(f"{u['orig']}：{u['heading'][:30]}")
            continue
        finish_unit(u, r, default_type)
        u['order'] = r.get('order', 10_000 + i)
        kept.append(u)
    kept.sort(key=lambda u: u['order'])
    notes = collect_endnotes(kept)
    if notes is not None:
        kept.append(notes)
    for i, u in enumerate(kept, 1):
        u['name'] = name_fn(u, i) if name_fn else f"{i:03d}-{u['type']}.xhtml"
    return kept


def rewrite_links_and_images(units, out, read_asset):
    """Point internal links at the output documents; collect images into out/images/."""
    by_orig = defaultdict(list)
    id_index = {}
    id_owner = defaultdict(set)
    for u in units:
        by_orig[u['orig']].append(u)
        for el in u['top'].iter():
            if isinstance(el.tag, str) and el.get('id'):
                id_index.setdefault((u['orig'], el.get('id')), u['name'])
                id_owner[el.get('id')].add(u['name'])
    used_names = {}
    for u in units:
        for el in list(u['top'].iter()):
            if not isinstance(el.tag, str) or el.getparent() is None or in_foreign(el):
                continue
            href = el.get('href') if local(el) == 'a' else None
            if href and not re.match(r'^[a-z][a-z0-9+.-]*:', href, re.I):
                path, _, frag = href.partition('#')
                target = posixpath.normpath(posixpath.join(posixpath.dirname(u['orig']), path)) if path else u['orig']
                dest = id_index.get((target, frag)) if frag else (by_orig[target][0]['name'] if by_orig.get(target) else None)
                if dest is None and frag and len(id_owner.get(frag, ())) == 1:
                    dest = next(iter(id_owner[frag]))  # the id moved to another document (e.g. collected notes)
                if dest is None:
                    # target was skipped (image wrapper page, boilerplate) or never existed: keep the content
                    STATS['links_unresolved'].append(f"{u['name']}: {href}（已去掉链接）")
                    unwrap(el)
                    continue
                new = ('' if dest == u['name'] else dest) + (f'#{frag}' if frag else '')
                if new != href:
                    STATS['links_rewritten'] += 1
                el.set('href', new or '#')
            if local(el) == 'img' and el.get('src'):
                src = posixpath.normpath(posixpath.join(posixpath.dirname(u['orig']), el.get('src')))
                if src not in used_names:
                    base = re.sub(r'[^a-z0-9._-]+', '-', posixpath.basename(src).lower())
                    n, stem, ext = 1, *posixpath.splitext(base)
                    cand = base
                    while cand in used_names.values():
                        n += 1
                        cand = f'{stem}-{n}{ext}'
                    data = read_asset(src)
                    if data is None:
                        STATS['links_unresolved'].append(f"{u['name']}: img {src}")
                        continue
                    (out / 'images').mkdir(exist_ok=True)
                    (out / 'images' / cand).write_bytes(data)
                    used_names[src] = cand
                el.set('src', f'images/{used_names[src]}')


def serialize_unit(u):
    lang = u['lang']
    original = 'sbp-original' in (u['top'].get('class') or '')
    html = etree.Element(q('html'), nsmap={None: XH, 'epub': EP})
    html.set('lang', lang)
    html.set(XML_LANG, lang)
    head = etree.SubElement(html, q('head'))
    etree.SubElement(head, q('meta')).set('charset', 'utf-8')
    etree.SubElement(head, q('title')).text = u['title']
    body = etree.SubElement(html, q('body'))
    if u['body_type']:
        body.set(EP_TYPE, ' '.join(u['body_type']))
    body.text = '\n'
    body.append(u['top'])
    u['top'].tail = '\n'
    if lang.startswith('zh') and not original and u.get('type') != 'copyright-page':  # 8.1 verbatim zone
        fix_punct = u.get('fix_punct', True)
        if fix_punct:
            fix_zh_punct(body)  # before spacing: '，' then drops the space that followed ','
        fix_zh_spaces(body)
        if fix_punct:
            fix_zh_punct(body)  # punctuation that became adjacent to Chinese once spaces were removed
            fix_zh_spaces(body)
    etree.cleanup_namespaces(html, top_nsmap={None: XH, 'epub': EP})
    return etree.tostring(html, xml_declaration=True, encoding='utf-8', doctype='<!DOCTYPE html>')


def toml_value(v):
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, dict):
        return '{ ' + ', '.join(f'{k} = {toml_value(x)}' for k, x in v.items()) + ' }'
    if isinstance(v, list):
        return '[' + ', '.join(toml_value(x) for x in v) + ']'
    return json.dumps(str(v), ensure_ascii=False)


def unreviewed_drops(conf):
    ok = conf.get('review', {}).get('drop_ok', [])
    return sorted(k for k in STATS['dropped_class'] if not any(fnmatch.fnmatch(k, pat) for pat in ok))


def corrections_from(conf):
    """[[replace]] entries and rules with sub/sub_prefix are text corrections; they travel with the source."""
    items = []
    for r in conf.get('replace', []):
        n = STATS['replacements'].get(r.get('note', r['pattern']), 0)
        items.append({'original': r['pattern'], 'corrected': r.get('with', ''), 'basis': r.get('note', ''),
                      'count': n, 'kind': 'regex'})
    for i, r in enumerate(conf.get('rule', [])):
        where = r.get('id') or r.get('text') or r.get('class') or r.get('tag', '')
        target = f"{r.get('file', '*')}#{where}"
        n = sum(v for k, v in STATS['rules'].items() if k.startswith(f'{i}:') and k.endswith(('set_alt', 'split_at')))
        if 'set_alt' in r:
            items.append({'kind': 'structure', 'action': 'alt', 'target': target, 'corrected': r['set_alt'],
                          'basis': r.get('note', '看图判断'), 'count': n})
        if r.get('split_at'):
            items.append({'kind': 'structure', 'action': 'split', 'target': target, 'corrected': r['split_at'],
                          'basis': r.get('note', ''), 'count': n})
        if r.get('sub') or r.get('sub_prefix'):
            n = sum(v for k, v in STATS['rules'].items() if k.startswith(f'{i}:'))
            items.append({'original': r.get('sub', [r.get('sub_prefix')])[0], 'corrected': r.get('sub', ['', ''])[1],
                          'basis': r.get('note', ''), 'count': n, 'kind': 'regex'})
    for k, ins in enumerate(conf.get('insert', [])):
        items.append({'kind': 'structure', 'action': 'insert',
                      'target': f"{ins.get('file', '*')}#{ins.get('before') or ins.get('after')}",
                      'corrected': ins.get('text', ''), 'basis': ins.get('basis', ins.get('note', '')),
                      'count': STATS['inserted'].get(f'{k}', 0)})
    return items


TRANSLATOR_CREDIT = 'Claude（个人学习中译）'
IDENTITY_KEYS = {'title', 'creators', 'publisher', 'date', 'identifier', 'privacy', 'original_date', 'language'}


def book_from_job(job, conf=None, source_name=''):
    """Book metadata for book.toml from the task config (docs/JOB_CONFIG.md), then the map's [book] for the
    catalogue and display keys. A translation made here gets its own identifier and names the translator;
    the original's ISBN goes to dc:source, never to dc:identifier (WORKFLOW: 书目元信息)."""
    import uuid
    conf = conf or {}
    translated = job.get('translated')
    creators = []
    for name in re.split(r'\s*[,，、;；]\s*', job.get('author', '') or ''):
        if name:
            role = 'edt' if '(editor)' in name or job.get('author_role') == 'edt' else job.get('author_role', 'aut')
            creators.append({'name': name.replace('(editor)', '').strip(), 'role': role})
    if job.get('translator'):
        creators.append({'name': job['translator'], 'role': 'trl'})
    if translated:
        creators.append({'name': TRANSLATOR_CREDIT, 'role': 'trl'})
    isbn = job.get('isbn', '')
    if translated:
        identifier = 'urn:uuid:' + str(uuid.uuid5(uuid.NAMESPACE_URL, 'ebook-workbench:' + job['id']))
        parts = [f"原书：{job.get('original_title', '')}" if job.get('original_title') else '原书',
                 job.get('publisher', ''), f'ISBN {isbn}' if isbn else '', job.get('published', '')]
        source = '，'.join(p for p in parts if p) + f"。{TRANSLATOR_CREDIT}，{translated}"
        date = str(translated)
    else:
        identifier = f'urn:isbn:{isbn}' if isbn else ''
        source = job.get('source_note') or source_name
        date = job.get('published', '')
    book = {'title': job['title'], 'original_title': job.get('original_title', ''), 'language': job.get('language', 'zh-CN'),
            'creators': creators, 'publisher': job.get('publisher', ''), 'identifier': identifier, 'date': date,
            'original_date': job.get('original_date', ''), 'edition': job.get('edition', ''), 'source': source,
            'privacy': job.get('privacy', 'personal')}
    extra = {k: v for k, v in conf.get('book', {}).items() if k not in IDENTITY_KEYS}
    return {**book, **extra}


PAGE_REF_RE = re.compile(r'第\s*(\d+)((?:\s*(?:–|—|-|~|、|，|,|和|与|及|至)\s*\d+)*)\s*页')
PAGE_REF_SKIP = {'a', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'code', 'pre', 'title'}


def link_page_refs(units):
    """Link printed-page references in the text ("见第 72 页", "第 6、11 页", "第 30–31 页") to the
    page anchors (span#page-N, SBP_PIPELINE: 页码). A number links only when that anchor exists in the
    book; a reference to another volume ("第1册第77页") stays text. Returns the number of links made."""
    where = {}
    for u in units:
        for el in u['top'].iter(q('span')):
            i = el.get('id') or ''
            if i.startswith('page-') and 'pagebreak' in (el.get(EP_TYPE) or ''):
                where.setdefault(i[5:], u['name'])
    if not where:
        return 0
    made = 0

    def pieces(text, doc):
        out, pos = [], 0
        for m in PAGE_REF_RE.finditer(text):
            if re.search(r'第\s*\d+\s*[册卷]\s*$', text[:m.start()]) or text[m.end():m.end() + 1] in '码数':
                continue
            nums = list(re.finditer(r'\d+', m.group(0)))
            for k, n in enumerate(nums):
                rng = k + 1 < len(nums) and re.fullmatch(r'\s*[–—\-~至]\s*', m.group(0)[n.end():nums[k + 1].start()])
                if k > 0 and re.fullmatch(r'\s*[–—\-~至]\s*', m.group(0)[nums[k - 1].end():n.start()]):
                    continue  # end of a range: linked with its start
                if n.group(0) not in where:
                    continue
                a0 = m.start() + n.start()
                a1 = m.start() + (nums[k + 1].end() if rng else n.end())
                out.append((text[pos:a0], text[a0:a1], where[n.group(0)], n.group(0)))
                pos = a1
        return out, text[pos:]

    def link(target, page, label, doc):
        a = etree.Element(q('a'))
        a.set('href', ('' if target == doc else target) + f'#page-{page}')
        a.text = label
        return a

    for u in units:
        doc = u['name']
        for el in list(u['top'].iter()):
            if not isinstance(el.tag, str) or etree.QName(el).localname in PAGE_REF_SKIP:
                continue
            if any(etree.QName(x).localname == 'a' for x in el.iterancestors() if isinstance(x.tag, str)):
                continue
            if el.text:
                segs, rest = pieces(el.text, doc)
                if segs:
                    el.text = segs[0][0]
                    for i, (before, label, target, page) in enumerate(segs):
                        a = link(target, page, label, doc)
                        el.insert(i, a)
                        a.tail = segs[i + 1][0] if i + 1 < len(segs) else rest
                    made += len(segs)
            for child in list(el):
                if not child.tail:
                    continue
                segs, rest = pieces(child.tail, doc)
                if not segs:
                    continue
                child.tail = segs[0][0]
                at = el.index(child) + 1
                for i, (before, label, target, page) in enumerate(segs):
                    a = link(target, page, label, doc)
                    el.insert(at + i, a)
                    a.tail = segs[i + 1][0] if i + 1 < len(segs) else rest
                made += len(segs)
    return made


def write_source(units, out, book, level=2, report_path=None, extra_report=None, conf=None, conversion=None):
    conf = conf or {}
    if conf.get('options', {}).get('page_refs', True):
        STATS['page_ref_links'] = link_page_refs(units)
    for u in units:
        (out / u['name']).write_bytes(serialize_unit(u))
    book = dict(book)
    book['spine'] = [u['name'] for u in units]
    lines = ['[sbp]', 'version = "0.6"', f'level = {level}', '', '[book]']
    lines += [f'{k} = {toml_value(v)}' for k, v in book.items() if v not in (None, '', [])]
    unrev = unreviewed_drops(conf)
    lines += ['', '[conversion]', f'dropped_class_kinds = {len(STATS["dropped_class"])}',
              f'unreviewed = {toml_value(unrev)}']
    lines += [f'{k} = {toml_value(v)}' for k, v in (conversion or {}).items()]
    for al in conf.get('lint_allow', []):  # reviewed exceptions recorded in the map
        lines += ['', '[[lint.allow]]'] + [f'{k} = {toml_value(v)}' for k, v in al.items()]
    (out / 'book.toml').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    corr = corrections_from(conf)
    if corr:
        body = ['# 修正记录：由转换器根据映射表生成。文字修正的 original 是匹配用的正则；kind = "structure" 是结构修正；count 是实际次数。', '']
        for c in corr:
            body += ['[[correction]]'] + [f'{k} = {toml_value(v)}' for k, v in c.items()] + ['']
        (out / 'corrections.toml').write_text('\n'.join(body), encoding='utf-8')
    if report_path:
        report = {k: (dict(v.most_common()) if isinstance(v, Counter) else v) for k, v in STATS.items()}
        report['documents'] = [{'name': u['name'], 'type': u['type'], 'title': u['title'], 'from': u['orig']}
                               for u in units]
        report.update(extra_report or {})
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')


def clear_dir(out):
    out.mkdir(parents=True, exist_ok=True)
    for p in out.iterdir():  # keep the directory itself: it may be another process's cwd
        shutil.rmtree(p) if p.is_dir() else p.unlink()


def summary():
    return {k: STATS[k] for k in ('documents_split', 'sections_added', 'zh_spaces_removed', 'zh_punct_fixed', 'pagebreaks',
                                  'noterefs_inferred', 'links_rewritten')} | \
        {'links_unresolved': len(STATS['links_unresolved']), 'page_ref_links': STATS.get('page_ref_links', 0), 'dropped_class_kinds': len(STATS['dropped_class'])}
