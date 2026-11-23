"""Overview for AI visual triage plus source scans for detailed comparison."""
import argparse
import json
from pathlib import Path
from PIL import Image, ImageDraw
import pymupdf

parser=argparse.ArgumentParser();parser.add_argument('work',type=Path);args=parser.parse_args();work=args.work
metrics=json.loads((work/'visual-metrics.json').read_text(encoding='utf-8'))
dest=work/'visual-overviews';dest.mkdir(exist_ok=True)
for first in range(0,len(metrics),24):
    batch=metrics[first:first+24]
    sheet=Image.new('RGB',(1200,1600),'#dedede');draw=ImageDraw.Draw(sheet)
    for index,entry in enumerate(batch):
        source=Image.open(work/'visual-shots'/f'page-{entry["pdf_page"]:04d}.png').convert('RGB')
        source.thumbnail((190,360))
        x=(index%6)*200;y=(index//6)*400
        draw.text((x+5,y+3),f'PDF {entry["pdf_page"]} | {entry["height"]} px',fill='black')
        sheet.paste(source,(x+5,y+25))
    sheet.save(dest/f'overview-{first//24+1:02d}.jpg',quality=90)
pdf=pymupdf.open('D:/Text/_tools/ebook-workbench/work/mixing-audio-4-zh/sources/混音指南（第4版）.pdf')
selected=sorted(set([3,5,14,17,33,70,83,212,256,300,411,540,554]+[m['pdf_page'] for m in metrics if m['overflow']]))
for number in selected:
    pix=pdf[number-1].get_pixmap(matrix=pymupdf.Matrix(1.4,1.4))
    pix.save(dest/f'source-{number:04d}.png')
print({'overviews':(len(metrics)+23)//24,'source_scans':selected})
