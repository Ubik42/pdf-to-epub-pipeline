"""Source-faithful range cards from individually reviewed appendix pages."""
import json, sys, html
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from adler_build import load_pages
W=Path(r'D:\text\_tools\ebook-workbench\work\adler-orchestration-zh')
pages=load_pages()
path=W/'review/semantic-overrides.json'
roles=json.loads(path.read_text(encoding='utf-8'))

def cards(page, anchor, rows, region):
    images=[]; body=[]
    for name, professional, sounding, amateur, note in rows:
        body.append('<section class="range-card"><h4>'+html.escape(name)+'</h4><p>记谱音域（专业演奏员）</p>')
        for label, box in [('专业',professional),('非专业',amateur)]:
            if not box: continue
            if label=='非专业':body.append('<p>记谱音域（非专业演奏员）</p>')
            token=f'⟦range{len(images)}⟧';body.append(token)
            images.append(dict(token=token,bbox=box,height_em=5 if box[3]-box[1]>.065 else 3.4,alt=name+'：'+label+'记谱音域'))
            if label=='专业':body.append('<p>发音音域：'+html.escape(sounding)+'</p>')
        if note:body.append('<p>'+html.escape(note)+'</p>')
        body.append('</section>')
    include=[]
    for b in pages[page]['blocks']:
        box=b['bbox'];cy=(box[1]+box[3])/2
        if region[1]<=cy<=region[3] and b['type'] not in ['header','page_number'] and b['source_id']!=anchor:
            include.append(b['source_id'])
            include.extend(b['source_id']+f'-caption-{j:02d}' for j,c in enumerate(b.get('captions',[])+b.get('footnotes',[])))
    # Verified replacement covers residual OCR fragments in the same table area.
    residual=W/f'review/residual-text-v2/page-{page:04d}.json'
    if residual.exists():
        for j,b in enumerate(json.loads(residual.read_text(encoding='utf-8'))['blocks']):
            cy=(b['bbox'][1]+b['bbox'][3])/2
            if region[1]<=cy<=region[3]:include.append(f'p{page:04d}-gap-{j:02d}')
    roles[anchor]=dict(html=''.join(body),inline_images=images,include=include,evidence='当前助手逐行查看原图后重排音域表；文字可重流，专业和非专业音域独立保留原谱。')

def box(x1,x2,y1,y2):return [x1,y1,x2,y2]
P=lambda a,b:box(.18,.35,a,b)
A=lambda a,b:box(.575,.744,a,b)
cards(796,'p0796-b003',[
 ('小提琴',P(.39,.449),'与记谱一致',A(.391,.446),''),
 ('中提琴',P(.448,.488),'与记谱一致',A(.45,.484),''),
 ('大提琴',P(.486,.527),'与记谱一致',A(.486,.526),''),
 ('低音提琴',P(.526,.567),'比记谱低八度',A(.529,.563),'② 菱形符头表示专业演奏员的音域；黑符头表示该音不是在所有的乐器上都有。'),
 ('竖琴（踏板置于上位）',P(.566,.657),'与记谱一致',None,''),
 ('吉他',P(.658,.701),'比记谱低八度',None,''),
 ('曼陀林',P(.699,.742),'与记谱一致',None,''),
 ('班卓琴',P(.74,.789),'与记谱一致，但次中音班卓琴要比记谱低八度',None,''),
 ('短笛',P(.807,.85),'比记谱高八度',A(.799,.842),'① 非专业音域中，全音符表示管弦乐队初学者的音域；黑符头表示业余演奏者的音域。')], [0,.35,1,.92])

P=lambda a,b:box(.196,.369,a,b)
A=lambda a,b:box(.588,.757,a,b)
cards(797,'p0797-b005',[
 ('长笛',P(.125,.172),'与记谱一致',A(.125,.171),''),
 ('中音长笛',P(.17,.211),'比记谱低纯四度',None,'通常不适合非专业团使用。'),
 ('双簧管',P(.211,.256),'与记谱一致',A(.21,.254),''),
 ('英国管',P(.254,.299),'比记谱低纯五度',A(.254,.297),'非专业管弦乐队很少使用。'),
 ('除低音以外所有单簧管',P(.304,.359),'降B：低大二度；A：低小三度；D：高大二度；降E：高小三度；中音降E：低大六度',A(.307,.361),'在非专业管弦乐队中，通常没有适合的D调和降E调单簧管。'),
 ('低音单簧管',P(.373,.423),'低大九度；如果用低音谱号记谱，低大二度',A(.376,.422),'非专业团体不太可能使用。'),
 ('大管',P(.425,.479),'与记谱一致',A(.426,.479),'非专业演奏员可能都无法演奏最低音和最高音。'),
 ('低音大管',P(.477,.532),'比记谱低八度',None,'通常不适合非专业团体。'),
 ('所有萨克斯管',P(.56,.609),'降B高音：低大二度；降E中音：低大六度；降B次中音：低大九度；降E上低音：低一个八度再加大六度；降B低音：低两个八度再加一个大二度',None,'如果用于非专业团体，萨克斯声部不应写得过低或过高。'),
 ('圆号（加基音）',P(.666,.707),'比记谱低纯五度',A(.672,.706),''),
 ('除降E和低音D以外的所有小号',P(.73,.779),'C：与记谱一致；降B：低大二度；D：高大二度；降E：高小三度；降B短号：低大二度；C调低音：低八度；降B低音：低大九度；夫吕号：低大二度',A(.733,.78),'现代交响乐队中通常只有降B、C调或D调小号；所有其他的小号，包括短号和夫吕号，大都用于管乐队中。'),
 ('降E和D调低音小号',P(.812,.862),'降E：低大六度；D：低小七度',None,''),
 ('次中音长号',P(.859,.906),'与记谱一致',A(.863,.906),'')],[0,.105,1,.918])

P=lambda a,b:box(.174,.365,a,b)
A=lambda a,b:box(.572,.739,a,b)
cards(798,'p0798-b001',[
 ('低音长号',P(.12,.171),'与记谱一致',A(.12,.168),''),
 ('中音长号',P(.169,.217),'与记谱一致',None,'通常不适合非专业管弦乐队。'),
 ('大号',P(.213,.262),'与记谱一致',A(.217,.261),''),
 ('尤风宁',P(.261,.311),'与记谱一致；若用高音谱号记谱，则低大九度',None,'非专业管弦乐队通常不用，但管乐队总是使用。'),
 ('上低音号',P(.309,.355),'与记谱一致；若用高音谱号记谱，则低大九度',None,''),
 ('定音鼓',box(.18,.43,.379,.423),'与记谱一致',None,''),
 ('木琴',P(.422,.468),'比记谱高八度',None,''),
 ('马林巴',P(.466,.508),'与记谱一致',None,''),
 ('颤音琴',P(.508,.563),'与记谱一致',None,''),
 ('钟琴',P(.559,.601),'比记谱高两个八度',None,''),
 ('管钟',P(.6,.634),'与记谱一致',None,''),
 ('钢琴',P(.656,.748),'与记谱一致',None,''),
 ('钢片琴',P(.747,.824),'比记谱高八度',None,''),
 ('古钢琴',P(.823,.909),'与记谱一致',None,'')],[0,.1,1,.918])
cards(799,'p0799-b001',[
 ('管风琴：手键盘',box(.255,.42,.126,.174),'与记谱一致',None,''),
 ('管风琴：脚键盘',box(.255,.42,.176,.216),'与记谱一致',None,''),
 ('脚踏式风琴',box(.203,.376,.221,.311),'与记谱一致',None,'')],[0,.103,1,.32])
path.write_text(json.dumps(roles,ensure_ascii=False,indent=2),encoding='utf-8')
print('39项音域条目已恢复')
