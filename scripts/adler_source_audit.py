"""Verify the immutable PDF, all native scan grids, and rendered mask semantics."""
from pathlib import Path
import hashlib,json
import pymupdf,numpy as np
from PIL import Image
from adler_build import WORK,read

def main():
    source=read(WORK/'source-inventory.json');pdf=Path(source['pdf'])
    assert hashlib.file_digest(pdf.open('rb'),'sha256').hexdigest()==source['sha256']
    doc=pymupdf.open(pdf);manifest=read(WORK/'source-scans/manifest.json');errors=[];records=[];samples=[]
    for record in manifest['pages']:
        n=record['pdf_page'];page=doc[n-1];path=WORK/'source-scans'/record['path'];images=page.get_images(full=True)
        placements=page.get_image_info(hashes=False)
        rect=placements[0]['bbox'] if placements else None
        # The source content stream places each scan at y=0.4838 points with
        # equal blank paper margins. Preserve the actual native image grid.
        geometry_ok=bool(len(images)==1 and len(placements)==1 and rect and abs(rect[0])<.05 and abs(rect[2]-page.rect.width)<.05 and 0<=rect[1]<1 and 0<=page.rect.height-rect[3]<1 and abs(rect[1]-(page.rect.height-rect[3]))<.1)
        if not geometry_ok:errors.append({'page':n,'image_geometry':rect})
        with Image.open(path) as im:
            if im.size!=(images[0][2],images[0][3]):errors.append({'page':n,'native_dimensions':im.size})
            im.verify()
        actual=hashlib.file_digest(path.open('rb'),'sha256').hexdigest()
        if actual!=record['sha256']:errors.append({'page':n,'manifest_hash_mismatch':True})
        records.append({'pdf_page':n,'native_scan_grid':True,'verified_sha256':actual,'pdf_placement':rect,'blank_outer_margins_only':geometry_ok})
        if n in [1,2,23,28,101,396,400,557,563,700,811,812]:
            pix=page.get_pixmap(matrix=pymupdf.Matrix(.75,.75),colorspace=pymupdf.csGRAY)
            reference=Image.frombytes('L',(pix.width,pix.height),pix.samples)
            with Image.open(path) as original:
                scan=original.convert('L').resize(reference.size,Image.Resampling.LANCZOS)
            a=np.array(reference,dtype='float32');b=np.array(scan,dtype='float32')
            difference=float(np.mean(np.abs(a-b)));inverted=float(np.mean(np.abs(a-(255-b))))
            samples.append({'pdf_page':n,'mean_pixel_difference':round(difference,3),'inverted_difference':round(inverted,3),'source_matches_display_semantics':difference<inverted and difference<15})
            if not samples[-1]['source_matches_display_semantics']:errors.append({'page':n,'display_semantics_failed':True})
    if len(records)!=812:errors.append({'source_scans':len(records)})
    result={'passed':not errors,'errors':errors,'source_pdf_unchanged':True,'source_sha256':source['sha256'],'native_scan_pages':len(records),'page_geometry_verified':all(r['blank_outer_margins_only'] for r in records),'samples':samples,'pages':records}
    (WORK/'review/source-fidelity.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({**{k:v for k,v in result.items() if k not in ['pages','errors']},'error_count':len(errors),'first_errors':errors[:5]},ensure_ascii=False,indent=2))
    if errors:raise SystemExit(1)

if __name__=='__main__':main()
