from pathlib import Path
import json,hashlib,shutil
R=Path(__file__).resolve().parents[2];W=R/'work/basic-music-theory-yan-tong'
d=json.loads((W/'review/visual-review.json').read_text('utf-8'));b=json.loads((W/'review/build.json').read_text('utf-8'))
assert d['passed'] and d['reader_verified'] and d['all_rendered_content_viewed']
candidate=Path(b['candidate']);sha=hashlib.file_digest(candidate.open('rb'),'sha256').hexdigest();assert sha==d['candidate_sha256']
target=Path('D:/text/BookInbox/基本乐理教程（第二版修订本）--晏成佺、童忠良.epub')
old=Path('D:/text/BookInbox/基本乐理教程（第二版修订本）--晏成佺、童忠良--自制校对稿.epub')
backup=W/'archive/bookinbox-before-final-delivery';backup.mkdir(parents=True,exist_ok=True)
if old.exists():
 archived=backup/old.name
 if not archived.exists():shutil.copy2(old,archived)
 assert old.read_bytes()==archived.read_bytes()
if target.exists():assert target.read_bytes()==candidate.read_bytes(),'Unexpected existing destination'
else:shutil.copy2(candidate,target)
assert hashlib.file_digest(target.open('rb'),'sha256').hexdigest()==sha
(W/'review/published-file.json').write_text(json.dumps(dict(target=str(target),sha256=sha,bytes=target.stat().st_size,old_file=str(old),old_backup=str(backup/old.name)),ensure_ascii=False,indent=2),'utf-8')
print(json.dumps(dict(published=str(target),sha256=sha),ensure_ascii=False))
