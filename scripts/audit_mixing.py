"""Full source coverage, local links, semantic counts and timing-table maths."""
import argparse
import collections
import json
import posixpath
import re
import zipfile
from pathlib import Path
from urllib.parse import unquote
from lxml import etree as ET

parser=argparse.ArgumentParser();parser.add_argument('work',type=Path);args=parser.parse_args();work=args.work
with zipfile.ZipFile(work/'混音指南（第4版）--视觉精修候选.epub') as archive:
    files=set(archive.namelist());docs={n:ET.fromstring(archive.read(n)) for n in files if n.endswith('.xhtml')}
    ids={n:set(t.xpath('//@id')) for n,t in docs.items()};errors=[]
    counts=collections.Counter();pages=[];timing_issues=[];checked_cells=0
    ns={'x':'http://www.w3.org/1999/xhtml'}
    for name,tree in docs.items():
        for key,count in collections.Counter(tree.xpath('//@id')).items():
            if count>1:errors.append((name,'duplicate',key))
        for element in tree.iter():
            if element.get('class'):counts[element.get('class')]+=1
            key=element.get('id','')
            if key.startswith('source-page-'):pages.append(int(key.removeprefix('source-page-')))
        for href in tree.xpath('//@href|//@src'):
            if href.startswith(('http:','https:','mailto:','data:')):continue
            base,_,fragment=href.partition('#')
            target=posixpath.normpath(posixpath.join(posixpath.dirname(name),unquote(base))) if base else name
            if target not in files or (fragment and target in ids and unquote(fragment) not in ids[target]):errors.append((name,href))
        for table in tree.xpath('//x:table[@class="timing-table"]',namespaces=ns):
            headers=[''.join(e.itertext()).replace(' ','') for e in table.xpath('.//x:th',namespaces=ns)]
            for row in table.xpath('.//x:tbody/x:tr',namespaces=ns):
                cells=[''.join(e.itertext()).strip() for e in row.xpath('./x:td',namespaces=ns)]
                if not cells or not cells[0].isdigit():continue
                bpm=int(cells[0])
                for index,header in enumerate(headers[1:],1):
                    match=re.fullmatch(r'1/(\d+)(D|T)?',header)
                    if not match or index>=len(cells):continue
                    expected=240000/bpm/int(match[1])*({'D':1.5,'T':2/3}.get(match[2],1))
                    checked_cells+=1
                    try:actual=float(cells[index])
                    except ValueError:timing_issues.append((name,bpm,header,cells[index],'not-number'));continue
                    if abs(actual-expected)>.015:timing_issues.append((name,bpm,header,actual,round(expected,2)))
    changes=[]
    with zipfile.ZipFile(work/'baseline.epub') as baseline:
        for page in range(3,558):
            if page in (95,473,557):continue
            old=ET.fromstring(baseline.read(f'EPUB/text/page_{page:04d}.xhtml'))
            old=old.xpath('//*[@class="source-page"]')[0]
            new=next(t.xpath(f'//*[@id="source-page-{page}"]/..')[0] for t in docs.values() if t.xpath(f'//*[@id="source-page-{page}"]'))
            normalize=lambda t:re.sub(r'[\s│∣•\-]','', ''.join(t.itertext()))
            if normalize(old)!=normalize(new):changes.append(page)
    report={'coverage':sorted(pages)==list(range(3,558)),'source_body_pages':len(pages),'links':errors,'counts':dict(counts),'unexpected_text_changes':changes,'timing_cells_checked':checked_cells,'timing_issues':timing_issues}
    (work/'visual-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))
    assert report['coverage'] and not errors and not changes
    assert counts['page-footnote']==71 and counts['noteref']==71 and counts['book-emphasis']==86
    assert not any(t.xpath('//*[@class="audio-box"]//*[self::x:h1 or self::x:h2 or self::x:h3]',namespaces=ns) for t in docs.values())
