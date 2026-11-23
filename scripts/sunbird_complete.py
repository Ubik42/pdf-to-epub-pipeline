"""Close persisted checkpoints only after final artifacts and real reader QA pass."""
import json, re, hashlib, datetime, zipfile
from pathlib import Path
from sunbird_build import WORK

def read(path): return json.loads(path.read_text(encoding='utf-8'))
def save(path,data): path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
run=Path(read(WORK/'summary-run.json')['run'])
summary=read(run/'summary-audit.json')
qa_root=WORK/'reader-qa-6vXPes'
qa=read(qa_root/'evidence.json')
assert qa['passed'] and not qa['cloud_synced']
assert len(qa['chapters'])==4
assert all(any(c['title'] in f for f in c['frames']) for c in qa['chapters'])
assert all((qa_root/n).is_file() for n in ['reader-single-420.png','reader-double-1100.png'])
structural=read(WORK/'review/structural-audit.json')
assert structural['structural_pass'] and structural['pdf_pages_covered']==442
epub=Path('D:/text/BookInbox/太阳鸟--郁秀--2000年版.epub')
candidate=WORK/'exports/太阳鸟--郁秀--2000年版-校对候选.epub'
assert sha(epub)==sha(candidate)
assert Path('D:/text/Selfmade/太阳鸟--郁秀.epub').resolve()==epub.resolve()
with zipfile.ZipFile(epub) as z:
    texts=[z.read(n).decode('utf-8') for n in z.namelist() if n.endswith('.xhtml')]
    assert all('大淼' not in t and '大蒜' not in t for t in texts)
    end=next(t for t in texts if '噢，这是怎样' in t)
    assert '一个冬天！' in end and '<h2>一个冬天！' not in end
notes=[Path(n) for n in summary['notes']]
assert all(p.is_file() for p in notes)
texts=[p.read_text(encoding='utf-8') for p in notes]
assert all('已 AI 总结: true' in t for t in texts)
assert '状态: 未阅读' in texts[0]
assert 'Koodo书号: \'1776446074040\'' in texts[0]
numbers=[int(n) for t in texts[1:] for n in re.findall(r'(?m)^## (\d+)\.',t)]
assert numbers==list(range(1,11)),numbers
for p in notes[1:]:
    assert '\n# AI剧情总结\n' in p.read_text(encoding='utf-8')
check=read(WORK/'review/epubcheck.json')
assert not check.get('messages'),check.get('messages')
now=datetime.datetime.now(datetime.timezone.utc).isoformat()
structural.update(reader_verified=True,reader_evidence=str(qa_root/'evidence.json'),reader_scope='Real Koodo: first/tenth/twentieth chapters and postscript navigation; screenshots of single narrow and double wide layouts visually inspected',epub_sha256=sha(epub))
save(WORK/'review/structural-audit.json',structural)
delivery=read(WORK/'review/delivery.json')
delivery.update(reader_check='Native Koodo reader verified: four actual chapter bodies and visually inspected narrow single-column/wide double-column rendering',reader_evidence=str(qa_root/'evidence.json'),reader_verified=True,epub_sha256=sha(epub),summary_notes=summary['notes'],summary_body_characters=summary['body_characters'],koodo_key='1776446074040',completed_at=now)
save(WORK/'review/delivery.json',delivery)
progress=read(WORK/'progress.json')
progress.update(stage='complete',next_action=None,source_read_complete=True,summary_read_chapters=list(range(1,21)),summary_read_front_and_backmatter=['引子','尾声','后记'],summary_written=True,summary_notes=summary['notes'],summary_body_characters=summary['body_characters'],split_body_characters=summary['split_body_characters'],native_reader_verified=True,reader_evidence=str(qa_root/'evidence.json'),epub_sha256=sha(epub),completed_at=now,full_word_by_word_source_proofread=False)
save(WORK/'progress.json',progress)
data=read(run/'run.json'); data.update(status='complete',next_unit=None,completed_at=now,source_read_complete=True,summary_written=True,production_epub=str(epub));save(run/'run.json',data)
info=read(WORK/'summary-run.json');info.update(state='complete',read_complete=True,summary_written=True,completed_at=now);save(WORK/'summary-run.json',info)
summary.update(final_checks_passed=True,completed_at=now);save(run/'summary-audit.json',summary)
source=read(WORK/'source.json');source['state']='processed_and_summarized';save(WORK/'source.json',source)
job=Path('D:/text/_tools/ebook-workbench/jobs/sunbird-yuxiu-1776446074040.toml')
job.write_text(job.read_text(encoding='utf-8').replace('status = "epub_delivered_summary_in_progress"','status = "complete"'),encoding='utf-8')
goal_path=WORK/'GOAL.md'
goal=goal_path.read_text(encoding='utf-8')
goal=goal.replace('目标：基于','当前状态：**已完成**。恢复时先核对 `progress.json` 与交付报告；两项成品均存在且当前版本已验收时结束循环，不重做OCR、重新导入书目或重复写总结。仅用户提出新修订或发现实际缺陷时继续对应步骤。\n\n目标：基于',1)
goal+='\n\n## 本次交付与恢复检查点\n\n'
goal+='- EPUB：`D:/text/BookInbox/太阳鸟--郁秀--2000年版.epub`；Selfmade真实软链接已维护，原扫描PDF保留。\n'
goal+='- Koodo沿用书号1776446074040，已通过原生编辑流程修订为EPUB，云同步未执行。\n'
goal+='- 全442页提取；引子、20章、尾声、后记及431个印刷正文页锚点完整；EPUBCheck无错误、无警告。\n'
goal+='- 原生Koodo完成第一、十、二十章及后记导航验证，窄屏单栏和宽屏双栏截图已查看；当前证据：`reader-qa-6vXPes/evidence.json`。\n'
goal+='- 回查页图修正作者署名、分类号、曹大森姓名及尾声跨页续句，恢复55段误判为页眉的正文。OCR修訂保留在review中，**未声称逐字审校全部扫描**。\n'
goal+='- 当前Codex已完整阅读引子、20章、尾声、后记；总结正文34967非空白字符，超过3万，拆成18068与16899字两篇。\n'
goal+='- 原笔记`D:/Obsidian/Text/书库/太阳鸟.md`下有两个直接分篇入口；剧情阶段1—10连续且有原章对照，后记不占剧情编号。已AI总结为true，用户状态仍是未阅读。\n'
goal+='- 分章草稿、完整导出和覆盖记录：`'+str(run).replace('\\','/')+'`。\n'
goal+='- 收尾记录：progress.json、review/delivery.json、review/structural-audit.json与总结运行summary-audit.json。完成时间：'+now+'。\n'
goal_path.write_text(goal,encoding='utf-8')
run_goal=run/'GOAL.md'
t=run_goal.read_text(encoding='utf-8').replace('当前尚未开始完整阅读。','当前已完整阅读引子、二十章、尾声、后记，总结已写入原书页与两个直接分篇；完整导出见exports，覆盖与终检见summary-audit.json。')
t+='\n\n当前运行已完成。恢复时核对run.json和主制作progress.json，不重新初始化或重复写入已交付笔记。\n'
run_goal.write_text(t,encoding='utf-8')
print(json.dumps({'complete':True,'epub':str(epub),'summary_body_characters':summary['body_characters'],'notes':summary['notes'],'reader_verified':True,'word_by_word_source_proofread':False},ensure_ascii=False))
