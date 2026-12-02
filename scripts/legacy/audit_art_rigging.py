"""Structural evidence for the Art of Rigging candidate, not visual sign-off."""
import json
import re
import sys
import zipfile
from pathlib import Path
from lxml import etree

work=Path(sys.argv[1])
data=json.loads((work/'structured.json').read_text(encoding='utf-8'))
documents={}
epub_name=sys.argv[2] if len(sys.argv)>2 else 'layout-preview.epub'
with zipfile.ZipFile(work/epub_name) as archive:
    for name in archive.namelist():
        if name.endswith('.xhtml'):
            documents[name]=etree.fromstring(archive.read(name))
ids={name:set(root.xpath('//@id')) for name,root in documents.items()}
all_ids=set().union(*ids.values())
represented={'p0001-b003':'cover', 'p0021-b008':'chapter-02-opener.png',
             'p0046-b010':'chapter-04-opener.png','p0074-b007':'chapter-05-opener.png'}
for root in documents.values():
    for figure in root.xpath('//*[local-name()="figure"]'):
        uid=figure.get('id')
        if uid and figure.xpath('.//*[local-name()="img"]'):
            represented[uid]='rendered figure with image'
missing=[u for u in data['units'] if u['kind']=='image' and u['id'] not in represented]
missing_anchors=[u['id'] for u in data['units'] if u['kind'] not in ('image','contents') and u['id'] not in all_ids]
broken=[]
for filename,root in documents.items():
    for href in root.xpath('//@href'):
        if '://' in href:continue
        path,sep,anchor=href.partition('#')
        target=str(Path(filename).parent/path).replace('\\','/') if path else filename
        if sep and (target not in ids or anchor not in ids[target]):broken.append([filename,href])
nav=next(root for name,root in documents.items() if name.endswith('/nav.xhtml'))
links=nav.xpath('//*[local-name()="nav" and @*[local-name()="type"]="toc"]//*[local-name()="a"]')
heading_map=[]
for filename,root in documents.items():
    if 'chapter-' not in filename:continue
    for e in root.iter():
        tag=etree.QName(e).localname
        if tag in ['h1','h2','h3','h4']:
            heading_map.append({'file':filename,'id':e.get('id'),'depth':int(tag[1]),'label':''.join(e.itertext())})
report={'kind':'structural_evidence_not_visual_acceptance','epub':epub_name,'source_images':sum(u['kind']=='image' for u in data['units']),
        'unrepresented_source_images':missing,'missing_source_anchors':missing_anchors,'broken_fragment_links':broken,'toc_links':len(links),
        'headings':heading_map}
(work/('candidate-structure-audit.json' if epub_name=='candidate.epub' else 'structure-audit.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='headings'},ensure_ascii=False))
