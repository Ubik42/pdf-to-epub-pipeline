"""Page packets for a scanned, magazine-style book: MinerU layout blocks + crops + an annotated page view.

    python scripts/layout_pages.py --job jobs/<id>.toml --pages 7-28

Input: work/<id>/extraction/mineru/pages-NNNN-MMMM.middle.json (scripts/parse_book.py --format middle_json)
and the archived PDF (one embedded scan per page).
Output per PDF page, work/<id>/extraction/pages/pNNN/:
  page.jpg      the page (white-balanced) for reading
  overlay.jpg   the page with numbered block boxes (t = text/title, i = image, x = furniture)
  blocks.json   [{id, type, bbox (0-1), text, level}]
  blocks.txt    the same as plain text, one block per line
  crops/iNN.png|jpg  image blocks at source resolution (longest side <= 1600 px), white-balanced

The assistant reads page.jpg and blocks.txt and writes editing/pages/pNNN.xhtml (see layout_assemble.py).
crop() is shared with the assembler so custom crops get the same treatment.
"""
import argparse
import io
import json
import re
import sys
import tomllib
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
MAX_SIDE = 1600
PAD = 0.006
FURNITURE = {"header", "footer", "page_number", "page_footnote"}


def load_job(path):
    job = tomllib.loads((ROOT / path).read_text(encoding="utf-8"))
    work = ROOT / job["paths"].get("work", f"work/{job['id']}")
    return job, work


def middle_pages(work):
    pages = {}
    for f in sorted((work / "extraction" / "mineru").glob("pages-*.middle.json")):
        first, last = (int(v) for v in re.match(r"pages-(\d+)-(\d+)", f.name).groups())
        d = json.loads(f.read_text(encoding="utf-8"))
        for p in d["pages"]:
            pno = p["page_idx"] + 1             # page_idx is 0-based in the whole document
            assert first <= pno <= last, (f.name, p["page_idx"])
            pages[pno] = p["blocks"]
    return pages


def block_text(b):
    out = []
    for c in b.get("content", []):
        if isinstance(c, dict):
            if c.get("type") in ("text", "inline_equation", "equation"):
                out.append(str(c.get("content", "")))
            elif isinstance(c.get("content"), list):
                out.append(block_text(c))
        elif isinstance(c, str):
            out.append(c)
    return " ".join(x for x in out if x).strip()


def page_image(doc, pno):
    """The page's scan at source resolution, white-balanced (grey paper → white)."""
    page = doc[pno - 1]
    imgs = page.get_images(full=True)
    if len(imgs) == 1:
        im = Image.open(io.BytesIO(doc.extract_image(imgs[0][0])["image"])).convert("RGB")
    else:
        pix = page.get_pixmap(dpi=300)
        im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    return white_balance(im)


def pixels(im):
    return im.get_flattened_data() if hasattr(im, "get_flattened_data") else im.getdata()


def white_balance(im):
    small = im.resize((max(1, im.width // 8), max(1, im.height // 8)))
    px = [p for p in pixels(small) if sum(p) > 3 * 170]
    if not px:
        return im
    bg = [sorted(c)[int(len(c) * 0.6)] for c in zip(*px)]
    if min(bg) >= 250:
        return im
    lut = []
    for c in bg:
        lut.extend(min(255, round(v * 255 / max(c, 1))) for v in range(256))
    return im.point(lut)


def crop(im, bbox, pad=PAD):
    x0, y0, x1, y1 = bbox
    W, H = im.size
    box = (max(0, int((x0 - pad) * W)), max(0, int((y0 - pad) * H)), min(W, int((x1 + pad) * W)), min(H, int((y1 + pad) * H)))
    c = im.crop(box)
    s = MAX_SIDE / max(c.size)
    if s < 1:
        c = c.resize((round(c.width * s), round(c.height * s)), Image.LANCZOS)
    return c


def save_crop(c, stem):
    """Mostly black-and-white content (notation, diagrams) → grey PNG; photos and colour → JPEG."""
    small = c.resize((max(1, c.width // 4), max(1, c.height // 4)))
    px = list(pixels(small))
    sat = sum(1 for r, g, b in px if max(r, g, b) - min(r, g, b) > 28) / len(px)
    mid = sum(1 for r, g, b in px if 60 < (r + g + b) / 3 < 200) / len(px)
    if sat < 0.02 and mid < 0.12:
        path = stem.with_suffix(".png")
        c.convert("L").save(path, optimize=True)
    else:
        path = stem.with_suffix(".jpg")
        c.save(path, quality=86, optimize=True)
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", required=True)
    ap.add_argument("--pages", required=True)
    a = ap.parse_args()
    job, work = load_job(a.job)
    first, _, last = a.pages.partition("-")
    rng = range(int(first), int(last or first) + 1)
    doc = pymupdf.open(ROOT / job["source"]["pdf"])
    mid = middle_pages(work)
    try:
        font = ImageFont.truetype("arialbd.ttf", 26)
    except OSError:
        font = ImageFont.load_default()
    for pno in rng:
        if pno not in mid:
            print(f"p{pno}: no layout data", file=sys.stderr)
            continue
        out = work / "extraction" / "pages" / f"p{pno:03d}"
        (out / "crops").mkdir(parents=True, exist_ok=True)
        im = page_image(doc, pno)
        view = im.resize((1200, round(im.height * 1200 / im.width)), Image.LANCZOS)
        view.save(out / "page.jpg", quality=85)
        ov = view.copy()
        dr = ImageDraw.Draw(ov)
        blocks = []
        nt = ni = nx = 0
        for b in mid[pno]:
            t = b["type"]
            if t in FURNITURE:
                nx += 1
                bid = f"x{nx:02d}"
            elif t in ("image", "table", "chart"):
                ni += 1
                bid = f"i{ni:02d}"
            else:
                nt += 1
                bid = f"t{nt:02d}"
            rec = {"id": bid, "type": t, "bbox": b["bbox"], "text": block_text(b) if not bid.startswith("i") else ""}
            if b.get("level"):
                rec["level"] = b["level"]
            if bid.startswith("i"):
                rec["file"] = save_crop(crop(im, b["bbox"]), out / "crops" / bid).name
            blocks.append(rec)
            x0, y0, x1, y1 = (v * s for v, s in zip(b["bbox"], (ov.width, ov.height, ov.width, ov.height)))
            colour = {"t": (0, 70, 220), "i": (220, 0, 0), "x": (150, 150, 150)}[bid[0]]
            dr.rectangle([x0, y0, x1, y1], outline=colour, width=3)
            dr.rectangle([x0, y0, x0 + 52, y0 + 30], fill=colour)
            dr.text((x0 + 4, y0 + 1), bid, fill="white", font=font)
        ov.save(out / "overlay.jpg", quality=80)
        (out / "blocks.json").write_text(json.dumps(blocks, ensure_ascii=False, indent=1), encoding="utf-8")
        lines = [f"{b['id']} [{b['type']}{' L' + str(b['level']) if b.get('level') else ''}] {b.get('file') or b['text']}" for b in blocks]
        (out / "blocks.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"p{pno}: {nt} text, {ni} image, {nx} furniture")


if __name__ == "__main__":
    main()
