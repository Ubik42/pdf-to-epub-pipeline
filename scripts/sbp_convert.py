"""SBP conversion library. Spec: docs/drafts/SBP_SPEC.md.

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
            'reflow': Counter(), 'replacements': Counter(),
            'zh_spaces_removed': 0, 'pagebreaks': 0, 'noterefs_inferred': 0, 'links_rewritten': 0,
            'links_unresolved': [], 'skipped_documents': [], 'merged_continuations': []}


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
    if 'text' in rule and not re.search(rule['text'], text_of(el)):
        return False
    return True


def apply_map(body, rules, name):
    orig = {el: el.get('class') for el in body.iter() if isinstance(el.tag, str)}  # match on source classes
    for el in list(body.iter()):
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
            if r.get('split_br'):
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
            elif r.get('drop'):
                drop(el)
            elif r.get('unwrap'):
                unwrap(el)
            break


# ---------- generic normalization ----------
def page_title(el):
    for v in (el.get('aria-label'), el.get('title')):
        m = re.search(r'(?:page\s+)?(\S+?)\.?\s*$', (v or '').strip())
        if v and m:
            return m.group(1)
    return re.sub(r'^(page|pg|p)[-_]?', '', el.get('id') or '')


def type_ok(tag, t, is_top, doc_type):
    if doc_type == 'index' and t in L.INDEX_TYPES:
        return True
    if tag == 'section':
        return t in L.DOC_TYPES if is_top else t in ('subchapter', 'example')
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
            if eid:
                el.set('id', eid)
            el.set(EP_TYPE, 'pagebreak')
            el.set('title', title)
            el.tag = q('span')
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
        if cls:
            keep = [c for c in cls if c in L.SBP_CLASSES or c.startswith('x-')]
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
        elif tag == 'img' and el.get('alt') is None:
            el.set('alt', '')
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
        if 'heading' in r and not re.search(r['heading'], unit['heading'] or ''):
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
    normalize(body, top, doc_type)
    infer_notes(body)
    unwrap_bare_sections(top)
    sectionize(top, top=True)
    root = tree.getroot()
    doc_lang = root.get('lang') or root.get(XML_LANG) or lang
    body_type = [t for t in L.types(body) if t in L.TYPES_BY_TAG['body']]
    units = []
    for i, part in enumerate(split_top(top)):
        units.append({'orig': orig, 'top': part, 'lang': part.get('lang') or doc_lang, 'body_type': body_type,
                      'prelude': i == 0, 'typed': bool([t for t in L.types(part) if t in L.DOC_TYPES])})
    return units


def finish_unit(unit, doc_rule, default_type):
    top = unit['top']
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
        body_text = ''.join(c.xpath('string()') for c in u['top'] if isinstance(c.tag, str)
                            and c is not L.Linter.own_heading(u['top'])).strip()
        if not body_text and not u['top'].xpath('.//*[local-name()="img"]'):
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
    for i, u in enumerate(kept, 1):
        u['name'] = name_fn(u, i) if name_fn else f"{i:03d}-{u['type']}.xhtml"
    return kept


def rewrite_links_and_images(units, out, read_asset):
    """Point internal links at the output documents; collect images into out/images/."""
    by_orig = defaultdict(list)
    id_index = {}
    for u in units:
        by_orig[u['orig']].append(u)
        for el in u['top'].iter():
            if isinstance(el.tag, str) and el.get('id'):
                id_index.setdefault((u['orig'], el.get('id')), u['name'])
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
    if lang.startswith('zh') and not original:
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


def write_source(units, out, book, level=2, report_path=None, extra_report=None):
    for u in units:
        (out / u['name']).write_bytes(serialize_unit(u))
    book = dict(book)
    book['spine'] = [u['name'] for u in units]
    lines = ['[sbp]', 'version = "0.3"', f'level = {level}', '', '[book]']
    lines += [f'{k} = {toml_value(v)}' for k, v in book.items() if v not in (None, '', [])]
    (out / 'book.toml').write_text('\n'.join(lines) + '\n', encoding='utf-8')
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
    return {k: STATS[k] for k in ('documents_split', 'sections_added', 'zh_spaces_removed', 'pagebreaks',
                                  'noterefs_inferred', 'links_rewritten')} | \
        {'links_unresolved': len(STATS['links_unresolved']), 'dropped_class_kinds': len(STATS['dropped_class'])}
