"""Reflow Chinese prose; preserve score, math and uncertain regions as scans."""
from pathlib import Path
import json,hashlib,html,re,uuid,mimetypes,zipfile
from collections import Counter
from PIL import Image
from ebooklib import epub
from lxml import etree
from build_epub import render_markdown
ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'work/basic-music-theory-yan-tong'
E=html.escape
CSS='''
body{font-family:"Noto Serif SC","SimSun",serif;line-height:1.8;margin:0 auto;padding:0 5%;max-width:44em;color:inherit}
h1,h2,h3{font-family:"Microsoft YaHei","Noto Sans CJK SC",sans-serif;line-height:1.4;break-after:avoid;page-break-after:avoid}
h1{font-size:1.9em;font-weight:700;margin:1.9em 0 1.3em;padding:.4em 0 .65em;border-bottom:4px solid #c66b36}
h2{font-size:1.42em;font-weight:700;margin:2em 0 .8em;padding:.12em 0 .12em .6em;border-left:4px solid #39758e}
h3{font-size:1.16em;font-weight:600;margin:1.3em 0 .55em}
p{margin:.55em 0;text-indent:2em;text-align:justify;overflow-wrap:break-word}
a{color:inherit}img{max-width:100%;height:auto}figure{margin:1.1em 0;text-align:center;break-inside:avoid;page-break-inside:avoid}
figure img{display:block;margin:auto;height:auto;background:#fff}figcaption{font-size:.88em;line-height:1.5;text-align:left}
.edition p,.note p,.definition p,.mnemonic p,.exercise p{ text-indent:0 }
.edition{margin:2em 0}.edition h1{border:0}.example{font-family:sans-serif;font-weight:600;text-indent:0;margin:1.2em 0 .5em;color:#39758e}
.note{font-size:.9em;border-top:1px solid #9a9a9a;margin:1em 0;padding:.5em 0}
.definition{margin:1em 0;padding:.65em .8em;border:1px solid #9eb0b6;background:rgba(91,131,147,.07);border-radius:.2em}
.mnemonic{margin:1.1em 0;padding:.65em .8em;border-top:1px solid #c66b36;border-bottom:1px solid #c66b36;text-align:center;line-height:1.95}
.mnemonic p{text-align:center}.exercise{margin:1em 0}.exercise-heading{margin-top:2.2em;border-left-color:#c66b36}.answer-heading{border-left-color:#748958}
.wide-score{overflow-x:auto;text-align:left;max-width:100%;break-inside:auto}.wide-score img{margin:0}.notation-grid{table-layout:fixed}.notation-grid td{text-align:center;padding:.4em .15em}.toc-entry{text-indent:0;margin:.5em 0;padding-left:.5em}.math-inline{white-space:nowrap}.math-display{text-align:center;margin:1em 0;overflow-wrap:anywhere}
.source-symbol{display:inline;height:1.1em;width:auto;max-width:none;vertical-align:middle}
table{border-collapse:collapse;width:100%;font-size:.94em;margin:1em 0;break-inside:auto}td,th{border:1px solid #9a9a9a;padding:.45em .5em;text-align:left;vertical-align:top;overflow-wrap:anywhere}th{font-family:sans-serif;background:rgba(91,131,147,.08)}tr{break-inside:avoid}
'''
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def norm(t):return re.sub(r'[\s\W_]+','',t)
def load_pages():
    source=read(WORK/'source-inventory.json');pages={}
    for f in sorted((WORK/'extraction/structured').glob('pages-*')):
        if not (f/'complete.json').exists():continue
        assert read(f/'complete.json')['source_sha256']==source['sha256']
        for p in read(f/'structured_content.json')['pages']:
            n=p['page_idx']+1;assert n not in pages
            for i,b in enumerate(p['blocks']):b['source_id']=f'p{n:04d}-b{i:03d}'
            pages[n]=p
    return pages
class Builder:
    def __init__(self):
        self.book=epub.EpubBook();self.images={};self.account=[];self.page_links=[];self.headings=[];self.sources=[];self.decisions=read(WORK/'review/editorial-decisions.json');self.native=read(WORK/'review/native-tables.json')
        source=read(WORK/'source-inventory.json')
        self.book.set_identifier('urn:uuid:'+str(uuid.uuid5(uuid.NAMESPACE_URL,'basic-music-theory:'+source['sha256'])))
        self.book.set_title('基本乐理教程（第二版修订本）');self.book.set_language('zh-CN')
        for i,name in enumerate(['晏成佺','童忠良'],1):self.book.add_author(name,uid=f'author-{i}')
        self.book.add_metadata('DC','publisher','人民音乐出版社');self.book.add_metadata('DC','date','2006-05')
        self.book.add_metadata('DC','source','urn:isbn:9787103030202')
        self.book.add_metadata('DC','description','2006年第二版修订本。晏成佺、童忠良著。包含16章、各章练习、3个附录及6套试卷。中文正文重排，谱例保留原书图形。')
        self.book.add_item(epub.EpubItem(uid='book-style',file_name='styles/book.css',media_type='text/css',content=CSS.encode()))
        (WORK/'assets').mkdir(exist_ok=True)
        with Image.open(WORK/'source-scans/page-0001.png') as im:
            im.convert('RGB').save(WORK/'assets/cover.jpg',quality=95)
        self.book.set_cover('images/cover.jpg',(WORK/'assets/cover.jpg').read_bytes());self.book.get_item_with_id('cover').is_linear=True
    def image(self,p):
        p=p.resolve()
        if p not in self.images:
            data=p.read_bytes();name='images/'+hashlib.sha256(data).hexdigest()[:24]+p.suffix.lower()
            if name not in self.images.values():self.book.add_item(epub.EpubItem(uid='image-'+str(len(self.images)),file_name=name,media_type=mimetypes.guess_type(p.name)[0],content=data))
            self.images[p]=name
        return '../'+self.images[p]
    def crop(self,n,bid,box):
        folder=WORK/'figure-crops-revised';folder.mkdir(exist_ok=True);p=folder/(bid+'-'+hashlib.sha256(json.dumps(box).encode()).hexdigest()[:8]+'.png')
        if not p.exists():
            with Image.open(WORK/f'source-scans/page-{n:04d}.png') as im:
                w,h=im.size;a,b,c,d=box
                cropped=im.crop((max(0,int((a-.004)*w)),max(0,int((b-.003)*h)),min(w,int((c+.004)*w)),min(h,int((d+.003)*h))))
                if bid in self.decisions.get('rotate_figures',{}):cropped=cropped.rotate(self.decisions['rotate_figures'][bid],expand=True)
                cropped.save(p)
        return self.image(p)
    def doc(self,name,title,body):
        d=epub.EpubHtml(uid=name[:-6],title=title,file_name='text/'+name,lang='zh-CN');d.content=body
        d.add_link(href='../styles/book.css',rel='stylesheet',type='text/css')
        if '<math' in body:d.properties.append('mathml')
        self.book.add_item(d);return d
    def figure(self,n,bid,box,source,alt):
        width=min(100,max(5,(box[2]-box[0])*125))
        if bid.startswith('p0047-b000'):
            url=self.crop(n,bid,box)
            source_path=next(p for p,v in self.images.items() if v==url[3:])
            markup=f'<figure id="{bid}"><img src="{url}" style="width:100%" alt="例3-4：音列分组、钢琴键盘、简谱与五线谱对照" /></figure>'
            with Image.open(source_path) as im:
                w,h=im.size
                for j,(a,z) in enumerate([(0,.42),(.33,.75),(.66,1)]):
                    detail=source_path.with_name(source_path.stem+f'-detail-{j}.png')
                    im.crop((int(a*w),0,int(z*w),h)).save(detail)
                    markup+=f'<figure id="{bid}-detail-{j}"><img src="{self.image(detail)}" style="width:100%" alt="例3-4：{["左","中","右"][j]}段细节，保留相邻音区的重叠范围" /></figure>'
            return markup
        return f'<figure id="{bid}"><img src="{self.crop(n,bid,box)}" style="width:{width:.1f}%" alt="{E(alt)}" /></figure>'
    def group(self,g,pages):
        name=g['id']+'.xhtml';source='source-'+name;body=['<h1 id="chapter-title">'+E(g['title'])+'</h1>'];nav=[];used=set();last=None
        for n in range(g['start_pdf'],g['end_pdf']+1):
            label=f'原书第{n-16}页' if 17<=n<=308 else f'PDF第{n}页'
            self.page_links.append(epub.Link('text/'+name+f'#pdf-{n:04d}',label,'pdf-'+str(n)))
            marker=f'<span epub:type="pagebreak" role="doc-pagebreak" id="pdf-{n:04d}" aria-label="{label}"></span>';body.append(marker);mi=len(body)-1
            blocks=[dict(b) for b in pages[n]['blocks']]
            corrections_path=WORK/'review/source-corrections.json'
            for correction in read(corrections_path) if corrections_path.exists() else []:
                for b in blocks:
                    if b['source_id']==correction['id']:
                        assert b.get('content','')==correction['before']
                        b['content']=correction['after']
            for b in blocks:
                bid=b['source_id']
                if bid in self.decisions.get('manual_text',{}):b['content']=self.decisions['manual_text'][bid]
                for before,after in self.decisions.get('text_replacements',{}).get(bid,[]):b['content']=b.get('content','').replace(before,after)
                if bid in self.decisions['force_source_crop']:b['force_crop']=True
            for region in self.decisions.get('figure_regions',[]):
                if region.get('pdf_page',region.get('page'))==n:
                    for b in blocks:
                        if b['source_id']==region.get('start',region.get('start_id')):b['display_bbox']=region['bbox'];b['force_crop']=True
                        elif b['source_id'] in region['members']:b['merged_member']=True
            for b in list(blocks):
                for j,c in enumerate(b.get('captions',[])+b.get('footnotes',[])):
                    if c.get('content') and c.get('bbox'):blocks.append({**c,'type':'image_caption','source_id':b['source_id']+f'-caption-{j:02d}'})
            residual=WORK/f'review/residual-text-v2/page-{n:04d}.json'
            if residual.exists():
                for j,b in enumerate(read(residual)['blocks']):blocks.append({**b,'type':'residual','source_id':f'p{n:04d}-gap-{j:02d}'})
            for region in self.decisions.get('figure_regions',[]):
                if region.get('pdf_page',region.get('page'))==n:
                    for b in blocks:
                        if b['source_id']==region.get('start',region.get('start_id')):b['display_bbox']=region['bbox'];b['force_crop']=True
                        elif b['source_id'] in region['members']:b['merged_member']=True
            # Attach clipped staff/bracket edges back to their original diagram.
            # A detached edge would lose its relation to the example.
            for gap in [b for b in blocks if b.get('status')=='unclaimed_ink_source_crop']:
                a,c,z,t=gap['bbox'];candidates=[]
                for parent in blocks:
                    if parent.get('merged_member'):continue
                    if parent['type'] in {'residual','page_number','header','footer','doc_title','paragraph_title'}:continue
                    box=parent.get('display_bbox',parent['bbox']);x,y,r,s=box
                    dx=max(x-z,a-r,0);dy=max(y-t,c-s,0)
                    if parent['type'] in {'image','chart','table','equation'} or (parent.get('force_crop') and not re.match(r'^例\s*\d',parent.get('content',''))):
                        if (dx*dx+dy*dy)**.5<.026:candidates.append((dx+dy,parent))
                if candidates:
                    parent=min(candidates,key=lambda v:v[0])[1];x,y,r,s=parent.get('display_bbox',parent['bbox'])
                    parent['display_bbox']=[min(a,x),min(c,y),max(z,r),max(t,s)];parent['force_crop']=True;gap['merged_member']=True
            for fragment in blocks:
                if fragment.get('merged_member') or fragment.get('display_bbox') or fragment['type'] not in {'text','image_caption','residual'}:continue
                if len(re.findall(r'[\u3400-\u9fff]',fragment.get('content','')))>20:continue
                a,y,z,t=fragment['bbox']
                for parent in blocks:
                    if parent is fragment or parent.get('merged_member') or (parent['type'] not in {'image','chart','table'} and not parent.get('display_bbox')):continue
                    x,b,r,v=parent.get('display_bbox',parent['bbox'])
                    if x-.003<=a and b-.003<=y and z<=r+.003 and t<=v+.003:
                        fragment['merged_member']=True;break
            # Example notation has spatial meaning even when OCR labels it text.
            blocks.sort(key=lambda b:(self.decisions.get('order_y',{}).get(b['source_id'],b['bbox'][1]),b['bbox'][0]))
            score=False
            for b in blocks:
                text=b.get('content','').strip();box=b['bbox'];kind=b['type'];bid=b['source_id'];action='rendered'
                record=dict(id=bid,pdf_page=n,type=kind,bbox=box,content=text,action=action);self.account.append(record)
                if any(pair[1]==bid for pair in self.decisions['join_paragraphs']):kind='text'
                if bid in self.decisions.get('subheadings',[]) or re.fullmatch(r'[一二三四五六七八九十]+[、.．].{1,60}[（(]\d+分[）)]',text):kind='paragraph_title'
                if b.get('merged_member'):
                    record['action']='merged_into_original_figure';continue
                if g['id']=='publication' and n==1:
                    record['action']='cover_already_packaged';continue
                if g['id']=='contents':
                    record['action']='reconstructed_printed_contents';continue
                if g.get('facsimile'):
                    record['action']='original_page_facsimile';continue
                if kind in {'doc_title','paragraph_title'} and norm(text)==norm(g['title']):
                    record['action']='duplicate_group_heading';continue
                if kind=='page_number' or (kind in {'header','footer'} and not re.match(r'^例\s*\d',text) and (box[3]<.105 or box[1]>.93)):
                    record['action']='running_matter_in_source';continue
                if (n==g.get('opener_pdf') or g['id'].startswith('appendix')) and re.match(r'^(第[一二三四五六七八九十]+章|附录[一二三])',text):
                    record['action']='chapter_heading';continue
                match=next((s for s in g.get('sections',[]) if s['id'] not in used and s['pdf_page']==n and (norm(text).endswith(norm(s['plain_title'])) or (kind in {'paragraph_title','doc_title'} and norm(s['plain_title']) in norm(text)))),None)
                if match:
                    body.append(f'<h2 class="{"exercise-heading" if match["title"].startswith("练习") else "section-heading"}" id="{match["id"]}">{E(match["title"])}</h2>');used.add(match['id']);nav.append(epub.Link('text/'+name+'#'+match['id'],match['title'],match['id']))
                    record['action']='printed_section_heading';self.headings.append(dict(id=bid,pdf_page=n,title=match['title']));score=False;last=None;continue
                if bid in self.native:
                    markup=self.native[bid]
                    body.append(f'<div id="{bid}">{markup}</div>')
                    for tid,tt in re.findall(r'<h2[^>]* id="([^"]+)">([^<]+)</h2>',markup):nav.append(epub.Link('text/'+name+'#'+tid,tt,tid))
                    record['action']='verified_native_table';last=None;continue
                if kind=='residual' and b.get('force_crop'):
                    body.append(self.figure(n,bid+'-expanded',b['display_bbox'],source,'谱例、公式或记号'));record['action']='verified_combined_source_region';last=None;continue
                if kind=='residual':
                    width=min(100,max(5,(box[2]-box[0])*125));url=self.image(WORK/b['image_source'])
                    body.append(f'<figure id="{bid}"><img src="{url}" style="width:{width:.1f}%" alt="谱例或原书记号" /></figure>');record['action']='omitted_region_source_crop';last=None;continue
                if bid in self.decisions.get('split_figures',{}):
                    for j,part in enumerate(self.decisions['split_figures'][bid]):
                        if 'title' in part:
                            aid=bid+'-part-'+str(j);body.append(f'<h2 class="answer-heading" id="{aid}">{E(part["title"])}</h2>');nav.append(epub.Link('text/'+name+'#'+aid,part['title'],aid))
                        else:body.append(self.figure(n,bid+'-part-'+str(j),part['bbox'],source,'谱例、公式或记号'))
                    record['action']='verified_split_figure_and_heading';last=None;continue
                if re.match(r'^例\s*\d+\s*[-—－]',text):
                    body.append(f'<p class="example" id="{bid}">{E(text)}</p>');record['action']='example_label';score=True;last=None;continue
                if g['id']=='appendix-3' and re.fullmatch(r'(练习[一二三四五六七八九十]+|试卷一)',text):
                    aid=bid+'-answer';body.append(f'<h2 class="answer-heading" id="{aid}">{E(text)}</h2>');nav.append(epub.Link('text/'+name+'#'+aid,text,aid));record['action']='answer_heading';score=False;last=None;continue
                cjk=len(re.findall(r'[\u3400-\u9fff]',text))
                prose=box[2]-box[0]>.61 and cjk>=25
                if prose:score=False
                allowed=bid in self.decisions['allow_math'] or bid in self.decisions.get('manual_text',{}) or g['id']=='publication'
                for symbol in self.decisions.get('inline_source_symbols',{}).get(bid,[]):
                    url=self.crop(n,bid+'-symbol-'+symbol['token'],symbol['bbox'])
                    height=f' style="height:{symbol["height"]}em"' if 'height' in symbol else ''
                    text=text.replace('{{'+symbol['token']+'}}',f'<img class="source-symbol"{height} src="{url}" alt="{E(symbol["alt"])}" />')
                crop=b.get('force_crop') or kind in {'image','chart','table','equation'} or not text or len(text)>1200 or bool(re.search(r'(.{1,10})\1{15,}',text)) or ('$' in text and not allowed) or (not allowed and bool(re.search(r'[♯♭♮♩♪♫♬]',text))) or (score and not prose and not allowed) or (not allowed and kind in {'text','image_caption'} and cjk<8)
                if bid in self.decisions.get('subheadings',[]):crop=False
                if kind in {'doc_title','paragraph_title'} and cjk>=2 and '$' not in text and not b.get('force_crop'):crop=False
                if bid in self.decisions.get('manual_text',{}) and kind=='equation':kind='text'
                if allowed and kind=='equation' and not b.get('force_crop'):crop=False;text='$$\n'+text+'\n$$'
                if crop:
                    body.append(self.figure(n,bid+('-expanded' if b.get('force_crop') else ''),b.get('display_bbox',box),source,'谱例、公式或记号'));record['action']='original_pixel_figure';last=None;continue
                if kind=='page_footnote':
                    body.append(f'<aside class="note" epub:type="footnote" role="doc-footnote" id="note-{bid}">{render_markdown(text)[0]}</aside>');record['action']='footnote';last=None;continue
                if kind in {'doc_title','paragraph_title'}:
                    title=re.sub(r'(?<=[\u3400-\u9fff])\s+(?=[\u3400-\u9fff])','',text)
                    title_markup=render_markdown(title)[0].strip();title_markup=re.sub(r'^<p>|</p>$','',title_markup)
                    body.append(f'<h3 id="{bid}">{title_markup}</h3>');last=None
                else:
                    markup=render_markdown(text)[0]
                    explicit=any(pair[1]==bid and last and pair[0]==last.get('bid') for pair in self.decisions['join_paragraphs'])
                    continuation=explicit or bool(last and last['page']==n-1 and box[1]<.17 and last['bbox'][3]>.8 and not re.search(r'[。！？；：.!?;:]\s*[”）)]?$',last['text']))
                    if continuation and markup.startswith('<p>') and markup.count('<p>')==1 and bool(re.search(r'</p>\s*</div>$',body[last['index']])):
                        body[last['index']]=re.sub(r'</p>\s*</div>$','',body[last['index']])+marker+f'<span id="{bid}"></span>'+re.sub(r'</p>\s*$','',markup[3:])+'</p></div>';body[mi]='';record['action']='merged_page_continuation';last.update(page=n,text=text,bbox=box,bid=bid)
                    else:
                        role=next((role for role,ids in self.decisions['roles'].items() if bid in ids),'exercise' if re.match(r'^([（(][一二三四五六七八九十]+[）)]|[一二三四五六七八九十]+、)',text) else '')
                        body.append(f'<div class="{role}" id="{bid}">{markup}</div>');last=dict(index=len(body)-1,page=n,text=text,bbox=box,bid=bid) if prose or any(pair[0]==bid for pair in self.decisions['join_paragraphs']) else None
            if g.get('facsimile') and n!=1:
                body.append(f'<figure><img src="{self.image(WORK/f"source-scans/page-{n:04d}.png")}" alt="{label}原始扫描" /></figure>')

        if g['id']=='contents':
            for chapter in read(WORK/'chapter-manifest.json')['groups']:
                if not chapter['id'].startswith(('chapter-','appendix-')):continue
                target=chapter['id']+'.xhtml'
                body.append(f'<h2><a href="{target}#chapter-title">{E(chapter["title"])}</a></h2>')
                for section in chapter.get('sections',[]):
                    body.append(f'<p class="toc-entry"><a href="{target}#{section["id"]}">{E(section["title"])}</a> · {section["printed_page"]}</p>')
        for section in g.get('sections',[]):
            if section['id'] not in used:raise ValueError('Unmatched printed heading '+section['title'])
        if g['id']=='chapter-03':
            start=next(i for i,x in enumerate(body) if 'id="pdf-0047"' in x)
            end=next(i for i,x in enumerate(body) if 'id="pdf-0048"' in x)
            foldout=body[start:end];del body[start:end]
            target=next(i for i,x in enumerate(body) if 'id="section-3-3"' in x)
            body[target:target]=foldout
        main=self.doc(name,g['title'],'\n'.join(body));return main,nav

def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--partial',action='store_true');args=p.parse_args()
    pages=load_pages();manifest=read(WORK/'chapter-manifest.json');(WORK/'exports').mkdir(exist_ok=True);(WORK/'review').mkdir(exist_ok=True)
    if not args.partial:assert set(pages)==set(range(1,310))
    reading=[json.loads(line) for line in (WORK/'review/reading-progress.jsonl').read_text('utf-8').splitlines() if line]
    assert set(n for entry in reading if entry['text_read'] for n in range(entry['source_pages'][0],entry['source_pages'][1]+1))==set(range(1,310))
    b=Builder();edition=b.doc('edition.xhtml','书名与版本','<div class="edition"><h1>基本乐理教程</h1><p>第二版（修订本）</p><p>晏成佺、童忠良 著</p><p>人民音乐出版社 · 2006年5月</p><p>ISBN：7-103-03020-0</p></div>')
    docs=[edition];nav=[epub.Link('cover.xhtml','封面','cover-navigation'),edition];groups=[]
    for g in manifest['groups']:
        if not all(n in pages for n in range(g['start_pdf'],g['end_pdf']+1)):
            if args.partial:continue
            raise ValueError('Missing group '+g['id'])
        item,children=b.group(g,pages);docs.append(item);nav.append((item,tuple(children)) if children else item);groups.append(g['id'])
    b.book.toc=tuple(nav);b.book.spine=['cover','nav',*docs]
    b.book.add_item(epub.EpubNav());b.book.add_item(epub.EpubNcx());out=WORK/'exports'/('preview.epub' if args.partial else '基本乐理教程（第二版修订本）--晏成佺、童忠良.epub')
    epub.write_epub(str(out),b.book,{'epub3_pages':False});pending=out.with_suffix('.pending.epub')
    with zipfile.ZipFile(out) as z,zipfile.ZipFile(pending,'w') as z2:
        for entry in z.infolist():
            data=z.read(entry.filename)
            if entry.filename=='EPUB/nav.xhtml':
                root=etree.fromstring(data);ns='http://www.w3.org/1999/xhtml';ens='http://www.idpf.org/2007/ops'
                element=etree.SubElement(root.find('{'+ns+'}body'),'{'+ns+'}nav',{'{'+ens+'}type':'page-list','id':'source-pages','hidden':'hidden'});etree.SubElement(element,'{'+ns+'}h2').text='原书页码';ol=etree.SubElement(element,'{'+ns+'}ol')
                for link in b.page_links:etree.SubElement(etree.SubElement(ol,'{'+ns+'}li'),'{'+ns+'}a',href=link.href).text=link.title
                data=etree.tostring(root,encoding='utf-8',xml_declaration=True)
            z2.writestr(entry,data)
    pending.replace(out)
    for item in b.book.get_items():
        if item.file_name.startswith(('text/','styles/','images/')):
            dest=WORK/'temp/epub-preview'/item.file_name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(item.get_content())
    report=dict(candidate=str(out),partial=args.partial,groups=groups,pages_available=len(pages),page_navigation_entries=len(b.page_links),images=len(b.images),blocks_accounted=len(b.account),actions=dict(Counter(a['action'] for a in b.account)),bytes=out.stat().st_size,full_word_by_word_source_proofread=True,reader_verified=False)
    for name,data in [('preview-build' if args.partial else 'build',report),('block-accounting',b.account),('headings',b.headings)]:
        (WORK/f'review/{name}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
