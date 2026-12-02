"""Local page-addressable OCR, retaining model/geometry/assets and atomic checkpoints."""
from pathlib import Path
import contextlib
import hashlib
import json
import time
import traceback

from mineru.parser import MinerUParser
from mineru.parser.writer import FileBasedDataWriter

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / 'work/mankiw-macro-10-zh'


def main():
    source = json.loads((WORK/'source-inventory.json').read_text(encoding='utf-8'))
    pdf = Path(source['pdf'])
    with pdf.open('rb') as handle:
        if hashlib.file_digest(handle,'sha256').hexdigest() != source['sha256']:
            raise ValueError('PDF fingerprint changed')
    segments = WORK/'extraction/structured'
    segments.mkdir(parents=True,exist_ok=True)
    parser = MinerUParser(tier='standard',parse_mode='ocr',image_analysis=True)
    completed = []
    for first in range(1,source['pages']+1,32):
        last = min(first+31,source['pages'])
        name = f'pages-{first:04d}-{last:04d}'
        folder = segments/name
        metadata = folder/'complete.json'
        if metadata.exists():
            previous=json.loads(metadata.read_text(encoding='utf-8'))
            actual=json.loads((folder/'structured_content.json').read_text(encoding='utf-8'))
            if previous['source_sha256']!=source['sha256'] or [p['page_idx'] for p in actual['pages']]!=list(range(first-1,last)):
                raise ValueError(f'Invalid checkpoint {name}')
            print('SKIP',name,flush=True)
        else:
            for attempt in range(1,3):
                print('START',name,'attempt',attempt,flush=True)
                started=time.time()
                pending=segments/f'{name}.pending-{time.time_ns()}'
                try:
                    with (segments/f'{name}.log').open('a',encoding='utf-8') as log, contextlib.redirect_stdout(log),contextlib.redirect_stderr(log):
                        result=parser.parse(pdf,page_range=f'{first}-{last}')
                        actual=result.structured_content()
                        if [p['page_idx'] for p in actual['pages']]!=list(range(first-1,last)):
                            raise ValueError('OCR page coverage mismatch')
                        result.save(FileBasedDataWriter(str(pending)))
                    (pending/'complete.json').write_text(json.dumps({'pages':[first,last],'source_sha256':source['sha256'],'seconds':round(time.time()-started,1),'backend':'local_mineru_standard','remote_upload':False},indent=2),encoding='utf-8')
                    pending.rename(folder)
                    print('DONE',name,'seconds',round(time.time()-started,1),flush=True)
                    break
                except Exception:
                    with (segments/f'{name}.log').open('a',encoding='utf-8') as log:
                        traceback.print_exc(file=log)
                    print('FAILED',name,'attempt',attempt,flush=True)
                    if attempt==2:
                        raise
        completed.append([first,last])
        progress=json.loads((WORK/'progress.json').read_text(encoding='utf-8'))
        progress.update({'stage':'structured_extraction_in_progress','structured_completed_ranges':completed,
                        'structured_completed_pages':last,'ocr_backend':'local MinerU standard with page geometry',
                        'running_process':{'command':'scripts/mankiw_macro_extract.py','logs':'extraction/structured/pages-*.log','duplicate_start_forbidden':True},
                        'next_action':'按逐页结构整理章节24至38；已有平面Markdown保留作为对照，不作精确页映射依据'})
        (WORK/'progress.json').write_text(json.dumps(progress,ensure_ascii=False,indent=2),encoding='utf-8')
    progress['stage']='extracted_needs_review'
    (WORK/'progress.json').write_text(json.dumps(progress,ensure_ascii=False,indent=2),encoding='utf-8')
    print('COMPLETE',source['pages'],'pages',flush=True)


if __name__=='__main__':
    main()
