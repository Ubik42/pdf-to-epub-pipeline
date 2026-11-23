"""Publish the validated local candidate and register the real Selfmade symlink."""
import json,shutil,hashlib
from pathlib import Path
from datetime import datetime
from sunbird_build import WORK
from sync_selfmade import ensure_link

def main():
    audit=json.loads((WORK/'review/structural-audit.json').read_text(encoding='utf-8'))
    check=json.loads((WORK/'review/epubcheck.json').read_text(encoding='utf-8'))
    assert audit['structural_pass']
    assert not any(m['severity'] in ('ERROR','FATAL','WARNING') for m in check.get('messages',[]))
    candidate=WORK/'exports/太阳鸟--郁秀--2000年版-校对候选.epub'
    target=Path('D:/text/BookInbox/太阳鸟--郁秀--2000年版.epub')
    assert candidate.is_file()
    if target.exists():
        shutil.copy2(target,WORK/f'exports/previous-{datetime.now():%Y%m%d-%H%M%S}.epub')
    target.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(candidate,target)
    assert hashlib.file_digest(candidate.open('rb'),'sha256').hexdigest()==hashlib.file_digest(target.open('rb'),'sha256').hexdigest()
    link=ensure_link(target,name='太阳鸟--郁秀.epub',apply=True)
    record={'epub':str(target),'selfmade':link,'edition':'2000年9月第1版','epubcheck_pass':True,'full_word_by_word_proofread':False,'reader_check':'actual XHTML at 390px/900px and simulated two columns, native Koodo pending','cloud_synced':False}
    (WORK/'review/delivery.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(record,ensure_ascii=False,indent=2))

if __name__=='__main__':
    main()
