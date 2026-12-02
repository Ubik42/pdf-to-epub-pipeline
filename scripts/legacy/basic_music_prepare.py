"""Printed contents copied from the supplied PDF, pages 11–16."""
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[2]
WORK=ROOT/'work/basic-music-theory-yan-tong'
DATA=[
('音的长短',1,'音符:1|音符的规范写法:3|休止符:4|附点:6|音符时值的基本划分与特殊划分:7|其他增时记号:9|练习一:10'),
('节奏与节拍',13,'节奏、节拍的概念:13|拍子与拍号:15|拍子的类型:16|散拍子与变拍子:17|击拍与指挥图式:19|切分音:20|音值组合法:21|节拍的正确划分:24|练习二:25'),
('音的高低',28,'音列与音级:28|音列分组:29|变音与等音:30|五线谱:32|谱号:33|谱表:35|练习三:37'),
('音程',40,'旋律音程与和声音程:40|音程的级数与音数:40|自然音程与变化音程:41|构成音程的方法:46|单音程与复音程:49|音程的转位:49|等音程:50|协和音程与不协和音程:51|练习四:52'),
('大小调体系（一）——调式、大调式',56,'调式及音阶的概念:56|自然大调的音阶结构:56|调与调号:58|等音调与调的五度循环:62|和声大调与旋律大调:64|大调中的稳定音与不稳定音:65|唱名法:66|练习五:66'),
('大小调体系（二）——小调式、平行调',70,'自然小调的音阶结构:70|平行调:71|小调的名称及调号:72|和声小调与旋律小调:74|正确使用临时升降号的方法:75|小调中的稳定音与不稳定音:76|大调色彩与小调色彩:77|辨明各种大、小调式的要点:78|练习六:80'),
('民族调式、中古调式',84,'五声调式:84|五声调式的音阶结构:86|五声调式的扩大:87|七声调式:88|同宫系统调及其调号:90|辨别各种民族调式的要点:93|中古调式:94|练习七:97'),
('和弦',103,'三和弦:103|转位三和弦:105|七和弦:106|转位七和弦:108|等和弦:110|大小调式中的和弦:111|不协和和弦的解决:113|练习八:114'),
('调的关系',120,'大小调式的近关系:120|中国传统调式的近关系:123|同主音大小调式:125|同主音五声调式:126|练习九:130'),
('调的转换',133,'转调:133|离调:142|调式交替:143|移调:145|练习十:150'),
('调式变音与半音阶',158,'调式变音及其记谱:158|具有典型意义的调式变音:159|调式变音与辅助音、经过音:160|调式变音与副导音:161|调式半音阶:163|调式半音阶的写法:164|练习十一:167'),
('速度、力度与演奏法记号',170,'速度:170|力度:173|演奏法记号:174|练习十二:179'),
('装饰音与略写记号',181,'装饰音:181|略写记号:186|震音记号:186|音型反复记号:187|自由反复记号:188|段落反复记号:189|段落反复术语:190|八度记号:191|练习十三:193'),
('近现代乐理知识',196,'同中音调与重同名调:196|中古调式的合成:198|人工调式:199|半音阶的其他记谱法:200|十二音技法:201|现代记谱法:203|练习十四:209'),
('中国古代乐理知识',212,'三分损益法:212|十二律:214|八十四调:215|“之调式”与“为调式”:217|颠曾阶名体系:219|工尺谱常识:221|练习十五:223'),
('律学常识',226,'平均律与音分:226|泛音列:227|五度相生律:228|纯律:230|五度律与平均律的比较:232|三种律制大音阶的比较:233|练习十六:235')]
CN=['一','二','三','四','五','六','七','八','九','十','十一','十二','十三','十四','十五','十六']
def main():
    groups=[dict(id='publication',title='原书封面与出版信息',start_pdf=1,end_pdf=3,facsimile=True),dict(id='preface',title='前言',start_pdf=4,end_pdf=10),dict(id='contents',title='原书目录',start_pdf=11,end_pdf=16,facsimile=True)]
    for i,(title,start,raw) in enumerate(DATA,1):
        sections=[]
        for j,pair in enumerate(raw.split('|'),1):
            t,p=pair.rsplit(':',1);label=t if t.startswith('练习') else f'§{j}. {t}'
            sections.append(dict(id=f'section-{i}-{j}',title=label,plain_title=t,printed_page=int(p),pdf_page=int(p)+16))
        groups.append(dict(id=f'chapter-{i:02}',title=f'第{CN[i-1]}章 {title}',start_pdf=start+16,end_pdf=(DATA[i][1]+15 if i<16 else 252),opener_pdf=start+16,sections=sections))
    groups.extend([dict(id='appendix-1',title='附录一：常用音乐术语',start_pdf=253,end_pdf=257),dict(id='appendix-2',title='附录二：基本乐理试卷',start_pdf=258,end_pdf=284,sections=[dict(id=f'exam-{i}',title=f'试卷{CN[i-1]}',plain_title=f'试卷{CN[i-1]}',pdf_page=p+16,printed_page=p) for i,p in enumerate([242,247,251,255,259,264],1)]),dict(id='appendix-3',title='附录三：习题与试卷选答',start_pdf=285,end_pdf=308),dict(id='back-cover',title='封底',start_pdf=309,end_pdf=309,facsimile=True)])
    assert [n for g in groups for n in range(g['start_pdf'],g['end_pdf']+1)]==list(range(1,310))
    (WORK/'chapter-manifest.json').write_text(json.dumps(dict(groups=groups,pdf_pages=309,source_toc_pages=list(range(11,17))),ensure_ascii=False,indent=2),encoding='utf-8')
    print('309 pages assigned; 16 chapters; 3 appendices')
if __name__=='__main__':main()
