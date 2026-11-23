"""One-time recoverable correction for inline-Courier prose classification."""
import json
from pathlib import Path
import pymupdf
from native_book import join_lines

work = Path('work/art-of-rigging-vol1-zh')
path = work / 'structured.json'
backup = work / 'structured.before-inline-code-fix.json'
if backup.exists():
    raise SystemExit('Already run; do not overwrite backup.')
backup.write_bytes(path.read_bytes())
data = json.loads(path.read_text(encoding='utf-8'))
source = json.loads((work / 'source.json').read_text(encoding='utf-8'))
doc = pymupdf.open(source['source_pdf'])
changed = []
for unit in data['units']:
    if unit['kind'] != 'code':
        continue
    index = int(unit['id'].split('-b')[1])
    block = doc[unit['pages'][0]-1].get_text('dict', sort=True)['blocks'][index]
    spans = [s for line in block['lines'] for s in line['spans']]
    ratio = sum(len(s['text']) for s in spans if any(x in s['font'].lower() for x in ['courier','mono'])) / max(1,sum(len(s['text']) for s in spans))
    if ratio < .65:
        unit['kind'] = 'text'
        unit['source'] = join_lines(unit['original_lines'])
        changed.append(unit['id'])
data['inline_code_prose_repairs'] = changed
path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({'prose_recovered':len(changed)}))
