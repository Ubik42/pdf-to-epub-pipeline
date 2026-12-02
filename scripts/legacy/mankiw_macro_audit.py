"""Audit full source coverage, actual XHTML references, TOC, spine and evidence."""
from collections import Counter
import hashlib
import json
from pathlib import Path,PurePosixPath
import posixpath
import re
import zipfile
from urllib.parse import unquote,urlsplit
from lxml import etree
from mankiw_macro_build import WORK,load_pages,read,SECTION


def main():
    build=read(WORK/'review/build.json');candidate=Path(build['candidate']);pages=load_pages()
    assert set(pages)==set(range(1,410))
    accounting=read(WORK/'review/block-accounting.json')
    expected={b['source_id'] for p in pages.values() for b in p['blocks']}
    assert {b['id'] for b in accounting}==expected
    assert len({b['id'] for b in accounting})==len(accounting)
    errors=[];headings=read(WORK/'review/headings.json')
    actual_sections={m[1] for h in headings if (m:=SECTION.match(h['label']))}
    printed_sections={m[1] for n in range(18,24) for b in pages[n]['blocks'] for m in re.finditer(r'(?:^|\n)(?:- )?(\d{2}\.\d+(?:\.\d+)?)\s*[^\n]+',b.get('content',''))}
    missing=sorted(printed_sections-actual_sections)
    if missing:errors.append({'missing_printed_sections':missing})
    xml={};links=0;images=0;footnotes=0
    with zipfile.ZipFile(candidate) as book:
        names=set(book.namelist())
        for name in names:
            if name.endswith(('.xhtml','.opf','.ncx')):
                try:xml[name]=etree.fromstring(book.read(name))
                except Exception as ex:errors.append({'invalid_xml':name,'error':str(ex)})
        ids={n:{e.get('id') for e in root.iter() if e.get('id')} for n,root in xml.items()}
        for name,root in xml.items():
            for element in root.iter():
                if etree.QName(element).localname=='img':images+=1
                if element.get('{http://www.idpf.org/2007/ops}type')=='footnote':footnotes+=1
                for attr in ['href','src']:
                    value=element.get(attr)
                    if not value:continue
                    uri=urlsplit(value)
                    if uri.scheme or uri.netloc:continue
                    target=posixpath.normpath(posixpath.join(posixpath.dirname(name),unquote(uri.path))) if uri.path else name
                    links+=1
                    if target not in names:errors.append({'missing_target':target,'from':name})
                    elif uri.fragment and unquote(uri.fragment) not in ids.get(target,set()):errors.append({'missing_anchor':value,'from':name})
        nav=xml['EPUB/nav.xhtml'];ns={'h':'http://www.w3.org/1999/xhtml','e':'http://www.idpf.org/2007/ops','o':'http://www.idpf.org/2007/opf'}
        page_list=nav.xpath('//h:nav[@e:type="page-list"]//h:a',namespaces=ns)
        if len(page_list)!=409:errors.append({'page_list_count':len(page_list)})
        main_page_ids=[key for name,values in ids.items() if name.startswith('EPUB/text/') and not '/source-' in name for key in values if re.fullmatch(r'pdf-\d{4}',key)]
        if set(main_page_ids)!={f'pdf-{n:04d}' for n in range(1,410)}:errors.append({'main_source_anchors_incomplete':True})
        source_images=[element for name,root in xml.items() if '/source-' in name for element in root.iter() if etree.QName(element).localname=='img']
        if len(source_images)!=409:errors.append({'source_image_count':len(source_images)})
        opf=xml['EPUB/content.opf'];manifest={i.get('id'):i.get('href') for i in opf.xpath('//o:manifest/o:item',namespaces=ns)}
        spine=[{'file':manifest[i.get('idref')],'linear':i.get('linear','yes')} for i in opf.xpath('//o:spine/o:itemref',namespaces=ns)]
        chapters=[r['file'] for r in spine if re.match(r'text/chapter-\d+\.xhtml$',r['file']) and r['linear']=='yes']
        if chapters!=[f'text/chapter-{n}.xhtml' for n in range(24,39)]:errors.append({'chapter_spine':chapters})
        for n in range(24,39):
            root=xml[f'EPUB/text/chapter-{n}.xhtml'];text=''.join(root.itertext())
            if len(text)<1000:errors.append({'short_chapter':n,'chars':len(text)})
        cover=book.read('EPUB/images/cover.jpg')
        if len(cover)<1000:errors.append({'empty_cover':True})
    check=read(WORK/'review/epubcheck.json')
    messages=[m for m in check.get('messages',[]) if m['severity'] in {'FATAL','ERROR','WARNING'}]
    if messages:errors.append({'epubcheck_messages':messages})
    report={'structural_pass':not errors,'errors':errors,'source_pages':409,'source_blocks':len(expected),'source_blocks_accounted':len(accounting),'source_block_actions':dict(Counter(a['action'] for a in accounting)),'printed_sections':len(printed_sections),'body_sections':len(actual_sections),'missing_printed_sections':missing,'internal_references_checked':links,'image_elements':images,'source_comparison_images':len(source_images),'page_list_entries':len(page_list),'footnotes':footnotes,'chapter_spine':chapters,'epubcheck_messages':len(messages),'candidate_sha256':hashlib.file_digest(candidate.open('rb'),'sha256').hexdigest(),'full_word_by_word_source_proofread':False,'quality_grade':'本地校对稿；含完整原页对照','reader_verified':False}
    (WORK/'review/structural-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))
    if errors:raise SystemExit(1)


if __name__=='__main__':main()
