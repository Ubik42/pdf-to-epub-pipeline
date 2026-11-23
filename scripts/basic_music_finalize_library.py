from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1];W=ROOT/'work/basic-music-theory-yan-tong'
publication=json.loads((W/'review/published-file.json').read_text('utf-8'));target=Path(publication['target']);old=Path(publication['old_file']);backup=Path(publication['old_backup'])
link=Path('D:/text/Selfmade/基本乐理教程（第二版修订本）.epub')
assert target.is_file() and target.parent==Path('D:/text/BookInbox')
if link.is_symlink() and link.resolve()==old.resolve():link.unlink()
elif link.exists():assert link.is_symlink() and link.resolve()==target
from sync_selfmade import ensure_link
result=ensure_link(target,name=link.name,apply=True)
if old.exists():
 assert old.read_bytes()==backup.read_bytes()
 old.unlink()
assert link.is_symlink() and link.resolve()==target and not old.exists()
(W/'review/selfmade.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf-8')
print(json.dumps(result,ensure_ascii=False))
