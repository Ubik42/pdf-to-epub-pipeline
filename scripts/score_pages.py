"""Page analysis for scanned score books (sight-singing, études): staff systems, exercise numbers, text lines.

Usage:
  python scripts/score_pages.py extract --job jobs/<id>.toml            # embedded page scans → extraction/pages/
  python scripts/score_pages.py analyse --job jobs/<id>.toml [--pages 11-20]   # → extraction/layout/pNNN.json
  python scripts/score_pages.py sheet   --job jobs/<id>.toml --pages 11-20      # contact sheet of the analysis

Analysis per page (deterministic; the assistant reviews every page against the contact sheets):
- staff lines: rows where a long horizontal dark run covers most of the text width; five evenly spaced lines
  make a staff. Each staff becomes a band that extends up and down to the middle of the white gap to its
  neighbours (tempo marks, origin labels and lyrics travel with their staff).
- text: RapidOCR boxes outside staff bands are text lines (headings, prose); a short number box left of a
  staff's first line is that staff's exercise number.
"""
import argparse
import json
import re
import sys
import tomllib
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


def job_paths(job):
    j = tomllib.loads((ROOT / job).read_text(encoding='utf-8'))
    work = ROOT / j['paths'].get('work', f"work/{j['id']}")
    return j, work, Path(j['source']['pdf'])


def page_range(spec, n):
    if not spec:
        return list(range(1, n + 1))
    out = []
    for part in spec.split(','):
        a, _, b = part.partition('-')
        out += list(range(int(a), int(b or a) + 1))
    return [p for p in out if 1 <= p <= n]


def extract(job):
    import pymupdf
    j, work, pdf = job_paths(job)
    out = work / 'extraction' / 'pages'
    out.mkdir(parents=True, exist_ok=True)
    d = pymupdf.open(pdf)
    for i, page in enumerate(d, 1):
        imgs = page.get_images(full=True)
        if not imgs:  # no embedded scan (blank or vector page): render it
            page.get_pixmap(dpi=300, colorspace=pymupdf.csGRAY).save(out / f'p{i:03d}.png')
            continue
        x = d.extract_image(max(imgs, key=lambda m: m[2] * m[3])[0])
        img = Image.open(__import__('io').BytesIO(x['image'])).convert('L')
        if np.asarray(img).mean() < 100:  # stored as an inverted mask: black page, white ink
            img = Image.eval(img, lambda v: 255 - v)
        img.save(out / f'p{i:03d}.png', optimize=True)
    print(len(d), 'pages ->', out)


def skew_angle(im):
    """Rotation (degrees) that makes staff lines horizontal: maximises the row-profile energy."""
    small = im.resize((im.width // 3, im.height // 3))
    best = (None, 0.0)
    for a in np.arange(-2.0, 2.01, 0.1):
        r = np.asarray(small.rotate(a, resample=Image.BILINEAR, fillcolor=255)) < 128
        v = float((r.sum(axis=1).astype(float) ** 2).sum())
        if best[0] is None or v > best[0]:
            best = (v, float(round(a, 2)))
    return best[1]


def load_page(work, n):
    """Deskewed page (angle cached in extraction/angles.json, so analysis and crops use the same pixels)."""
    p = next((work / 'extraction' / 'pages').glob(f'p{n:03d}.*'))
    im = Image.open(p).convert('L')
    cache = work / 'extraction' / 'angles.json'
    angles = json.loads(cache.read_text(encoding='utf-8')) if cache.exists() else {}
    if str(n) not in angles:
        angles[str(n)] = skew_angle(im)
        cache.write_text(json.dumps(angles, indent=0), encoding='utf-8')
    if angles[str(n)]:
        im = im.rotate(angles[str(n)], resample=Image.BILINEAR, fillcolor=255)
    return im, np.asarray(im) < 128


def longest_runs(row_mask):
    """Length of the longest horizontal dark run in each row."""
    out = np.zeros(row_mask.shape[0], dtype=int)
    for y in range(row_mask.shape[0]):
        r = row_mask[y]
        if not r.any():
            continue
        d = np.diff(np.concatenate(([0], r.astype(np.int8), [0])))
        s, e = np.where(d == 1)[0], np.where(d == -1)[0]
        out[y] = (e - s).max()
    return out


def staff_span(ink, st):
    """Left and right ends of a staff from horizontal line pixels (runs at least one spacing long) in a
    band around the staff: robust to page curvature, which breaks a fixed-row test."""
    sp = st['space']
    y0, y1 = max(0, int(st['y0'] - sp)), int(st['y1'] + sp)
    band = ink[y0:y1].astype(np.int32)
    L = max(6, int(sp))
    run = np.zeros_like(band)
    c = np.cumsum(np.pad(band, ((0, 0), (1, 0))), axis=1)
    full = (c[:, L:] - c[:, :-L]) == L          # a run of L dark pixels starts here
    for k in range(L):                           # mark every pixel of such runs
        run[:, k:k + full.shape[1]] |= full
    cols = run.sum(axis=0) >= 3                  # at least three line pixels in the column
    k = max(3, int(sp * 0.8))
    cols = np.convolve(cols.astype(int), np.ones(k, dtype=int), 'same') > 0
    d = np.diff(np.concatenate(([0], cols.astype(np.int8), [0])))
    a, b = np.where(d == 1)[0], np.where(d == -1)[0]
    if not len(a):
        return st['x0'], st['x1']
    i = int(np.argmax(b - a))
    return int(a[i] + k // 2), int(b[i] - 1 - k // 2)


def margin_number(im, ink, st):
    """Ink in the margin left of the staff: the exercise number box (and its OCR reading), or None."""
    sp = st['space']
    y0, y1 = int(st['y0'] - sp), int(st['y1'] + sp)
    x1 = int(st['x0'] - sp * 0.4)
    x0 = max(0, int(x1 - sp * 8))
    if x1 - x0 < sp * 2:
        return None
    crop = ink[y0:y1, x0:x1]
    if crop.sum() < sp * sp * 0.8:
        return None
    ys, xs = np.where(crop)
    return [int(x0 + xs.min() - 6), int(y0 + ys.min() - 6), int(x0 + xs.max() + 7), int(y0 + ys.max() + 7)]


def staff_ok(ink, st, boxes=None):
    """Staff lines cross a whole narrow strip; horizontal strokes of text lines do not (≥ 0.74 vs ≤ 0.68).
    A faint scan can fall below that, so a weak staff is rejected only when OCR found Chinese text
    between its lines (prose lines that happened to look like five parallel lines)."""
    w = ink.shape[1]
    best = 0.0
    for fa in (0.16, 0.28, 0.40, 0.52, 0.64, 0.76):
        a, b = int(w * fa), int(w * (fa + 0.12))
        prof = ink[max(0, st['y0'] - 1):st['y1'] + 2, a:b].sum(axis=1) / (b - a)
        if len(prof) >= 5:
            best = max(best, float(np.sort(prof)[-5:].mean()))
    if best >= 0.74:
        return True
    if boxes is None:
        return False
    return not any(re.search(r'[一-鿿]', b['text']) and st['y0'] <= (b['y0'] + b['y1']) / 2 <= st['y1']
                   and b['x1'] - b['x0'] > st['space'] * 3 for b in boxes)


def find_staves(ink):
    """Staves found in any of three vertical strips (a beam or curvature can hide a line in one strip)."""
    w = ink.shape[1]
    found = []
    for fa, fb in ((0.16, 0.28), (0.28, 0.40), (0.40, 0.52), (0.52, 0.64), (0.64, 0.76), (0.76, 0.88), (0.18, 0.40), (0.40, 0.62)):
        for st in find_staves_in(ink, int(w * fa), int(w * fb)):
            if not any(min(st['y1'], o['y1']) - max(st['y0'], o['y0']) > st['space'] * 2 for o in found):
                found.append(st)
    return sorted(found, key=lambda st: st['y0'])


def staff_extent(ink, found, sp):
    """Left and right ends of the staff lines: columns where at least three of the found lines are dark
    (a line may be broken by a pixel or two, so each line row is dilated vertically by one row)."""
    hits = np.zeros(ink.shape[1], dtype=int)
    for y0, y1 in found:
        hits += ink[max(0, y0 - 1):y1 + 2].any(axis=0)
    on = hits >= min(3, len(found))
    # close small gaps, then take the longest run
    k = max(3, int(sp * 0.6))
    on = np.convolve(on.astype(int), np.ones(k, dtype=int), 'same') > 0
    d = np.diff(np.concatenate(([0], on.astype(np.int8), [0])))
    st, en = np.where(d == 1)[0], np.where(d == -1)[0]
    if not len(st):
        return 0, ink.shape[1] - 1
    i = int(np.argmax(en - st))
    return int(st[i] + k // 2), int(en[i] - 1 - k // 2)


def find_staves_in(ink, a, b):
    h, w = ink.shape
    # staff lines in a narrow strip left of centre: tolerant of page curvature, and every staff
    # (including an indented first system) crosses it
    prof = ink[:, a:b].sum(axis=1)
    rows = np.where(prof > (b - a) * 0.35)[0]
    lines = []  # [y0, y1]
    for y in rows:
        if lines and y - lines[-1][1] <= 3:
            lines[-1][1] = y
        else:
            lines.append([int(y), int(y)])
    # a beam lying on a staff line makes one thick cluster: its top and bottom edges are candidate lines,
    # the even-spacing test below keeps only the real ones
    thin = []
    for l in lines:
        if l[1] - l[0] <= 8:
            thin.append(l)
        elif l[1] - l[0] <= 40:
            thin += [[l[0], l[0] + 2], [l[1] - 2, l[1]]]
    lines = thin
    centers = [(l[0] + l[1]) / 2 for l in lines]
    diffs = [d for d in np.diff(centers) if 8 <= d <= 60]
    if not diffs:
        return []
    sp = float(np.median(diffs))
    staves, k = [], 0
    used = set()
    while k < len(centers):
        if k in used:
            k += 1
            continue
        chain, steps = [k], 0
        while steps < 4:  # the next line is about one spacing below; stray candidates in between are skipped
            target = centers[chain[-1]] + sp
            best = min((j for j in range(chain[-1] + 1, len(centers)) if centers[j] <= target + 0.3 * sp),
                       key=lambda j: abs(centers[j] - target), default=None)
            if best is None or abs(centers[best] - target) > 0.25 * sp:
                break
            chain.append(best)
            steps += 1
        if steps == 4:  # five evenly spaced lines
            y0 = lines[chain[0]][0]
            y1 = max(lines[chain[-1]][1], int(centers[chain[0]] + 4 * sp + 2))
            x0, x1 = staff_extent(ink, [lines[c] for c in chain], sp)
            # staff: thin dark lines with light rows between them; text rows are dense throughout
            yy = np.arange(y0, y1 + 1)
            near = np.zeros(len(yy), dtype=bool)
            for c in chain:
                near |= (yy >= lines[c][0] - 2) & (yy <= lines[c][1] + 2)
            between = prof[y0:y1 + 1][~near]
            if len(between) and between.mean() > (b - a) * 0.3:
                k += 1
                continue
            staves.append({'y0': int(y0), 'y1': int(y1), 'x0': x0, 'x1': x1, 'space': sp})
            used.update(range(chain[0], chain[-1] + 1))
            k = chain[-1] + 1
        else:
            k += 1
    return staves


def bands(ink, staves):
    """Extend each staff up/down to the middle of the blank gap that separates it from its neighbours."""
    h = ink.shape[0]
    prof = ink.sum(axis=1)
    out = []
    for i, s in enumerate(staves):
        top_lim = staves[i - 1]['y1'] if i else 0
        bot_lim = staves[i + 1]['y0'] if i + 1 < len(staves) else h - 1
        sp = s['space']
        top = max(gap_mid(prof, top_lim, s['y0'], up=True), int(s['y0'] - sp * 3.2))
        bottom = min(gap_mid(prof, s['y1'], bot_lim, up=False), int(s['y1'] + sp * 2.6))
        out.append({**s, 'top': top, 'bottom': bottom})
    return out


def gap_mid(prof, a, b, up):
    """Middle of the widest blank run between rows a and b; falls back to the midpoint."""
    seg = prof[a:b]
    blank = seg <= 2
    best, cur, start = (0, None), 0, None
    for k, v in enumerate(blank):
        if v:
            if start is None:
                start = k
            cur = k - start + 1
            if cur > best[0]:
                best = (cur, start)
        else:
            start = None
    if best[1] is None or best[0] < 6:
        return int((a + b) // 2)
    return int(a + best[1] + best[0] // 2)


_OCR = None


def ocr(im):
    global _OCR
    if _OCR is None:
        from rapidocr_onnxruntime import RapidOCR
        _OCR = RapidOCR()
    res, _ = _OCR(np.asarray(im.convert('RGB')))
    out = []
    for box, text, conf in res or []:
        xs, ys = [p[0] for p in box], [p[1] for p in box]
        out.append({'text': text, 'conf': round(float(conf), 3), 'x0': int(min(xs)), 'y0': int(min(ys)),
                    'x1': int(max(xs)), 'y1': int(max(ys))})
    return out


_REC = None


def read_number(crop):
    """Detection + recognition on the crop padded with white: digits of an exercise number."""
    global _REC
    if _REC is None:
        from rapidocr_onnxruntime import RapidOCR
        _REC = RapidOCR()
    big = Image.new('L', (crop.width + 200, crop.height + 200), 255)
    big.paste(crop, (100, 100))
    res, _ = _REC(np.asarray(big.convert('RGB')))
    txt = ''.join(str(r[1]) for r in (res or []))
    txt = txt.translate(str.maketrans({'O': '0', 'o': '0', 'l': '1', 'I': '1', 'S': '5', 'B': '8', 'Z': '2'}))
    m = re.search(r'\d{1,4}', txt)
    return m.group(0) if m else None


def renumber(work, n):
    """Re-read exercise numbers of an analysed page from the stored number boxes."""
    f = work / 'extraction' / 'layout' / f'p{n:03d}.json'
    rec = json.loads(f.read_text(encoding='utf-8'))
    im, _ = load_page(work, n)
    for st in rec['staves']:
        if st.get('number_box'):
            t = read_number(im.crop(tuple(st['number_box'])))
            st['number'] = int(t) if t else -1
    f.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding='utf-8')
    return [st['number'] for st in rec['staves'] if st.get('number_box')]


def analyse_page(work, n, reuse=False):
    """reuse=True: recompute staves and numbers, keep the page's earlier OCR boxes (fast)."""
    im, ink = load_page(work, n)
    h, w = ink.shape
    staves = bands(ink, find_staves(ink))
    f = work / 'extraction' / 'layout' / f'p{n:03d}.json'
    if reuse and f.exists():
        old = json.loads(f.read_text(encoding='utf-8'))
        boxes = old['text'] + [b for st in old['staves'] for b in st.get('labels', [])]             + ([{'text': old['folio'], 'conf': 1, 'x0': 0, 'y0': 0, 'x1': 1, 'y1': 1}] if False else [])
    else:
        boxes = ocr(im)
    for s in staves:
        s['labels'], s['number'] = [], None
    text = []
    for st in staves:  # an exercise number sits in the margin left of its first staff
        sp = st['space']
        y0, y1 = int(st['y0'] - sp), int(st['y1'] + sp)
        x1 = int(st['x0'] - sp * 0.4)
        x0 = max(0, int(x1 - sp * 8))
        if x1 - x0 < sp * 2:
            continue
        crop = ink[y0:y1, x0:x1]
        if crop.sum() < sp * sp * 0.8:
            continue
        ys, xs = np.where(crop)
        bx = (x0 + xs.min() - 6, y0 + ys.min() - 6, x0 + xs.max() + 7, y0 + ys.max() + 7)
        st['number_box'] = [int(v) for v in bx]
        t = read_number(im.crop(bx))
        st['number'] = int(t) if t else -1  # -1: a mark is there but unreadable; the reviewer fills it in
    for b in boxes:
        cy = (b['y0'] + b['y1']) / 2
        owner = next((s for s in staves if s['top'] <= cy <= s['bottom']), None)
        if owner is None:
            text.append(b)
        elif not (owner.get('number_box') and b['x1'] <= owner['number_box'][2] + 4):
            owner['labels'].append(b)
    folio = [b for b in text if re.fullmatch(r'\d{1,3}', b['text'].strip()) and (b['y1'] < h * 0.06 or b['y0'] > h * 0.95)]
    text = [b for b in text if b not in folio]
    rec = {'page': n, 'width': w, 'height': h, 'folio': folio[0]['text'] if folio else None,
           'staves': staves, 'text': text}
    out = work / 'extraction' / 'layout'
    out.mkdir(parents=True, exist_ok=True)
    (out / f'p{n:03d}.json').write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding='utf-8')
    return rec


def sheet(work, pages, dest):
    from PIL import ImageDraw
    tiles = []
    for n in pages:
        rec = json.loads((work / 'extraction' / 'layout' / f'p{n:03d}.json').read_text(encoding='utf-8'))
        im, _ = load_page(work, n)
        im = im.convert('RGB')
        dr = ImageDraw.Draw(im)
        for s in rec['staves']:
            col = (220, 0, 0) if s['number'] is not None else (0, 120, 220)
            dr.rectangle([s['x0'] - 5, s['top'], s['x1'] + 5, s['bottom']], outline=col, width=6)
            if s['number'] is not None:
                dr.text((s['x0'] - 140, s['y0']), str(s['number']), fill=(220, 0, 0))
        for b in rec['text']:
            dr.rectangle([b['x0'], b['y0'], b['x1'], b['y1']], outline=(0, 160, 0), width=4)
        tiles.append(im.resize((im.width // 4, im.height // 4)))
    w, h = tiles[0].size
    cols = min(5, len(tiles))
    out = Image.new('RGB', (w * cols, h * ((len(tiles) + cols - 1) // cols)), 'white')
    for k, t in enumerate(tiles):
        out.paste(t, ((k % cols) * w, (k // cols) * h))
    out.save(dest)
    print(dest)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['extract', 'analyse', 'sheet', 'renumber', 'restaff'])
    ap.add_argument('--job', required=True)
    ap.add_argument('--pages')
    ap.add_argument('--out')
    ap.add_argument('--resume', action='store_true', help='skip pages that already have a layout file')
    a = ap.parse_args()
    j, work, pdf = job_paths(a.job)
    if a.cmd == 'extract':
        return extract(a.job)
    n = len(list((work / 'extraction' / 'pages').glob('p*.*')))
    pages = page_range(a.pages, n)
    if a.cmd == 'restaff':
        for p in pages:
            if (work / 'extraction' / 'layout' / f'p{p:03d}.json').exists():
                rec = analyse_page(work, p, reuse=True)
                print(p, 'staves', len(rec['staves']), [st['number'] for st in rec['staves'] if st.get('number') is not None], flush=True)
        return 0
    if a.cmd == 'renumber':
        for p in pages:
            if (work / 'extraction' / 'layout' / f'p{p:03d}.json').exists():
                print(p, renumber(work, p), flush=True)
        return 0
    if a.cmd == 'analyse':
        for p in pages:
            if a.resume and (work / 'extraction' / 'layout' / f'p{p:03d}.json').exists():
                continue
            rec = analyse_page(work, p)
            print(p, 'staves', len(rec['staves']), 'numbers', [s['number'] for s in rec['staves'] if s['number'] is not None],
                  'text', len(rec['text']), flush=True)
    else:
        sheet(work, pages, Path(a.out or work / 'review' / f'layout-{pages[0]}-{pages[-1]}.png'))


if __name__ == '__main__':
    sys.exit(main())
