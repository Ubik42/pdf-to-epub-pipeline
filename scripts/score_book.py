"""Assemble a scanned score book from the page analyses of score_pages.py into ordered XHTML documents.

Usage: python scripts/score_book.py --job jobs/<id>.toml [--sheets]

Reads work/<id>/extraction/layout/pNNN.json and the job's [score] table:

  [score]
  skip_pages = [1, 5]              # cover, printed table of contents (navigation is generated)
  folio_offset = 4                 # printed page = PDF page - offset (pages that carry a folio)
  first_exercise = 1
  exercise_from = 11               # staves on earlier pages (teaching notes) are examples, not exercises
  [[score.heading]]                # every heading of the book, in order
  title = "第一章　识谱与基本节拍节奏的训练"
  level = 1
  page = 11                        # PDF page where it starts
  printed = true                   # false: not printed in the book (e.g. 版权页); inserted at the page top
  [[score.fix]]                    # reviewed corrections to the automatic analysis
  page = 100
  staff = 3                        # 0-based staff index on that page
  numbered = false                 # or number = 123

Writes work/<id>/extraction/xhtml/NNN.xhtml (one per level-1 heading) and images/, plus
extraction/assembly.json (exercise list with pages, for review). --sheets writes contact sheets of every
exercise crop to review/sheets/ for the visual check.
"""
import argparse
import json
import re
import sys
import tomllib
import unicodedata
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import score_pages as P  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
XH = 'http://www.w3.org/1999/xhtml'


LABEL = re.compile(r'^\s*(?:[a-hA-H]|例\s*\d+)\s*[.．]?\s*$')


def heading_like(txt, title):
    """OCR of a large heading drops or adds a character ("第五章童变化音"): compare by similarity."""
    import difflib
    a, b = norm(txt), norm(title)
    if len(a) < 2:
        return False
    if a == b:
        return True
    return len(a) >= 0.6 * len(b) and difflib.SequenceMatcher(None, a, b).ratio() >= 0.75


def norm(t):
    t = unicodedata.normalize('NFKC', t or '')
    return re.sub(r'[\s　·.,，、:：;；()（）\-—]', '', t)


def esc(t):
    return (t or '').replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


def text_lines(boxes):
    """Group OCR boxes into lines (vertical overlap), left to right."""
    lines = []
    for b in sorted(boxes, key=lambda b: (b['y0'] + b['y1']) / 2):
        cy, h = (b['y0'] + b['y1']) / 2, b['y1'] - b['y0']
        for ln in lines:
            if abs(ln['cy'] - cy) < max(8, 0.5 * min(h, ln['h'])):
                ln['boxes'].append(b)
                break
        else:
            lines.append({'cy': cy, 'h': h, 'boxes': [b]})
    for ln in lines:
        ln['boxes'].sort(key=lambda b: b['x0'])
        ln['x0'] = min(b['x0'] for b in ln['boxes'])
        ln['x1'] = max(b['x1'] for b in ln['boxes'])
        ln['y0'] = min(b['y0'] for b in ln['boxes'])
        ln['y1'] = max(b['y1'] for b in ln['boxes'])
    return sorted(lines, key=lambda ln: ln['y0'])


def graphic_blocks(ink, rec, lines):
    """Ink that is neither a staff band nor OCR text: rhythm lines, diagrams, symbols inside text."""
    m = ink.copy()
    for s in rec['staves']:
        m[max(0, s['top']):s['bottom'] + 1] = False
    for ln in lines:
        for b in ln['boxes']:
            m[max(0, b['y0'] - 3):b['y1'] + 4, max(0, b['x0'] - 3):b['x1'] + 4] = False
    h, w = m.shape
    m[:, :int(w * 0.03)] = False
    m[:, int(w * 0.97):] = False
    m[:int(h * 0.025)] = False
    m[int(h * 0.975):] = False
    prof = m.sum(axis=1)
    rows = prof > 6
    blocks, y = [], 0
    while y < h:
        if not rows[y]:
            y += 1
            continue
        y0 = y
        gap = 0
        while y < h and gap < 18:
            gap = 0 if rows[y] else gap + 1
            y += 1
        y1 = y - gap
        if y1 - y0 >= 18 and m[y0:y1].sum() > 400:
            cols = np.where(m[y0:y1].any(axis=0))[0]
            blocks.append({'y0': y0, 'y1': y1, 'x0': int(cols.min()), 'x1': int(cols.max())})
    return blocks


def clean_staves(work, n, rec):
    """Before numbering (staff indices must stay stable): drop text lines mistaken for a staff, and staves
    that overlap an earlier one (a second chain found on the same staff, offset by a line or two)."""
    if not rec['staves']:
        return
    im, ink = P.load_page(work, n)
    for s in rec['staves']:  # staff ends from line pixels; rebuild the margin box when the end moved
        x0, x1 = P.staff_span(ink, s)
        if abs(x0 - s['x0']) > s['space']:
            s['x0'], s['x1'] = x0, max(x1, s['x1'])
            box = P.margin_number(im, ink, s)
            if box != s.get('number_box'):
                s['number_box'] = box
                s['number'] = (int(t) if (t := P.read_number(im.crop(tuple(box)))) else -1) if box else None
    kept = []
    for s in sorted(rec['staves'], key=lambda s: s['y0']):
        if not P.staff_ok(ink, s, rec['text'] + s.get('labels', [])):
            rec['text'] += s.get('labels', [])
            continue
        clash = next((k for k in kept if min(k['y1'], s['y1']) - max(k['y0'], s['y0']) > 0), None)
        if clash is not None:
            if (s['x1'] - s['x0']) > (clash['x1'] - clash['x0']):  # keep the longer staff
                kept[kept.index(clash)] = s
            continue
        kept.append(s)
    rec['staves'] = kept
    for i, s in enumerate(kept):  # bands may overlap after removals: clip to the neighbours
        if i:
            s['top'] = max(s['top'], kept[i - 1]['y1'] + 2)
        if i + 1 < len(kept):
            s['bottom'] = min(s['bottom'], kept[i + 1]['y0'] - 2)


def indented(staves, k, book_margin):
    """A numbered first line starts further right than the continuation lines around it. Page curvature
    shifts whole regions of a page, so compare with the staves nearby (three above and below), and fall
    back to the book-wide margin when every neighbour is indented too."""
    s = staves[k]
    near = [t['x0'] for i, t in enumerate(staves) if i != k and abs(i - k) <= 3]
    local = min(near) if near else book_margin
    if local > book_margin + 2.5 * s['space']:  # all neighbours indented (one-line exercises)
        local = book_margin
    return s['x0'] > local + 2.5 * s['space']


def nearer_prev(el, prv, nxt):
    """A mark between two staves belongs to the one it is nearer to (dynamics under a staff are printed
    close below it; tempo and origin close above the next)."""
    if prv is None:
        return False
    st = prv[2][1]
    below = el['y0'] - st['y1']
    if below > st['space'] * 5:
        return False
    if nxt is None:
        return True
    above = nxt[2][1]['y0'] - el['y1']
    return below < above


def number_plan(cfg, pages, recs, margin):
    """Decide which margin marks start an exercise and which number each gets.

    Candidates are staves with ink in the left margin. A geometric test (the staff is indented past the
    book's continuation margin) proposes; the OCR number (reliable from two digits on) confirms, resyncs
    after a missed or extra mark, or vetoes a mark whose number belongs to the next one. Every decision
    that departs from plain counting is logged for review."""
    cands = []
    for n in pages:
        if n < cfg.get('exercise_from', 0) or n in cfg.get('skip_pages', []):
            continue
        for k, s in enumerate(recs[n]['staves']):
            if s.get('number_box'):
                geom = indented(recs[n]['staves'], k, margin[n % 2])
                cands.append({'page': n, 'staff': k, 'ocr': s.get('number'), 'geom': geom})
    out, log = {}, []
    # anchors: marks whose OCR number is plausible (two digits or more, increasing, near the running count)
    anchors, last = [], cfg.get('first_exercise', 1) - 1
    for i, c in enumerate(cands):
        o = c['ocr']
        if o is not None and o >= 10 and last < o <= last + 12:
            anchors.append(i)
            last = o
    bounds = [(-1, cfg.get('first_exercise', 1) - 1)] + [(i, cands[i]['ocr']) for i in anchors] + [(len(cands), None)]
    for (ia, na), (ib, nb) in zip(bounds, bounds[1:]):
        if ia >= 0:
            out[(cands[ia]['page'], cands[ia]['staff'])] = {'number': na}
        inner = cands[ia + 1:ib]
        need = (nb - na - 1) if nb is not None else None
        if need is None:  # after the last anchor: every indented mark counts
            chosen = [c for c in inner if c['geom']]
        elif len(inner) <= need:
            chosen = inner
            if len(inner) < need:
                log.append(f"p{inner[0]['page'] if inner else cands[ib]['page']}: {need - len(inner)} number(s) between "
                           f"{na} and {nb} have no mark (missed staff or number)")
        else:
            def score(c, pos):
                exp = str(na + 1 + pos)
                o = c['ocr']
                sc = 2 if (o is not None and o > 0 and exp.startswith(str(o))) else 0
                return sc + (1 if c['geom'] else 0)
            # keep the `need` best marks, in reading order; rank by evidence, then position
            ranked = sorted(range(len(inner)), key=lambda k: (-score(inner[k], min(k, need - 1)), k))[:need]
            chosen = [inner[k] for k in sorted(ranked)]
            for c in inner:
                if c not in chosen:
                    log.append(f"p{c['page']} staff {c['staff']}: extra mark between {na} and {nb} (treated as continuation)")
        num = na
        for c in inner:
            key = (c['page'], c['staff'])
            if c in chosen:
                num += 1
                out[key] = {'number': num}
            else:
                out[key] = {'numbered': False}
    return out, log


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--job', required=True)
    ap.add_argument('--sheets', action='store_true')
    a = ap.parse_args()
    job, work, pdf = P.job_paths(a.job)
    _WORK[0] = work
    CAPTIONS.update({str(k): v for k, v in job.get('score', {}).get('captions', {}).items()})
    cfg = job.get('score', {})
    lay = work / 'extraction' / 'layout'
    pages = sorted(int(p.stem[1:]) for p in lay.glob('p*.json'))
    recs = {n: json.loads((lay / f'p{n:03d}.json').read_text(encoding='utf-8')) for n in pages}
    for n in pages:
        clean_staves(work, n, recs[n])
    fixes = {(f['page'], f['staff']): f for f in cfg.get('fix', [])}
    # book-wide left edge of continuation staves, per page parity
    margin = {}
    for parity in (0, 1):
        xs = [s['x0'] for n in pages if n % 2 == parity for s in recs[n]['staves']]
        margin[parity] = float(np.percentile(xs, 25)) if xs else 0
    headings = list(cfg.get('heading', []))
    decided, sync_log = number_plan(cfg, pages, recs, margin)
    for key, v in decided.items():
        fixes.setdefault(key, v)
    out_dir = work / 'extraction' / 'xhtml'
    img_dir = out_dir / 'images'
    img_dir.mkdir(parents=True, exist_ok=True)
    for f in out_dir.glob('*.xhtml'):
        f.unlink()
    docs, cur = [], None           # cur: list of html strings of the current document
    para, exercise = None, None    # open paragraph (dict) / open exercise figure (dict)
    expected = cfg.get('first_exercise', 1)
    assembly = []
    hidx = 0

    def flush_para():
        nonlocal para
        if para and cur is not None:
            cur.append(f'<p>{para["html"]}</p>')
        para = None

    def flush_ex():
        nonlocal exercise
        if exercise and cur is not None and exercise['items']:
            cur.append(exercise)
            assembly.append({k: v for k, v in exercise.items() if k != 'items'})
        exercise = None

    def open_doc(title, level):
        nonlocal cur
        flush_para()
        flush_ex()
        if level == 1:
            cur = []
            docs.append(cur)
        if cur is None:
            cur = []
            docs.append(cur)
        cur.append(f'<h{level}>{esc(title)}</h{level}>')

    def crop(n, y0, y1, x0, x1, tag, erase=None):
        im, ink = P.load_page(work, n)
        if erase:  # the exercise number lives in the caption; whiten it in the picture
            im = im.copy()
            im.paste(255, tuple(int(v) for v in erase))
            ink = np.asarray(im) < 128
        h, w = ink.shape
        y0, y1 = max(0, y0), min(h, y1)
        x0, x1 = max(0, x0), min(w, x1)
        sub = ink[y0:y1, x0:x1]
        if sub.any():
            ys, xs = np.where(sub)
            y0, y1 = y0 + max(0, ys.min() - 10), y0 + min(sub.shape[0], ys.max() + 11)
            x0, x1 = x0 + max(0, xs.min() - 10), x0 + min(sub.shape[1], xs.max() + 11)
        name = f'p{n:03d}-{tag}.png'
        im.crop((x0, y0, x1, y1)).point(lambda v: 0 if v < 128 else 255).convert('1').save(img_dir / name, optimize=True)
        return name, (x1 - x0, y1 - y0)

    for n in pages:
        if n in cfg.get('skip_pages', []):
            continue
        rec = recs[n]
        im, ink = P.load_page(work, n)
        h, w = ink.shape
        if n < cfg.get('exercise_from', 0):  # teaching notes: a sentence inside a staff band is prose
            for st in rec['staves']:
                prose = [b for b in st.get('labels', []) if len(re.findall(r'[\u4e00-\u9fff]', b['text'])) >= 2]
                if prose:
                    st['labels'] = [b for b in st['labels'] if b not in prose]
                    rec['text'] += prose
                    above = [b['y1'] for b in prose if b['y1'] <= st['y0']]
                    if above:
                        st['top'] = max(st['top'], max(above) + 4)
        lines = text_lines(rec['text'])
        gblocks = graphic_blocks(ink, rec, lines)
        # a text line OCR detection missed shows up as a low, wide graphic block: read it again
        th = float(np.median([ln['h'] for ln in lines])) if lines else 45.0
        for g in list(gblocks):
            if g['y1'] - g['y0'] < th * 2.2 and g['x1'] - g['x0'] > w * 0.05:
                sub = im.crop((max(0, g['x0'] - 20), max(0, g['y0'] - 20), g['x1'] + 20, g['y1'] + 20))
                boxes = [b for b in P.ocr(sub) if re.search(r'[一-鿿]', b['text']) and b['conf'] > 0.6]
                if boxes:
                    ox, oy = max(0, g['x0'] - 20), max(0, g['y0'] - 20)
                    for b in boxes:
                        b.update(x0=b['x0'] + ox, x1=b['x1'] + ox, y0=b['y0'] + oy, y1=b['y1'] + oy)
                    lines.extend(text_lines(boxes))
                    gblocks.remove(g)
        lines.sort(key=lambda ln: ln['y0'])
        # inline graphics: blocks inside a text line's vertical range
        for g in list(gblocks):
            for ln in lines:
                if g['y0'] >= ln['y0'] - 12 and g['y1'] <= ln['y1'] + 12:
                    ln.setdefault('inline', []).append(g)
                    gblocks.remove(g)
                    break
        # running heads and folios (top 7.5 % / bottom 4 % of the page) are page furniture; the page number
        # survives as the pagebreak marker
        folio_like = lambda ln: re.fullmatch(r'\s*[0-9IlOo]{1,3}[a-z]?\s*', ''.join(b['text'] for b in ln['boxes'])) is not None
        lines = [ln for ln in lines if not ((ln['y1'] < h * 0.075 or (ln['y0'] < h * 0.075 and folio_like(ln)))
                                            or ln['y0'] > h * 0.96)]
        # a heading and an origin printed on one line ("二、五个升降号 … 湖南民歌"): split the origin off
        split = []
        for ln in lines:
            right = [b for b in ln['boxes'] if b['x0'] > w * 0.6]
            left = [b for b in ln['boxes'] if b not in right]
            if right and left and any(heading_like(''.join(b['text'] for b in left), hd['title']) for hd in headings):
                split += text_lines(left) + text_lines(right)
            else:
                split.append(ln)
        lines = sorted(split, key=lambda ln: ln['y0'])
        gblocks = [g for g in gblocks if not (g['y0'] < h * 0.075 or g['y0'] > h * 0.96)]
        elements = [('line', ln['y0'], ln) for ln in lines] + [('staff', s['top'], (k, s)) for k, s in enumerate(rec['staves'])] \
            + [('graphic', g['y0'], g) for g in gblocks]
        elements.sort(key=lambda e: e[1])
        # tempo marks, origins and composers printed just above a staff belong to it; so do notation
        # lines that OCR mistook for text ("2-4", digits and symbols only)
        on_exercise_page = n >= cfg.get('exercise_from', 0)
        keep = []
        for i, (kind, y, el) in enumerate(elements):
            small = kind == 'graphic' and rec['staves'] and (el['x1'] - el['x0']) < 6 * rec['staves'][0]['space']                 and (el['y1'] - el['y0']) < 3 * rec['staves'][0]['space']
            below = kind == 'graphic' and any(e[0] == 'staff' for e in keep[-1:]) and                 el['y0'] <= keep[-1][2][1]['y1'] + keep[-1][2][1]['space'] * 5 if keep else False
            if kind == 'graphic' and (on_exercise_page or small or below):  # symbols above or below a staff belong to it
                nxt = next((e for e in elements[i + 1:] if e[0] == 'staff'), None)
                prv = next((e for e in reversed(keep) if e[0] == 'staff'), None)
                if nearer_prev(el, prv, nxt):
                    st = prv[2][1]
                    st['attach_bottom'] = max(st.get('attach_bottom', st['bottom']), el['y1'] + 6)
                    continue
                if nxt and el['y1'] >= nxt[2][1]['y0'] - nxt[2][1]['space'] * 8 and                         not any(e[0] == 'line' and e[1] > el['y1'] and e[1] < nxt[2][1]['y0'] - nxt[2][1]['space'] * 8
                                for e in elements[i + 1:]):
                    st = nxt[2][1]
                    st['attach_top'] = min(st.get('attach_top', st['top']), el['y0'] - 6)
                    continue
                if prv and el['y0'] <= prv[2][1]['y1'] + prv[2][1]['space'] * 5:
                    st = prv[2][1]
                    st['attach_bottom'] = max(st.get('attach_bottom', st['bottom']), el['y1'] + 6)
                    continue
            if kind == 'line':
                txt = ''.join(bx['text'] for bx in el['boxes'])
                is_heading = any(heading_like(txt, hd['title']) for hd in headings)
                cjk = len(re.findall(r'[\u4e00-\u9fff]', txt))
                if on_exercise_page:  # score pages: only headings and notes are prose
                    prose = txt.lstrip().startswith('注') or bool(re.search(r'[。！？]\s*$', txt)) or cjk > 28
                else:                 # teaching notes: only notation-like lines are labels
                    prose = bool(re.search(r'[：:。，,]\s*$', txt)) or cjk > 0
                if not is_heading and not LABEL.match(txt) and not prose:
                    nxt = next((e for e in elements[i + 1:] if e[0] == 'staff'), None)
                    prv = next((e for e in reversed(keep) if e[0] == 'staff'), None)
                    if prv and any(e[0] in ('line', 'graphic') and e[1] > prv[1] for e in keep if e is not prv and keep.index(e) > keep.index(prv)):
                        prv = None  # something else sits between that staff and this line
                    if nearer_prev(el, prv, nxt):
                        st = prv[2][1]  # dynamics under the staff, nearer to it than to the next one
                        st['attach_bottom'] = max(st.get('attach_bottom', st['bottom']), el['y1'] + 6)
                        continue
                    if nxt and nxt[0] == 'staff' and el['y1'] >= nxt[2][1]['y0'] - nxt[2][1]['space'] * 8:
                        st = nxt[2][1]  # tempo, composer, origin above the staff
                        st['attach_top'] = min(st.get('attach_top', st['top']), el['y0'] - 6)
                        st.setdefault('labels', []).extend(el['boxes'])
                        continue
                    if prv and prv[0] == 'staff' and el['y0'] <= prv[2][1]['y1'] + prv[2][1]['space'] * 5:
                        st = prv[2][1]  # dynamics or performance words under the staff
                        st['attach_bottom'] = max(st.get('attach_bottom', st['bottom']), el['y1'] + 6)
                        continue
                if not is_heading and not re.search(r'[\u4e00-\u9fffA-Za-z]', txt):
                    keep.append(('graphic', y, {'y0': el['y0'], 'y1': el['y1'], 'x0': el['x0'], 'x1': el['x1']}))
                    continue
            keep.append((kind, y, el))
        elements = keep
        # cut lines: each staff may extend up to the element before it and down to the element after it;
        # the picture is cut at the widest blank band in between (shared by both neighbours, so nothing
        # is lost or duplicated)
        def ext_top(e):
            return e[2][1].get('attach_top', e[2][1]['top']) if e[0] == 'staff' else e[2]['y0']

        def ext_bottom(e):
            return e[2][1].get('attach_bottom', e[2][1]['bottom']) if e[0] == 'staff' else e[2]['y1']

        for i, e in enumerate(elements):
            if e[0] != 'staff':
                continue
            st = e[2][1]
            st['cut_prev'] = ext_bottom(elements[i - 1]) if i else int(h * 0.075)
            st['cut_next'] = ext_top(elements[i + 1]) if i + 1 < len(elements) else int(h * 0.965)
        folio = n - cfg.get('folio_offset', 0)
        page_mark = f'<span epub:type="pagebreak" id="page-{n}" title="{folio}"/>' if folio >= 1 and n not in cfg.get('no_folio', []) else ''
        # headings that are not printed: insert at the top of their page
        while hidx < len(headings) and headings[hidx]['page'] == n and not headings[hidx].get('printed', True):
            open_doc(headings[hidx]['title'], headings[hidx].get('level', 1))
            hidx += 1
        if page_mark:
            if exercise:
                exercise['items'].append(page_mark)
            elif para:
                para['html'] += page_mark
            elif cur is not None:
                cur.append(page_mark)
            else:
                pending_mark = page_mark  # noqa: F841 (before the first document: dropped)
        override = next((o for o in cfg.get('page', []) if o['page'] == n), None)
        if override:  # reviewed transcription of a page with irregular layout (title page, CIP data)
            flush_para()
            flush_ex()
            html = override['html']
            if override.get('crop'):  # a whole-page diagram: crop given as fractions [x0, y0, x1, y1] of the page
                fx0, fy0, fx1, fy1 = override['crop']
                name, (gw, gh) = crop(n, int(fy0 * h), int(fy1 * h), int(fx0 * w), int(fx1 * w), 'page')
                html = html.replace('{img}', f'<img src="images/{name}" alt="{esc(override.get("alt", ""))}" width="{gw}" height="{gh}"/>')
            cur.append(html)
            continue
        text_left = min((ln['x0'] for ln in lines), default=0)
        text_right = max((ln['x1'] for ln in lines), default=w)
        prev_line = None
        pending_label = None
        for kind, _, el in elements:
            if kind == 'line':
                ln = el
                txt = ''.join(b['text'] for b in ln['boxes'])
                if hidx < len(headings) and headings[hidx]['page'] <= n and heading_like(txt, headings[hidx]['title']):
                    open_doc(headings[hidx]['title'], headings[hidx].get('level', 1))
                    hidx += 1
                    prev_line = None
                    continue
                if LABEL.match(txt) and not ln.get('inline'):
                    flush_para()
                    flush_ex()
                    pending_label = ln
                    prev_line = None
                    continue
                flush_ex()
                # inline graphics become images inside the text, placed by x
                pieces = [(b['x0'], esc(b['text'])) for b in ln['boxes']]
                for k, g in enumerate(ln.get('inline', [])):
                    name, (gw, gh) = crop(n, g['y0'] - 4, g['y1'] + 4, g['x0'] - 4, g['x1'] + 4, f'i{int(ln["y0"])}-{k}')
                    pieces.append((g['x0'], f'<img src="images/{name}" alt="" class="x-solf-inline" width="{gw}" height="{gh}"/>'))
                html = ''.join(t for _, t in sorted(pieces))
                ch = max(20, ln['h'])
                indent = ln['x0'] - text_left > ch * 1.2
                centered = abs((ln['x0'] + ln['x1']) / 2 - w / 2) < w * 0.08 and (ln['x1'] - ln['x0']) < w * 0.5
                short_prev = prev_line is not None and prev_line['x1'] < text_right - ch * 1.5
                if para is None or indent or centered or short_prev or (prev_line and ln['y0'] - prev_line['y1'] > ch * 1.3):
                    flush_para()
                    para = {'html': html}
                else:
                    para['html'] += html
                prev_line = ln
                continue
            prev_line = None
            if kind == 'graphic':
                flush_para()
                flush_ex()
                g = el
                exercise = {'number': None, 'pages': [n], 'items': [('box', n, g)]}
                flush_ex()
                continue
            k, s = el
            fx = fixes.get((n, k), {})
            sp = s['space']
            numbered = bool(s.get('number_box')) and indented(rec['staves'], k, margin[n % 2]) and n >= cfg.get('exercise_from', 0)
            if 'numbered' in fx:
                numbered = fx['numbered']
            if 'number' in fx:
                numbered = True
            flush_para()
            if numbered:
                flush_ex()
                num = fx.get('number', expected)
                origin = ''.join(b['text'] for b in sorted(s.get('labels', []), key=lambda b: b['x0'])
                                 if b['y1'] <= s['y0'] + sp and b['x0'] > w * 0.55)
                exercise = {'number': num, 'ocr': s.get('number'), 'pages': [n], 'origin': origin, 'items': []}
                expected = num + 1
            elif exercise is None or pending_label is not None:
                flush_ex()
                exercise = {'number': None, 'pages': [n], 'items': []}
            if n not in exercise['pages']:
                exercise['pages'].append(n)
            last = exercise['items'][-1] if exercise['items'] else None
            if isinstance(last, list) and last[0] == n:
                last[1].append(s)
            else:
                top = pending_label['y0'] if pending_label is not None else None
                exercise['items'].append([n, [s], s.get('number_box') if numbered else None,
                                          None if numbered else s.get('number_box'), top])
                pending_label = None
    flush_para()
    flush_ex()
    # reviewed inline notation inside prose: [[score.inline]] page, text (OCR text to replace),
    # html (replacement with {0} {1} … for the crops), boxes ([x0, y0, x1, y1] in deskewed page pixels)
    for k, il in enumerate(cfg.get('inline', [])):
        imgs = []
        for j, bx in enumerate(il['boxes']):
            name, (gw, gh) = crop(il['page'], bx[1], bx[3], bx[0], bx[2], f'n{k}-{j}')
            imgs.append(f'<img src="images/{name}" alt="{esc(il.get("alt", ["节奏型"] * 9)[j] if isinstance(il.get("alt"), list) else il.get("alt", "节奏型"))}" '
                        f'class="x-solf-inline" width="{gw}" height="{gh}"/>')
        done = False
        for d in docs:
            for i, x in enumerate(d):
                if isinstance(x, str) and il['text'] in x:
                    d[i] = x.replace(il['text'], il['html'].format(*imgs), 1)
                    done = True
                    break
            if done:
                break
        if not done:
            print('inline not placed:', il['text'])
    for k, d in enumerate(docs, 1):
        body = []
        for x in d:
            body.append(x if isinstance(x, str) else render_figure(x, crop))
        nl = chr(10)
        html = ('<?xml version="1.0" encoding="utf-8"?>' + nl + '<html xmlns="http://www.w3.org/1999/xhtml" '
                'xmlns:epub="http://www.idpf.org/2007/ops" lang="zh-CN" xml:lang="zh-CN"><head><meta charset="utf-8"/>'
                '<title>doc</title></head><body><section>' + nl + nl.join(body) + nl + '</section></body></html>')
        (out_dir / f'{k:03d}.xhtml').write_text(html, encoding='utf-8')
    (work / 'extraction' / 'assembly.json').write_text(json.dumps(assembly, ensure_ascii=False, indent=0), encoding='utf-8')
    nums = [e['number'] for e in assembly if e.get('number') is not None]
    mism = [e for e in assembly if e.get('number') is not None and e.get('ocr') not in (None, -1) and e['ocr'] != e['number']]
    (work / 'extraction' / 'number-log.txt').write_text('\n'.join(sync_log), encoding='utf-8')
    gaps = [(a, b) for a, b in zip(nums, nums[1:]) if b != a + 1]
    print('number log', len(sync_log), 'gaps', gaps[:20])
    print(len(docs), 'documents,', len(nums), 'exercises', (nums[0], nums[-1]) if nums else '', 'OCR disagreements', len(mism))


CAPTIONS = {}  # [score.captions]: reviewed origin texts by exercise number


def clean_origin(t):
    """OCR of the origin line picks up neighbouring marks: performance words, breath marks, metronome
    figures, bracket variants, a repeated or broken title."""
    t = re.sub(r'D\.\s*[CS]\.*\s*(al\.?\s*Fine)?|(?<![A-Za-z])a\s*tempo(?![A-Za-z])'
               r'|(?<![A-Za-z])(dim|rit|cresc|riten|rall)\.?(?![A-Za-z])', '', t, flags=re.I)
    t = re.sub(r'^[\s(（]*[Vv][)）]?(?=[\u4e00-\u9fff〔【\[{])', '', t)
    t = re.sub(r'^[\s\-—=－]*\d+\s*', '', t)
    t = re.sub(r'[【\[{〔]\s*([\u4e00-\u9fff]{1,4})\s*[】\]}〕]', r'【\1】', t)
    t = re.sub(r'^([\u4e00-\u9fff]{1,4})[】\]}]', r'【\1】', t)
    t = re.sub(r'《[^》]*$', '', t)  # an opening title mark never closed
    t = re.sub(r'(?<=[\u4e00-\u9fff])一(?=[\u4e00-\u9fff]{2,}夫|[\u4e00-\u9fff]{2,}科)', '-', t)
    t = re.sub(r'^[A-Za-z][A-Za-z .,=♩\d\-]*(?=[\u4e00-\u9fff〔])', '', t)  # a tempo word in front
    for wrong, right in (('染可夫斯基', '柴可夫斯基'), ('戚尔第', '威尔第'), ('啥恰图良', '哈恰图良'),
                         ('洗星海', '冼星海'), ('劫拉姆斯', '勃拉姆斯')):
        t = t.replace(wrong, right)  # OCR confusions seen repeatedly in this kind of book
    t = re.sub(r'(?<=[圣])一(?=桑)', '-', t)
    t = t.strip(' ·.,，、-')
    half = len(t) // 2
    if len(t) % 2 == 0 and t[:half] == t[half:]:
        t = t[:half]
    return t


_PROF = {}
_WORK = [None]


def page_profile(n):
    if n not in _PROF:
        _, ink = P.load_page(_WORK[0], n)
        _PROF[n] = ink.sum(axis=1)
    return _PROF[n]


def blank_cut(prof, a, b):
    """Cut row between rows a and b (a ≤ b): the middle of the widest truly blank band; when no row is
    blank (marks fill the gap), the row with the least ink, so a line of text is never cut through."""
    a, b = int(a), int(b)
    if b <= a:
        return a
    seg = prof[a:b]
    best, start = (0, None), None
    for k, v in enumerate(seg <= 2):
        if v:
            start = k if start is None else start
            if k - start + 1 > best[0]:
                best = (k - start + 1, start)
        else:
            start = None
    if best[1] is None:
        return a + int(np.argmin(seg))
    return a + best[1] + best[0] // 2


def render_figure(ex, crop):
    parts = []
    for it in ex['items']:
        if isinstance(it, str):
            parts.append(it)  # page marker
        elif isinstance(it, tuple) and it[0] == 'box':
            _, n, g = it
            name, (gw, gh) = crop(n, g['y0'] - 6, g['y1'] + 6, g['x0'] - 6, g['x1'] + 6, f'g{g["y0"]}')
            parts.append(f'<img src="images/{name}" alt="" width="{gw}" height="{gh}"/>')
        else:
            n, sts, nbox, mbox, top = it[:5]
            sp = sts[0]['space']
            y0, y1 = min(s.get('attach_top', s['top']) for s in sts), max(s.get('attach_bottom', s['bottom']) for s in sts)
            first, last = sts[0], sts[-1]
            prof = page_profile(n)
            if 'cut_prev' in first:
                y0 = min(y0, blank_cut(prof, first['cut_prev'], min(y0, first['y0'])))
                y0 = max(y0, first['cut_prev'] + 2)  # never into the element above (a text line)
            if 'cut_next' in last:
                y1 = max(y1, blank_cut(prof, max(y1, last['y1']), last['cut_next']))
                y1 = min(y1, last['cut_next'] - 2)
            if top is not None:
                y0 = min(y0, top - 8)  # the example label ("a.") above the staff
            x0 = min(s['x0'] for s in sts) - int(sp * (8 if nbox else 0.6))  # room for a four-digit number
            if mbox:
                x0 = min(x0, mbox[0] - 4)  # an example's margin label ("例1.") stays in the picture
            # whiten the printed number only where it really is in the margin, left of every staff line
            erase = [nbox[0] - 3, nbox[1] - 3, nbox[2] + 3, nbox[3] + 3] \
                if nbox and nbox[2] < min(s['x0'] for s in sts) else None
            if nbox:
                x0 = min(x0, nbox[0])
            pw = P.load_page(_WORK[0], n)[1].shape[1]
            x0 = max(x0, int(pw * 0.02))  # scan edge specks stay out
            name, (gw, gh) = crop(n, y0, y1, x0, int(pw * 0.98), f'e{y0}', erase=erase)
            parts.append(f'<img src="images/{name}" alt="" width="{gw}" height="{gh}"/>')
            it.append(name)
    cap = ''
    if ex.get('number') is not None:
        origin = CAPTIONS.get(str(ex['number']), clean_origin(ex.get('origin', '')))
        cap = f'<figcaption><span class="sbp-label">{ex["number"]}</span>{esc(origin)}</figcaption>'
        return f'<figure class="x-solf-exercise" id="ex-{ex["number"]}">{cap}{"".join(parts)}</figure>'
    return f'<figure class="x-solf-example">{"".join(parts)}</figure>'


if __name__ == '__main__':
    sys.exit(main())
