"""Retain strong unclaimed ink bands, including OCR-invisible staff lines."""
import json
from pathlib import Path
import numpy as np
from PIL import Image
from basic_music_build import WORK,load_pages,read
def main():
    records=[]
    for n,p in load_pages().items():
        path=WORK/f'review/residual-text-v2/page-{n:04d}.json'
        if not path.exists():continue
        residual=read(path)
        if residual.get('ink_audited'):continue
        with Image.open(WORK/f'source-scans/page-{n:04d}.png') as original:
            im=original.convert('L');im.thumbnail((1000,1500));a=np.array(im);h,w=a.shape;ink=a<150
            boxes=[child['bbox'] for b in p['blocks'] for child in [b]+b.get('captions',[])+b.get('footnotes',[])]+[b['bbox'] for b in residual['blocks']]
            for x,y,z,t in boxes:ink[max(0,int(y*h)-4):min(h,int(t*h)+4),max(0,int(x*w)-4):min(w,int(z*w)+4)]=False
            ink[:int(h*.085)]=False;ink[int(h*.935):]=False;ink[:,:int(w*.06)]=False;ink[:,int(w*.94):]=False
            active=np.flatnonzero(ink.sum(axis=1)>=max(10,w*.012));runs=[]
            for y in active:
                if runs and y-runs[-1][-1]<=10:runs[-1].append(y)
                else:runs.append([y])
            added=[]
            for run in runs:
                top,bottom=max(0,run[0]-4),min(h,run[-1]+5);ys,xs=np.where(ink[top:bottom])
                if len(xs)<100 or bottom-top<5 or xs.max()-xs.min()<w*.04:continue
                box=[max(0,(xs.min()-5)/w),top/h,min(1,(xs.max()+6)/w),bottom/h]
                i=len(residual['blocks']);crop=path.parent/f'p{n:04d}-ink-{i:02}.png';ow,oh=original.size;x,y,z,t=box
                original.crop((int(x*ow),int(y*oh),int(z*ow),int(t*oh))).save(crop)
                b=dict(content='',bbox=box,status='unclaimed_ink_source_crop',image_source=str(crop.relative_to(WORK)).replace('\\','/'));residual['blocks'].append(b);added.append(box)
        residual['ink_audited']=True;path.write_text(json.dumps(residual,ensure_ascii=False,indent=2),encoding='utf-8');records.append(dict(page=n,added_regions=added))
    out=WORK/'review/ink-audit.json';previous=read(out) if out.exists() else []
    previous.extend(records);out.write_text(json.dumps(previous,indent=2),encoding='utf-8');print('Ink coverage',len(previous),'pages; added',sum(len(x['added_regions']) for x in previous),'regions')
if __name__=='__main__':main()
