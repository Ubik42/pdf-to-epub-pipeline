from pathlib import Path
import json,re
W=Path(__file__).resolve().parents[1]/'work/basic-music-theory-yan-tong'
p=W/'review/editorial-decisions.json';d=json.loads(p.read_text('utf-8'))
d['manual_text'].update({'p0105-b003':'这里需要指出的是雅乐音阶中的变徵和燕乐音阶中的闰，都不是临时变化音，而是调式内的音级。但这个“♯”或“♭”记号却不记在调号内，而与临时变音一样记谱。','p0236-b004':'♯F音——普通乐理中作为F音的高半音或G音的低半音；颠曾关系中却作为商音(D)的上方大三度音，即商颠。'})
for bid in ['p0105-b003','p0236-b004']:
 if bid in d['force_source_crop']:d['force_source_crop'].remove(bid)
heads=['p0123-b007','p0123-b010','p0220-b005','p0220-b016','p0222-b013','p0223-b016','p0224-b002','p0224-b013']
for bid in heads:
 if bid not in d['subheadings']:d['subheadings'].append(bid)
d['order_y']={'p0298-b012':.698,'p0298-b016':.699}
nativep=W/'review/native-tables.json';native=json.loads(nativep.read_text('utf-8'))
def paras(items):return ''.join('<p>'+s+'</p>' for s in items)
native['p0147-b000']=paras(['5. E—♯g（　）','6. ♭b—f（　）','7. ♯F—♯g（　）','8. A—b（　）','9. ♭e商—f羽（　）','10. G宫 G徵（　）','11. ♭B徵—f羽（　）','12. ♯f角—A宫（　）'])
d['figure_regions'].append(dict(pdf_page=147,start='p0147-b000',bbox=[.156,.095,.789,.216],members=[f'p0147-b{i:03d}' for i in range(1,8)]))
native['p0294-gap-00']=paras(['1. ♯f和声小调。','2. A自然大调。','3. E自然大调。','4. e自然小调。','5. ♭B自然大调。','6. b旋律小调。','7. b和声小调。','8. F旋律大调。','9. a和声小调。','10. ♭b自然小调。'])
d['figure_regions'].append(dict(pdf_page=294,start='p0294-gap-00',bbox=[.09,.12,.884,.216],members=['p0294-b002','p0294-b003','p0294-gap-01','p0294-gap-02']))
answers=['五声G羽','五声E商','清乐F角或燕乐F羽','五声A徵','清乐G角或燕乐G羽','清乐♯F羽或雅乐♯F角或燕乐♯F商','清乐E羽或雅乐E角、燕乐E商','五声E商','五声C宫','雅乐D徵或清乐D宫','清乐A角或燕乐A羽','清乐♭B宫或雅乐♭B徵','五声F徵','清乐♯C角或燕乐♯C羽','五声G宫','燕乐A徵或雅乐A羽、清乐A商','雅乐D角或清乐D羽、燕乐D商','燕乐♯C羽或清乐♯C角']
native['p0294-b011']=paras([f'{i}. {s}。' for i,s in enumerate(answers,1)])
d['figure_regions'].append(dict(pdf_page=294,start='p0294-b011',bbox=[.10,.602,.881,.88],members=['p0294-b012','p0294-b013','p0294-b014']))
d['figure_regions'].append(dict(pdf_page=294,start='p0294-b008',bbox=[.159,.382,.879,.464],members=['p0294-b000','p0294-b008-caption-00','p0294-b008-caption-01']))
for bid,markup in native.items():
 if '<h2 id=' in markup:native[bid]=markup.replace('<h2 id=','<h2 class="answer-heading" id=')
nativep.write_text(json.dumps(native,ensure_ascii=False,indent=2),'utf-8')
p.write_text(json.dumps(d,ensure_ascii=False,indent=2),'utf-8')
reviewp=W/'review/visual-review.json';review=json.loads(reviewp.read_text('utf-8'))
for group,nums in {'chapter-02':list(range(5,20)),'reprint-note':[1,2],'chapter-13':list(range(11,17)),'appendix-2':list(range(3,31)),'appendix-3':list(range(1,28))}.items():review['actual_full_render_views'].append(dict(render='full-render-092ec86497ca',group=group,images=nums,findings=['当前Codex逐张检查了全部连续内容；发现的选答编号和跨栏顺序已按原页修订。']))
reviewp.write_text(json.dumps(review,ensure_ascii=False,indent=2),'utf-8')
