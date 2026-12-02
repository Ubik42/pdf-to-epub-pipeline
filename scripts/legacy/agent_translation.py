"""Source-bound batches for translation authored by the current assistant.

No model/API calls. Records are self-attested authorship, not proof of reading.
"""
import argparse
import hashlib
import json
from pathlib import Path

EXCLUDED={'image','code','chapter-number','contents'}


def source_hash(text):return hashlib.sha256(text.encode('utf-8')).hexdigest()


def expected(work):
    data=json.loads((work/'structured.json').read_text(encoding='utf-8'))
    return data,[u for u in data['units'] if u['kind'] not in EXCLUDED]


def load_direct(work):
    data,units=expected(work);by_id={u['id']:u for u in units};records={}
    path=work/'agent-translations.jsonl'
    if not path.exists():return records
    for line in path.read_text(encoding='utf-8').splitlines():
        record=json.loads(line);unit=by_id.get(record['id'])
        validate_record(record,unit)
        records[record['id']]=record
    return records


def validate_record(record,unit):
    if unit is None:raise ValueError('Unknown source ID: '+record['id'])
    if record.get('source')!=unit['source'] or record.get('source_sha256')!=source_hash(unit['source']):
        raise ValueError('Source mismatch: '+record['id'])
    if record.get('producer')!='codex_current_assistant' or record.get('reviewed') is not True:
        raise ValueError('Direct authored/reviewed record required: '+record['id'])
    if record.get('action') not in ('translate','preserve_original') or not record.get('translation','').strip():
        raise ValueError('Invalid action/text: '+record['id'])
    if record['action']=='preserve_original' and record['translation']!=unit['source']:
        raise ValueError('Original was changed: '+record['id'])


def prepare(work):
    data,units=expected(work);directory=work/'agent_batches';directory.mkdir(exist_ok=True)
    batches=[];batch=[];size=0
    for u in units:
        if batch and ('chapter_number' in u or size+len(u['source'])>12000):
            batches.append(batch);batch=[];size=0
        batch.append({'id':u['id'],'kind':u['kind'],'pages':u['pages'],'source':u['source'],
                      'source_sha256':source_hash(u['source']),
                      'suggested_action':'preserve_original' if u['pages'][0]<=7 else 'translate'})
        size+=len(u['source'])
    if batch:batches.append(batch)
    for index,batch in enumerate(batches,1):
        path=directory/f'source-{index:03d}.json'
        payload={'book_source_sha256':data['source_sha256'],'batch':index,'units':batch}
        if path.exists() and json.loads(path.read_text(encoding='utf-8'))!=payload:
            raise FileExistsError('Source batch changed; archive old batches first: '+str(path))
        if not path.exists():path.write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'batches':len(batches),'source_units':len(units),'directory':str(directory)}))


def import_records(work,path):
    data,units=expected(work);by_id={u['id']:u for u in units}
    payload=json.loads(path.read_text(encoding='utf-8'))
    if payload.get('book_source_sha256')!=data['source_sha256']:raise ValueError('Wrong source book')
    records=payload['records'];ids=[r['id'] for r in records]
    if len(set(ids))!=len(ids):raise ValueError('Duplicate ID in submission')
    for record in records:validate_record(record,by_id.get(record['id']))
    existing=load_direct(work);changed=[r for r in records if existing.get(r['id'])!=r]
    with (work/'agent-translations.jsonl').open('a',encoding='utf-8') as output:
        for record in changed:output.write(json.dumps(record,ensure_ascii=False)+'\n')
    print(json.dumps({'imported':len(changed),'unchanged':len(records)-len(changed)}))


def check(work,require_complete=False):
    _,units=expected(work);records=load_direct(work)
    missing=[u['id'] for u in units if u['id'] not in records]
    print(json.dumps({'expected':len(units),'direct_reviewed':len(records),'remaining':len(missing),
                      'direct_translation_complete':not missing,'missing_first_10':missing[:10]},ensure_ascii=False))
    if require_complete and missing:raise SystemExit('Incomplete direct translation; release as direct-translated is blocked.')


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['prepare','import','check']);parser.add_argument('work',type=Path)
    parser.add_argument('submission',nargs='?',type=Path);parser.add_argument('--require-complete',action='store_true');args=parser.parse_args()
    if args.command=='prepare':prepare(args.work)
    elif args.command=='check':check(args.work,args.require_complete)
    elif args.submission:import_records(args.work,args.submission)
    else:parser.error('import requires submission JSON')
