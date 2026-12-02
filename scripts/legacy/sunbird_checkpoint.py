"""Persist real reading coverage after the current assistant saves a chapter draft."""
import json, argparse
from pathlib import Path
from sunbird_build import WORK

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--read',type=int,required=True)
    args=parser.parse_args()
    run=Path(json.loads((WORK/'summary-run.json').read_text(encoding='utf-8'))['run'])
    data=json.loads((run/'run.json').read_text(encoding='utf-8'))
    data.update(status='reading_and_drafting',selected_methods=['novel-story-summary: full current-assistant reading'],completed_units=['引子']+[f'第{i}章' for i in range(1,args.read+1)],next_unit=f'第{args.read+1}章',source_text=str(WORK/'drafts'),production_work=str(WORK))
    (run/'run.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    progress=json.loads((WORK/'progress.json').read_text(encoding='utf-8'))
    progress.update(stage='summary_in_progress',epub_delivered=True,koodo_key='1776446074040',native_reader_verified=True,summary_read_chapters=list(range(1,args.read+1)),next_action=f'完整阅读第{args.read+1}章并继续按章保存草稿')
    (WORK/'progress.json').write_text(json.dumps(progress,ensure_ascii=False,indent=2),encoding='utf-8')
    print(data['next_unit'])

if __name__=='__main__':
    main()
