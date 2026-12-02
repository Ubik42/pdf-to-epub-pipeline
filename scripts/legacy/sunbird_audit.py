"""Necessary coverage and EPUB reference checks for this scanned novel."""
import json, zipfile, posixpath
from pathlib import Path
from lxml import etree
from sunbird_build import WORK

def main():
    path=WORK/'exports/太阳鸟--郁秀--2000年版-校对候选.epub'
    ranges=[]
    for p in sorted((WORK/'extraction/paged').glob('pages-*/complete.json')):
        first,last=json.loads(p.read_text(encoding='utf-8'))['pages']
        ranges.extend(range(first,last+1))
    errors=[]
    if ranges!=list(range(1,443)):
        errors.append('PDF coverage is not exactly 1 through 442')
    mapping=json.loads((WORK/'review/content-map.json').read_text(encoding='utf-8'))
    expected=[5,5,6,4,4,5,4,3,3,5,4,4,3,4,4,4,4,5,3,5]
    if len(mapping)!=23:
        errors.append('Expected prologue, 20 chapters, epilogue, postscript')
    for m,count in zip(mapping[1:21],expected):
        if m['sections']!=count:
            errors.append(f"{m['title']}: expected {count} sections, found {m['sections']}")
    pagebreaks=[]
    with zipfile.ZipFile(path) as z:
        names=set(z.namelist())
        trees={name:etree.fromstring(z.read(name)) for name in names if name.endswith('.xhtml')}
        for name,tree in trees.items():
            for node in tree.xpath('//*[@href or @src]'):
                ref=node.get('href') or node.get('src')
                if not ref or '://' in ref or ref.startswith('data:'):
                    continue
                file,_,anchor=ref.partition('#')
                target=posixpath.normpath(posixpath.join(posixpath.dirname(name),file)) if file else name
                if target not in names:
                    errors.append(f'{name}: missing {target}')
                elif anchor and target in trees and not trees[target].xpath('//*[@id=$anchor]',anchor=anchor):
                    errors.append(f'{name}: missing anchor {ref}')
            pagebreaks.extend(tree.xpath('//@id[starts-with(.,"pdf-page-")]'))
        if set(pagebreaks)!={f'pdf-page-{n}' for n in range(12,443)} or len(pagebreaks)!=431:
            errors.append('Body pagebreaks do not cover 431 printed pages exactly')
        nav=trees.get('EPUB/nav.xhtml')
        if nav is None or not nav.xpath('//*[local-name()="nav" and @epub:type="page-list"]',namespaces={'epub':'http://www.idpf.org/2007/ops'}):
            errors.append('No EPUB page-list')
    result={'epub':str(path),'pdf_pages_covered':len(ranges),'narrative_sections':len(mapping),'pagebreaks':len(pagebreaks),'errors':errors,'structural_pass':not errors,'full_text_source_proofread':False,'reader_verified':False}
    (WORK/'review/structural-audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))
    if errors:
        raise SystemExit(1)

if __name__=='__main__':
    main()
