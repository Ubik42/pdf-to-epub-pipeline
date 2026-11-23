#!/usr/bin/env python3
"""Page-addressable extraction and EPUB building for PDFs with a usable text layer.

The private JSON keeps the English source beside every Chinese translation. A full
Chinese EPUB cannot be built until every substantive text block has a translation.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
from collections import Counter
from pathlib import Path

import pymupdf
from ebooklib import epub


def join_lines(lines: list[str]) -> str:
    result = ""
    for line in lines:
        line = line.strip()
        if not line:
            continue
        if result.endswith("-") and line[:1].islower():
            result = result[:-1] + line
        elif result:
            result += " " + line
        else:
            result = line
    return re.sub(r"\s+", " ", result).strip()


def extract(pdf_path: Path, work: Path) -> None:
    work.mkdir(parents=True, exist_ok=True)
    asset_dir = work / "assets"
    asset_dir.mkdir(exist_ok=True)
    fingerprint = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
    document = pymupdf.open(pdf_path)
    pages: list[dict] = []
    warnings: list[dict] = []
    for page_index, page in enumerate(document):
        blocks: list[dict] = []
        for block_index, source in enumerate(page.get_text("dict", sort=True)["blocks"]):
            block_id = f"p{page_index + 1:04d}-b{block_index:03d}"
            if source["type"] == 1:
                data = source["image"]
                digest = hashlib.sha256(data).hexdigest()
                suffix = source.get("ext", "png")
                asset_name = f"{digest[:20]}.{suffix}"
                destination = asset_dir / asset_name
                if not destination.exists():
                    destination.write_bytes(data)
                blocks.append({"id": block_id, "kind": "image", "asset": asset_name,
                               "bbox": [round(x, 2) for x in source["bbox"]]})
                continue
            lines = source.get("lines", [])
            text = join_lines(["".join(span["text"] for span in line["spans"]) for line in lines])
            if not text:
                continue
            spans = [span for line in lines for span in line["spans"]]
            size = max((span["size"] for span in spans), default=0)
            bold = any("bold" in span["font"].lower() for span in spans)
            bbox = [round(x, 2) for x in source["bbox"]]
            kind = "figure-caption" if re.match(r"^Figure\s+\d", text, re.I) else "text"
            if re.match(r"^(Chapter\s+\d+|PART\s+[IVX]+)\b", text, re.I) and size >= 14:
                kind = "heading"
            elif bold and size >= 15 and len(text) < 140:
                kind = "heading"
            elif re.match(r"^(\d+[.)]|Step\s+\d+[:.])\s", text, re.I):
                kind = "step"
            elif re.match(r"^(Note|Gotcha|Rule\s*#?\d+)\s*[:.]", text, re.I):
                kind = "callout"
            # Running page numbers are not prose. Keep them as page metadata.
            if len(text) <= 4 and re.fullmatch(r"[ivxlcdm]+|\d+", text, re.I) and (bbox[1] < 55 or bbox[1] > 735):
                continue
            if "\ufffd" in text:
                warnings.append({"page": page_index + 1, "block": block_id, "issue": "replacement-character"})
            blocks.append({"id": block_id, "kind": kind, "source": text,
                           "bbox": bbox, "font_size": round(size, 2), "bold": bold})
        pages.append({"pdf_page": page_index + 1, "blocks": blocks})
    payload = {"schema": 1, "source_pdf": str(pdf_path), "source_sha256": fingerprint,
               "source_bytes": pdf_path.stat().st_size, "page_count": len(document),
               "pdf_metadata": document.metadata, "toc": document.get_toc(),
               "pages": pages, "warnings": warnings}
    (work / "source.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    counts = Counter(block["kind"] for page in pages for block in page["blocks"])
    print(json.dumps({"pages": len(pages), "toc": len(payload["toc"]), "blocks": counts,
                      "warnings": len(warnings), "sha256": fingerprint}, ensure_ascii=False, default=dict))


def load_translations(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                entry = json.loads(line)
                values[entry["id"]] = entry["translation"].strip()
    return values


def load_effective_translations(work: Path) -> dict[str, str]:
    values = load_translations(work / "translations.jsonl")
    values.update(load_translations(work / "corrections.jsonl"))
    return values


def build(work: Path, output: Path, title: str, author: str, allow_partial: bool,
          publisher: str = "", date: str = "", isbn: str = "") -> None:
    if work.name == "rig-it-right-3-zh" and (work / "structured.json").exists() and (work / "edited-translations.jsonl").exists():
        # Never silently rebuild the rejected page-per-file draft after editing.
        from refine_native import build as build_refined
        build_refined(work, output)
        return
    source = json.loads((work / "source.json").read_text(encoding="utf-8"))
    translations = load_effective_translations(work)
    untranslated = [block["id"] for page in source["pages"] for block in page["blocks"]
                    if block["kind"] != "image" and block["id"] not in translations]
    if untranslated and not allow_partial:
        raise SystemExit(f"未完成译文：{len(untranslated)} 个文本块；前几个：{', '.join(untranslated[:8])}")
    book = epub.EpubBook()
    book.set_identifier("urn:sha256:" + source["source_sha256"])
    book.set_title(title + ("（翻译校对预览）" if untranslated else ""))
    book.set_language("zh-CN" if not untranslated else "mul")
    book.add_author(author)
    if publisher:
        book.add_metadata("DC", "publisher", publisher)
    if date:
        book.add_metadata("DC", "date", date)
    if isbn:
        book.add_metadata("DC", "identifier", isbn, {"id": "original-isbn"})
    book.add_metadata("DC", "description", "个人学习用译本；逐页对应源 PDF。")
    css = """body{font-family:serif;line-height:1.65;margin:0 4%;color:inherit}p{margin:.55em 0 1em;text-align:justify;text-indent:2em}h1,h2,h3{line-height:1.35;text-indent:0;break-after:avoid}h1{font-size:1.45em;margin:1.5em 0 .8em}h2{font-size:1.2em;margin:1.2em 0 .65em}h3{font-size:1.05em;margin:1em 0 .5em}.page-label{font-size:.75em;opacity:.65;text-align:right;text-indent:0;margin:.5em 0 1em;border-bottom:1px solid #aaa}figure{margin:1em 0;break-inside:avoid}.figure{display:block;max-width:100%;height:auto;margin:1em auto}.caption,figcaption{text-align:center;text-indent:0;font-size:.88em;margin:.5em 0 1.3em}.step,.list{text-indent:0;margin:.5em 0 .8em;white-space:pre-line}.callout{text-indent:0;font-weight:bold;border-left:3px solid #888;padding-left:.7em;margin:1em 0}.source{color:#777}a{color:inherit}img{max-width:100%}"""
    book.add_item(epub.EpubItem(uid="style", file_name="style/book.css", media_type="text/css", content=css))
    assets = sorted({block["asset"] for page in source["pages"] for block in page["blocks"] if block["kind"] == "image"})
    for asset in assets:
        suffix = Path(asset).suffix.lower()
        mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".tif": "image/tiff"}.get(suffix)
        if not mime:
            raise SystemExit(f"未知图片格式：{asset}")
        book.add_item(epub.EpubItem(uid="img-" + Path(asset).stem, file_name="images/" + asset,
                                    media_type=mime, content=(work / "assets" / asset).read_bytes()))
    facsimile_file = work / "facsimiles.json"
    facsimiles = json.loads(facsimile_file.read_text(encoding="utf-8")) if facsimile_file.exists() else {}
    for pdf_page, image_name in facsimiles.items():
        book.add_item(epub.EpubItem(uid=f"facsimile-{pdf_page}", file_name="facsimiles/" + image_name,
                                    media_type="image/png", content=(work / image_name).read_bytes()))
    cover_block = next((block for block in source["pages"][0]["blocks"] if block["kind"] == "image"), None)
    if cover_block and Path(cover_block["asset"]).suffix.lower() in {".jpg", ".jpeg", ".png"}:
        book.set_cover("cover" + Path(cover_block["asset"]).suffix.lower(),
                       (work / "assets" / cover_block["asset"]).read_bytes(), create_page=False)
    by_page: dict[int, list[tuple[int, str, int]]] = {}
    for index, (level, label, page) in enumerate(source["toc"], start=1):
        by_page.setdefault(page, []).append((level, label, index))
    chapters: list[epub.EpubHtml] = []
    outline: list[dict] = []
    stack: list[tuple[int, list[dict]]] = [(0, outline)]
    for page in source["pages"]:
        n = page["pdf_page"]
        filename = f"pages/p{n:04d}.xhtml"
        parts = [f'<p class="page-label" epub:type="pagebreak" id="page-{n}" title="PDF {n}">PDF {n}</p>']
        position = 0
        while position < len(page["blocks"]):
            block = page["blocks"][position]
            if block["kind"] == "image":
                following = page["blocks"][position + 1] if position + 1 < len(page["blocks"]) else None
                if following and following["kind"] == "figure-caption":
                    caption = html.escape(translations.get(following["id"], following["source"]))
                    parts.append(f'<figure><img class="figure" src="../images/{html.escape(block["asset"])}" alt="{caption}"/><figcaption id="{following["id"]}">{caption}</figcaption></figure>')
                    position += 2
                    continue
                parts.append(f'<img class="figure" src="../images/{html.escape(block["asset"])}" alt="原书第 {n} 页插图"/>')
                position += 1
                continue
            following = page["blocks"][position + 1] if position + 1 < len(page["blocks"]) else None
            if block["kind"] == "heading" and re.fullmatch(r"\d{1,2}", block["source"]) and following and following["kind"] == "heading":
                title_text = translations.get(following["id"], following["source"])
                parts.append(f'<h1 id="{block["id"]}">第{html.escape(block["source"])}章 {html.escape(title_text)}</h1>')
                position += 2
                continue
            content = translations.get(block["id"], block["source"])
            escaped = html.escape(content).replace("\n", "<br/>")
            if block["kind"] == "heading":
                tag = "h1" if block["font_size"] >= 25 else "h2" if block["font_size"] >= 17 else "h3"
            else:
                tag = "p"
            klass = block["kind"] if block["kind"] != "text" else "body"
            if content.lstrip().startswith("•"):
                klass = "list"
            if block["id"] not in translations:
                klass += " source"
            parts.append(f'<{tag} id="{block["id"]}" class="{klass}">{escaped}</{tag}>')
            position += 1
        if str(n) in facsimiles:
            parts.append(f'<figure><img class="figure" src="../facsimiles/{html.escape(facsimiles[str(n)])}" alt="原书 PDF 第 {n} 页对照图"/><figcaption>原书 PDF 第 {n} 页对照图：用于核对代码和版式</figcaption></figure>')
        chapter = epub.EpubHtml(title=f"PDF {n}", file_name=filename, lang="zh-CN")
        chapter.add_link(href="../style/book.css", rel="stylesheet", type="text/css")
        chapter.content = f'<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><head><title>PDF {n}</title></head><body>{"".join(parts)}</body></html>'.encode("utf-8")
        book.add_item(chapter)
        chapters.append(chapter)
        for level, label, index in by_page.get(n, []):
            while stack and stack[-1][0] >= level:
                stack.pop()
            translated_label = translations.get(f"toc-{index}", label)
            node = {"label": translated_label, "href": filename, "id": f"toc-{index}", "children": []}
            stack[-1][1].append(node)
            stack.append((level, node["children"]))

    def as_nav(nodes: list[dict]) -> list:
        return [
            (epub.Section(node["label"], node["href"]), tuple(as_nav(node["children"])))
            if node["children"] else epub.Link(node["href"], node["label"], node["id"])
            for node in nodes
        ]

    book.toc = as_nav(outline)
    book.spine = ["nav", *chapters]
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    output.parent.mkdir(parents=True, exist_ok=True)
    epub.write_epub(str(output), book, {})
    print(json.dumps({"output": str(output), "pages": len(chapters), "images": len(assets),
                      "untranslated_blocks": len(untranslated)}, ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    p_extract = sub.add_parser("extract")
    p_extract.add_argument("pdf", type=Path)
    p_extract.add_argument("work", type=Path)
    p_build = sub.add_parser("build")
    p_build.add_argument("work", type=Path)
    p_build.add_argument("output", type=Path)
    p_build.add_argument("--title", required=True)
    p_build.add_argument("--author", required=True)
    p_build.add_argument("--publisher", default="")
    p_build.add_argument("--date", default="")
    p_build.add_argument("--isbn", default="")
    p_build.add_argument("--allow-partial", action="store_true")
    args = parser.parse_args()
    if args.command == "extract":
        extract(args.pdf, args.work)
    else:
        build(args.work, args.output, args.title, args.author, args.allow_partial,
              args.publisher, args.date, args.isbn)


if __name__ == "__main__":
    main()
