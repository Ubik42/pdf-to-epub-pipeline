"""Restartable local OCR of Mankiw microeconomics, 64-page atomic batches."""
from pathlib import Path
import hashlib,json,subprocess,sys,time,zipfile
ROOT=Path(__file__).resolve().parents[2]
WORK=ROOT/'work/mankiw-micro-10-zh'
PDF=next(Path('D:/Downloads').glob('*74dc0100*.pdf'))
WORK.mkdir(parents=True,exist_ok=True)
sha=hashlib.sha256(PDF.read_bytes()).hexdigest()
state={'source':str(PDF),'sha256':sha,'pages':566,'backend':'local MinerU 4.0.7 standard OCR','remote_upload':False,'batch_pages':64,'completed':[],'stage':'extracting'}
status=WORK/'parse-state.json'
for first in range(1,567,64):
 last=min(first+63,566);name=f'pages-{first:04d}-{last:04d}';folder=WORK/'segments'/name
 archive=WORK/'segments'/f'{name}.zip';meta=folder/'complete.json'
 archive.parent.mkdir(parents=True,exist_ok=True)
 if meta.exists() and json.loads(meta.read_text())['sha256']==sha:
  print('SKIP',name,flush=True)
 else:
  log=WORK/'segments'/f'{name}.log'
  cmd=[str(ROOT/'.venv/Scripts/mineru-kit.exe'),'parse',str(PDF),'--pages',f'{first}-{last}','--tier','standard','--ocr-mode','ocr','--format','zip','--output',str(archive),'--verbose']
  for attempt in range(2):
   start=time.time();print('START',name,flush=True)
   with log.open('a',encoding='utf-8') as out:
    rc=subprocess.run(cmd,stdout=out,stderr=subprocess.STDOUT).returncode
   if rc==0 and zipfile.is_zipfile(archive):
    with zipfile.ZipFile(archive) as z:
     if 'structured_content.json' not in z.namelist():raise RuntimeError('Missing structured result')
     z.extractall(folder)
    pages=json.loads((folder/'structured_content.json').read_text(encoding='utf-8'))['pages']
    indices=[p['page_idx'] for p in pages]
    if indices!=list(range(first-1,last)):raise RuntimeError(f'Unexpected page coverage {name}: {indices}')
    meta.write_text(json.dumps({'sha256':sha,'pages':[first,last],'seconds':round(time.time()-start,1)},indent=2))
    print('DONE',name,'seconds',round(time.time()-start,1),flush=True);break
  else:
   state['stage']='needs_retry';state['failed_batch']=name
   status.write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8');sys.exit(1)
 state['completed'].append([first,last]);state['completed_pages']=last
 status.write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
state['stage']='extracted'
status.write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
print('FULL EXTRACTION COMPLETE',flush=True)
