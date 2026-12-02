"""Assemble per-page translated fragments into document XHTML for sbp_from_xhtml.py, and check block coverage.

    python scripts/layout_assemble.py --job jobs/<id>.toml [--pages 1-28] [--check]

Fragments: work/<id>/editing/pages/pNNN.xhtml, written by the assistant after reading extraction/pages/pNNN/.

    <page xmlns:epub="http://www.idpf.org/2007/ops" pdf="13" printed="12"
          drop="x01 x02 t07" producer="claude_main_session">
      <h2 data-src="t01">节奏</h2>
      <p data-src="t02 t03">……</p>
      <figure data-src="i01"><img src="i01" alt="节拍器"/></figure>
      <figure><img src="crop:0.10,0.40,0.92,0.61" alt=""/><figcaption>……</figcaption></figure>
      <aside epub:type="tip" data-src="t05">……</aside>
    </page>

- Every block id of the page (t, i, x) must be named once in a data-src or in drop (x = page furniture).
  Text that is part of an image (labels, lyrics, notation read as text) goes to drop; say why in
  `why="t07: text inside i02"` when it is not obvious.
- img src: a block id (its crop) or crop:x0,y0,x1,y1 (0-1 page coordinates; same white balance).
- img data-mask="x0,y0,x1,y1;…": page areas painted with the surrounding paper colour before cropping
  (text that sits beside a figure inside its rectangle: a heading, a credit line).
- data-en="English as printed": source text read from the page by eye, when OCR missed or garbled
  the block; it replaces the block text in the translation record.
- data-cont on the first block of a page joins it to the last element of the same kind on the previous
  page (a paragraph, list or table broken by the page turn); the page anchor then sits inside the joined
  element. With this the chain serves any PDF book, not only magazine-style ones.
- A new document starts at every h1. data-* attributes, page attributes and the page element are removed.
- printed="N" inserts the invisible page anchor span[epub:type=pagebreak] (printed page numbers only).

Output: extraction/xhtml/NNN.xhtml + extraction/xhtml/img/, and editing/translation-records.jsonl
(block ids, English source, Chinese result, producer) for TRANSLATION_WORKFLOW provenance.
"""
import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

import pymupdf
from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout_pages as L  # noqa: E402

PAGE_PX = 860   # CSS px for the full page width: the text block (~84 % of the page) fills the 42em column
XHTML = "http://www.w3.org/1999/xhtml"
EPUB = "http://www.idpf.org/2007/ops"


def text_of(el):
    return " ".join("".join(el.itertext()).split())


def check_page(frag, blocks):
    ids = {b["id"] for b in blocks}
    used = []
    for el in frag.iter():
        if isinstance(el.tag, str) and el.get("data-src"):
            used.extend(el.get("data-src").split())
    for el in frag.iter("img"):
        s = el.get("src", "")
        if not s.startswith("crop:"):
            used.append(s)
    used = [u for u in used]
    drop = frag.get("drop", "").split()
    problems = []
    named = used + drop
    for b in sorted(ids - set(named)):
        problems.append(f"block {b} not accounted for")
    for u in sorted(set(named) - ids):
        problems.append(f"unknown block {u}")
    for u in sorted(set(drop) & set(used)):
        problems.append(f"block {u} both used and dropped")
    for el in frag.iter("img"):
        if el.get("alt") is None:
            problems.append(f"img {el.get('src')} without alt")
    return problems


def mask_areas(page_im, spec):
    """Paint page areas (x0,y0,x1,y1;… in 0-1 page coordinates) with the paper colour just outside them:
    removes text left in a figure crop (a heading or credit beside the notation) without cutting the figure."""
    from PIL import ImageDraw
    im = page_im.copy()
    W, H = im.size
    draw = ImageDraw.Draw(im)
    for part in spec.split(";"):
        x0, y0, x1, y1 = (float(v) for v in part.split(","))
        box = (int(x0 * W), int(y0 * H), int(x1 * W), int(y1 * H))
        # the paper colour: the light end (75th percentile) of a thin band just outside the area
        band = []
        for strip in ((box[0], max(0, box[1] - 8), box[2], box[1]), (box[0], box[3], box[2], min(H, box[3] + 8)),
                      (max(0, box[0] - 8), box[1], box[0], box[3]), (box[2], box[1], min(W, box[2] + 8), box[3])):
            if strip[2] > strip[0] and strip[3] > strip[1]:
                band.extend(L.pixels(page_im.crop(strip)))
        if not band:
            band = [(255, 255, 255)]
        colour = tuple(sorted(px[c] for px in band)[len(band) * 3 // 4] for c in range(3))
        draw.rectangle(box, fill=colour)
    return im


def join_continuation(prev, c):
    """Join block c (continued from the previous page) into prev, an element of the same tag."""
    if c.tag in ("ul", "ol", "dl", "table", "tbody"):
        for k in list(c):
            prev.append(k)
        return
    if len(prev):
        prev[-1].tail = (prev[-1].tail or "") + (c.text or "")
    else:
        prev.text = (prev.text or "") + (c.text or "")
    for k in list(c):
        prev.append(k)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", required=True)
    ap.add_argument("--pages")
    ap.add_argument("--check", action="store_true", help="only check coverage")
    a = ap.parse_args()
    job, work = L.load_job(a.job)
    frag_dir = work / "editing" / "pages"
    files = sorted(frag_dir.glob("p*.xhtml"))
    if a.pages:
        f0, _, f1 = a.pages.partition("-")
        lo, hi = int(f0), int(f1 or f0)
        files = [f for f in files if lo <= int(f.stem[1:]) <= hi]
    doc = pymupdf.open(L.ROOT / job["source"]["pdf"])
    out = work / "extraction" / "xhtml"
    bad = 0
    pages = []
    for f in files:
        frag = etree.parse(str(f), etree.XMLParser(remove_blank_text=False)).getroot()
        pno = int(frag.get("pdf"))
        blocks = json.loads((work / "extraction" / "pages" / f"p{pno:03d}" / "blocks.json").read_text(encoding="utf-8"))
        probs = check_page(frag, blocks)
        for p in probs:
            print(f"{f.name}: {p}")
        bad += len(probs)
        pages.append((pno, frag, blocks))
    if a.check or bad:
        print(f"{len(files)} pages, {bad} problems")
        return 1 if bad else 0

    if out.exists():
        shutil.rmtree(out)
    (out / "img").mkdir(parents=True)
    records = []
    docs = []
    for pno, frag, blocks in pages:
        bmap = {b["id"]: b for b in blocks}
        pdir = work / "extraction" / "pages" / f"p{pno:03d}"
        page_im = None
        for n, img in enumerate(frag.iter("img")):
            s = img.get("src")
            masks = img.attrib.pop("data-mask", None)
            if s.startswith("crop:") or masks:
                if page_im is None:
                    page_im = L.page_image(doc, pno)
                bbox = [float(v) for v in s[5:].split(",")] if s.startswith("crop:") else bmap[s]["bbox"]
                im = mask_areas(page_im, masks) if masks else page_im
                pad = 0 if s.startswith("crop:") else L.PAD
                path = L.save_crop(L.crop(im, bbox, pad=pad), out / "img" / f"p{pno:03d}-c{n + 1:02d}")
            else:
                bbox = bmap[s]["bbox"]
                src = pdir / "crops" / bmap[s]["file"]
                path = out / "img" / f"p{pno:03d}-{src.name}"
                shutil.copy2(src, path)
            img.set("src", f"img/{path.name}")
            if not img.get("width"):    # keep the size the figure has on the printed page
                img.set("width", str(min(720, round((bbox[2] - bbox[0]) * PAGE_PX))))
        producer = frag.get("producer", "claude_main_session")
        for el in frag.iter():
            if not isinstance(el.tag, str):
                continue
            srcs = [x for x in (el.get("data-src") or "").split() if not x.startswith("i")]
            en = el.get("data-en")      # English read by eye from the page (block missed or misread by OCR)
            if srcs or en:
                if not en:
                    en = " ".join(bmap[x]["text"] for x in srcs)
                records.append({"page": pno, "ids": srcs or ["page-read"], "source": en,
                                "source_sha256": hashlib.sha256(en.encode()).hexdigest(),
                                "translation": text_of(el), "producer": producer})
            for k in ("data-src", "data-en"):
                if k in el.attrib:
                    del el.attrib[k]
        children = list(frag)
        if frag.get("printed"):
            anchor = etree.Element("span")
            anchor.set(f"{{{EPUB}}}type", "pagebreak")
            anchor.set("id", f"page-{frag.get('printed')}")
            anchor.set("title", frag.get("printed"))
            # put the anchor inside the first block so it never stands alone between sections
            first = next((e for c in children if isinstance(c.tag, str) for e in c.iter()
                          if e.tag in ("h1", "h2", "h3", "h4", "p", "li", "figcaption", "dt", "dd", "th", "td")), None)
            if first is not None:
                anchor.tail = first.text
                first.text = None
                first.insert(0, anchor)
            # a page with no text element (only uncaptioned figures) gets no anchor: an empty p is not allowed
        for c in children:
            if not isinstance(c.tag, str):
                continue
            cont = c.attrib.pop("data-cont", None)
            if cont is not None and docs and docs[-1] and docs[-1][-1].tag == c.tag:
                # the block goes on from the previous page: join it to the last element of the same kind
                join_continuation(docs[-1][-1], c)
                continue
            if c.tag == "h1" or (c.tag == "header" and c.find("h1") is not None) or not docs:
                docs.append([])
            docs[-1].append(c)

    for i, items in enumerate(docs, 1):
        html = etree.Element(f"{{{XHTML}}}html", nsmap={None: XHTML, "epub": EPUB})
        html.set("lang", "zh-CN")
        html.set("{http://www.w3.org/XML/1998/namespace}lang", "zh-CN")
        head = etree.SubElement(html, f"{{{XHTML}}}head")
        etree.SubElement(head, f"{{{XHTML}}}meta").set("charset", "utf-8")
        etree.SubElement(head, f"{{{XHTML}}}title").text = "doc"
        body = etree.SubElement(html, f"{{{XHTML}}}body")
        sec = etree.SubElement(body, f"{{{XHTML}}}section")
        for el in items:
            for e in el.iter():
                if isinstance(e.tag, str) and not e.tag.startswith("{"):
                    e.tag = f"{{{XHTML}}}{e.tag}"
            sec.append(el)
        etree.cleanup_namespaces(html)
        (out / f"{i:03d}.xhtml").write_bytes(etree.tostring(html, xml_declaration=True, encoding="utf-8"))
    rec_path = work / "editing" / "translation-records.jsonl"
    rec_path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
    print(f"{len(pages)} pages -> {len(docs)} documents in {out}; {len(records)} translation records")
    return 0


if __name__ == "__main__":
    sys.exit(main())
