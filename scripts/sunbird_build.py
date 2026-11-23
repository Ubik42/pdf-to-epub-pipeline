"""Build the Sunbird novel candidate from reviewed page-addressable OCR.

The printed contents controls chapters. Output stays private until reader review.
"""
import json, re, html
from pathlib import Path
import pymupdf
from ebooklib import epub
from markdown_it import MarkdownIt
from mineru import ParseResult
from mineru.types import TextBlock

WORK=Path('D:/text/_tools/ebook-workbench/work/sunbird-yuxiu-1776446074040')
PDF=Path('D:/text/KoodoLib/book/1776446074040.pdf')
STARTS=[3,26,51,77,100,120,141,165,183,202,229,249,269,285,304,323,345,365,390,404]
NUMBERS=['一','二','三','四','五','六','七','八','九','十','十一','十二','十三','十四','十五','十六','十七','十八','十九','二十']
CSS='''body { font-family: serif; line-height:1.8; } p { text-indent:2em; margin:.25em 0; }
h1 { font-size:1.65em; text-align:center; margin:1.5em 0 1em; }
h2 { font-size:1.2em; margin:1.6em 0 .8em; } h1,h2 { break-after:avoid; }
img { max-width:100%; height:auto; } .front p { text-indent:0; margin:.7em 0; }
.signature { text-align:right; text-indent:0; margin:.5em 1em 1.5em; }
.source-page { font-size:0; } nav li { line-height:1.6; }'''

def load_ocr_pages():
    pages,continuations,removed,rescued={}, {}, [], []
    corrections=json.loads((WORK/'review/ocr-corrections.json').read_text(encoding='utf-8'))
    for path in sorted((WORK/'extraction/paged').glob('pages-*/middle_json.json')):
        result=ParseResult.from_json(path.read_text(encoding='utf-8'))
        for page in result.pages:
            n=page.page_idx+1
            copy=result.middle_json.model_copy(deep=True)
            one=page.model_copy(deep=True)
            keep=[]
            for block in one.blocks:
                box=block.bbox
                margin=bool(box and (box[0]>.81 or (box[2]<.16 and box[2]-box[0]<.07)))
                if block.type=='image':
                    removed.append({'pdf_page':n,'type':block.type,'bbox':list(box) if box else None,'reason':'scan decoration or watermark; original cover and author photograph separately retained'})
                elif n>=12 and margin:
                    removed.append({'pdf_page':n,'type':block.type,'bbox':list(box),'reason':'outside printed text column; running title or ornament'})
                else:
                    if n>=12 and block.type in ('header','footer','aside_text') and block.content:
                        plain=''.join(getattr(s,'content','') for s in block.content)
                        if plain.strip() in ('[NO TEXT]','NO TEXT') or (box and box[3]<.065):
                            removed.append({'pdf_page':n,'type':block.type,'bbox':list(box) if box else None,'reason':'scanner edge noise or no-text placeholder'})
                            continue
                        rescued.append({'pdf_page':n,'original_type':block.type,'bbox':list(box) if box else None,'content':[s.model_dump() for s in block.content]})
                        block=TextBlock(type='text',index=block.index,bbox=block.bbox,content=block.content)
                    keep.append(block)
            one.blocks=keep
            copy.pages=[one]
            text=ParseResult(middle_json=copy).markdown()
            pages[n]=clean_page(text)
            for correction in corrections:
                if correction['pdf_page']==n:
                    if correction['before'] not in pages[n]:
                        raise ValueError(f'Correction no longer matches original page {n}')
                    pages[n]=pages[n].replace(correction['before'],correction['after'],1)
            main=[b for b in keep if b.type in ('text','paragraph_title','doc_title')]
            continuations[n]=bool(main and getattr(main[0],'continues_prev',False))
            if any(c.get('continues_prev') for c in corrections if c['pdf_page']==n):
                continuations[n]=True
    (WORK/'review/layout-removals.json').write_text(json.dumps(removed,ensure_ascii=False,indent=2),encoding='utf-8')
    (WORK/'review/rescued-text.json').write_text(json.dumps(rescued,ensure_ascii=False,indent=2),encoding='utf-8')
    # A misclassified first line has no continuation flag. Rejoin only when
    # the previous page ends within a word/sentence and the rescue is first.
    for r in rescued:
        n=r['pdf_page']
        snippet=''.join(s.get('content','') for s in r['content'])
        if n>12 and pages[n].startswith(snippet) and pages[n-1] and pages[n-1][-1] not in '。！？.!?：:…\u201d\u2019':
            continuations[n]=True
    return pages,continuations

def clean_page(text):
    text=re.sub(r'!\[[^\]]*\]\([^)]*\)','',text)
    # Keep actual numbered section headings; page headers will be reviewed
    # against coordinate evidence rather than deleted by substring guessing.
    text=re.sub(r'(?m)^\s*#{1,6}\s*$', '', text)
    return re.sub(r'\n{3,}', '\n\n',text).strip()

def main():
    pages,continuations=load_ocr_pages()
    for n in range(1,443):
        if n not in pages:
            raise ValueError(f'Cannot build incomplete extraction: missing PDF page {n}')
    # The six contents pages end at PDF 11: printed body 1 is PDF 12.
    ranges=[('引子',12,13)]
    for i,p in enumerate(STARTS):
        end=(STARTS[i+1]+10) if i<19 else 438
        ranges.append((f'第{NUMBERS[i]}章',p+11,end))
    ranges.extend([('尾声',439,440),('后记',441,442)])
    book=epub.EpubBook()
    book.set_identifier('urn:isbn:9787539915210')
    book.set_title('太阳鸟')
    book.set_language('zh-CN')
    book.add_author('郁秀')
    book.add_metadata('DC','publisher','江苏文艺出版社')
    book.add_metadata('DC','date','2000-09')
    book.add_metadata('DC','description','据2000年9月第1版扫描PDF制作的本地OCR重排版。')
    doc=pymupdf.open(PDF)
    cover=doc[0].get_pixmap(matrix=pymupdf.Matrix(1.5,1.5)).tobytes('jpeg')
    (WORK/'assets/cover.jpg').write_bytes(cover)
    book.set_cover('cover.jpg',cover)
    css=epub.EpubItem(uid='novel-css',file_name='style/novel.css',media_type='text/css',content=CSS.encode())
    book.add_item(css)
    renderer=MarkdownIt('commonmark',{'html':True})
    front=epub.EpubHtml(title='出版信息与题记',file_name='text/front.xhtml',lang='zh-CN')
    portrait_source=WORK/'extraction/paged/pages-0001-0032/images/page_4_image_0.jpg'
    portrait=epub.EpubItem(uid='author-photo',file_name='images/author.jpg',media_type='image/jpeg',content=portrait_source.read_bytes())
    book.add_item(portrait)
    front.content='<div class="front"><h1>太阳鸟</h1><p>郁秀 著</p>'+renderer.render('\n\n'.join(pages[n] for n in range(2,5)))+'<p><img src="../images/author.jpg" alt="郁秀"/></p>'+renderer.render(pages[5])+'</div>'
    front.add_link(href='../style/novel.css',rel='stylesheet',type='text/css')
    book.add_item(front)
    toc=[epub.Link('cover.xhtml','封面','cover-nav'),front]
    spine=['cover',front]
    page_links=[]
    content_map=[]
    for i,(title,start,end) in enumerate(ranges):
        name=f'text/section-{i:02d}.xhtml'
        chapter=epub.EpubHtml(title=title,file_name=name,lang='zh-CN')
        chunks=[]
        for n in range(start,end+1):
            page=pages[n]
            # Normalize the known chapter heading, preserving all section titles.
            if n==start:
                page=re.sub(r'^#{1,6}\s*(?:第[一二三四五六七八九十]+章|引\s*子|尾\s*声|后\s*记)\s*\n?', '',page,count=1)
            markup=renderer.render(page)
            markup=re.sub(r'<p>(——[^<]+)</p>',r'<p class="signature">\1</p>',markup)
            marker=f'<span id="pdf-page-{n}" class="source-page" epub:type="pagebreak" role="doc-pagebreak" aria-label="原书第{n-11}页"></span>'
            if chunks and continuations[n] and markup.startswith('<p>') and chunks[-1].rstrip().endswith('</p>'):
                chunks[-1]=chunks[-1].rstrip()[:-4]
                chunks.append(marker+markup[3:])
            else:
                chunks.append(marker+markup)
            page_links.append((name+f'#pdf-page-{n}',str(n-11)))
        body='\n'.join(chunks)
        sections=[]
        def heading(m):
            label=re.sub('<[^>]+>','',m.group(2)).strip()
            if not re.match(r'^\d+[ .、]?\s*\S',label):
                return m.group(0)
            anchor=f'section-{i}-{len(sections)+1}'
            sections.append(epub.Link(name+'#'+anchor,label,anchor))
            return f'<h2 id="{anchor}">{m.group(2)}</h2>'
        body=re.sub(r'<h([1-6])>(.*?)</h\1>',heading,body,flags=re.S)
        chapter.content=f'<h1>{html.escape(title)}</h1>'+body
        chapter.add_link(href='../style/novel.css',rel='stylesheet',type='text/css')
        book.add_item(chapter)
        spine.append(chapter)
        toc.append((chapter,sections) if sections else chapter)
        content_map.append({'title':title,'pdf_pages':[start,end],'printed_pages':[start-11,end-11],'sections':len(sections)})
        reading=''
        for n in range(start,end+1):
            part=pages[n]
            if reading and continuations[n]:
                reading=reading.rstrip()+part.lstrip()
            else:
                reading+='\n\n'+part
        (WORK/f'drafts/section-{i:02d}.md').write_text('# '+title+'\n\n'+reading.strip(),encoding='utf-8')
    book.toc=toc
    book.spine=spine
    nav=epub.EpubNav()
    book.add_item(nav)
    book.add_item(epub.EpubNcx())
    # Ebooklib adds semantic page-list from content pagebreaks.
    output=WORK/'exports/太阳鸟--郁秀--2000年版-校对候选.epub'
    epub.write_epub(str(output),book,{'epub3_pages':True,'pages_title':'原书页码'})
    (WORK/'review/content-map.json').write_text(json.dumps(content_map,ensure_ascii=False,indent=2),encoding='utf-8')
    print(output)
    print('23 narrative/backmatter sections; 431 printed body pages; candidate requires review')

if __name__=='__main__':
    main()
