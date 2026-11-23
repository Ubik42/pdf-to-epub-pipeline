import json,sys,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from adler_build import load_pages
from build_epub import render_markdown
W=Path(r'D:\text\_tools\ebook-workbench\work\adler-orchestration-zh')
pages=load_pages();path=W/'review/semantic-overrides.json';s=json.loads(path.read_text(encoding='utf-8'))
blocks={b['source_id']:b for p in pages.values() for b in p['blocks']}

def restore(bid,text,boxes,include=()):
    n=int(bid[1:5]);assets=[]
    previous=s.get(bid,{})
    for j,item in enumerate(boxes):
        box,height=item if isinstance(item,tuple) else (item,1.8)
        assets.append(dict(token=f'⟦g{j}⟧',bbox=box,height_em=height,alt='原书记谱符号'))
    covered=list(include)
    region=blocks[bid]['bbox']
    for b in pages[n]['blocks']:
        if b['source_id']==bid:continue
        if b['type'] in ['image','equation']:
            cx=(b['bbox'][0]+b['bbox'][2])/2;cy=(b['bbox'][1]+b['bbox'][3])/2
            if region[0]<=cx<=region[2] and region[1]<=cy<=region[3]:covered.append(b['source_id'])
    residual=W/f'review/residual-text-v2/page-{n:04d}.json'
    if residual.exists():
        for j,b in enumerate(json.loads(residual.read_text(encoding='utf-8'))['blocks']):
            cx=(b['bbox'][0]+b['bbox'][2])/2;cy=(b['bbox'][1]+b['bbox'][3])/2
            if region[0]<=cx<=region[2] and region[1]<=cy<=region[3]:covered.append(f'p{n:04d}-gap-{j:02d}')
    markup=render_markdown(text)[0]
    if previous.get('role','').startswith('heading'):
        tag='h'+previous['role'][-1];markup=f'<{tag}>'+re.sub(r'^<p>|</p>\s*$','',markup.strip())+f'</{tag}>'
    s[bid]=dict(html=markup,inline_images=assets,include=covered,evidence='当前助手重新查看原页，正文以文字排版，只有原书记谱符号按实际位置裁切并嵌入句子。')

restore('p0041-b002','1. 记谱为⟦g0⟧或⟦g1⟧，经常被演奏为：⟦g2⟧或⟦g3⟧。',[[.258,.14,.32,.16],[.347,.14,.418,.16],[.574,.137,.64,.165],[.666,.136,.749,.165]])
restore('p0041-b005',blocks['p0041-b005']['content'].replace('♪','⟦g0⟧'),[[.262,.341,.298,.36]])
restore('p0041-b012',blocks['p0041-b012']['content'].replace(':or or','：⟦g0⟧ or ⟦g1⟧ or ⟦g2⟧。'),[[.295,.889,.313,.914],[.346,.888,.362,.914],[.396,.889,.413,.914]])
restore('p0052-b011',(blocks['p0052-b011']['content']+blocks['p0052-b012']['content']).replace('$\\phi$','⟦g0⟧').replace('标示为，','标示为⟦g1⟧，'),[[.252,.789,.269,.809],[.466,.817,.497,.833]],['p0052-b012'])
restore('p0053-b007',blocks['p0053-b007']['content'].replace('$\\uparrow\\downarrow$','⟦g0⟧'),[[.766,.896,.799,.922]])
restore('p0060-b012',blocks['p0060-b012']['content'].replace('$\\frac{1}{2}$','⟦g0⟧'),[([.805,.686,.862,.721],2.3)])
restore('p0066-b007',blocks['p0066-b007']['content'].replace('拉弦。','拉弦⟦g0⟧。'),[[.44,.252,.477,.273]])
restore('p0066-b008',blocks['p0066-b008']['content'].replace('↓ √','⟦g0⟧'),[[.335,.324,.385,.341]])
restore('p0066-b010',blocks['p0066-b010']['content']+'⟦g0⟧。',[([.444,.349,.56,.398],3.2)])
restore('p0066-b013',blocks['p0066-b013']['content'].replace('最高的音','最高的音⟦g0⟧'),[([.61,.446,.693,.486],2.8)])
restore('p0068-b004',blocks['p0068-b004']['content'].replace('$A^{6}\\left(\\frac{3}{8}\\right)$','$A^{6}$（⟦g0⟧）'),[([.174,.31,.235,.351],2.6)])
restore('p0068-b008',blocks['p0068-b008']['content'].replace('从 D $^{4}$  开始','从 D $^{4}$ ⟦g0⟧开始'),[([.161,.81,.22,.837],2)])
restore('p0092-b008',blocks['p0092-b008']['content'].replace('♀','⟦g0⟧'),[[.205,.617,.218,.632]])
restore('p0111-b002',blocks['p0111-b002']['content'].replace('波浪线（）','波浪线（⟦g0⟧）').replace('用和来','用⟦g1⟧和⟦g2⟧来'),[([.893,.328,.905,.345],1.8),([.151,.375,.164,.399],2),([.181,.373,.195,.399],2)])
restore('p0114-b010',blocks['p0114-b010']['content'].replace('$A^{2}$ ( )','$A^{2}$（⟦g0⟧）').replace('$F^{5}$ ( )','$F^{5}$（⟦g1⟧）'),[([.432,.446,.489,.469],2),([.576,.442,.629,.469],2)])
restore('p0141-b002',blocks['p0141-b002']['content'].replace('确保音型','确保⟦g0⟧音型'),[[.132,.248,.157,.27]])
restore('p0188-b005',blocks['p0188-b005']['content'].replace('$sfp, sf > p < f$','⟦g0⟧'),[[.075,.446,.231,.463]])
restore('p0221-b006',blocks['p0221-b006']['content'].replace('\\_\\_\\_\\_','⟦g0⟧'),[([.793,.678,.851,.715],2.5)])
restore('p0238-b009',blocks['p0238-b009']['content'].replace('（）','（⟦g0⟧）',1).replace('（）','（⟦g1⟧）',1).replace('（）','（⟦g2⟧）',1).replace('（）','（⟦g3⟧）',1),[([.337,.599,.397,.628],2.2),([.659,.592,.733,.624],2.4),([.777,.592,.85,.624],2.4),([.111,.644,.184,.675],2.4)])
restore('p0440-b003',blocks['p0440-b003']['content'].replace('$\\triangle =$','⟦g0⟧ =').replace('$\\phi =$','⟦g1⟧ ='),[([.478,.218,.498,.238],1.9),([.601,.215,.625,.239],1.9)])
restore('p0446-b007',blocks['p0446-b007']['content'].replace('谱号（）','谱号（⟦g0⟧）'),[[.135,.372,.149,.391]])
for bid,box in [('p0446-b016',[.232,.793,.267,.813]),('p0446-b017',[.387,.817,.42,.837]),('p0446-b018',[.348,.843,.382,.863]),('p0446-b019',[.448,.867,.482,.888]),('p0446-b020',[.188,.894,.222,.914])]:restore(bid,blocks[bid]['content']+' ⟦g0⟧',[box])
for bid,box in [('p0447-b001',[.216,.113,.235,.131]),('p0447-b002',[.395,.136,.41,.158]),('p0447-b003',[.337,.166,.398,.186]),('p0447-b004',[.657,.195,.714,.216]),('p0447-b005',[.339,.224,.398,.244])]:restore(bid,blocks[bid]['content'].replace('♀','')+' ⟦g0⟧',[box])
restore('p0458-b003',blocks['p0458-b003']['content'].replace('表示符号:)','表示符号：⟦g0⟧）'),[[.739,.126,.768,.147]])
restore('p0458-b004',blocks['p0458-b004']['content'].replace('$^{①}$','⟦g0⟧'),[([.201,.179,.333,.206],2.4)])
restore('p0461-b016','可转通通鼓：⟦g0⟧',[([.28,.887,.416,.909],2.4)])
restore('p0465-b011','一对钹：⟦g0⟧',[[.224,.521,.244,.54]])
restore('p0465-b012','吊钹：⟦g0⟧或⟦g1⟧',[[.205,.548,.229,.562],[.254,.548,.282,.562]])
restore('p0465-b013','脚踏钹：⟦g0⟧',[[.223,.571,.247,.586]])
restore('p0475-b005',blocks['p0475-b005']['content'].replace('有响弦:☐','有响弦：⟦g0⟧').replace('无响弦:☐','无响弦：⟦g1⟧'),[[.431,.297,.462,.309],[.563,.297,.594,.309]])
for bid,label,box in [('p0475-b007','1. 双音连击',[.256,.458,.283,.478]),('p0475-b008','2. 三音连击',[.262,.488,.291,.508]),('p0475-b009','3. 四音轮奏',[.263,.518,.297,.54]),('p0475-b010','4. 滚奏',[.214,.549,.347,.576])]:restore(bid,label+' ⟦g0⟧',[box])
restore('p0475-b011',blocks['p0475-b011']['content'].replace('$\\dot{\\beta}$','⟦g0⟧'),[[.268,.675,.281,.696]])
restore('p0476-b004','颤音的记谱多为：⟦g0⟧',[[.279,.239,.293,.258]])
restore('p0477-b002',blocks['p0477-b002']['content'].replace('①','⟦g0⟧').replace('②','⟦g1⟧'),[[.853,.201,.875,.218],[.264,.225,.292,.243]])
restore('p0526-b006',blocks['p0526-b006']['content'].replace('主要节奏型','主要节奏型⟦g0⟧'),[([.365,.481,.461,.506],2.4)])
restore('p0584-b008',blocks['p0584-b008']['content'].replace('记谱为的','记谱为⟦g0⟧的')+blocks['p0585-b001']['content'],[([.465,.882,.521,.914],2.5)],['p0585-b001'])
restore('p0587-b002',blocks['p0587-b002']['content']+blocks['p0588-b001']['content'].replace('♩ ♩ ♩','⟦g0⟧'),[[.695,.152,.746,.171]],['p0588-b001']);s['p0587-b002']['inline_images'][0]['page']=588
restore('p0609-b003',(blocks['p0609-b003']['content']+blocks['p0610-b002']['content']).replace(':H 表示','：⟦g0⟧表示').replace('用 7 来','用⟦g1⟧来').replace('N$^{7}$','⟦g2⟧',1).replace('N$^{7}$','⟦g3⟧',1),[[.402,.907,.424,.922],[.226,.111,.244,.125],[.598,.109,.623,.124],[.521,.155,.547,.17]],['p0610-b002'])
for a in s['p0609-b003']['inline_images'][1:]:a['page']=610
restore('p0610-b004',blocks['p0610-b004']['content'].replace('$\\overline{\\mathrm{P}}$','⟦g0⟧').replace('$\\overline{\\mathrm{S}}$','⟦g1⟧'),[[.592,.882,.61,.895],[.802,.882,.819,.895]])
s['p0610-b004']['html']='<aside class="note">'+s['p0610-b004']['html']+'</aside>'
text=blocks['p0653-b006']['content']
for j in range(4):text=text.replace('音域为:','音域为：⟦g'+str(j)+'⟧',1)
restore('p0653-b006',text,[([.578,.365,.697,.398],2.4),([.115,.399,.232,.436],2.6),([.55,.451,.669,.485],2.4),([.16,.484,.274,.517],2.4)])
# Include the source's next-page clause in the restored paragraph.
s['p0053-b007']['html']=s['p0053-b007']['html'].replace('</p>',render_markdown(blocks['p0054-b001']['content'])[0].strip()[3:-4]+'</p>')
s['p0053-b007']['include'].append('p0054-b001')
path.write_text(json.dumps(s,ensure_ascii=False,indent=2),encoding='utf-8')
print('行内符号已恢复')
