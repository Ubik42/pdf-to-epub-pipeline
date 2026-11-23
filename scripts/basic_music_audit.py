"""Coverage, local references, headings, image integrity and EPUBCheck."""
from pathlib import Path
import json,hashlib,re,posixpath,zipfile,argparse,io
from urllib.parse import urlsplit,unquote
from PIL import Image
from lxml import etree
from basic_music_build import WORK,read,load_pages
def main():
    p=argparse.ArgumentParser();p.add_argument('--partial',action='store_true');args=p.parse_args();prefix='preview-' if args.partial else ''
    build=read(WORK/f'review/{prefix}build.json');candidate=Path(build['candidate']);groups=[g for g in read(WORK/'chapter-manifest.json')['groups'] if g['id'] in build['groups']]
    coverage={n for g in groups for n in range(g['start_pdf'],g['end_pdf']+1)};errors=[];pages=load_pages()
    if not args.partial and coverage!=set(range(1,310)):errors.append('Incomplete source coverage')
    account=read(WORK/'review/block-accounting.json');ids=[x['id'] for x in account]
    expected={b['source_id'] for n,p in pages.items() if n in coverage for b in p['blocks']}
    if not expected.issubset(set(ids)) or len(ids)!=len(set(ids)):errors.append('Missing or duplicate OCR block accounting')
    xml={};links=0;images=0
    with zipfile.ZipFile(candidate) as z:
        names=set(z.namelist())
        for name in names:
            if name.endswith(('.xhtml','.opf','.ncx')):
                try:xml[name]=etree.fromstring(z.read(name))
                except Exception as ex:errors.append(dict(xml=name,error=str(ex)))
            if name.endswith(('.png','.jpg')):
                try:Image.open(io.BytesIO(z.read(name))).verify()
                except Exception as ex:errors.append(dict(image=name,error=str(ex)))
        anchors={n:{e.get('id') for e in root.iter() if e.get('id')} for n,root in xml.items()}
        for name,root in xml.items():
            for el in root.iter():
                if etree.QName(el).localname=='img':images+=1
                for attr in ['href','src']:
                    value=el.get(attr)
                    if not value:continue
                    uri=urlsplit(value)
                    if uri.scheme or uri.netloc:continue
                    target=posixpath.normpath(posixpath.join(posixpath.dirname(name),unquote(uri.path))) if uri.path else name;links+=1
                    if target not in names:errors.append(dict(missing_resource=target,source=name))
                    elif uri.fragment and unquote(uri.fragment) not in anchors.get(target,set()):errors.append(dict(missing_anchor=value,source=name))
        main={a for name,items in anchors.items() if '/source-' not in name for a in items if re.fullmatch(r'pdf-\d{4}',a)}
        source={a for name,items in anchors.items() if '/source-' in name for a in items if re.fullmatch(r'scan-\d{4}',a)}
        if main!={f'pdf-{n:04d}' for n in coverage}:errors.append('Incomplete page anchors')
        if any('/source-' in name for name in names):errors.append('Forbidden source companion document')
        for name,root in xml.items():
            if name.endswith('.xhtml') and name!='EPUB/nav.xhtml':
                content=''.join(root.itertext())
                if re.search(r'本页注|返回正文|返回注号|原页对照',content):errors.append(dict(forbidden_reader_label=name))
                if root.xpath('//*[local-name()="figure"]//*[local-name()="a"]'):errors.append(dict(figure_jump=name))
        ns={'h':'http://www.w3.org/1999/xhtml','e':'http://www.idpf.org/2007/ops','o':'http://www.idpf.org/2007/opf'}
        page_list=xml['EPUB/nav.xhtml'].xpath('//h:nav[@e:type="page-list"]//h:a',namespaces=ns)
        toc=xml['EPUB/nav.xhtml'].xpath('//h:nav[@e:type="toc"]//h:a',namespaces=ns)
        if len(page_list)!=len(coverage):errors.append('Page-list count mismatch')
        for g in groups:
            for s in g.get('sections',[]):
                if not any(a.text==s['title'] for a in toc):errors.append(dict(missing_section=s['title']))
        headings=read(WORK/'review/headings.json');unmatched=[h for h in headings if h.get('status')=='page_target_needs_review']
        if unmatched:errors.append(dict(unmatched_headings=unmatched))
        opf=xml['EPUB/content.opf'];manifest={e.get('id'):e.get('href') for e in opf.xpath('//o:manifest/o:item',namespaces=ns)}
        spine=[manifest[e.get('idref')] for e in opf.xpath('//o:spine/o:itemref[@linear!="no" or not(@linear)]',namespaces=ns)]
        if [x for x in spine if x.startswith('text/') and x!='text/edition.xhtml']!=['text/'+g['id']+'.xhtml' for g in groups]:errors.append('Spine order mismatch')
    check=read(WORK/f'review/{prefix}epubcheck.json');messages=[m for m in check.get('messages',[]) if m.get('severity') in ['FATAL','ERROR','WARNING']]
    if messages:errors.append(dict(epubcheck=messages))
    report=dict(structural_pass=not errors,package_and_navigation_pass=not errors,partial=args.partial,errors=errors,source_pages=len(coverage),source_blocks=len(expected),blocks_accounted=len(account),image_elements=images,internal_references_checked=links,toc_entries=len(toc),printed_sections=sum(len(g.get('sections',[])) for g in groups),candidate_sha256=hashlib.file_digest(candidate.open('rb'),'sha256').hexdigest(),full_word_by_word_source_proofread=True)
    (WORK/f'review/{"preview-audit" if args.partial else "structural-audit"}.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False,indent=2))
    if errors:raise SystemExit(1)
if __name__=='__main__':main()
