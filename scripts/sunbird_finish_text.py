"""Persist already-read prose and evidence-based final OCR fixes; no text generation."""
import json, re
from pathlib import Path
from sunbird_build import WORK, load_ocr_pages

run=Path(json.loads((WORK/'summary-run.json').read_text(encoding='utf-8'))['run'])
if (run/'summary-audit.json').exists():
    existing=json.loads((run/'summary-audit.json').read_text(encoding='utf-8'))
    if all(Path(n).is_file() for n in existing['notes']):
        print(json.dumps({'state':'already_saved','notes':existing['notes']},ensure_ascii=False))
        raise SystemExit(0)
pages,_=load_ocr_pages()
correction_path=WORK/'review/ocr-corrections.json'
corrections=json.loads(correction_path.read_text(encoding='utf-8'))
evidence='同一人物曹大森的受控姓名统一：原PDF80、81页姓名及称呼，PDF7页原目录这不就是大森吗；PDF136与336页原图亦均为大森。见name-page-80.png、name-page-81.png、final-page-7.png、final-page-136.png、final-page-336.png。按全文上下文核对均指同一人物，不声称已逐字审校整部扫描。'
changes=[]
for n,text in sorted(pages.items()):
    for alias in ['大淼','大蒜']:
        for _ in range(text.count(alias)):
            corrections.append({'pdf_page':n,'before':alias,'after':'大森','evidence':evidence})
        if alias in text:
            changes.append({'pdf_page':n,'before':alias,'after':'大森','count':text.count(alias)})
corrections.extend([
    {'pdf_page':136,'before':'大家乐不可支','after':'大森乐不可支','evidence':'final-page-136.png上半页原句大森乐不可支'},
    {'pdf_page':440,'before':'## 一个冬天！','after':'一个冬天！','evidence':'final-page-440.png首行续上页噢，这是怎样；正文续句不是标题','continues_prev':True},
])
correction_path.write_text(json.dumps(corrections,ensure_ascii=False,indent=2),encoding='utf-8')
(WORK/'review/name-normalization.json').write_text(json.dumps({'evidence':evidence,'changes':changes,'occurrences':sum(c['count'] for c in changes)},ensure_ascii=False,indent=2),encoding='utf-8')

drafts={}
for path in sorted((run/'drafts').glob('*.md')):
    text=path.read_text(encoding='utf-8').replace('大淼','大森').replace('大蒜','大森')
    path.write_text(text,encoding='utf-8')
    drafts[int(path.name.split('-')[0])]=text.strip()
stages=[
    (1,1,'1. 离家赴美：父亲的荣誉与女儿的起点（引子—第1章）'),
    (2,3,'2. 进入留学生的生活：室友、前辈与第一次心动（第2—3章）'),
    (4,5,'3. 聚会之后：婚姻的裂缝与课堂上的成长（第4—5章）'),
    (6,7,'4. 搬家与靠近：大森的来路、朋友的日常（第6—7章）'),
    (8,9,'5. 爱情牵出旧事：阿晴、苏锐与林希的过去（第8—9章）'),
    (10,10,'6. 等待终于换来交往：新恋情与旧婚姻同时展开（第10章）'),
    (11,12,'7. 失恋与分居：天舒和唐敏面对关系的破裂（第11—12章）'),
    (13,15,'8. 各自度过夏天：婚姻散场、重逢与重新选择（第13—15章）'),
    (16,18,'9. 成家的不同道路：杨一、大森与阿晴寻找新的生活（第16—18章）'),
    (19,21,'10. 最后的等待：旧情再临、生命骤逝与独自出发（第19—20章、尾声）'),
]
sections=[]
for start,end,title in stages:
    bodies=[]
    for n in range(start,end+1):
        text=drafts[n]
        if n==1:
            text=re.sub(r'^##[^\n]+\n+','',text)
        bodies.append(text)
    sections.append('## '+title+'\n\n'+'\n\n'.join(bodies))
parts=['\n\n'.join(sections[:6]),'\n\n'.join(sections[6:])+'\n\n'+drafts[22]]
def count_body(text):
    return len(re.sub(r'\s','',re.sub(r'(?m)^#{1,6} .*\n?','',text)))
counts=[count_body(p) for p in parts]
assert sum(counts)>30000 and all(c<=30000 for c in counts),counts
folder=Path('D:/Obsidian/Text/书库/太阳鸟')
folder.mkdir(exist_ok=True)
names=['01 初到美国与初恋开始','02 关系破裂与新的选择']
targets=[]
for name,body in zip(names,parts):
    target=folder/(name+'.md')
    if target.exists():
        raise RuntimeError(f'Unexpected existing split note: {target}')
    target.write_text('---\n已 AI 总结: true\n---\n\n# AI剧情总结\n\n'+body+'\n',encoding='utf-8')
    targets.append(str(target))
main=Path('D:/Obsidian/Text/书库/太阳鸟.md')
old=main.read_text(encoding='utf-8')
assert '\n# AI剧情总结' not in old,'Main already contains summary; review before replacing'
(run/'exports').mkdir(exist_ok=True)
(run/'exports/太阳鸟-完整剧情总结.md').write_text('# AI剧情总结\n\n'+'\n\n'.join(parts)+'\n',encoding='utf-8')
links='\n'.join('- [[Text/书库/太阳鸟/'+n+']]' for n in names)
main.write_text(old.replace('已 AI 总结: false','已 AI 总结: true').rstrip()+'\n\n# AI剧情总结\n\n'+links+'\n',encoding='utf-8')
report={'source_read':['引子']+[f'第{i}章' for i in range(1,21)]+['尾声','后记'],
        'source_method':'Current Codex assistant read complete corrected chapter text; truncated outputs were continued before drafting',
        'stages':[s[2] for s in stages],'body_characters':sum(counts),'split_body_characters':counts,
        'split_reason':'One independent story exceeds 30000 non-whitespace body characters',
        'notes':[str(main)]+targets,'user_reading_status_preserved':'未阅读',
        'open_ending_preserved':True,'reveal_order_preserved':True,'postscript_unnumbered':True}
(run/'summary-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
data=json.loads((run/'run.json').read_text(encoding='utf-8'))
data.update(status='summary_written_final_epub_qa_pending',completed_units=report['source_read'],next_unit=None,full_source_read=True,summary_notes=report['notes'])
(run/'run.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
info=json.loads((WORK/'summary-run.json').read_text(encoding='utf-8'))
info.update(state='summary_written_final_epub_qa_pending',read_complete=True,notes=report['notes'])
(WORK/'summary-run.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'body_characters':sum(counts),'split_body_characters':counts,'notes':report['notes'],'name_corrections':sum(c['count'] for c in changes)},ensure_ascii=False))
