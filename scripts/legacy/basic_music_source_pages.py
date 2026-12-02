"""Preserve all original scan pixels and an auditable page inventory."""
from pathlib import Path
import hashlib, io, json
import pymupdf
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT/'work/basic-music-theory-yan-tong'

def main():
    source=json.loads((WORK/'source-inventory.json').read_text(encoding='utf-8'))
    doc=pymupdf.open(source['pdf']); folder=WORK/'source-scans';folder.mkdir(exist_ok=True)
    records=[]
    for i,page in enumerate(doc):
        path=folder/f'page-{i+1:04d}.png'
        images=page.get_images(full=True)
        if len(images)!=1:raise ValueError(f'Unexpected layered page {i+1}')
        scan=doc.extract_image(images[0][0])
        if not path.exists():
            with Image.open(io.BytesIO(scan['image'])) as im:
                stencil='/ImageMask true' in doc.xref_object(images[0][0])
                if stencil:im=ImageOps.invert(im.convert('L')).convert('1')
                im.save(path,optimize=False)
        with Image.open(path) as im:
            width,height=im.size;mode=im.mode
        records.append({'pdf_page':i+1,'path':path.name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                        'width':width,'height':height,'mode':mode,'original_scan_pixels':True,'pdf_stencil_semantics_applied':True,'xref':images[0][0]})
        if (i+1)%64==0: print('ORIGINAL SCANS',i+1,'/',len(doc),flush=True)
    (folder/'manifest.json').write_text(json.dumps({'source_sha256':source['sha256'],'pages':records},ensure_ascii=False,indent=2),encoding='utf-8')
    print('COMPLETE original pixels',len(records),flush=True)

if __name__=='__main__':main()
