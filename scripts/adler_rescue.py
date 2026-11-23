"""Find omitted scan text without replacing the immutable MinerU evidence.

Unreviewed additions remain original-pixel crops in the EPUB. RapidOCR is a
locator, not authority for names, notes, or music notation.
"""
from pathlib import Path
import json,time,re
import numpy as np
from PIL import Image,ImageDraw
from rapidocr_onnxruntime import RapidOCR

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'work/adler-orchestration-zh'

def main():
    dest=WORK/'review/residual-text-v2';dest.mkdir(parents=True,exist_ok=True)
    engine=RapidOCR(intra_op_num_threads=2,inter_op_num_threads=2)
    completed=set()
    supplement=WORK/'extraction/supplement-596-597'
    expected=814 if (supplement/'source.json').exists() else 812
    while len(completed)<expected:
        ready={}
        for folder in sorted((WORK/'extraction/structured').glob('pages-*')):
            if not (folder/'complete.json').is_file():continue
            for page in json.loads((folder/'structured_content.json').read_text(encoding='utf-8'))['pages']:
                ready[page['page_idx']+1]=page
        if expected==814:
            for i,page in enumerate(json.loads((supplement/'structured_content.json').read_text(encoding='utf-8'))['pages']):ready[813+i]=page
        advanced=0
        for n,page in ready.items():
            if n in completed:continue
            path=dest/f'page-{n:04d}.json'
            if path.exists():
                try:
                    previous=json.loads(path.read_text(encoding='utf-8'))
                    if previous['pdf_page']!=n or 'blocks' not in previous:raise ValueError('Invalid page record')
                except (ValueError,KeyError):
                    path.rename(path.with_suffix('.interrupted-'+str(time.time_ns())+'.json'))
                else:completed.add(n);continue
            scan=WORK/f'source-scans/page-{n:04d}.png'
            if not scan.exists() or not scan.with_suffix('.display-fixed').exists():continue
            with Image.open(scan) as original:
                im=original.convert('RGB');im.thumbnail((1800,2600))
                masked=im.copy();draw=ImageDraw.Draw(masked);w,h=im.size
                all_blocks=[child for block in page['blocks'] for child in [block]+block.get('captions',[])+block.get('footnotes',[])]
                for block in all_blocks:
                    a,b,c,d=block['bbox']
                    draw.rectangle((int(a*w)-3,int(b*h)-3,int(c*w)+3,int(d*h)+3),fill='white')
                # Source companions preserve all margin matter. Main text is inside this band.
                draw.rectangle((0,0,w,h*.103),fill='white')
                draw.rectangle((0,h*.93,w,h),fill='white')
                result,_=engine(np.asarray(masked))
                lines=[]
                for box,text,confidence in result or []:
                    if confidence<.8 or len(text.strip())<2:continue
                    if not re.search(r'[\u3400-\u9fffA-Za-z]',text):continue
                    xs=[p[0]/w for p in box];ys=[p[1]/h for p in box]
                    bbox=[max(0,min(xs)-.006),max(0,min(ys)-.004),min(1,max(xs)+.006),min(1,max(ys)+.004)]
                    lines.append({'content':text,'confidence':round(float(confidence),4),'bbox':bbox,'status':'source_crop_unreviewed'})
                # Preserve left-to-right fragments of each missed printed line together.
                lines.sort(key=lambda r:(r['bbox'][1],r['bbox'][0]));groups=[]
                for line in lines:
                    if groups and abs(line['bbox'][1]-groups[-1]['bbox'][1])<.008:
                        g=groups[-1];g['content']+=' '+line['content'];g['bbox']=[min(g['bbox'][0],line['bbox'][0]),min(g['bbox'][1],line['bbox'][1]),max(g['bbox'][2],line['bbox'][2]),max(g['bbox'][3],line['bbox'][3])]
                    else:groups.append(dict(line))
                for i,line in enumerate(groups):
                    a,b,c,d=line['bbox'];ow,oh=original.size
                    crop=dest/f'p{n:04d}-gap-{i:02d}.png'
                    original.crop((int(a*ow),int(b*oh),int(c*ow),int(d*oh))).save(crop)
                    line['image_source']=str(crop.relative_to(WORK)).replace('\\','/')
                pending=path.with_suffix('.pending')
                pending.write_text(json.dumps({'pdf_page':n,'blocks':groups,'backend':'local_RapidOCR_locator','original_source_pixels':True},ensure_ascii=False,indent=2),encoding='utf-8')
                pending.replace(path)
            completed.add(n);advanced+=1
            if n%16==0:print('RESIDUAL REVIEW',n,'omitted lines',len(groups),flush=True)
        if not advanced:time.sleep(5)
    print('COMPLETE residual text coverage',len(completed),flush=True)

if __name__=='__main__':main()
