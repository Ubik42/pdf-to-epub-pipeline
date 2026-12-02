"""Resumable local OCR with page evidence, original assets and readable per-page text."""
import json, hashlib, time, re
from pathlib import Path
from mineru import MinerUParser, ParseResult
from mineru.parser.writer import FileBasedDataWriter

WORK=Path('D:/text/_tools/ebook-workbench/work/sunbird-yuxiu-1776446074040')
PDF=Path('D:/text/KoodoLib/book/1776446074040.pdf')
EXPECTED='55e544a8254c021beeb5b5cab7171ee65678a0f29c5759c3c16848b16bd0ea16'
def process_range(parser, first, completed):
    last=min(first+31,442)
    dest=WORK/f'extraction/paged/pages-{first:04d}-{last:04d}'
    marker=dest/'complete.json'
    if marker.exists():
        info=json.loads(marker.read_text(encoding='utf-8'))
        assert info['sha256']==EXPECTED and info['pages']==[first,last]
        print('SKIP',first,last,flush=True)
    else:
        print('START',first,last,flush=True)
        started=time.time()
        result=parser.parse(PDF,page_range=f'{first}-{last}')
        result.save(FileBasedDataWriter(str(dest)))
        assert [p.page_idx for p in result.pages]==list(range(first-1,last))
        for page in result.pages:
            middle=result.middle_json.model_copy(deep=True)
            middle.pages=[page]
            text=ParseResult(middle_json=middle).markdown()
            text=re.sub(r'!\[[^\]]*\]\([^)]*\)','',text)
            (WORK/f'reading/source-page-{page.page_idx+1:04d}.md').write_text(text,encoding='utf-8')
        marker.write_text(json.dumps({'sha256':EXPECTED,'pages':[first,last],'seconds':round(time.time()-started,1)},indent=2),encoding='utf-8')
        print('DONE',first,last,flush=True)
    completed.append([first,last])
    progress=json.loads((WORK/'progress.json').read_text(encoding='utf-8'))
    progress.update(stage='paged_ocr_running',ocr_completed_ranges=completed,next_action='核对逐页正文与目录，构建EPUB并完整读写总结')
    (WORK/'progress.json').write_text(json.dumps(progress,ensure_ascii=False,indent=2),encoding='utf-8')

def main():
    assert hashlib.file_digest(PDF.open('rb'),'sha256').hexdigest()==EXPECTED
    parser=MinerUParser(tier='standard',parse_mode='ocr')
    completed=[]
    for first in range(1,443,32):
        process_range(parser, first, completed)
    print('COMPLETE all 442 pages',flush=True)

if __name__ == '__main__':
    main()
