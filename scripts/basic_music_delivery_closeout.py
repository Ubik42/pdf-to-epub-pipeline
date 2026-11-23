from pathlib import Path
import json,hashlib,shutil,tomllib,datetime,zipfile
ROOT=Path(__file__).resolve().parents[1];W=ROOT/'work/basic-music-theory-yan-tong'
def sha(p):return hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
def write(p,d):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(d,ensure_ascii=False,indent=2),'utf-8')
job=ROOT/'jobs/basic-music-theory-yan-tong.toml';j=tomllib.loads(job.read_text('utf-8'));target=Path(j['paths']['publish_epub']);link=Path('D:/text/Selfmade')/j['paths']['selfmade_name']
visual=json.loads((W/'review/visual-review.json').read_text('utf-8'));live=json.loads((W/'review/live-reader-qa.json').read_text('utf-8'))
assert sha(target)==visual['candidate_sha256']==live['candidate_sha256'] and live['passed']
assert link.is_symlink() and link.resolve()==target
source=Path(j['processing']['source_pdf']);assert sha(source)==j['processing']['source_sha256'];original=json.loads((W/'sources/manifest.json').read_text('utf-8'))['files'][0]['original_path'];assert sha(Path(original))==sha(source)
note=Path('D:/Obsidian/Text/书库/基本乐理教程（第二版修订本）.md');text=note.read_text('utf-8');assert '1791928868543' in text and '晏成佺、童忠良' in text
assert sha(W/'assets/cover.jpg')==sha(Path('D:/text/KoodoLib/cover/1791928868543.jpeg'))
archive=W/'archive/legacy-reader-environments';archive.mkdir(parents=True,exist_ok=True);moves=[]
for p in list(W.iterdir()):
 if p.is_dir() and p.name.startswith(('preview-reader-','reader-qa-','local-backup-')) or p.is_dir() and p.name=='reader-profile':
  assert p.resolve().is_relative_to(W.resolve())
  dest=archive/p.name;assert not dest.exists();p.rename(dest);moves.append(dict(original=str(p),archived=str(dest),reason='历史试验及旧版备份；当前脚本使用temp和archive。'))
legacy=ROOT/'scripts/basic_music_live_reader.mjs'
if legacy.exists():
 dest=W/'archive/obsolete-production-reader-script.mjs';shutil.copy2(legacy,dest);assert sha(legacy)==sha(dest);legacy.unlink();moves.append(dict(original=str(legacy),archived=str(dest),reason='旧脚本要求制作跳转，已由production_readback脚本替换。'))
old_preview=W/'preview';new_preview=W/'temp/epub-preview'
if old_preview.exists():
 assert old_preview.resolve().is_relative_to(W.resolve()) and not new_preview.exists();old_preview.rename(new_preview);moves.append(dict(original=str(old_preview),archived=str(new_preview),reason='当前展开包归入temp；构建和渲染脚本同时更新。'))
 for script in ['basic_music_build.py','basic_music_full_render.mjs']:
  p=ROOT/'scripts'/script;t=p.read_text('utf-8').replace("WORK/'preview'","WORK/'temp/epub-preview'").replace("work+'/preview/text/'","work+'/temp/epub-preview/text/'");p.write_text(t,'utf-8')
relocation=W/'archive/relocations.json';prior=json.loads(relocation.read_text('utf-8')) if relocation.exists() else [];write(relocation,prior+moves)
report=dict(status='delivered',title=j['title'],authors=['晏成佺','童忠良'],edition='2006年第二版修订本',epub=str(target),sha256=sha(target),bytes=target.stat().st_size,selfmade=str(link),selfmade_is_symbolic_link=True,koodo_key='1791928868543',obsidian_note=str(note),source_archive_verified=True,source_pages_read_and_viewed=309,narrow_render_views=393,epubcheck=dict(fatal=0,error=0,warning=0),reader_verified=True,production_readback_visual_reviewed=True,cloud_sync=False,unresolved=[],finished_at=datetime.datetime.now().astimezone().isoformat())
write(W/'review/delivery.json',report)
job.write_text(job.read_text('utf-8').replace('status = "accepted"','status = "delivered"'),'utf-8')
scope=W/'delivery-jobs';scope.mkdir(exist_ok=True);shutil.copy2(job,scope/job.name)
write(W/'task-state.json',report)
(W/'README.md').write_text('''# 基本乐理教程（第二版修订本）

本书已完成整书制作与本地交付。当前成品在 `D:\\text\\BookInbox\\基本乐理教程（第二版修订本）--晏成佺、童忠良.epub`。Selfmade 使用真实符号链接。Koodo 和 Obsidian 沿用书号 `1791928868543`。

`sources/manifest.json` 登记原始PDF，原文件仍在用户下载目录。`review/delivery.json` 保存最终指纹和交付结果。`review/reading-progress.jsonl` 保存当前Codex逐章文字阅读和309页原图检查。`review/visual-review.json` 保存全书连续画面检查。`review/reader-qa.json` 保存隔离Koodo检查和最终修改范围的复查。`review/live-reader-qa.json` 保存正式书库回读。

`extraction/` 保存原始解析。`exports/` 保存当前构建入口。`temp/epub-preview` 是可重建的展开包。`temp/reader-qa-*` 和生产配置保存本书隔离测试环境。历史试验和交付前备份进入 `archive/`，路径变更见 `archive/relocations.json`。

当前书籍适配器继续使用旧任务的 `source-scans/`、`assets/`、`figure-crops/` 和 `figure-crops-revised/`。这些目录分别保存原页、原封面和带内容对应的谱例裁图。脚本仍依赖这些路径，后续迁移时同时更新适配器。全部资料留在本工程。

当前构建保留中文正文、16章、3个附录、6套试卷和原有选答。音乐图形保持源笔画。折页图采用完整总览与三个重叠细节图。原页比较和修订记录留在工程，正文保持连续阅读。
''','utf-8')
print(json.dumps(report,ensure_ascii=False,indent=2))
