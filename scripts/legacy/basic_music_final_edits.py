from pathlib import Path
import json
W=Path(__file__).resolve().parents[2]/'work/basic-music-theory-yan-tong'
p=W/'review/editorial-decisions.json'
d=json.loads(p.read_text('utf-8'))
joins=[['p0058-b011','p0059-b000'],['p0072-b008','p0073-b000'],['p0159-b006-caption-01','p0160-b000'],['p0179-b008-caption-01','p0180-b000'],['p0204-b010','p0205-b001'],['p0206-b013','p0207-b000']]
for pair in joins:
 if pair not in d['join_paragraphs']:d['join_paragraphs'].append(pair)
 for bid in pair:
  if bid not in d['allow_math']:d['allow_math'].append(bid)
  if bid in d['force_source_crop']:d['force_source_crop'].remove(bid)
d['manual_text'].update({
 'p0191-b004':'断音又称跳音或顿音，常用的有三种，分别以圆点（·）、三角（▼）及圆点加弧线（{{staccato}}）来标记，表示某些音或和弦要断续地演奏。不同的记号表示不同的时值。在单声部音乐中，断音记号通常记在符头一边，如下例：',
 'p0193-b003':'滑音记号通常用曲线和箭头表示，{{downcurve}}或{{downline}}代表下滑音，{{upcurve}}或{{upline}}代表上滑音，在我国民间音乐中很常见。',
 'p0204-b010':'在记号 {{repeat}} 范围内的音，可作多次反复，反复的次数视音',
 'p0206-b001':r'(1) D.C.与Fine（或$\overset{\text{𝄐}}{\parallel}$）',
 'p0206-b004':'(2) D.S.与𝄋',
 'p0206-b012':'(4) 对接记号“𝄌”与coda'
})
d['inline_source_symbols']={
 'p0191-b004':[dict(token='staccato',bbox=[.362,.532,.489,.55],alt='圆点加弧线')],
 'p0193-b003':[dict(token='downcurve',bbox=[.584,.439,.618,.458],alt='向下曲线箭头'),dict(token='downline',bbox=[.657,.439,.68,.458],alt='向下直线箭头'),dict(token='upcurve',bbox=[.835,.439,.871,.458],alt='向上曲线箭头'),dict(token='upline',bbox=[.127,.474,.148,.493],alt='向上直线箭头')],
 'p0204-b010':[dict(token='repeat',bbox=[.197,.852,.328,.873],alt='两端带圆圈的反复范围括号')]
}
for bid in d['inline_source_symbols']:
 if bid in d['force_source_crop']:d['force_source_crop'].remove(bid)
d['subheadings']=['p0206-b001','p0206-b004','p0206-b008','p0206-b012']
d['figure_regions'].append(dict(pdf_page=32,start='p0032-b007',bbox=[.38,.53,.62,.617],members=['p0032-b006'])) if not any(r.get('start')=='p0032-b007' for r in d['figure_regions']) else None
p.write_text(json.dumps(d,ensure_ascii=False,indent=2),'utf-8')
manifest=json.loads((W/'sources/manifest.json').read_text('utf-8'))
source=json.loads((W/'source-inventory.json').read_text('utf-8'))
source.setdefault('original_pdf',source['pdf'])
source['pdf']=str(next((W/'sources').glob('*.pdf')))
(W/'source-inventory.json').write_text(json.dumps(source,ensure_ascii=False,indent=2),'utf-8')
