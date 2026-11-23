"""Book-specific EPUB adapter preserving OCR evidence, marginalia and source pages."""
from pathlib import Path
import argparse,collections,difflib,hashlib,html,json,re,zipfile,uuid
import pymupdf as fitz
from ebooklib import epub
from markdown_it import MarkdownIt
from latex2mathml.converter import convert
from lxml import etree

ROOT=Path(__file__).resolve().parents[1];WORK=ROOT/'work/mankiw-micro-10-zh'
PDF=Path('D:/Text/_tools/ebook-workbench/work/mankiw-micro-10-zh/sources/经济学原理（第10版）微观经济学分册.pdf')
TITLE='经济学原理（第10版）：微观经济学分册'
EPUBNS='http://www.idpf.org/2007/ops';XHTML='http://www.w3.org/1999/xhtml'
MD=MarkdownIt('commonmark',{'html':True}).enable('table')
CSS='''body{font-family:serif;line-height:1.8;color:inherit;margin:0;padding:0 4%;}
h1,h2,h3,h4{font-family:sans-serif;line-height:1.4;break-after:avoid;text-indent:0;}
h1{font-size:1.65em;margin:1.3em 0 .8em;border-bottom:2px solid #b89835;padding-bottom:.5em;}
h2{font-size:1.3em;margin:1.6em 0 .7em;}h3{font-size:1.12em;margin:1.2em 0 .6em;}
p{margin:.35em 0;text-indent:2em;}p.continuation,p.caption,.book-info p,aside p{ text-indent:0;}
figure{margin:1.2em 0;text-align:center;}figure img{max-width:100%;height:auto;object-fit:contain;}
figcaption{font-size:.88em;text-align:left;line-height:1.6;margin:.45em 0;}
.source-page{display:block;height:0;line-height:0;visibility:hidden;}
.source-scan img{width:100%;max-height:none;} .chapter-banner img{max-height:18em;}
.terms{margin:1em 0;padding:.7em 1em;border-left:.2em solid #b89835;background:rgba(184,152,53,.08);font-size:.92em;}
.terms p{margin:.25em 0;} .footnote{font-size:.85em;border-top:1px solid #aaa;margin-top:1em;padding-top:.5em;}
.noteref{font-size:.72em;vertical-align:super;text-indent:0;} .math-block{overflow-x:auto;text-align:center;margin:.8em 0;}
math{font-size:1em;}ul,ol{padding-left:1.6em;}li{margin:.4em 0;}li p{text-indent:0;}
table{border-collapse:collapse;font-size:.9em;}td,th{border:1px solid #aaa;padding:.4em;}
.part{font-family:sans-serif;font-size:.9em;letter-spacing:.1em;color:#8b6f20;margin:1.2em 0 0;text-indent:0;}
.book-info{font-size:.95em;}.book-info dt{font-weight:bold;margin-top:.6em;}.book-info dd{margin-left:0;}
blockquote{margin:1em .5em;padding-left:1em;border-left:2px solid #aaa;}blockquote p{text-indent:0;}
@media(max-width:480px){body{padding:0 3%;}h1{font-size:1.5em;}figure{margin:1em 0;}}
'''
PARTS={1:'第1篇 导言',4:'第2篇 市场如何运行',7:'第3篇 市场和福利',10:'第4篇 公共部门经济学',14:'第5篇 企业行为与产业组织',19:'第6篇 劳动市场经济学',22:'第7篇 深入研究的论题'}

def tidy(s):
 s=str(s or '').replace('\x00','').replace('\r','')
 s=re.sub(r'(?<=[\u3400-\u9fff]) +(?=[\u3400-\u9fff])','',s)
 return s.strip()

def norm(s):return re.sub(r'[\W_]+','',tidy(s)).lower()

def markup(s,inline=False):
 s=tidy(s)
 placeholders={}
 def math(m):
  expr=m.group(1).strip();key=f'MANKIWMATH{len(placeholders)}TOKEN'
  try: val=convert(expr)
  except Exception:val='<code>'+html.escape(expr)+'</code>'
  placeholders[key]=val;return key
 s=re.sub(r'\$\$(.*?)\$\$',math,s,flags=re.S)
 s=re.sub(r'\$([^\n$]+)\$',math,s)
 text=MD.renderInline(s) if inline else MD.render(s)
 for k,v in placeholders.items():text=text.replace(k,v)
 return text

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--partial',action='store_true');args=ap.parse_args()
 state=json.loads((WORK/'parse-state.json').read_text(encoding='utf-8'))
 if state['stage']!='extracted' and not args.partial:raise RuntimeError('Full 566-page extraction required')
 source=fitz.open(PDF);pages=[]
 for f in sorted((WORK/'segments').glob('pages-*/structured_content.json')):
  if not (f.parent/'complete.json').exists():continue
  data=json.loads(f.read_text(encoding='utf-8'))
  for p in data['pages']:p['segment']=str(f.parent)
  pages.extend(data['pages'])
 indices=[p['page_idx'] for p in pages]
 if indices!=list(range(len(pages))):raise RuntimeError('Missing/duplicate/nonsequential source pages')
 if not args.partial and len(pages)!=566:raise RuntimeError('Page coverage incomplete')
 toc=json.loads((WORK/'aux-toc.json').read_text(encoding='utf-8'))
 corrections=json.loads((WORK/'source-corrections.json').read_text(encoding='utf-8'))
 if corrections['source_sha256']!=state['sha256']:raise RuntimeError('Correction source mismatch')
 # Printed source table of contents spells 税收; auxiliary bookmark said 赋税.
 toc=[(level,label.replace('应用：赋税的代价','应用：税收的代价'),page) for level,label,page in toc]
 docgroups=[('书前',2,28)]+[(label,page,(toc[i+1][2]-1 if i+1<len(toc) else 565)) for i,(level,label,page) in enumerate(toc) if level==1]
 # Compute main chapter ranges from level-one entries only.
 top=[x for x in toc if x[0]==1]
 docgroups=[('书前',2,28)]+[(label,page,top[i+1][2]-1 if i+1<len(top) else 565) for i,(_,label,page) in enumerate(top)]+[('封底',566,566)]
 book=epub.EpubBook();book.set_identifier('urn:uuid:'+str(uuid.uuid5(uuid.NAMESPACE_URL,'mankiw-micro-10-zh:'+state['sha256'])))
 book.set_title(TITLE+'（自制EPUB·校对稿）');book.set_language('zh-CN')
 book.add_author('N.格里高利·曼昆');book.add_author('梁小民',role='trl',uid='translator1');book.add_author('梁砾',role='trl',uid='translator2')
 book.add_metadata('DC','publisher','北京大学出版社');book.add_metadata('DC','date','2025-09')
 book.add_metadata('DC','source','ISBN 9787301361238；2025年中文第10版扫描本')
 book.add_metadata('DC','subject','经济学；微观经济学')
 book.add_metadata('DC','description','正式中文译本扫描转换的本机校对稿。保留23章、术语表、索引、图表和源页定位；尚未逐字审定全文。')
 cover=WORK/'cover-source.png';book.set_cover('images/cover.png',cover.read_bytes())
 css=epub.EpubItem(uid='style',file_name='style/book.css',media_type='text/css',content=CSS.encode());book.add_item(css)
 resources={};audit={'source_sha256':state['sha256'],'page_count':len(pages),'blocks':collections.Counter(),'assets':[],'heading_matches':[],'unmatched_navigation':[],'footnotes':0,'terms':0,'table_images':0,'formula_fallbacks':0,'reader_validation':'pending','full_character_proofread':False}
 def image(path):
  path=Path(path);key=str(path.resolve())
  if key not in resources:
   if not path.is_file():raise FileNotFoundError(path)
   name=f'images/asset-{len(resources):04d}{path.suffix.lower()}';resources[key]=name
   media='image/png' if path.suffix.lower()=='.png' else 'image/jpeg'
   book.add_item(epub.EpubItem(uid=f'image{len(resources)}',file_name=name,media_type=media,content=path.read_bytes()))
   audit['assets'].append({'href':name,'source':key})
  return '../'+resources[key]
 def crop(page,bbox,label):
  target=WORK/'source-crops'/f'p{page+1:04d}-{label}.png';target.parent.mkdir(exist_ok=True)
  if not target.exists():
   rect=source[page].rect
   clip=fitz.Rect(bbox[0]*rect.width,bbox[1]*rect.height,bbox[2]*rect.width,bbox[3]*rect.height)
   source[page].get_pixmap(matrix=fitz.Matrix(2,2),clip=clip).save(target)
  return image(target)
 def native_container(page,bbox):
  rect=source[page].rect
  wanted=fitz.Rect(bbox[0]*rect.width,bbox[1]*rect.height,bbox[2]*rect.width,bbox[3]*rect.height)
  candidates=[];native=[fitz.Rect(im['bbox']) for im in source[page].get_image_info()]
  for im in native:
   if im.get_area()/rect.get_area()>.85:continue
   overlap=(wanted&im).get_area()/max(wanted.get_area(),1)
   if overlap>.94 and im.get_area()>=wanted.get_area()*.95:candidates.append(im)
  if not candidates:return bbox,False
  container=min(candidates,key=lambda im:im.get_area())
  # The original OCR PDF often stored a figure title strip immediately above its box.
  for im in native:
   if im.get_area()/rect.get_area()>.85 or im==container:continue
   width_overlap=max(0,min(im.x1,container.x1)-max(im.x0,container.x0))/max(min(im.width,container.width),1)
   gap=min(abs(im.y1-container.y0),abs(container.y1-im.y0))
   if width_overlap>.85 and gap<3 and im.height<rect.height*.12:container=container|im
  container=container&rect
  return [container.x0/rect.width,container.y0/rect.height,container.x1/rect.width,container.y1/rect.height],True
 info=epub.EpubHtml(title='书目信息与制作说明',file_name='text/info.xhtml',lang='zh-CN')
 info.content=f'''<h1>书目信息</h1><section class="book-info"><dl><dt>书名</dt><dd>{TITLE}</dd><dt>作者</dt><dd>N.格里高利·曼昆（N. Gregory Mankiw）</dd><dt>译者</dt><dd>梁小民、梁砾</dd><dt>原书版本</dt><dd>北京大学出版社，2025年9月，第10版；ISBN 9787301361238</dd></dl><h2>制作说明</h2><p>本文件由用户提供的566页中文扫描PDF转换为可重排EPUB，保留原译，不作摘要或重译。扫描识别在本机完成；疑难图表以原图保留。</p><p>这是本机校对稿。章节、页覆盖、资源及链接经过检查，代表性页面对照原扫描；尚未逐字复核全文，识别文字可能仍有错误。需要精确引用时请核对原版。</p><p>可通过目录访问章节和小节，通过来源页目录定位原PDF页面。原书边码、印刷页码与PDF序号可能不同。</p><p>书目核验：<a href="https://book.douban.com/subject/37527745/">豆瓣同ISBN条目</a>，2026年10月4日。封面采用本书扫描封面，同版公开封面仅作版本核对。</p></section>'''
 info.add_link(href='../style/book.css',rel='stylesheet',type='text/css');book.add_item(info)
 spine=['cover','nav',info];navtree=[epub.Link(info.file_name,'书目信息与制作说明','info')];page_links=[];docs=[]
 for gi,(label,first,last) in enumerate(docgroups):
  selected=[p for p in pages if first<=p['page_idx']+1<=last]
  if not selected:continue
  name=f'text/section-{gi:02d}.xhtml';body=[];childnav=[]
  chapnum=re.match(r'第(\d+)章',label);chapnum=int(chapnum[1]) if chapnum else None
  if chapnum in PARTS:body.append(f'<p class="part">{PARTS[chapnum]}</p>')
  body.append(f'<h1 id="chapter">{html.escape(label)}</h1>')
  seenheads=set();pending=[]
  for p in selected:
   pg=p['page_idx']+1;seg=Path(p['segment']);anchor=f'p{pg:04d}'
   body.append(f'<span class="source-page" id="{anchor}" epub:type="pagebreak" role="doc-pagebreak" aria-label="PDF第{pg}页"></span>')
   page_links.append((name+'#'+anchor,f'PDF {pg}'))
   # Scan-preserved front legal pages, printed contents and back cover.
   if pg in set(range(2,6))|set(range(18,29))|{566}:
    src=crop(pg-1,[0,0,1,1],'full')
    body.append(f'<figure class="source-scan"><img src="{src}" alt="{html.escape(label)}，原PDF第{pg}页" /></figure>');continue
   blocks=[dict(b) for b in p['blocks']]
   for correction in corrections['corrections']:
    if correction['page']==pg and correction['action']=='insert_missing_heading':
     added={'type':'paragraph_title','content':correction['content'],'bbox':correction['bbox']}
     pos=next((bi for bi,b in enumerate(blocks) if b.get('bbox',[0,0,0,0])[1]>=added['bbox'][3]),len(blocks))
     blocks.insert(pos,added)
     audit.setdefault('source_verified_corrections',[]).append(correction)
   for bi,b in enumerate(blocks):
    box=b.get('bbox',[0,0,1,1]);text=tidy(b.get('content',''))
    if b['type'] in ('header','footer') and box[1]>=.08 and box[3]<=.903 and text:
     if len(text)==1 and box[2]-box[0]<.12:continue
     audit.setdefault('restored_misclassified',[]).append({'page':pg,'original_type':b['type'],'text':text})
     b['type']='text'
   containers={}
   for bi,b in enumerate(blocks):
    if b['type'] in ('chart','table'):
     box,expanded=native_container(pg-1,b.get('bbox',[0,0,1,1]))
     if expanded:containers[bi]=box
   candidates=[(lvl,t,idx) for idx,(lvl,t,tp) in enumerate(toc) if tp==pg and lvl>1]
   assignments={};used=set()
   for lvl,target,idx in candidates:
    scores=[]
    for bi,b in enumerate(blocks):
     if bi in used or b['type'] not in ('paragraph_title','doc_title','text'):continue
     text=b.get('content','');score=difflib.SequenceMatcher(None,norm(target),norm(text)).ratio()
     if b['type'] in ('paragraph_title','doc_title'):score+=.12
     # Category and subtitle were printed together but are often separate OCR blocks.
     if text.strip() in ('参考资料','案例研究','新闻摘录') and target.startswith(text.strip()):score=.9
     scores.append((score,bi))
    if scores and max(scores)[0]>=.68:
     score,bi=max(scores);used.add(bi);assignments[bi]=(lvl,target,idx)
     audit['heading_matches'].append({'page':pg,'label':target,'score':round(score,3),'ocr':blocks[bi].get('content','')})
    else:
     audit['unmatched_navigation'].append({'page':pg,'label':target,'level':lvl})
     # A valid page target is preferable to inventing a missing body heading.
     childnav.append((lvl,epub.Link(name+'#'+anchor,target,f'nav-{idx}')))
   terms=[];notes=[];pageparts=[]
   for bi,b in enumerate(blocks):
    typ=b['type'];audit['blocks'][typ]+=1;text=tidy(b.get('content',''));box=b.get('bbox',[0,0,1,1])
    if typ in ('footer','header','page_number','discarded'):continue
    if typ=='page_footnote':notes.append(text);continue
    if typ=='aside_text' and re.fullmatch(r'\d{1,4}',text) and (box[0]<.08 or box[2]>.92):continue
    if typ in ('text','aside_text','ref_text') and bi not in assignments:
     inside=next((ci for ci,cb in containers.items() if box[0]>=cb[0]-.005 and box[1]>=cb[1]-.005 and box[2]<=cb[2]+.005 and box[3]<=cb[3]+.005),None)
     if inside is not None:
      audit.setdefault('figure_text_preserved_in_scan',[]).append({'page':pg,'text':text,'figure_block':inside});continue
    marginal=typ=='text' and pg>=29 and box[2]-box[0]<.22 and (box[0]>.74 or box[2]<.25) and len(text)<200
    if typ=='aside_text' or marginal:
     if text:terms.append(text)
     continue
    if bi in assignments:
     level,target,idx=assignments[bi];level=min(4,max(2,level));hid=f'h{idx:04d}'
     pageparts.append(f'<h{level} id="{hid}">{html.escape(target)}</h{level}>')
     childnav.append((level,epub.Link(name+'#'+hid,target,f'nav-{idx}')));seenheads.add(norm(target));continue
    if typ in ('paragraph_title','doc_title'):
     if norm(text)==norm(label) or (chapnum and re.match(r'^第\s*'+str(chapnum)+r'\s*章',text)) or (chapnum and pg==first and norm(text)==norm(re.sub(r'^第\d+章\s*','',label))):continue
     level=3 if re.match(r'^\d+\.\d+\.\d+',text) else 2
     if text:pageparts.append(f'<h{level}>{markup(text,True)}</h{level}>')
     continue
    if typ in ('image','chart','table'):
     if chapnum and pg==first and typ=='image' and box[1]<.15 and box[3]<.28:
      # This narrow scan strip contains only the chapter title already rendered above.
      audit.setdefault('chapter_title_strips_replaced',[]).append({'page':pg,'bbox':box});continue
     if bi in containers:
      src=crop(pg-1,containers[bi],f'container{bi}')
      audit.setdefault('expanded_source_figures',[]).append({'page':pg,'original_bbox':box,'source_bbox':containers[bi]})
     else:
      src=b.get('image_source');src=image(seg/src) if src else crop(pg-1,box,f'block{bi}')
     caps=b.get('captions',[]);caps=[str(x.get('content','')) if isinstance(x,dict) else str(x) for x in caps]
     caption=' '.join(caps);alt=caption or ('表格' if typ=='table' else '图表' if typ=='chart' else '原书插图')+f'（PDF第{pg}页）'
     cls='chapter-banner' if pg==first and typ=='image' and box[1]<.3 else 'book-figure'
     pageparts.append(f'<figure class="{cls}"><img src="{src}" alt="{html.escape(alt,quote=True)}" />'+(f'<figcaption>{markup(caption,True)}</figcaption>' if caption else '')+'</figure>')
     if typ=='table':audit['table_images']+=1
     for note in b.get('footnotes',[]):pageparts.append(markup(str(note)))
     continue
    if typ in ('interline_equation','equation','formula'):
     # OCR produced syntactically valid but incorrect equations (e.g. Δy → Δγ).
     # Source pixels are authoritative; retain every display formula without guessing.
     src=crop(pg-1,box,f'equation{bi}')
     pageparts.append(f'<figure class="formula"><img src="{src}" alt="原书公式，PDF第{pg}页" /></figure>')
     audit['formula_fallbacks']+=1
     continue
    if text:
     rendered=markup(text)
     if b.get('continues_prev'):rendered=rendered.replace('<p>','<p class="continuation">',1)
     pageparts.append(rendered)
   body.extend(pageparts)
   if terms:
    body.append('<aside class="terms" aria-label="原书边栏">'+''.join(markup(t) for t in terms)+'</aside>');audit['terms']+=len(terms)
   if notes:
    refs=' '.join(f'<a id="ref-{pg}-{j}" class="noteref" epub:type="noteref" role="doc-noteref" href="#fn-{pg}-{j}">注{j+1}</a>' for j in range(len(notes)))
    body.append('<p class="caption">'+refs+'</p>')
    for j,text in enumerate(notes):
     body.append(f'<aside id="fn-{pg}-{j}" class="footnote" epub:type="footnote" role="doc-footnote">{markup(text)}<p><a href="#ref-{pg}-{j}">返回注号</a></p></aside>');audit['footnotes']+=1
  doc=epub.EpubHtml(title=label,file_name=name,lang='zh-CN');doc.content='\n'.join(body);doc.add_link(href='../style/book.css',rel='stylesheet',type='text/css')
  if '<math' in doc.content:doc.properties.append('mathml')
  book.add_item(doc);spine.append(doc);docs.append({'file':name,'title':label,'pages':[first,min(last,len(pages))]})
  # Hierarchical navigation, using verified OCR heading matches and source-page fallbacks.
  nested=[];i=0
  while i<len(childnav):
   level,link=childnav[i];children=[];j=i+1
   if level==2:
    while j<len(childnav) and childnav[j][0]>2:children.append(childnav[j][1]);j+=1
   nested.append((epub.Section(link.title,link.href),tuple(children)) if children else link);i=j
  navtree.append((epub.Section(label,name+'#chapter'),tuple(nested)) if nested else epub.Link(name+'#chapter',label,f'chapter-{gi}'))
 book.toc=tuple(navtree);book.spine=spine;book.add_item(epub.EpubNav());book.add_item(epub.EpubNcx())
 candidate=WORK/('partial.epub' if args.partial else 'candidate.epub')
 epub.write_epub(str(candidate),book,{'epub3_pages':False})
 # Add the source-cover pagebreak and full source-page navigation to the generated nav.
 with zipfile.ZipFile(candidate) as z:items=[(x,z.read(x.filename)) for x in z.infolist()]
 new=[]
 for info,data in items:
  if info.filename=='EPUB/cover.xhtml':
   root=etree.fromstring(data);body=root.find('{'+XHTML+'}body')
   span=etree.Element('{'+XHTML+'}span',id='p0001',attrib={'{'+EPUBNS+'}type':'pagebreak','role':'doc-pagebreak','aria-label':'PDF第1页'})
   body.insert(0,span);data=etree.tostring(root,xml_declaration=True,encoding='utf-8')
  if info.filename=='EPUB/nav.xhtml':
   root=etree.fromstring(data);body=root.find('{'+XHTML+'}body');nav=etree.SubElement(body,'{'+XHTML+'}nav',attrib={'{'+EPUBNS+'}type':'page-list','id':'source-pages','hidden':'hidden'})
   h=etree.SubElement(nav,'{'+XHTML+'}h2');h.text='原PDF来源页';ol=etree.SubElement(nav,'{'+XHTML+'}ol')
   for href,label in [('cover.xhtml#p0001','PDF 1')]+page_links:
    li=etree.SubElement(ol,'{'+XHTML+'}li');a=etree.SubElement(li,'{'+XHTML+'}a',href=href);a.text=label
   data=etree.tostring(root,xml_declaration=True,encoding='utf-8')
  new.append((info,data))
 with zipfile.ZipFile(candidate.with_suffix('.tmp'),'w') as z:
  for info,data in new:z.writestr(info,data)
 candidate.with_suffix('.tmp').replace(candidate)
 unpack=WORK/('preview-partial' if args.partial else 'preview');unpack.mkdir(exist_ok=True)
 with zipfile.ZipFile(candidate) as z:z.extractall(unpack)
 audit['documents']=docs;audit['bytes']=candidate.stat().st_size;audit['stage']='styled';audit['candidate']=str(candidate)
 (WORK/('partial-audit.json' if args.partial else 'build-audit.json')).write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps({'candidate':str(candidate),'pages':len(pages),'documents':len(docs),'images':len(resources),'unmatched_navigation':len(audit['unmatched_navigation']),'bytes':candidate.stat().st_size},ensure_ascii=False))

if __name__=='__main__':main()
