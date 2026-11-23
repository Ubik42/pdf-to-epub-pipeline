"""Check source coverage, every resource/link/anchor, TOC, spine and EPUBCheck."""
from pathlib import Path
import argparse,hashlib,json,posixpath,re,zipfile
from urllib.parse import urlsplit,unquote
from lxml import etree
from adler_build import WORK,read,load_pages

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--partial',action='store_true');args=parser.parse_args()
    build=read(WORK/f'review/{"preview-build" if args.partial else "build"}.json');candidate=Path(build['candidate'])
    pages=load_pages();groups=read(WORK/'chapter-manifest.json')['groups'];selected=[g for g in groups if g['id'] in build['groups']]
    coverage={n for g in selected for n in range(g['start_pdf'],g['end_pdf']+1)}
    if 615 in coverage and 813 in pages and 814 in pages:coverage.update([813,814])
    errors=[]
    source_complete=read(WORK/'review/source-completeness.json') if (WORK/'review/source-completeness.json').exists() else None
    if not args.partial and (not source_complete or not source_complete.get('passed')):
        errors.append({'source_completeness_unresolved':source_complete.get('missing_printed_pages') if source_complete else 'not_checked'})
    if not args.partial and coverage!=set(range(1,815)):errors.append('Incomplete original-source and repair-page coverage')
    account=read(WORK/'review/block-accounting.json');ids=[a['id'] for a in account]
    expected={b['source_id'] for n,p in pages.items() if n in coverage for b in p['blocks']}
    if not expected.issubset(set(ids)) or len(ids)!=len(set(ids)):errors.append('Missing or duplicate source block accounting')
    xml={};links=0;footnotes=0;images=0
    with zipfile.ZipFile(candidate) as book:
        names=set(book.namelist())
        for name in names:
            if name.endswith(('.xhtml','.opf','.ncx')):
                try:xml[name]=etree.fromstring(book.read(name))
                except Exception as ex:errors.append({'xml':name,'error':str(ex)})
        anchors={name:{e.get('id') for e in root.iter() if e.get('id')} for name,root in xml.items()}
        for name,root in xml.items():
            if not name.endswith('.xhtml') or name=='EPUB/nav.xhtml':continue
            body=root.find('{http://www.w3.org/1999/xhtml}body')
            visible=''.join(body.itertext()) if body is not None else ''
            if any(label in visible for label in ['返回正文','返回注号','本页注']):errors.append({'reading_controls_in_content':name})
            if root.xpath('//*[contains(concat(" ",normalize-space(@class)," ")," source-jump ")]'):errors.append({'source_page_labels_in_body':name})
            if name.startswith('EPUB/text/chapter-'):
                if any('source-' in (a.get('href') or '') for a in root.iter('{http://www.w3.org/1999/xhtml}a')):errors.append({'source_jumps_in_chapter':name})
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
                    if target not in names:errors.append({'missing_resource':target,'from':name})
                    elif uri.fragment and unquote(uri.fragment) not in anchors.get(target,set()):errors.append({'missing_anchor':value,'from':name})
        ns={'h':'http://www.w3.org/1999/xhtml','e':'http://www.idpf.org/2007/ops','o':'http://www.idpf.org/2007/opf'}
        page_list=xml['EPUB/nav.xhtml'].xpath('//h:nav[@e:type="page-list"]//h:a',namespaces=ns)
        if len(page_list)!=len(coverage):errors.append({'page_list_count':len(page_list),'expected':len(coverage)})
        main_anchors={k for name,items in anchors.items() if name.startswith('EPUB/text/') and '/source-' not in name for k in items if re.fullmatch(r'pdf-\d{4}',k)}
        if main_anchors!={f'pdf-{n:04d}' for n in coverage}:errors.append('Incomplete main page anchors')
        scan_anchors={k for name,items in anchors.items() if '/source-' in name for k in items if re.fullmatch(r'scan-\d{4}',k)}
        if build.get('include_source_comparison',True):
            if scan_anchors!={f'scan-{n:04d}' for n in coverage}:errors.append('Incomplete original scans')
        else:
            if scan_anchors:errors.append('Unexpected embedded source comparison')
            if any(not (WORK/f'source-scans/page-{n:04d}.png').is_file() for n in coverage):errors.append('Missing engineering source scans')
        toc=xml['EPUB/nav.xhtml'].xpath('//h:nav[@e:type="toc"]//h:a',namespaces=ns)
        toc_targets={a.get('href') for a in toc}
        for g in selected:
            for s in g.get('sections',[]):
                if not any(a.text==s['title'] and a.get('href','').startswith('text/'+g['id']+'.xhtml#') for a in toc):errors.append({'missing_printed_section':s['title']})
        opf=xml['EPUB/content.opf'];manifest={e.get('id'):e.get('href') for e in opf.xpath('//o:manifest/o:item',namespaces=ns)}
        spine=[manifest[e.get('idref')] for e in opf.xpath('//o:spine/o:itemref[@linear!="no" or not(@linear)]',namespaces=ns)]
        actual=[x for x in spine if x.startswith('text/') and x not in ['text/edition.xhtml']]
        if actual!=['text/'+g['id']+'.xhtml' for g in selected]:errors.append({'spine':actual})
    checkpath=WORK/f'review/{"preview-epubcheck" if args.partial else "epubcheck"}.json'
    check=read(checkpath);messages=[m for m in check.get('messages',[]) if m.get('severity') in ['ERROR','FATAL','WARNING']]
    if messages:errors.append({'epubcheck':messages})
    package_errors=[e for e in errors if not (isinstance(e,dict) and 'source_completeness_unresolved' in e)]
    report={'structural_pass':not errors,'package_and_navigation_pass':not package_errors,'source_completeness_pass':bool(source_complete and source_complete.get('passed')),'partial':args.partial,'errors':errors,'source_pages':len(coverage),'source_blocks':len(expected),'blocks_accounted':len(account),'source_comparison_pages':len(scan_anchors),'image_elements':images,'internal_references_checked':links,'footnotes':footnotes,'toc_entries':len(toc),'printed_sections':sum(len(g.get('sections',[])) for g in selected),'candidate_sha256':hashlib.file_digest(candidate.open('rb'),'sha256').hexdigest(),'full_word_by_word_source_proofread':False,'reader_verified':False}
    (WORK/f'review/{"preview-audit" if args.partial else "structural-audit"}.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))
    if errors:raise SystemExit(1)

if __name__=='__main__':main()
