"""Apply PDF image-mask display semantics to the preserved native scan pixels."""
from pathlib import Path
import hashlib,json,io
import pymupdf
from PIL import Image,ImageOps
from adler_build import WORK,read

def main():
    source=read(WORK/'source-inventory.json');doc=pymupdf.open(source['pdf']);folder=WORK/'source-scans'
    records=[]
    for n in range(1,813):
        path=folder/f'page-{n:04d}.png';marker=folder/f'page-{n:04d}.display-fixed'
        xref=doc[n-1].get_images(full=True)[0][0]
        valid=False
        if path.exists() and marker.exists():
            try:
                with Image.open(path) as existing:
                    existing.verify()
                valid=True
            except Exception:pass
        if not valid:
            assert '/ImageMask true' in doc.xref_object(xref)
            data=doc.extract_image(xref)
            pending=path.with_suffix('.pending')
            with Image.open(io.BytesIO(data['image'])) as im:
                ImageOps.invert(im.convert('L')).convert('1').save(pending,format='PNG')
            pending.replace(path)
            marker.write_text('PDF ImageMask true; native sample grid; black ink on white paper',encoding='utf-8')
        with Image.open(path) as im:w,h=im.size;mode=im.mode
        records.append({'pdf_page':n,'path':path.name,'width':w,'height':h,'mode':mode,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'original_scan_pixels':True,'pdf_stencil_semantics_applied':True,'xref':xref})
        if n%64==0:print('STENCIL DISPLAY FIX',n,flush=True)
    (folder/'manifest.json').write_text(json.dumps({'source_sha256':source['sha256'],'pages':records},ensure_ascii=False,indent=2),encoding='utf-8')
    print('COMPLETE stencil display semantics',flush=True)

if __name__=='__main__':main()
