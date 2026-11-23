"""Reflowable Adler textbook, native-pixel scores, and complete source companions."""
from pathlib import Path
import argparse, hashlib, html, json, mimetypes,re,uuid,zipfile
from collections import Counter
from PIL import Image
from ebooklib import epub
from lxml import etree
from build_epub import render_markdown

ROOT=Path(__file__).resolve().parents[1];WORK=ROOT/'work/adler-orchestration-zh'
E=html.escape
CSS='''
body{font-family:serif;line-height:1.8;margin:0 auto;padding:0 4%;max-width:48em;color:inherit}
h1{font-family:sans-serif;font-size:1.65em;line-height:1.4;margin:1.6em 0 1.2em}
h2{font-family:sans-serif;font-size:1.25em;line-height:1.45;margin:1.8em 0 .65em;padding-bottom:.3em;border-bottom:1px solid #888}
h3{font-size:1.08em;line-height:1.5;margin:1.3em 0 .5em}
h1,h2,h3{break-after:avoid;page-break-after:avoid}
p{margin:.4em 0;text-indent:2em;text-align:left;overflow-wrap:break-word}
a{color:inherit}img{max-width:100%;height:auto}figure{margin:1em 0;text-align:center}
figure img{display:block;margin:auto;max-height:80vh;object-fit:contain}figcaption{font-size:.88em;line-height:1.6;text-align:left;margin-top:.5em}
figcaption p,.edition p,.note p,.caption p,.part,.residual p{ text-indent:0 }
.caption{margin:1.1em 0 .5em;font-size:.93em}.caption p{margin:.25em 0}
.note{font-size:.88em;line-height:1.6;border-top:1px solid #aaa;padding-top:.5em;margin-top:1em}
.part{font-family:sans-serif;font-size:1.1em;margin:1.5em 0 .7em;border-bottom:2px solid #777;padding-bottom:.5em}
.residual{margin:.45em 0;text-align:left}.residual img{display:block;height:auto}
.source-scan img{width:100%;max-height:80vh;object-fit:contain}.source-scan{margin:1.5em 0}.source-scan h2{font-size:1em}
.source-scan p{text-indent:0}.math-display{overflow-x:auto;text-align:center}.math-source{white-space:pre-wrap}
ul,ol{padding-left:1.5em}li{margin:.3em 0}li p{text-indent:0}table{border-collapse:collapse;font-size:.9em;max-width:100%}
td,th{border:1px solid #999;padding:.35em}.edition{line-height:1.65}
'''

def read(path):return json.loads(path.read_text(encoding='utf-8'))
def norm(text):return re.sub(r'[\s\W_]+','',text)
def printed_page(n):
    if n in [813,814]:return n-217
    if 19<=n<=556:return n-16
    if n>=563:return n-(18 if 616<=n<=703 else 20)
    return None

def load_pages():
    source=read(WORK/'source-inventory.json');pages={}
    for folder in sorted((WORK/'extraction/structured').glob('pages-*')):
        if not (folder/'complete.json').is_file():continue
        assert read(folder/'complete.json')['source_sha256']==source['sha256']
        for page in read(folder/'structured_content.json')['pages']:
            n=page['page_idx']+1
            if n in pages:raise ValueError(f'Duplicate source page {n}')
            page['folder']=folder
            for i,b in enumerate(page['blocks']):b['source_id']=f'p{n:04d}-b{i:03d}'
            pages[n]=page
    supplement=WORK/'extraction/supplement-596-597'
    if (supplement/'source.json').exists():
        evidence=read(supplement/'source.json')
        assert hashlib.file_digest(Path(evidence['pdf']).open('rb'),'sha256').hexdigest()==evidence['sha256']
        for i,page in enumerate(read(supplement/'structured_content.json')['pages']):
            n=813+i;page['folder']=supplement;page['supplement_pdf_page']=page['page_idx']+1
            for j,b in enumerate(page['blocks']):b['source_id']=f'p{n:04d}-b{j:03d}'
            pages[n]=page
    return pages

class Builder:
    def __init__(self,pages,include_source_comparison=False):
        self.pages=pages;self.book=epub.EpubBook();self.images={};self.account=[];self.headings=[];self.page_links=[];self.source_spine=[]
        self.source=read(WORK/'source-inventory.json')
        self.include_source_comparison=include_source_comparison
        override_path=WORK/'review/semantic-overrides.json'
        self.semantic=read(override_path) if override_path.exists() else {}
        self.source_blocks={b['source_id']:b for page in pages.values() for b in page['blocks']}
        for page in pages.values():
            for parent in page['blocks']:
                for j,child in enumerate(parent.get('captions',[])+parent.get('footnotes',[])):
                    self.source_blocks[parent['source_id']+f'-caption-{j:02d}']=child
        self.joined_members={member for override in self.semantic.values() for member in override.get('join',[])}
        self.joined_members.update(member for override in self.semantic.values() for member in override.get('include',[]))
        self.book.set_identifier('urn:uuid:'+str(uuid.uuid5(uuid.NAMESPACE_URL,'adler-orchestration:'+self.source['sha256'])))
        self.book.set_title('配器法教程（第三版·上下册·自制EPUB校对稿）')
        self.book.set_language('zh-CN');self.book.add_author('塞缪尔·阿德勒（Samuel Adler）')
        for i,name in enumerate(['金平','郭小虎','张翅','王璠','黄蕾','柴扉','张睿博','孙萌'],1):self.book.add_author(name,role='trl',uid=f'translator-{i}')
        self.book.add_metadata('DC','publisher','中央音乐学院出版社')
        self.book.add_metadata('DC','date','2010-05');self.book.add_metadata('DC','source','urn:isbn:9787810963473')
        self.book.add_metadata('DC','description','中文第三版上下册合卷。正文按章重排，谱例及特殊记谱符号保留扫描原图，原书第596、597页由同版下册补齐。')
        stylesheet=WORK/'assets/book-revision.css'
        self.book.add_item(epub.EpubItem(uid='book-style',file_name='styles/book.css',media_type='text/css',content=stylesheet.read_bytes() if stylesheet.exists() else CSS.encode()))
        for font in sorted((WORK/'assets/fonts').glob('Adler*.ttf')):
            self.book.add_item(epub.EpubItem(uid=font.stem,file_name='fonts/'+font.name,media_type='font/ttf',content=font.read_bytes()))
        for license_file in sorted((WORK/'assets/fonts').glob('*-OFL.txt')):
            self.book.add_item(epub.EpubItem(uid=license_file.stem,file_name='fonts/'+license_file.name,media_type='text/plain',content=license_file.read_bytes()))
        (WORK/'assets').mkdir(exist_ok=True)
        with Image.open(WORK/'source-scans/page-0001.png') as cover:
            cover=cover.convert('RGB');cover.thumbnail((1800,2600));cover.save(WORK/'assets/cover.jpg',quality=94)
        self.book.set_cover('images/cover.jpg',(WORK/'assets/cover.jpg').read_bytes())
        self.book.get_item_with_id('cover').is_linear=True

    def image(self,path):
        path=path.resolve()
        if path not in self.images:
            data=path.read_bytes();name='images/'+hashlib.sha256(data).hexdigest()[:24]+path.suffix.lower()
            self.book.add_item(epub.EpubItem(uid='image-'+str(len(self.images)),file_name=name,media_type=mimetypes.guess_type(path.name)[0],content=data))
            self.images[path]=name
        return '../'+self.images[path]

    def doc(self,name,title,body):
        item=epub.EpubHtml(uid=name[:-6],title=title,file_name='text/'+name,lang='zh-CN');item.content=body
        item.add_link(href='../styles/book.css',rel='stylesheet',type='text/css')
        if '<math' in body:item.properties.append('mathml')
        self.book.add_item(item);return item

    def body(self,text):
        lines=text.splitlines()
        if re.match(r'^\s*(?:\d+[.．、]|[a-d][.]|[•·]|\\-)',text):
            rendered=[]
            for line in lines:
                match=re.match(r'^\s*(\d+[.．、]|[a-z][.]|[•·]|\\-)\s*(.*)',line)
                if match:
                    label,content=match.groups();level='1' if label[0].isdigit() else '2' if label[0].isalpha() else '3'
                    label='•' if label=='\\-' else label
                    content=render_markdown(content)[0].strip()
                    if content.startswith('<p>') and content.endswith('</p>'):content=content[3:-4]
                    rendered.append(f'<p class="list-item list-level-{level}"><span class="list-label">{E(label)}</span>{content}</p>')
                elif line.strip():
                    content=render_markdown(line)[0]
                    rendered.append('<div class="list-continuation">'+content+'</div>')
            return ''.join(rendered)
        return render_markdown(text)[0].strip()

    def crop(self,n,bid,bbox,padding=.004):
        folder=WORK/'figure-crops-v2';folder.mkdir(exist_ok=True);path=folder/(bid+'-'+hashlib.sha256(repr((bbox,padding)).encode()).hexdigest()[:10]+'.png')
        if not path.exists():
            with Image.open(WORK/f'source-scans/page-{n:04d}.png') as im:
                w,h=im.size;a,b,c,d=bbox
                im.crop((max(0,int((a-padding)*w)),max(0,int((b-padding)*h)),min(w,int((c+padding)*w)),min(h,int((d+padding)*h)))).save(path)
        return self.image(path)

    def group(self,g):
        name=g['id']+'.xhtml';source_name='source-'+name;first,last=g['start_pdf'],g['end_pdf']
        body=[];children=[];used=set();last_prose=None;reading_materials=False
        if g.get('part'):body.append('<div class="part">'+E(g['part'])+'</div>')
        body.append('<h1 id="chapter-title">'+E(g['title'])+'</h1>')
        section_targets={s['id']:None for s in g.get('sections',[])}
        page_order=list(range(first,last+1))
        if 615 in page_order and 813 in self.pages and 814 in self.pages:
            position=page_order.index(615)+1;page_order[position:position]=[813,814]
        for n in page_order:
            page=self.pages[n];blocks=[dict(b) for b in page['blocks']]
            if n==446:
                first_heading=next(b for b in blocks if b['source_id']=='p0446-b009')
                second_heading=next(b for b in blocks if b['source_id']=='p0446-b010')
                first_heading['content']+=' '+second_heading['content']
                second_heading['combined_heading_member']=True
            # Model attachment guesses are not reading order. Child text keeps
            # its own original position, including headings attached to images.
            for parent in list(blocks):
                for j,child in enumerate(parent.get('captions',[])+parent.get('footnotes',[])):
                    if child.get('content') and child.get('bbox'):
                        blocks.append({**child,'type':'image_caption','source_id':parent['source_id']+f'-caption-{j:02d}'})
            if n==23:
                # Visually verified instrument-family plate: relative sizes and
                # labels are part of its meaning and must stay in one picture.
                plate_images=[b for b in blocks if b['type']=='image']
                plate_ids={b['source_id'] for b in plate_images}
                for b in blocks:
                    if b['source_id']==plate_images[0]['source_id']:
                        b['display_bbox']=[.21,.273,.847,.574]
                    elif b['source_id'] in plate_ids or any(b['source_id'].startswith(key+'-caption-') for key in plate_ids):
                        b['combined_member']=True
            residual_path=WORK/f'review/residual-text-v2/page-{n:04d}.json'
            residuals=read(residual_path)['blocks'] if residual_path.exists() else []
            for j,b in enumerate(residuals):blocks.append({**b,'type':'residual','source_id':f'p{n:04d}-gap-{j:02d}'})
            correction_path=WORK/'review/source-corrections.json'
            corrections=read(correction_path) if correction_path.exists() else []
            for b in blocks:
                for correction in corrections:
                    if correction['id']==b['source_id']:
                        assert b.get('content','')==correction['before'],'Source correction no longer matches'
                        b['original_content']=b['content'];b['content']=correction['after']
            by_id={b['source_id']:b for b in blocks}
            for b in blocks:
                override=self.semantic.get(b['source_id'],{})
                b['semantic_role']=override.get('role','')
                if override.get('bbox'):b['display_bbox']=override['bbox']
                if override.get('join'):
                    for member in override['join']:
                        child=by_id[member] if member in by_id else self.source_blocks[member]
                        child_text=next((c['after'] for c in corrections if c['id']==member),child.get('content',''))
                        b['content']+=child_text
                        b.setdefault('joined_ids',[]).append(member)
                if b['source_id'] in self.joined_members:b['semantic_member']='joined_prose_member'
                if override.get('role')=='source_crop':
                    members=[b]+[by_id[member] for member in override.get('include',[])]
                    boxes=[member.get('display_bbox',member['bbox']) for member in members]
                    region=[min(box[0] for box in boxes),min(box[1] for box in boxes),max(box[2] for box in boxes),max(box[3] for box in boxes)]
                    region=override.get('bbox',region)
                    b['display_bbox']=region
                    for child in blocks:
                        if child is b:continue
                        cx=(child['bbox'][0]+child['bbox'][2])/2;cy=(child['bbox'][1]+child['bbox'][3])/2
                        if child in members or (region[0]<=cx<=region[2] and region[1]<=cy<=region[3] and child['type'] in {'residual','image','equation','image_caption'}):
                            child['semantic_member']='covered_by_verified_source_crop'
            blocks.sort(key=lambda b:(self.semantic.get(b['source_id'],{}).get('sort_y',b.get('display_bbox',b['bbox'])[1]),b['bbox'][0]))
            printed=printed_page(n)
            source_label=f'补页PDF {n-752}' if n in [813,814] else f'PDF {n}'
            label=source_label+(f' · 原书 {printed}' if printed is not None else '')
            self.page_links.append(epub.Link('text/'+name+f'#pdf-{n:04d}',label,'pdf-'+str(n)))
            body.append(f'<span epub:type="pagebreak" role="doc-pagebreak" id="pdf-{n:04d}" aria-label="{E(label)}"></span>')
            marker_index=len(body)-1;notes=[]
            for b in blocks:
                kind=b['type'];text=b.get('content','').strip();box=b['bbox'];bid=b['source_id'];action='rendered';role=b.get('semantic_role','')
                if n in [704,705]:action='confirmed_duplicate_page_in_source_companion'
                elif b.get('semantic_member'):action=b['semantic_member']
                elif role=='duplicate_fragment':action='verified_duplicate_fragment'
                elif b.get('combined_heading_member'):action='combined_heading_member'
                elif b.get('combined_member'):action='combined_figure_member'
                elif kind=='page_number':action='page_navigation'
                elif norm(text)=='配器法教程' and box[3]<.115:action='running_matter'
                elif kind in {'header','footer'} and not role and not text.startswith('CD') and ((box[3]<.112 and len(text)<100) or (box[1]>.93 and len(text)<100)):action='running_matter'
                elif n==g.get('opener_pdf') and box[3]<.29 and kind in {'doc_title','paragraph_title'} and re.match(r'^第[一二三四五六七八九十]+章',text):action='chapter_heading'
                elif g.get('part') and n<g.get('opener_pdf',0):action='part_in_source_companion'
                record={'id':bid,'pdf_page':n,'type':kind,'bbox':box,'content':text,'action':action};self.account.append(record)
                if action!='rendered':continue
                override=self.semantic.get(bid,{})
                if reading_materials and (role.startswith('heading') or override.get('ends_reading_materials') or re.match(r'^CD\s*[-－]',text)):
                    body.append('</section>');reading_materials=False
                if override.get('html'):
                    markup=override['html']
                    for j,asset in enumerate(override.get('inline_images',[])):
                        url=self.crop(asset.get('page',n),bid+f'-inline-{j}',asset['bbox'],padding=asset.get('padding',0))
                        style='width:100%;height:auto;display:block' if asset.get('full_width') else f'height:{asset.get("height_em",2)}em'
                        img=f'<img class="inline-score" src="{url}" style="{style}" alt="{E(asset.get("alt","原书记谱符号"))}" />'
                        markup=markup.replace(asset['token'],img)
                    heading_tag=re.match(r'<h([2345])(?=[ >])',markup)
                    if heading_tag:
                        level=heading_tag[1]
                        markup=re.sub(r'<h'+level+r'(?=[ >])',f'<h{level} id="{bid}-heading"',markup,count=1)
                        label=re.sub(r'<[^>]+>','',markup.split('</h'+level+'>',1)[0])
                        children.append(epub.Link('text/'+name+'#'+bid+'-heading',html.unescape(label),bid+'-heading'))
                    body.append(f'<div id="{bid}">{markup}</div>');record['action']='visually_restored_html';last_prose=None;continue
                if reading_materials and role!='reference_heading' and (kind in {'doc_title','paragraph_title'} or role.startswith('heading') or (text and not re.match(r'^[A-Za-zÀ-ž]',text) and not text.startswith('补充学习材料') and kind not in {'page_footnote','residual','equation','image'})):
                    body.append('</section>');reading_materials=False
                heading_plain=re.sub(r'[（(][^）)]*[）)]','',text)
                match=next((s for s in g.get('sections',[]) if s['pdf_page']==n and s['id'] not in used and (norm(text)==norm(s['title']) or (kind in {'doc_title','paragraph_title','residual'} and (norm(text).startswith(norm(s['title'])) or norm(heading_plain)==norm(s['title']))))),None)
                if match:
                    anchor=match['id'];heading_label=text if norm(heading_plain)==norm(match['title']) and norm(text)!=norm(match['title']) else match['title']
                    body.append(f'<h2 id="{anchor}">{E(heading_label)}</h2>');used.add(anchor);section_targets[anchor]='text/'+name+'#'+anchor
                    self.headings.append({'file':name,'id':anchor,'title':match['title'],'pdf_page':n,'source_id':bid,'printed_contents':True})
                    record['action']='printed_section_heading';last_prose=None;continue
                if kind=='page_footnote':notes.append(b);continue
                if text.startswith('补充学习材料'):
                    if reading_materials:body.append('</section>')
                    body.append(f'<section class="reading-materials" id="{bid}"><h4>补充学习材料</h4>')
                    reading_materials=True;record['action']='reading_materials_heading';last_prose=None;continue
                if role=='reference_heading':
                    body.append(f'<h4 class="reference-heading" id="{bid}">{E(text)}</h4>')
                    record['action']='reference_category_heading';last_prose=None;continue
                if role=='source_crop':
                    region=b.get('display_bbox',box)
                    url=self.crop(n,bid+'-verified',region,padding=override.get('padding',.004))
                    body.append(f'<div class="source-text" id="{bid}"><img src="{url}" style="width:100%" alt="{E(text or "原书符号说明")}" /></div>')
                    record['action']='verified_symbol_source_crop';last_prose=None;continue
                if role in {'quotation','byline','signature','diagram_label','caption','callout','bibliography_comment','instrument_list','reference_entry'} or re.match(r'^CD\s*[-－]',text) or re.match(r'^[（(]英\s*[:：]',text):
                    klass={'diagram_label':'diagram-label'}.get(role,role)
                    if not klass:klass='media-note' if text.startswith('CD') else 'instrument-names'
                    body.append(f'<div class="{klass}" id="{bid}">{self.body(text)}</div>')
                    record['action']='semantic_'+klass;last_prose=None;continue
                if role.startswith('heading') or (kind in {'doc_title','paragraph_title'} and role!='prose'):
                    title=re.sub(r'(?<=[\u3400-\u9fff])\s+(?=[\u3400-\u9fff])','',text)
                    if norm(title)==norm(g['title']):record['action']='chapter_heading';continue
                    level=role[-1] if role.startswith('heading') else '3'
                    tail=''
                    separator=self.semantic.get(bid,{}).get('split_heading_after')
                    if separator and separator in title:
                        pos=title.index(separator)+len(separator);title,tail=title[:pos],title[pos:]
                    body.append(f'<h{level} id="{bid}">{E(title)}</h{level}>');children.append(epub.Link('text/'+name+'#'+bid,title,bid));last_prose=None
                    if tail:body.append(f'<div id="{bid}-prose">{self.body(tail)}</div>')
                    continue
                if kind in {'image','chart','table','equation'}:
                    displaybox=b.get('display_bbox',box)
                    url=self.crop(n,bid+('-ensemble' if 'display_bbox' in b else ''),displaybox,padding=override.get('padding',.004));width=100 if displaybox[2]-displaybox[0]>=.3 else min(70,max(16,(displaybox[2]-displaybox[0])*180))
                    captions=b.get('captions',[])+b.get('footnotes',[])
                    caption='\n\n'.join(c.get('content','') for c in captions)
                    body.append(f'<figure id="{bid}"><img src="{url}" style="width:{width:.1f}%" alt="{E(caption or "原书谱例或插图")}" /></figure>')
                    record['action']='original_pixel_figure';last_prose=None;continue
                if kind=='residual':
                    url=self.image(WORK/b['image_source']);width=min(100,max(14,(box[2]-box[0])*120))
                    body.append(f'<div class="residual" id="{bid}"><img src="{url}" style="width:{width:.1f}%" alt="原书文字" /></div>')
                    record['action']='omitted_text_source_crop';last_prose=None;continue
                if text:
                    markup=self.body(text)
                    if b.get('joined_ids'):markup=''.join(f'<span id="{member}"></span>' for member in b['joined_ids'])+markup
                    is_caption=re.match(r'^(?:谱?例|图)\s*\d+\s*[-—–－]\s*\d+[a-z]?(?:\s|[:：])',text)
                    if is_caption and role!='prose' and not re.search(r'给出|列出|所示|说明了|体现|至\s*\d+|和\s*\d+',text[:35]):
                        body.append(f'<div class="caption" id="{bid}">{markup}</div>');last_prose=None
                    else:
                        # Join evidenced page-edge continuations while keeping both page anchors.
                        continuation=bool(b.get('continues_prev')) or bool(not reading_materials and last_prose and last_prose['page']==n-1 and box[1]<.16 and last_prose['bbox'][3]>.82 and not re.search(r'[。！？.!?；;：:]\s*[”）)]?$',last_prose['text']))
                        if continuation and last_prose and markup.startswith('<p>') and markup.count('<p>')==1:
                            previous=body[last_prose['index']]
                            if previous.endswith('</p></div>'):
                                marker=f'<span id="{bid}"></span>'
                                if last_prose['page']==n-1:marker=body[marker_index]+marker;body[marker_index]=''
                                body[last_prose['index']]=previous[:-10]+marker+markup[3:-4]+'</p></div>'
                                record['action']='merged_page_continuation';last_prose.update(page=n,text=text,bbox=box);continue
                        body.append(f'<div id="{bid}">{markup}</div>')
                        last_prose={'index':len(body)-1,'page':n,'text':text,'bbox':box} if box[2]-box[0]>.5 else None
            for j,note in enumerate(notes,1):
                nid=f'fn-{n}-{j}';rid=f'fnref-{n}-{j}'
                body.append(f'<aside class="note" epub:type="footnote" role="doc-footnote" id="{nid}">{self.body(note["content"])}</aside>')
        printed=[]
        for s in g.get('sections',[]):
            target=section_targets[s['id']] or 'text/'+name+f'#pdf-{s["pdf_page"]:04d}'
            printed.append(epub.Link(target,s['title'],s['id']))
            if not section_targets[s['id']]:self.headings.append({'file':name,'title':s['title'],'pdf_page':s['pdf_page'],'status':'contents_target_page_heading_needs_review'})
        if reading_materials:body.append('</section>')
        mainbody='\n'.join(body)
        navigation=printed+children
        navigation.sort(key=lambda link:mainbody.find('id="'+link.href.split('#')[-1]+'"'))
        # Navigation follows the visually verified heading hierarchy.
        tree=[];stack=[(1,tree)]
        for link in navigation:
            target=link.href.split('#')[-1]
            heading=re.search(r'<h([2345])\b[^>]*id="'+re.escape(target)+'"',mainbody)
            level=int(heading[1]) if heading else 2
            while stack[-1][0]>=level:stack.pop()
            child_nodes=[];stack[-1][1].append((link,child_nodes));stack.append((level,child_nodes))
        def freeze(nodes):return [(link,tuple(freeze(kids))) if kids else link for link,kids in nodes]
        navigation=freeze(tree)
        main=self.doc(name,g['title'],mainbody)
        if not self.include_source_comparison:return main,navigation,None
        sourcebody=['<h1>'+E(g['title'])+' · 原页对照</h1>']
        for n in page_order:
            scan_label=f'下册补充PDF第{n-752}页 · 原书第{n-217}页' if n in [813,814] else f'PDF第{n}页'
            sourcebody.append(f'<section class="source-scan" id="scan-{n:04d}"><img src="{self.image(WORK/f"source-scans/page-{n:04d}.png")}" alt="{scan_label}原始扫描" /></section>')
        companion=self.doc(source_name,g['title']+' · 原页对照','\n'.join(sourcebody));self.source_spine.append((companion,'no'))
        return main,navigation,companion

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--partial',action='store_true');parser.add_argument('--through-page',type=int,default=812);parser.add_argument('--include-source-comparison',action='store_true');args=parser.parse_args()
    (WORK/'exports').mkdir(exist_ok=True);(WORK/'review').mkdir(exist_ok=True)
    pages=load_pages();manifest=read(WORK/'chapter-manifest.json')
    if not args.partial:
        assert set(pages)==set(range(1,815)),f'Original 812 source pages and both repaired pages required: {len(pages)}/814'
        assert all((WORK/f'review/residual-text-v2/page-{n:04d}.json').exists() for n in pages),'Residual text checks incomplete'
    builder=Builder(pages,args.include_source_comparison)
    info=builder.doc('edition.xhtml','版本说明','''<div class="edition"><h1>配器法教程</h1><p>第三版 · 上下册</p><p>塞缪尔·阿德勒（Samuel Adler）著<br />金平等译，金平审校<br />中央音乐学院出版社，2010年5月<br />原书ISBN：9787810963473</p><p>原书第596、597页已用同版下册补齐。第684、685页的重复扫描在正文中只呈现一次。谱例及特殊记谱符号保留原图。</p><p>原书的光盘标记保留；本文件未附光盘音视频。</p></div>''')
    documents=[info];nav=[epub.Link('cover.xhtml','封面','cover-navigation'),info];sources=[];finished=[]
    for group in manifest['groups']:
        if group['end_pdf']>args.through_page:continue
        if not all(n in pages and (WORK/f'source-scans/page-{n:04d}.display-fixed').exists() for n in range(group['start_pdf'],group['end_pdf']+1)):
            if args.partial:continue
            raise ValueError('Incomplete group '+group['id'])
        item,children,companion=builder.group(group);documents.append(item);nav.append((item,tuple(children)) if children else item);finished.append(group['id'])
        if companion:sources.append(companion)
    builder.book.toc=tuple(nav);builder.book.spine=['cover','nav',*documents]
    if sources:
        guide=builder.doc('source-guide.xhtml','原页对照','<h1>原页对照</h1><ul>'+''.join(f'<li><a href="{s.file_name[5:]}">{E(s.title)}</a></li>' for s in sources)+'</ul>')
        builder.book.toc=tuple(nav+[(guide,tuple(sources))]);builder.book.spine.extend([(guide,'no'),*builder.source_spine])
    builder.book.add_item(epub.EpubNcx());builder.book.add_item(epub.EpubNav())
    output=WORK/'exports'/('preview.epub' if args.partial else '配器法教程（第三版·上下册）-自制EPUB校对稿.epub')
    epub.write_epub(str(output),builder.book,{'epub3_pages':False})
    pending=output.with_suffix('.pending.epub')
    with zipfile.ZipFile(output) as original,zipfile.ZipFile(pending,'w') as revised:
        for entry in original.infolist():
            data=original.read(entry.filename)
            if entry.filename=='EPUB/nav.xhtml':
                root=etree.fromstring(data);ns='http://www.w3.org/1999/xhtml';ens='http://www.idpf.org/2007/ops'
                body=root.find('{'+ns+'}body');element=etree.SubElement(body,'{'+ns+'}nav',{'{'+ens+'}type':'page-list','id':'source-pages','hidden':'hidden'})
                etree.SubElement(element,'{'+ns+'}h2').text='原书页码';ol=etree.SubElement(element,'{'+ns+'}ol')
                for link in builder.page_links:
                    li=etree.SubElement(ol,'{'+ns+'}li');etree.SubElement(li,'{'+ns+'}a',href=link.href).text=link.title
                data=etree.tostring(root,encoding='utf-8',xml_declaration=True)
            revised.writestr(entry,data)
    pending.replace(output)
    preview=WORK/'temp/epub-preview';preview.mkdir(parents=True,exist_ok=True)
    for item in builder.book.get_items():
        if item.file_name.startswith(('text/','styles/','images/','fonts/')):
            dest=preview/item.file_name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(item.get_content())
    report={'candidate':str(output),'partial':args.partial,'include_source_comparison':args.include_source_comparison,'groups':finished,'pages_available':len(pages),'page_navigation_entries':len(builder.page_links),'images':len(builder.images),'blocks_accounted':len(builder.account),'actions':dict(Counter(b['action'] for b in builder.account)),'bytes':output.stat().st_size,'full_word_by_word_source_proofread':False,'reader_verified':False}
    for name,data in [('preview-build' if args.partial else 'build',report),('block-accounting',builder.account),('headings',builder.headings)]:
        (WORK/f'review/{name}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
