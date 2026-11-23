"""Book-specific reflowable Chinese textbook adapter with source-page comparison.

All OCR blocks are accounted for. Only geometric running matter is suppressed;
unverified tables/formulae retain visible source crops. Original page composites
are non-linear companion documents, not the main reading spine.
"""
import argparse
from collections import Counter
import hashlib
import html
import json
import mimetypes
from pathlib import Path
import re
import uuid
import zipfile
from lxml import etree

from ebooklib import epub
from build_epub import render_markdown

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'work/mankiw-macro-10-zh'
EXPORT=WORK/'exports'
REVIEW=WORK/'review'
E=html.escape
SECTION=re.compile(r'^(\d{2}\.\d+(?:\.\d+)?)(?![\d.])\s*(.+)$')
END_TITLES={'内容概要','关键概念','复习题','问题与应用','讨论题'}
CSS='''
body{font-family:serif;line-height:1.75;margin:0 auto;padding:0 5%;max-width:48em;color:inherit}
h1{font-family:sans-serif;font-size:1.65em;line-height:1.4;margin:1.7em 0 1.5em;font-weight:700}
h2{font-family:sans-serif;font-size:1.22em;line-height:1.45;margin:1.7em 0 .7em;padding-bottom:.35em;border-bottom:1px solid #929b9f}
h3{font-family:sans-serif;font-size:1.08em;line-height:1.5;margin:1.35em 0 .5em}
h4{font-size:1em;line-height:1.5;margin:1em 0 .4em}
h1,h2,h3,h4{break-after:avoid;page-break-after:avoid}
p{margin:.5em 0;text-indent:2em;text-align:left;overflow-wrap:break-word}
li p,figcaption p,aside p,.part,.book-data p,.source-page p{ text-indent:0 }
li{margin:.4em 0}ul,ol{padding-left:1.7em}a{color:inherit}
.part{font-family:sans-serif;font-size:.9em;letter-spacing:.05em;padding:.8em 0;border-bottom:2px solid #59646a;margin:1.4em 0 0}
figure{margin:1.25em 0;text-align:center}img{max-width:100%;height:auto;object-fit:contain}figure img{display:block;margin:auto}
figcaption{font-size:.88em;line-height:1.6;text-align:left;margin-top:.6em}figcaption p{margin:.3em 0}
.equation img{max-height:8em;width:auto}.small-figure img{max-width:12em}.small-figure{margin:.8em 0}
.glossary-aside{border-left:3px solid #7b878d;padding:.65em 1em;margin:1em 0;font-size:.92em;line-height:1.65}
.footnote{font-size:.88em;border-top:1px solid #aaa;padding-top:.5em;margin-top:1.1em}
.footnote p{text-indent:0}.source-jump{font-size:.88em;text-indent:0;margin:1.4em 0}
.source-page{margin:1.5em 0}.source-page h2{font-size:1em}.source-page img{width:100%}
.math-display{overflow-x:auto;text-align:center;margin:1em 0}.math-source{white-space:pre-wrap}
table{border-collapse:collapse;max-width:100%;font-size:.9em}td,th{border:1px solid #aaa;padding:.35em;vertical-align:top}
.table-wrap{overflow-x:auto}.caption-label{font-weight:700}sup{font-size:.75em}
.book-data{line-height:1.65}.book-data p{margin:.8em 0}.quality-note{padding:1em;border:1px solid #999;margin:1.5em 0}
.part-summary p{font-size:.9em;text-indent:0;margin:.2em 0;line-height:1.5}
'''


def read(path):return json.loads(path.read_text(encoding='utf-8'))


def load_pages():
    pages={}
    source=read(WORK/'source-inventory.json')
    for folder in sorted((WORK/'extraction/structured').glob('pages-*')):
        if not (folder/'complete.json').is_file():continue
        meta=read(folder/'complete.json')
        if meta['source_sha256']!=source['sha256']:raise ValueError('Source mismatch')
        for page in read(folder/'structured_content.json')['pages']:
            number=page['page_idx']+1
            if number in pages:raise ValueError(f'Duplicate page {number}')
            page['folder']=folder
            for i,block in enumerate(page['blocks']):block['source_id']=f'p{number:04d}-b{i:03d}'
            pages[number]=page
    return pages


class Builder:
    def __init__(self,pages):
        self.pages=pages;self.book=epub.EpubBook();self.images={};self.account=[];self.page_links=[];self.source_spine=[]
        self.headings=[];self.generated=[];self.source_manifest=read(WORK/'source-pages/manifest.json')
        self.source_pages={p['pdf_page']:p for p in self.source_manifest['pages']}
        self.book.set_identifier('urn:uuid:'+str(uuid.uuid5(uuid.NAMESPACE_URL,'mankiw-macro-10-zh:'+self.source_manifest['source_sha256'])))
        self.book.set_title('经济学原理（第10版）：宏观经济学分册（自制EPUB·校对稿）')
        self.book.set_language('zh-CN');self.book.add_author('N.格里高利·曼昆')
        self.book.add_author('梁小民',role='trl',uid='translator-1');self.book.add_author('梁砾',role='trl',uid='translator-2')
        self.book.add_metadata('DC','publisher','北京大学出版社（原版）')
        self.book.add_metadata('DC','date','2025-09');self.book.add_metadata('DC','source','urn:isbn:9787301361221')
        self.book.add_metadata('DC','description','根据2025年中文正式译本扫描PDF制作的自制重排校对稿。完整保留原页对照；识别文字尚未完成逐字校勘。')
        self.book.add_item(epub.EpubItem(uid='style',file_name='styles/book.css',media_type='text/css',content=CSS.encode()))
        from PIL import Image
        cover_path=WORK/'source-pages'/self.source_pages[1]['path']
        cover=Image.open(cover_path).convert('RGB');(WORK/'assets').mkdir(exist_ok=True)
        cover.save(WORK/'assets/cover.jpg',quality=95)
        self.book.set_cover('images/cover.jpg',(WORK/'assets/cover.jpg').read_bytes())
        self.book.get_item_with_id('cover').is_linear=True

    def image(self,path):
        path=path.resolve()
        if not path.is_file():raise FileNotFoundError(path)
        if path not in self.images:
            content=path.read_bytes();name=f'images/{hashlib.sha256(content).hexdigest()[:24]}{path.suffix.lower()}'
            self.book.add_item(epub.EpubItem(uid=f'image-{len(self.images)}',file_name=name,media_type=mimetypes.guess_type(path.name)[0] or 'image/png',content=content))
            self.images[path]=name
        return '../'+self.images[path]

    def document(self,name,title,content):
        item=epub.EpubHtml(uid=name.removesuffix('.xhtml'),title=title,file_name='text/'+name,lang='zh-CN')
        item.content=content;item.add_link(href='../styles/book.css',rel='stylesheet',type='text/css')
        if '<math' in content:item.properties.append('mathml')
        self.book.add_item(item);self.generated.append({'file':item.file_name,'title':title})
        return item

    def body(self,text):
        # All content comes from an accounted OCR block. Rendering does not correct facts.
        markup,_=render_markdown(text)
        return markup

    def source_companion(self,name,title,first,last,mainfile):
        content=[f'<h1>{E(title)} · 原页对照</h1>']
        for n in range(first,last+1):
            record=self.source_pages[n]
            url=self.image(WORK/'source-pages'/record['path'])
            content.append(f'<section class="source-page" id="scan-{n:04d}"><h2>PDF 第{n}页</h2><p><a href="{mainfile}#pdf-{n:04d}">返回重排正文</a></p><img src="{url}" alt="原书PDF第{n}页" /></section>')
        item=self.document('source-'+name,title+' · 原页对照','\n'.join(content))
        self.source_spine.append((item,'no'))
        return item

    def chapter(self,name,title,first,last,chapter=None,part=None,opener=None):
        content=[];nav=[];used=set();mainfile=name;sourcefile='source-'+name
        last_prose=None
        if part:content.append(f'<div class="part">{E(part)}</div>')
        content.append(f'<h1 id="chapter-title">{E(title)}</h1>')
        for n in range(first,last+1):
            page=self.pages[n];blocks=page['blocks'];notes=[];sidebars=[]
            wide_prose=[b for b in blocks if b['type']=='text' and b['bbox'][2]-b['bbox'][0]>.5]
            left_margin=any(b['bbox'][0]>.24 for b in wide_prose)
            right_margin=any(b['bbox'][2]<.76 for b in wide_prose)
            figure_captions={};consumed_captions=set()
            combined_charts={};consumed_charts=set()
            chart_blocks=[b for b in blocks if b['type']=='chart']
            chart_labels=[b for b in blocks if re.match(r'^图\s*\d+[-.]\d+',b.get('content',''))]
            if len(chart_blocks)>1 and len(chart_labels)==1:
                from PIL import Image
                rect=[min(b['bbox'][0] for b in chart_blocks)-.04,min(b['bbox'][1] for b in chart_blocks)-.04,max(b['bbox'][2] for b in chart_blocks)+.03,max(b['bbox'][3] for b in chart_blocks)+.03]
                image=Image.open(WORK/'source-pages'/self.source_pages[n]['path'])
                crop=image.crop((max(0,int(rect[0]*image.width)),max(0,int(rect[1]*image.height)),min(image.width,int(rect[2]*image.width)),min(image.height,int(rect[3]*image.height))))
                crop_dir=WORK/'figure-crops';crop_dir.mkdir(exist_ok=True);crop_path=crop_dir/f'charts-{n:04d}.png';crop.save(crop_path)
                combined_charts[chart_blocks[0]['source_id']]=crop_path
                consumed_charts.update(b['source_id'] for b in chart_blocks[1:])
            if chapter:
                for graphic in blocks:
                    if graphic['type'] not in {'image','chart'} or graphic['bbox'][2]-graphic['bbox'][0]<.28:continue
                    x1,y1,x2,y2=graphic['bbox'];matches=[]
                    for other in blocks:
                        if other['type'] not in {'text','aside_text'} or len(other.get('content',''))<35:continue
                        a,b,c,d=other['bbox'];overlap=max(0,min(y2,d)-max(y1,b))
                        adjacent=(a>=x2-.015 and a-x2<.12) or (c<=x1+.015 and x1-c<.12)
                        if c-a<.24 and adjacent and overlap/max(.001,d-b)>.65:
                            matches.append(other)
                    if matches:
                        matches.sort(key=lambda b:b['bbox'][1]);figure_captions[graphic['source_id']]=matches
                        consumed_captions.update(b['source_id'] for b in matches)
            printed=[b['content'].strip() for b in blocks if b['type']=='page_number' and b['bbox'][1]>.88]
            label='PDF '+str(n)+((' · 原书 '+printed[-1]) if printed else '')
            self.page_links.append(epub.Link('text/'+name+f'#pdf-{n:04d}',label,f'page-{n}'))
            content.append(f'<span epub:type="pagebreak" role="doc-pagebreak" id="pdf-{n:04d}" aria-label="{E(label)}"></span>')
            page_anchor_index=len(content)-1;first_prose=True
            for block in blocks:
                kind=block['type'];text=block.get('content','').strip();bbox=block['bbox'];bid=block['source_id']
                action='rendered';reason=''
                # Header classification is unreliable for this book (e.g. PDF 32).
                # Only true margin matter is omitted, and every omission remains audited.
                if kind=='page_number':action='page_metadata';reason='preserved in source-page navigation'
                elif kind in {'header','footer'} and (bbox[1]>.89 or (bbox[3]<.08 and len(text)<90)):
                    action='running_matter';reason='outside content area; retained in source-page image'
                elif n==opener and bbox[3]<.24 and len(text)<70 and (re.search(r'第\s*\d+\s*章',text) or text.replace(' ','') in title.replace(' ','') or title.replace(' ','') in text.replace(' ','')):
                    action='chapter_heading_restored';reason='visually confirmed manifest heading replaces OCR fragment'
                elif part and n<opener and kind=='image' and bbox[1]>.5:
                    action='part_artwork_in_source';reason='decorative part-opening illustration retained in source companion; compact reflow part heading used'
                self.account.append({'id':bid,'pdf_page':n,'type':kind,'bbox':bbox,'source_content_sha256':hashlib.sha256(text.encode()).hexdigest(),'action':action,'reason':reason})
                if action!='rendered':continue
                if bid=='p0044-b002':
                    content.append('<h2 id="review-questions">复习题</h2>')
                    nav.append(epub.Link('text/'+name+'#review-questions','复习题','nav-'+name+'-review-questions'))
                    self.headings.append({'file':name,'id':'review-questions','label':'复习题','pdf_page':44,'level':2,'recovered_from':'source page; heading omitted by OCR before first question'})
                if bid in consumed_charts:
                    self.account[-1]['action']='combined_chart';self.account[-1]['reason']='source-page crop preserves panels of a single numbered figure'
                    continue
                if bid in consumed_captions:
                    self.account[-1]['action']='figure_caption';self.account[-1]['reason']='adjacent narrow caption overlaps associated diagram vertically'
                    continue
                if kind=='page_footnote':notes.append(block);continue
                is_sidebar=(chapter is not None and kind in {'text','aside_text','header'} and bbox[2]-bbox[0]<.23 and ((bbox[0]>.71 and right_margin) or (bbox[2]<.25 and left_margin)) and re.sub(r'^\d{3}\s+','',text) not in END_TITLES and not SECTION.match(text))
                if is_sidebar:sidebars.append(block);continue
                if kind in {'image','chart','table','equation'}:
                    last_prose=None
                    captions=block.get('captions',[])+block.get('footnotes',[])
                    trailing_headings=[c for c in captions if SECTION.match(c.get('content','')) and chapter and c.get('bbox',[0,0,0,0])[1]>=bbox[3]-.01 and int(SECTION.match(c['content'])[1].split('.')[0])==chapter]
                    captions=[c for c in captions if c not in trailing_headings]
                    caption=' '.join(c.get('content','') for c in captions+figure_captions.get(bid,[]))
                    if bid=='p0028-b000':caption='图24-1 循环流量图\n\n'+caption
                    if block.get('image_source'):
                        url=self.image(combined_charts.get(bid,page['folder']/block['image_source']))
                        alt=caption or (re.sub(r'<[^>]*>',' ',text) if kind in {'table','equation'} else '') or f'原书PDF第{n}页插图'
                        klass='equation' if kind=='equation' else ('small-figure' if bbox[2]-bbox[0]<.22 else 'book-figure')
                        content.append(f'<figure class="{klass}" id="{bid}"><img src="{url}" alt="{E(alt)}" />'+(f'<figcaption>{self.body(caption)}</figcaption>' if caption else '')+'</figure>')
                    elif text:
                        content.append(f'<div id="{bid}" class="table-wrap">{self.body(text)}</div>')
                    else:raise ValueError(f'Missing image and text: {bid}')
                    for c in trailing_headings:
                        match=SECTION.match(c['content']);key=match[1];label=key+' '+match[2];anchor='sec-'+key.replace('.','-');level=3 if key.count('.')==2 else 2
                        if anchor in used:raise ValueError(f'Duplicate recovered caption heading {anchor}')
                        used.add(anchor);content.append(f'<h{level} id="{anchor}">{E(label)}</h{level}>')
                        nav.append(epub.Link('text/'+name+'#'+anchor,label,'nav-'+name+'-'+anchor));self.headings.append({'file':name,'id':anchor,'label':label,'pdf_page':n,'level':level,'recovered_from':'misclassified image caption'})
                    continue
                numeric=SECTION.match(text.replace('\n',' '))
                end_title=re.sub(r'^\d{3}\s+','',text) in END_TITLES
                heading=kind in {'doc_title','paragraph_title'} or end_title or (numeric and len(text)<100 and chapter and int(numeric[1].split('.')[0])==chapter)
                if heading:
                    last_prose=None
                    label=re.sub(r'^\d{3}\s+','',text) if end_title else text
                    if numeric and chapter and int(numeric[1].split('.')[0])==chapter:
                        key=numeric[1];level=3 if key.count('.')==2 else 2;label=key+' '+numeric[2]
                    else:key=bid;level=2 if end_title else 3
                    anchor='sec-'+key.replace('.','-')
                    if anchor in used:anchor+='-'+bid
                    used.add(anchor)
                    content.append(f'<h{level} id="{anchor}">{E(label)}</h{level}>')
                    if numeric or end_title:
                        nav.append(epub.Link('text/'+name+'#'+anchor,label,'nav-'+name+'-'+anchor))
                        self.headings.append({'file':name,'id':anchor,'label':label,'pdf_page':n,'level':level})
                elif text:
                    rendered=self.body(text)
                    if part and n<opener:
                        summary=re.sub(r'\|','',text).strip()
                        content.append(f'<div class="part-summary" id="{bid}">{self.body(summary)}</div>')
                        last_prose=None
                        continue
                    continuation=bool(block.get('continues_prev'))
                    if last_prose and last_prose['page']==n-1 and bbox[1]<.15 and last_prose['bbox'][3]>.74 and not re.search(r'[。！？.!?；;：:]\s*[”）\)]?$',last_prose['text']):continuation=True
                    if continuation and last_prose and rendered.startswith('<p>') and rendered.count('<p>')==1 and re.search(r'</p>\s*</div>$',content[last_prose['index']]):
                        marker=f'<span id="{bid}"></span>'
                        if first_prose and last_prose['page']==n-1:
                            marker=content[page_anchor_index]+marker;content[page_anchor_index]=''
                        addition=re.sub(r'^<p>|</p>\s*$','',rendered)
                        content[last_prose['index']]=re.sub(r'</p>\s*</div>$',lambda m:marker+addition+'</p></div>',content[last_prose['index']])
                        self.account[-1]['action']='merged_paragraph';self.account[-1]['reason']='parser continuation or evidenced page-edge continuation; all text retained'
                        last_prose.update({'page':n,'bbox':bbox,'text':text})
                    else:
                        content.append(f'<div id="{bid}">{rendered}</div>')
                        last_prose={'index':len(content)-1,'page':n,'bbox':bbox,'text':text} if kind in {'text','header'} and bbox[2]-bbox[0]>.28 else None
                    first_prose=False
            if sidebars:
                sidebars.sort(key=lambda b:(round(b['bbox'][0],1),b['bbox'][1]))
                content.append('<aside class="glossary-aside">'+''.join(f'<div id="{b["source_id"]}">{self.body(b.get("content",""))}</div>' for b in sidebars)+'</aside>')
            for i,note in enumerate(notes,1):
                nid=f'fn-{n:04d}-{i}';rid=f'ref-{n:04d}-{i}'
                content.append(f'<p id="{rid}" class="source-jump"><a epub:type="noteref" role="doc-noteref" href="#{nid}">本页注 {i}</a></p><aside epub:type="footnote" role="doc-footnote" class="footnote" id="{nid}">{self.body(note["content"])}<p><a href="#{rid}">返回注号</a></p></aside>')
        content.append(f'<p class="source-jump"><a href="{sourcefile}">本章原页对照</a></p>')
        item=self.document(name,title,'\n'.join(content))
        source=self.source_companion(name,title,first,last,mainfile)
        return item,tuple(nav),source


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--partial',action='store_true');args=parser.parse_args()
    EXPORT.mkdir(exist_ok=True);REVIEW.mkdir(exist_ok=True)
    pages=load_pages();manifest=read(WORK/'chapter-manifest.json')
    if not args.partial and set(pages)!=set(range(1,410)):raise ValueError(f'Full OCR required; currently {len(pages)}/409 pages')
    build=Builder(pages)
    info=build.document('edition.xhtml','版本与制作说明','''<h1>版本与制作说明</h1><div class="book-data"><p>经济学原理（第10版）：宏观经济学分册</p><p>N.格里高利·曼昆 著<br />梁小民、梁砾 译</p><p>原版：北京大学出版社，2025年9月第1版。原版ISBN：9787301361221。</p><div class="quality-note"><p>本文件为扫描中文正式译本的自制重排校对稿，未重新翻译。文字经本地识别与结构整理，尚未完成全文逐字校勘；遇到疑点请使用目录中的原页对照。公式、图表优先保留原图。</p></div><p>原书第24至38章的编号保留。正文边码为英文原书页码，中文印刷页码和PDF页码分别记录。原始版权与出版信息见书前资料。</p></div>''')
    documents=[info];navigation=[info];source_nav=[];completed=[]
    groups=[('front.xhtml','书前资料',1,23,None)]
    groups += [(f'chapter-{c["number"]}.xhtml',f'第{c["number"]}章 {c["title"]}',c['start_pdf'],c['end_pdf'],c) for c in manifest['chapters']]
    groups += [(key+'.xhtml',manifest[key]['title'],manifest[key]['start_pdf'],manifest[key]['end_pdf'],None) for key in ['glossary','index','back_cover']]
    for name,title,first,last,chapter in groups:
        if not all(n in pages for n in range(first,last+1)):
            if args.partial:continue
            raise ValueError(f'Incomplete group {name}')
        item,children,source=build.chapter(name,title,first,last,chapter and chapter['number'],chapter and chapter.get('part'),chapter and chapter['opener_pdf'])
        documents.append(item);navigation.append((item,children) if children else item);source_nav.append(source)
        if chapter:completed.append(chapter['number'])
    sources_index=build.document('source-guide.xhtml','原页对照','<h1>原页对照</h1><p>以下页面保留原书版面，供核对图表、公式、注释和识别文字。正常阅读请使用前面的重排章节。</p><ul>'+''.join(f'<li><a href="{s.file_name.removeprefix("text/")}">{E(s.title)}</a></li>' for s in source_nav)+'</ul>')
    build.book.toc=tuple(navigation+[(sources_index,tuple(source_nav))]);build.book.add_item(epub.EpubNcx());build.book.add_item(epub.EpubNav())
    build.book.pages=build.page_links
    build.book.spine=['cover','nav',*documents,(sources_index,'no'),*build.source_spine]
    target=EXPORT/('preview-first-chapters.epub' if args.partial else '经济学原理（第10版）宏观经济学分册-自制EPUB-校对稿.epub')
    epub.write_epub(str(target),build.book,{'epub3_pages':False})
    # Ebooklib scans all epub:type attributes as pages, including footnotes.
    # Build the page-list from our actual page evidence instead.
    temporary=target.with_suffix('.pending.epub')
    with zipfile.ZipFile(target) as original,zipfile.ZipFile(temporary,'w') as revised:
        for info in original.infolist():
            data=original.read(info.filename)
            if info.filename=='EPUB/nav.xhtml':
                root=etree.fromstring(data);ns='http://www.w3.org/1999/xhtml';ens='http://www.idpf.org/2007/ops'
                body=root.find('{'+ns+'}body');nav=etree.SubElement(body,'{'+ns+'}nav',{'{'+ens+'}type':'page-list','id':'source-pages','hidden':'hidden'})
                etree.SubElement(nav,'{'+ns+'}h2').text='原书页码';ol=etree.SubElement(nav,'{'+ns+'}ol')
                for link in build.page_links:
                    li=etree.SubElement(ol,'{'+ns+'}li');etree.SubElement(li,'{'+ns+'}a',href=link.href).text=link.title
                data=etree.tostring(root,encoding='utf-8',xml_declaration=True)
            revised.writestr(info,data)
    temporary.replace(target)
    # Export exact chapter bodies for visual checks without rerendering the source.
    preview=WORK/'preview';preview.mkdir(exist_ok=True)
    for item in build.book.get_items():
        if item.file_name.startswith(('text/','styles/','images/')):
            path=preview/item.file_name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(item.get_content())
    report={'candidate':str(target),'partial':args.partial,'pages_available':len(pages),'source_page_navigation_entries':len(build.page_links),'chapters_structured':completed,'generated_documents':build.generated,'assets':len(build.images),'blocks_accounted':len(build.account),'actions':dict(Counter(r['action'] for r in build.account)),'full_word_by_word_source_proofread':False,'reader_verified':False,'file_bytes':target.stat().st_size}
    (REVIEW/('preview-build.json' if args.partial else 'build.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    (REVIEW/'block-accounting.json').write_text(json.dumps(build.account,ensure_ascii=False,indent=2),encoding='utf-8')
    (REVIEW/'headings.json').write_text(json.dumps(build.headings,ensure_ascii=False,indent=2),encoding='utf-8')
    progress=read(WORK/'progress.json');progress['chapters_structured']=completed;progress['candidate']=str(target);progress['full_source_proofread']=False
    (WORK/'progress.json').write_text(json.dumps(progress,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:report[k] for k in ['candidate','partial','pages_available','source_page_navigation_entries','chapters_structured','assets','blocks_accounted','actions','file_bytes']},ensure_ascii=False))


if __name__=='__main__':main()
