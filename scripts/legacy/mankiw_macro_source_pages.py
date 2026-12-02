"""Retain composited source-page pixels for self-contained source comparison.

The source uses layered images and OCR glyphs; extracting its largest JPEG loses
foreground content. Render all page layers into lossless PNG, keeping the PDF.
"""
import hashlib
import json
from pathlib import Path
import pymupdf

ROOT=Path(__file__).resolve().parents[2]
WORK=ROOT/'work/mankiw-macro-10-zh'


def main():
    source=json.loads((WORK/'source-inventory.json').read_text(encoding='utf-8'))
    folder=WORK/'source-pages'
    folder.mkdir(exist_ok=True)
    doc=pymupdf.open(source['pdf'])
    color_evidence=WORK/'review/source-color-audit.json'
    colored={p['pdf'] for p in json.loads(color_evidence.read_text(encoding='utf-8'))['colored_pages']} if color_evidence.exists() else set(range(1,len(doc)+1))
    records=[]
    for i,page in enumerate(doc):
        colorspace=pymupdf.csRGB if i+1 in colored else pymupdf.csGRAY
        pix=page.get_pixmap(matrix=pymupdf.Matrix(2,2),colorspace=colorspace)
        data=pix.tobytes('png');suffix='png';exact=False
        width,height=pix.width,pix.height
        name=f'page-{i+1:04d}.{suffix}'
        target=folder/name
        digest=hashlib.sha256(data).hexdigest()
        if not target.exists() or hashlib.sha256(target.read_bytes()).hexdigest()!=digest:target.write_bytes(data)
        records.append({'pdf_page':i+1,'path':name,'sha256':digest,'original_scan_bytes':exact,'width':width,'height':height,'colorspace':'RGB' if i+1 in colored else 'GRAY'})
    (folder/'manifest.json').write_text(json.dumps({'source_sha256':source['sha256'],'pages':records},ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'pages':len(records),'exact_scan_pages':sum(r['original_scan_bytes'] for r in records),'total_bytes':sum((folder/r['path']).stat().st_size for r in records)},ensure_ascii=False))


if __name__=='__main__':main()
