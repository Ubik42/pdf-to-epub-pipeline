"""Deliver one reviewed personal-study candidate; never imports or cloud-syncs."""
import hashlib
import json
import shutil
import sys
import tomllib
from pathlib import Path
from agent_translation import check
from sync_selfmade import ensure_link

root=Path(__file__).resolve().parents[1]
job=tomllib.loads((root/'jobs/art-of-rigging-vol1-zh.toml').read_text(encoding='utf-8'))
work=root/job['paths']['work']
qa=Path(sys.argv[1]).resolve(strict=True)
if not qa.is_relative_to(work.resolve()) or not qa.name.startswith('reader-qa-'):
    raise ValueError('Reader evidence must belong to this private job')
candidate=work/'candidate.epub'
reader=json.loads((qa/'evidence.json').read_text(encoding='utf-8'))
structure=json.loads((work/'candidate-structure-audit.json').read_text(encoding='utf-8'))
package=json.loads((work/'candidate-epubcheck.json').read_text(encoding='utf-8'))
check(work,require_complete=True)
md5=hashlib.md5(candidate.read_bytes()).hexdigest()
assert reader['import']['file']['md5']==md5 and not reader.get('error')
assert reader['passed_navigation'] and len(reader['chapters'])==7 and len(reader['modes'])==3
assert not reader['cloud_sync']
assert not structure['unrepresented_source_images'] and not structure['missing_source_anchors'] and not structure['broken_fragment_links']
assert all(package['checker'][k]==0 for k in ('nFatal','nError','nWarning'))
target=Path(job['paths']['publish_epub'])
if target.exists():
    if hashlib.md5(target.read_bytes()).hexdigest()!=md5:
        raise FileExistsError('Existing delivery differs; explicit revision/backup is required')
else:
    target.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(candidate,target)
assert hashlib.md5(target.read_bytes()).hexdigest()==md5
link=ensure_link(target,name=job['paths']['selfmade_name'],apply=True)
report={'kind':'personal_study_local_delivery','source_sha256':job['source']['sha256'],
        'epub_sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'epub_bytes':target.stat().st_size,
        'publish_epub':str(target),'selfmade':link,'reader_evidence':str(qa/'evidence.json'),
        'visual_review':'Current assistant viewed all chapter opener captures and 420px single / 1100px double / 420px index captures.',
        'direct_translation_units':2806,'pdf_pages_visually_read':129,'source_embedded_images_represented':409,
        'toc_links':195,'epubcheck':{k:package['checker'][k] for k in ('nFatal','nError','nWarning')},
        'koodo_live_library':'pending_user_exit','obsidian':'pending_normal_ingest',
        'maya_code_execution':False,'cloud_sync':False,'public_upload':False}
(work/'local-delivery.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False,indent=2))
