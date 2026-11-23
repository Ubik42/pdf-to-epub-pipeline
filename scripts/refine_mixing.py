"""Private Mixing Audio structural editing, preserving source-page footnotes.

The immutable OCR and former EPUB remain evidence, not asserted clean text.
No OCR text is rewritten without explicit source-backed correction records.
"""
import argparse
import copy
import hashlib
import io
import json
import posixpath
import re
import zipfile
from pathlib import Path
from urllib.parse import unquote
from lxml import etree as ET
from PIL import Image

X = 'http://www.w3.org/1999/xhtml'
O = 'http://www.idpf.org/2007/opf'
E = 'http://www.idpf.org/2007/ops'
NS = {'x': X, 'o': O}
STYLE = '''
/* Source pages remain semantic containers, not forced reading-screen pages. */
body{line-height:1.65;margin:0 3%;color:inherit}
p{text-align:left;line-height:1.65;overflow-wrap:break-word;orphans:2;widows:2}
.source-page{break-before:auto;break-after:auto;min-height:0}
.source-page-number{font-size:.72em;opacity:.65;margin:.65em 0 .3em}
.book-figure,.audio-box,.book-emphasis,.page-footnote{break-inside:auto;page-break-inside:auto}
.book-figure{margin:1em 0}.book-figure img{max-height:75vh;object-fit:contain}
.book-figure figcaption,.figure-caption{text-align:center;text-indent:0;line-height:1.45}
.book-emphasis{display:block;text-align:center;font-weight:700;text-indent:0;margin:1em .5em;line-height:1.5}
.book-emphasis::before,.book-emphasis::after{content:none}
.emphasis-pipe{display:inline;font-weight:400;padding:0 .5em}
.audio-box{background:rgba(128,128,128,.08);color:inherit;padding:.65em .75em}
.audio-box img{width:1.8em;max-width:1.8em}
.audio-track-label{font-weight:700;margin:.65em 0 .25em}
.page-footnote{font-size:.84em;line-height:1.5;margin-top:.55em}
table{width:auto;max-width:100%;table-layout:auto}td,th{overflow-wrap:anywhere}
.math-inline{white-space:normal}math{max-width:100%}
.example-lead{font-weight:700}.part-title{margin:1.5em 0}
.page-footnote span{color:inherit!important}pre{white-space:pre-wrap;overflow-wrap:anywhere}
.audio-icon{width:1.8em;max-width:1.8em;margin:.35em 0;height:auto}
h2{background:rgba(128,128,128,.12);border:0;padding:.25em .4em;line-height:1.4}
h3{font-size:1.08em;margin:1.1em 0 .55em;line-height:1.4}
h4{font-size:1em;margin:1em 0 .5em;line-height:1.4}
td,th{font-size:inherit;line-height:1.4;padding:.3em}
table{font-size:.8em}th{text-align:center}
.timing-table{font-size:.76em;width:100%;max-width:100%}
.timing-table td,.timing-table th{white-space:nowrap;overflow-wrap:normal;padding:.3em .2em;text-align:right}
.timing-table th:first-child{white-space:normal;text-align:left}
.table-scroll{max-width:100%;overflow-x:auto;margin:1em 0}
.table-scroll .timing-table{min-width:340px;margin:0}
'''


def build(work):
    original = work / 'baseline.epub'
    output = work / '混音指南（第4版）--视觉精修候选.epub'
    with zipfile.ZipFile(original) as archive:
        contents = {n: archive.read(n) for n in archive.namelist()}
    docs = {n: ET.fromstring(b) for n, b in contents.items() if n.endswith('.xhtml')}
    source_files = sorted(n for n in docs if re.search(r'/page_\d+\.xhtml$', n))
    assert len(source_files) == 555
    fixes_path = work / 'visual-corrections.json'
    fixes = json.loads(fixes_path.read_text(encoding='utf-8')) if fixes_path.exists() else []
    for fix in fixes:
        tree = docs[f'EPUB/text/page_{fix["pdf_page"]:04d}.xhtml']
        found = 0
        for element in tree.iter():
            for attribute in ('text', 'tail'):
                text = getattr(element, attribute)
                if text and fix['before'] in text:
                    setattr(element, attribute, text.replace(fix['before'], fix['after']))
                    found += text.count(fix['before'])
        if found != fix.get('occurrences', 1):
            raise ValueError(f'Correction source mismatch: {fix}, found={found}')
    for page in (95, 473, 557):
        # AI inspected these source scans: they are genuinely blank. Remove
        # OCR model narration but retain the semantic page anchor.
        tree = docs[f'EPUB/text/page_{page:04d}.xhtml']
        container = tree.xpath('//*[@class="source-page"]')[0]
        for child in list(container):
            if child.get(f'{{{E}}}type') != 'pagebreak':container.remove(child)
    audio_repairs = []
    for name, tree in docs.items():
        for block in tree.xpath('//x:pre|//*[@class="docvortex-algorithm"]', namespaces=NS):
            text = ''.join(block.itertext())
            if not text.lstrip().startswith(('音轨', '- 主歌人声', '- 副歌人声')):continue
            replacement = ET.Element(f'{{{X}}}aside', {'class': 'audio-box'}) if text.lstrip().startswith('音轨') else ET.Element(f'{{{X}}}ul')
            for line in text.splitlines():
                line = line.strip()
                if not line:continue
                if replacement.tag.endswith('}ul'):
                    element = ET.SubElement(replacement, f'{{{X}}}li');element.text = line.lstrip('- ')
                else:
                    element = ET.SubElement(replacement, f'{{{X}}}p')
                    if re.match(r'^音轨\s*\d', line):
                        element.set('class', 'audio-track-label');ET.SubElement(element, f'{{{X}}}strong').text = line
                    else:element.text = line
            previous = block.getprevious()
            if replacement.tag.endswith('}aside') and previous is not None and previous.tag.endswith('}p') and previous.find(f'{{{X}}}img') is not None:
                block.getparent().remove(previous);replacement.insert(0, previous)
            block.getparent().replace(block, replacement)
            audio_repairs.append(name)
    emphasis_repairs = []
    for name,tree in docs.items():
        for empty in list(tree.xpath('//x:p',namespaces=NS)):
            if len(empty)==0 and not (empty.text or '').strip():empty.getparent().remove(empty)
        for block in list(tree.xpath('//*[@class="math-display"]')):
            if block.getparent() is None:continue
            text = ''.join(block.itertext()).strip()
            if re.search(r'[\u4e00-\u9fff]',text):
                # Source scans confirm these are bar-emphasised prose, not maths.
                following=block.getnext()
                if name.endswith('page_0393.xhtml') and following is not None and following.get('class')=='math-display':
                    text+=''.join(following.itertext()).strip();following.getparent().remove(following)
                replacement=ET.Element(f'{{{X}}}p',{'class':'book-emphasis'});replacement.text=text.strip('∣│|')
                block.getparent().replace(block,replacement);emphasis_repairs.append(name)
            elif name.endswith('page_0459.xhtml'):
                formulas=[line.strip() for line in text.split('•') if line.strip()]
                if len(formulas)!=4:raise ValueError('MS/LR equation parsing changed')
                replacement=ET.Element(f'{{{X}}}ul',{'class':'equation-list'})
                for formula in formulas:ET.SubElement(replacement,f'{{{X}}}li').text=formula
                block.getparent().replace(block,replacement)
        if name.endswith('page_0393.xhtml'):
            for paragraph in tree.xpath('//x:p',namespaces=NS):
                if ''.join(paragraph.itertext()).startswith('延时器不太会像混响器那样'):
                    paragraph.set('class','book-emphasis');emphasis_repairs.append(name)
    tree=docs['EPUB/text/page_0300.xhtml']
    primary=tree.xpath('//x:ul',namespaces=NS)[0]
    items=list(primary)
    if len(items)!=5 or not ''.join(items[2].itertext()).strip().startswith('增益衰减在什么时刻开始'):raise ValueError('Nested list source changed')
    nested=ET.SubElement(items[1],f'{{{X}}}ul',{'class':'nested-list'})
    for child in items[2:4]:primary.remove(child);nested.append(child)
    for physical in (189,211,316):
        tree=docs[f'EPUB/text/page_{physical:04d}.xhtml']
        prose=[h for h in tree.xpath('//x:h1',namespaces=NS) if not h.get('id') and len(''.join(h.itertext()))>20]
        if physical==189:
            first,second=prose
            first.text=''.join(first.itertext())+'\n'+''.join(second.itertext());second.getparent().remove(second);prose=[first]
        for heading in prose:
            heading.tag=f'{{{X}}}p';heading.set('class','book-emphasis');emphasis_repairs.append(f'PDF {physical}: false chapter heading')
            if heading.getparent().get('class')=='audio-box':
                box=heading.getparent();holder=box.getparent();box.remove(heading);holder.insert(holder.index(box),heading)
    for physical in (181,188):
        tree=docs[f'EPUB/text/page_{physical:04d}.xhtml']
        for heading in tree.xpath('//x:h1',namespaces=NS):
            if not ''.join(heading.itertext()).strip() and len(heading)==0:heading.getparent().remove(heading)
    icon_count = 0
    extra_boxes = []
    for name, tree in docs.items():
        for image in tree.xpath('//x:img', namespaces=NS):
            image_path = posixpath.normpath(posixpath.join(posixpath.dirname(name), image.get('src')))
            if image_path not in contents:continue
            width, height = Image.open(io.BytesIO(contents[image_path])).size
            if max(width, height)>160 or not .8<width/height<1.2:continue
            image.set('class', 'audio-icon');icon_count += 1
            parent = image.getparent()
            if parent is None or parent.tag != f'{{{X}}}p' or parent.getparent().get('class') == 'audio-box':continue
            siblings = list(parent.getparent());start = siblings.index(parent)
            following = siblings[start+1:]
            if not any(e.get('class')=='audio-track-label' for e in following[:4]):continue
            chosen = [parent];finished = False
            for node in following:
                if node.tag != f'{{{X}}}p':break
                text = ''.join(node.itertext()).strip()
                if finished and not re.match(r'^(?:.*音源|.*音色来源)[:：]', text):break
                chosen.append(node)
                if text.startswith(('插件:', '插件：')):finished = True
            if not finished:continue  # No grounded end boundary: do not swallow prose.
            holder = parent.getparent();index = holder.index(parent)
            box = ET.Element(f'{{{X}}}aside', {'class':'audio-box'})
            for node in chosen:holder.remove(node);box.append(node)
            holder.insert(index,box);extra_boxes.append(name)
    box_boundaries = []
    for name,tree in docs.items():
        for heading in tree.xpath('//x:h2|//x:h3',namespaces=NS):
            if ''.join(heading.itertext()).strip().startswith('音轨'):
                heading.tag=f'{{{X}}}p';heading.set('class','audio-track-label')
        # Old range wrapping consumed subsequent section headings and even
        # nested a later gray box. Source section titles are outside audio boxes.
        for box in reversed(tree.xpath('//*[@class="audio-box"]')):
            children=list(box)
            boundary=next((i for i,node in enumerate(children) if node.get('class')=='audio-box' or
                (node.tag in (f'{{{X}}}h1',f'{{{X}}}h2',f'{{{X}}}h3') and re.match(r'^\d+\.', ''.join(node.itertext()).strip()))),None)
            if boundary is None:continue
            holder=box.getparent();at=holder.index(box)+1
            for node in children[boundary:]:box.remove(node);holder.insert(at,node);at+=1
            box_boundaries.append(name)
    groups = [];part_waiting=False
    for name in source_files:
        tree = docs[name]
        page = int(re.search(r'page_(\d+)', name)[1])
        part=bool(tree.xpath('//*[@class="part-title"]'))
        chapter=bool(tree.xpath('//x:h1[@id]',namespaces=NS))
        starts = page in (3,10) or part or chapter
        if (starts and not (chapter and part_waiting)) or not groups:
            groups.append([])
        groups[-1].append(name)
        if part:part_waiting=True
        if chapter:part_waiting=False
    mapping = {name: f'EPUB/text/section_{index:03d}.xhtml' for index, group in enumerate(groups, 1) for name in group}
    assembled = {}
    metrics = []
    for index, group in enumerate(groups, 1):
        root = copy.deepcopy(docs[group[0]])
        body = root.find(f'{{{X}}}body')
        for child in list(body): body.remove(child)
        mathml = False
        for name in group:
            old = docs[name]
            for marker in old.xpath('//*[@class="book-emphasis"]'):
                first = ET.Element(f'{{{X}}}span', {'class': 'emphasis-pipe'})
                first.text = '│';first.tail = marker.text;marker.text = None
                marker.insert(0, first)
                last = ET.SubElement(marker, f'{{{X}}}span', {'class': 'emphasis-pipe'});last.text = '│'
            for child in old.find(f'{{{X}}}body'):
                body.append(copy.deepcopy(child))
            mathml |= bool(old.xpath('//*[local-name()="math"]'))
        title = root.find(f'{{{X}}}head/{{{X}}}title')
        headings = body.xpath('.//x:h1[@id]', namespaces=NS) or body.xpath('.//x:h1', namespaces=NS)
        title.text = ''.join(headings[0].itertext()) if headings else ('印刷目录' if index == 2 else '书前')
        new_name = mapping[group[0]]
        assembled[new_name] = root
        metrics.append({'file': new_name, 'pages': [int(re.search(r'page_(\d+)', n)[1]) for n in group], 'mathml': mathml})
    final_docs = {n: t for n, t in docs.items() if n not in mapping}
    final_docs.update(assembled)
    timing_cells = 0
    for tree in assembled.values():
        for table in tree.xpath('//x:table',namespaces=NS):
            headings=table.xpath('.//x:th',namespaces=NS)
            if not headings or not ''.join(headings[0].itertext()).startswith('BPM'):continue
            table.set('class','timing-table')
            for cell in table.xpath('.//x:td',namespaces=NS):
                if len(cell)==0 and cell.text:
                    cell.text=re.sub(r'(?<=\d)\s+(?=\d)', '', cell.text);timing_cells+=1
            holder=table.getparent();at=holder.index(table);holder.remove(table)
            region=ET.Element(f'{{{X}}}div',{'class':'table-scroll','role':'region','aria-label':'节拍时值表，窄屏可横向滚动','tabindex':'0'})
            region.append(table);holder.insert(at,region)
    # The old heading regex required a space after the section number, omitting
    # many OCR headings. Rebuild the complete hierarchy from actual headings.
    nav_root = final_docs['EPUB/nav.xhtml']
    toc = next(e for e in nav_root.iter() if e.get(f'{{{E}}}type') == 'toc')
    for child in list(toc):toc.remove(child)
    ET.SubElement(toc, f'{{{X}}}h1').text = '目录'
    top = ET.SubElement(toc, f'{{{X}}}ol')
    stack = [(0,top)]
    toc_count = 0
    for index, (name, tree) in enumerate(assembled.items(),1):
        if index in (1,2):
            item = ET.SubElement(top,f'{{{X}}}li')
            ET.SubElement(item,f'{{{X}}}a',href=name.removeprefix('EPUB/')+'#source-page-'+str(metrics[index-1]['pages'][0])).text = '书前' if index==1 else '印刷目录'
            toc_count += 1
        for heading in tree.xpath('//x:h1|//x:h2|//x:h3',namespaces=NS):
            label_tree = copy.deepcopy(heading)
            for ref in label_tree.xpath('.//*[@class="noteref"]'):ref.getparent().remove(ref)
            label = ''.join(label_tree.itertext()).strip()
            number = re.match(r'^(\d+(?:\.\d+){1,3})(?![\d.])',label)
            chapter = heading.get('id','').startswith('chapter-')
            appendix = heading.get('id','').startswith('appendix-')
            part = heading.get('class')=='part-title'
            if not (number or chapter or appendix or part):continue
            if number:
                key=number[1];heading.set('id','sec-'+key.replace('.','-'))
                heading.tag=f'{{{X}}}h{min(4,key.count(".")+1)}'
                level=key.count('.')+2
            else:
                level=1 if part or appendix else 2
                if part:heading.set('id',f'part-{index}')
            while stack[-1][0]>=level:stack.pop()
            item=ET.SubElement(stack[-1][1],f'{{{X}}}li')
            ET.SubElement(item,f'{{{X}}}a',href=name.removeprefix('EPUB/')+'#'+heading.get('id')).text=label
            nested=ET.SubElement(item,f'{{{X}}}ol');stack.append((level,nested));toc_count+=1
    for empty in list(toc.xpath('.//x:ol[not(x:li)]',namespaces=NS)):empty.getparent().remove(empty)
    for name, tree in final_docs.items():
        for element in tree.iter():
            for attribute in ('href', 'src'):
                href = element.get(attribute)
                if not href or href.startswith(('http:', 'https:', 'mailto:', 'data:')):continue
                base, separator, fragment = href.partition('#')
                target = posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(base))) if base else name
                # Fragment-only references in concatenated pages keep unique page IDs.
                if target in mapping:
                    dest = mapping[target]
                    if not fragment:
                        fragment = 'source-page-' + str(int(re.search(r'page_(\d+)', target)[1]))
                    element.set(attribute, posixpath.relpath(dest, posixpath.dirname(name)) + '#' + fragment)
        contents[name] = ET.tostring(tree, encoding='utf-8', xml_declaration=True)
    ncx = ET.fromstring(contents['EPUB/toc.ncx'])
    ncx_ns=ET.QName(ncx).namespace
    navmap=ncx.find(f'{{{ncx_ns}}}navMap')
    for child in list(navmap):navmap.remove(child)
    sequence=[0]
    def legacy_navigation(ordered,parent):
        for item in ordered:
            link=item.find(f'{{{X}}}a')
            if link is None:continue
            sequence[0]+=1
            point=ET.SubElement(parent,f'{{{ncx_ns}}}navPoint',id=f'nav-{sequence[0]}',playOrder=str(sequence[0]))
            label=ET.SubElement(point,f'{{{ncx_ns}}}navLabel');ET.SubElement(label,f'{{{ncx_ns}}}text').text=link.text
            ET.SubElement(point,f'{{{ncx_ns}}}content',src=link.get('href'))
            child=item.find(f'{{{X}}}ol')
            if child is not None:legacy_navigation(child,point)
    legacy_navigation(top,navmap)
    contents['EPUB/toc.ncx'] = ET.tostring(ncx, encoding='utf-8', xml_declaration=True)
    opf = ET.fromstring(contents['EPUB/content.opf'])
    manifest = opf.find(f'{{{O}}}manifest');spine = opf.find(f'{{{O}}}spine')
    for item in list(manifest):
        if 'EPUB/' + item.get('href', '') in mapping:manifest.remove(item)
    for item in list(spine):spine.remove(item)
    ET.SubElement(spine, f'{{{O}}}itemref', idref='cover')
    for index, entry in enumerate(metrics, 1):
        attrs = {'id': f'refined-{index}', 'href': entry['file'].removeprefix('EPUB/'), 'media-type': 'application/xhtml+xml'}
        if entry['mathml']:attrs['properties'] = 'mathml'
        ET.SubElement(manifest, f'{{{O}}}item', attrs)
        ET.SubElement(spine, f'{{{O}}}itemref', idref=attrs['id'])
    contents['EPUB/content.opf'] = ET.tostring(opf, encoding='utf-8', xml_declaration=True)
    contents['EPUB/styles/book.css'] += STYLE.encode('utf-8')
    for name in mapping:contents.pop(name)
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('mimetype', contents.pop('mimetype'), compress_type=zipfile.ZIP_STORED)
        for name, data in contents.items():archive.writestr(name, data)
    report = {'output': str(output), 'source_pages': 557, 'body_pages': 555, 'sections': len(groups), 'toc_entries':toc_count,'corrections': len(fixes), 'timing_cells_formatted':timing_cells,'blank_pages_cleaned': [95,473,557], 'false_code_blocks_repaired':audio_repairs,'prose_not_math':emphasis_repairs,'box_boundaries_repaired':box_boundaries, 'normalized_icons':icon_count,'extra_audio_boxes':extra_boxes, 'groups': metrics}
    (work / 'visual-build-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    with zipfile.ZipFile(output) as archive:archive.extractall(work / 'visual-render')
    print(json.dumps({k: v for k, v in report.items() if k != 'groups'}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser();parser.add_argument('work', type=Path)
    build(parser.parse_args().work)
