"""Full resource/link/page-coverage audit of the generated Mankiw EPUB."""
from pathlib import Path,PurePosixPath
from urllib.parse import unquote,urlsplit
import collections,json,posixpath,re,zipfile
from lxml import etree
ROOT=Path(__file__).resolve().parents[2];WORK=ROOT/'work/mankiw-micro-10-zh';P=WORK/'candidate.epub'
z=zipfile.ZipFile(P);names=set(z.namelist());issues=[];roots={};ids={};pageids=[]
for name in names:
 if name.endswith(('.xhtml','.opf','.ncx')):
  try:r=etree.fromstring(z.read(name));roots[name]=r
  except Exception as e:issues.append({'kind':'xml','file':name,'error':str(e)});continue
  nodes=r.xpath('//*[@id]');vals=[n.get('id') for n in nodes];ids[name]=set(vals)
  for v,c in collections.Counter(vals).items():
   if c>1:issues.append({'kind':'duplicate_id','file':name,'id':v})
  pageids.extend(v for v in vals if re.fullmatch(r'p\d{4}',v))
for name,r in roots.items():
 for node in r.xpath('//*[@href or @src]'):
  for attr in ['href','src']:
   href=node.get(attr)
   if not href:continue
   url=urlsplit(href)
   if url.scheme or href.startswith('//'):continue
   path=unquote(url.path);target=posixpath.normpath(posixpath.join(posixpath.dirname(name),path)) if path else name
   if target not in names:issues.append({'kind':'missing_resource','file':name,'href':href})
   elif url.fragment and unquote(url.fragment) not in ids.get(target,set()):issues.append({'kind':'missing_anchor','file':name,'href':href})
css=z.read('EPUB/style/book.css').decode()
for src in re.findall(r'url\([\"\']?([^\)\"\']+)',css):
 if not src.startswith(('data:','http')) and posixpath.normpath('EPUB/style/'+src) not in names:issues.append({'kind':'css_resource','src':src})
if set(pageids)!={f'p{i:04d}' for i in range(1,567)}:issues.append({'kind':'source_page_coverage','missing':sorted({f'p{i:04d}' for i in range(1,567)}-set(pageids))})
audit=json.loads((WORK/'build-audit.json').read_text(encoding='utf-8'));docs=audit['documents'];chapters=[d for d in docs if re.match(r'^第\d+章',d['title'])]
if len(chapters)!=23:issues.append({'kind':'chapter_count','count':len(chapters)})
for label in ['术语表','索引']:
 if not any(d['title']==label for d in docs):issues.append({'kind':'missing_backmatter','label':label})
nav=roots['EPUB/nav.xhtml'];navlinks=len(nav.xpath('//*[local-name()="nav" and @id="id"]/descendant::*[local-name()="a"]'))
textlen=sum(len(''.join(r.itertext())) for n,r in roots.items() if n.startswith('EPUB/text/section-'))
report={'passed':not issues,'issues':issues,'source_pages':len(set(pageids)),'chapters':len(chapters),'documents':len(docs),'assets':len(audit['assets']),'restored_body_blocks':len(audit.get('restored_misclassified',[])),'source_formula_crops':audit['formula_fallbacks'],'source_table_images':audit['table_images'],'terms':audit['terms'],'footnotes':audit['footnotes'],'text_characters_including_titles':textlen,'unmatched_navigation':audit['unmatched_navigation'],'full_character_proofread':False,'checks':['XML parsing','all internal resource references','all fragment links','duplicate anchors','566 source-page anchors','23 chapters and backmatter']}
(WORK/'structure-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False,indent=2));raise SystemExit(0 if not issues else 1)
