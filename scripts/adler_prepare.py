"""Printed contents transcribed from source PDF pages 3-5 and 559."""
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'work/adler-orchestration-zh'
TITLES=[
('管弦乐队的历史和现状',3),('弓弦乐器',7),('单独的弓弦乐器',51),('拨弦乐器',89),('为弦乐配器',112),
('木管组',164),('单独的木管乐器',179),('为木管及木管与弦乐的组合配器',229),('铜管乐器介绍',294),
('单独的铜管乐器',310),('为铜管乐器和与弦乐器、木管乐器相结合的铜管乐器配器',356),
('打击乐组',427),('键盘乐器',466),('为打击乐和键盘乐配器以及这二者与乐队的结合',483),
('为管弦乐队配器',543),('作为伴奏的管弦乐队',607),('管弦乐改编',661),('总谱和分谱的准备',748),('为管乐队或管乐合奏配器',763)]
CN=['一','二','三','四','五','六','七','八','九','十','十一','十二','十三','十四','十五','十六','十七','十八','十九']
SECTIONS={
2:'构造:8|定弦:9|指法:10|双音及和弦:11|分奏:12|揉弦:14|滑奏与滑音:15|琴弓:16|弓法:17|特殊的琴弓不离开琴弦的弓法:21|特殊的琴弓离开琴弦的弓法:26|颤音和其他色彩性效果的弓法:29|不使用琴弓的色彩性效果:34|弱音器:40|变格定弦:41|泛音:42|现代弦乐技法:49',
3:'小提琴:51|中提琴:65|大提琴:75|低音提琴:83',
4:'竖琴:89|吉他:101|曼陀林:104|班卓琴:107|齐特琴:109',
5:'合奏中的个性:112|前景—中景—背景:119|弦乐的对位式写作:133|弦乐的主调写作:142|用弦乐合奏为独奏者伴奏:151|把钢琴作品改编成弦乐:158',
6:'构造:164|木管乐器的分类:165|移调的原则:167|演奏技法:169|交响乐队的木管组:175|为木管配器:176',
7:'长笛:179|短笛:188|中音长笛:190|低音长笛:192|双簧管:193|英国管:198|双簧管家族中的其它成员:200|单簧管:204|高音单簧管：D调或降E调单簧管:210|低音单簧管:212|单簧管家族中的其它成员:214|萨克斯管:216|大管:220|低音大管:225',
8:'木管乐器在交响乐队中的作用:229|配器的多种处理手法:238|木管的主调写作:251|木管的对位写作:260|木管和声形成的对比性音色:269|用木管组来重复乐队中的其它乐器:275|木管乐器的新发音方法:282|特殊效果:287|从钢琴作品改编成木管和弦乐:289',
9:'铜管声部的写作:295|铜管乐器与乐队总谱的写作:296|超吹与泛音列的原则:297|U形管、活塞与伸缩管:299|音域:301|音的产生、发音与吐音:302|铜管乐器的共同特点和效果:302|弱音器:305|除弱音器以外的弱奏方法:309',
10:'圆号:310|小号:324|短号:335|小号家族的其它成员:337|长号:339|长号家族中的其它成员:347|大号:347|大号家族中的其它成员:352',
11:'铜管组的早期运用:356|现代管弦乐中铜管乐器的重复:361|铜管组的主调写作:363|用铜管乐器组呈示旋律:373|铜管组的对位写作:389|铜管乐器组在高潮部分的用法:409|用铜管乐器组来实现色彩效果:420',
12:'管弦乐队中的打击乐器在历史上的应用:427|打击乐演奏者的数目及排列:429|打击乐器的记谱:429|音槌、锣槌和鼓键:430|打击乐器的分类:431|有确定音高的乐器:433|无确定音高的乐器:449',
13:'钢琴:466|钢片琴:472|古钢琴:475|管风琴:477|脚踏式风琴:480',
14:'打击乐在大总谱中的位置:483|打击乐器组的舞台布局:492|打击乐器组的运用:494',
15:'同度和八度的全奏:544|乐队中前景、中景和背景因素的分配:554|为旋律或主要乐思配器:594|用管弦乐队来制造特殊效果:595',
16:'协奏曲:607|为独唱、合唱和唱诗班配伴奏:635',
17:'把键盘乐或小型室内乐改编为管弦乐:663|把小型室内乐改编为管弦乐:701|把管乐或管乐合奏改编为管弦乐:708|为某一特定编制而改编的不同的乐器组合形式:734',
18:'管弦乐总谱编制:748|优化谱:752|缩谱:755|分谱的准备:757',
19:'为管乐队配器:763|管乐队与管乐合奏的区别:763|管乐队或管乐合奏中的打击乐组:764|管乐队和管乐合奏的总谱编配:764|缩谱:769|把管弦乐作品改编为管乐队或管乐合奏作品:773'}

def pdf_page(p):
    # The supplied scan omits printed pages 596-597 and repeats 684-685.
    # These are source defects, confirmed from the original page images.
    if p<=540:return p+16
    if 596<=p<=597:raise ValueError('Printed page absent from supplied source')
    return p+(18 if 598<=p<=685 else 20)

def main():
    groups=[{'id':'front','title':'上册出版信息与原目录','start_pdf':1,'end_pdf':6},
            {'id':'preface-zh','title':'中文版序','start_pdf':7,'end_pdf':8},
            {'id':'preface-author-zh','title':'中文版前言','start_pdf':9,'end_pdf':10},
            {'id':'preface','title':'前言','start_pdf':11,'end_pdf':14},
            {'id':'translation-note','title':'中文版翻译说明','start_pdf':15,'end_pdf':16}]
    chapters=[]
    for i,(title,start) in enumerate(TITLES,1):
        end=(TITLES[i][1]-1 if i<len(TITLES) else 775)
        if i==14:end=540
        sections=[]
        for j,item in enumerate(SECTIONS.get(i,'').split('|'),1):
            if not item:continue
            label,page=item.rsplit(':',1)
            sections.append({'id':f'section-{i}-{j}','title':label,'printed_page':int(page),'pdf_page':pdf_page(int(page))})
        chapter={'id':f'chapter-{i:02d}','number':i,'title':f'第{CN[i-1]}章 {title}','start_pdf':pdf_page(start),'end_pdf':pdf_page(end),'opener_pdf':pdf_page(start),'sections':sections}
        if i==1:chapter.update(start_pdf=17,part='第一部分 乐器法')
        if i==15:chapter.update(start_pdf=561,part='第二部分 配器法')
        chapters.append(chapter)
        if i==15:groups.append({'id':'lower-front','title':'下册出版信息与原目录','start_pdf':557,'end_pdf':560})
        groups.append(chapter)
    groups.extend([{'id':'appendix-1','title':'附录1','start_pdf':796,'end_pdf':802},
                   {'id':'appendix-2','title':'附录2','start_pdf':803,'end_pdf':812}])
    coverage=[n for group in groups for n in range(group['start_pdf'],group['end_pdf']+1)]
    assert coverage==list(range(1,813))
    (WORK/'chapter-manifest.json').write_text(json.dumps({'source_toc_pages':[3,4,5,559],'chapters':chapters,'groups':groups,'pdf_pages':812,'missing_printed_pages':[596,597],'duplicated_pdf_pages':[704,705],'printed_page_offsets':[{'pdf':[19,556],'offset':16},{'pdf':[563,615],'offset':20},{'pdf':[616,703],'offset':18},{'pdf':[704,812],'offset':20}]},ensure_ascii=False,indent=2),encoding='utf-8')
    print('19 chapters, 2 appendices, all 812 source pages assigned; printed contents',sum(len(c['sections']) for c in chapters),'sections')

if __name__=='__main__':main()
