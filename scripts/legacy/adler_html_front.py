"""Build an offline front-section reader from the verified Adler EPUB."""
from pathlib import Path
import base64, hashlib, html, json, posixpath, zipfile
from lxml import etree

ROOT=Path(__file__).resolve().parents[2]
WORK=ROOT/'work/adler-orchestration-zh'
SELECTED=['edition','preface-zh','preface-author-zh','preface','translation-note','chapter-01','chapter-02']
NS={'x':'http://www.w3.org/1999/xhtml'}
E=html.escape

def main():
    build=json.loads((WORK/'review/build.json').read_text(encoding='utf-8'))
    candidate=Path(build['candidate'])
    audit=json.loads((WORK/'review/structural-audit.json').read_text(encoding='utf-8'))
    sha=hashlib.sha256(candidate.read_bytes()).hexdigest()
    assert sha==audit['candidate_sha256'] and audit['structural_pass']
    sections=[];navigation=[];records=[];resources={};image_count=0
    with zipfile.ZipFile(candidate) as book:
        for group in SELECTED:
            name='EPUB/text/'+group+'.xhtml';tree=etree.fromstring(book.read(name))
            body=tree.find('x:body',NS);title=''.join(body.find('.//x:h1',NS).itertext()).strip()
            for node in body.iter():
                if node.get('id'):node.set('id',group+'--'+node.get('id'))
                if node.tag.endswith('}span') and node.get('role')=='doc-pagebreak':
                    node.attrib.pop('aria-label',None);node.set('hidden','hidden')
            for img in body.findall('.//x:img',NS):
                resource=posixpath.normpath(posixpath.join(posixpath.dirname(name),img.get('src')))
                data=book.read(resource);resources[resource]=hashlib.sha256(data).hexdigest()
                kind='image/jpeg' if resource.lower().endswith(('.jpg','.jpeg')) else 'image/png'
                img.set('src','data:'+kind+';base64,'+base64.b64encode(data).decode())
                image_count+=1
            for figure in body.findall('.//x:figure',NS):
                previous=figure.getprevious()
                if previous is not None and 'caption' in previous.get('class','').split():
                    figure.set('data-caption',''.join(previous.itertext()).strip())
            for a in body.findall('.//x:a',NS):
                href=a.get('href','')
                if href.startswith('#'):a.set('href','#'+group+'--'+href[1:])
                elif '.xhtml' in href:
                    filename,_,anchor=href.partition('#');linked=Path(filename).stem
                    if linked in SELECTED:a.set('href','#'+linked+('--'+anchor if anchor else ''))
                    else:
                        a.attrib.pop('href',None)
            links=[f'<a href="#{group}" data-chapter="{group}">{E(title)}</a>']
            for heading in body.xpath('.//x:h2 | .//x:h3',namespaces=NS):
                if not heading.get('id'):continue
                label=''.join(heading.itertext()).strip();anchor=heading.get('id')
                links.append(f'<a class="level-2" href="#{E(anchor)}" data-chapter="{group}" data-anchor="{E(anchor)}">{E(label)}</a>')
            navigation.append(f'<details data-title="{E(title)}"><summary>{E(title)}</summary>'+''.join(links)+'</details>')
            # Retain original text and semantic elements; remove XML namespaces for HTML.
            for node in body.iter():
                if isinstance(node.tag,str):node.tag=etree.QName(node).localname
                for attr in list(node.attrib):
                    if attr.startswith('{'):del node.attrib[attr]
            etree.cleanup_namespaces(body)
            content=(body.text or '')+''.join(etree.tostring(x,encoding='unicode',method='html') for x in body)
            sections.append(f'<section class="book-chapter" id="{group}" data-title="{E(title)}"'+(' hidden' if group!='chapter-01' else '')+'>'+content+'</section>')
            records.append({'id':group,'title':title,'source_document':name,'text_characters':len(''.join(body.itertext()))})
    css=(ROOT/'templates/html-reader/reader.css').read_text(encoding='utf-8')
    script=(ROOT/'templates/html-reader/reader.js').read_text(encoding='utf-8')
    document='''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>配器法教程 · 前部试读</title><style>'''+css+'''</style></head><body>
<header class="toolbar"><button id="open-contents" aria-haspopup="dialog" aria-controls="contents">目录</button><span class="brand">配器法教程</span><small>第三版 · 前部试读</small><span class="spacer"></span><div class="size-controls"><button id="smaller" aria-label="缩小字号">字－</button><button id="larger" aria-label="放大字号">字＋</button></div><button id="theme" aria-pressed="false">深色</button></header>
<main class="reader"><div class="reading-label"><span id="current-title">第一章 管弦乐队的历史和现状</span><span><span id="chapter-count"></span> · <span id="font-state">21px</span></span></div>'''+''.join(sections)+'''<footer class="chapter-nav"><button id="previous">上一部分</button><button id="next">下一部分</button></footer></main>
<dialog id="contents" class="contents-dialog" aria-labelledby="contents-title"><div class="drawer-head"><h2 id="contents-title">目录</h2><button id="close-contents" aria-label="关闭目录">关闭</button></div><input id="toc-search" class="toc-search" type="search" placeholder="查找目录" aria-label="查找目录"><nav aria-label="书籍目录">'''+''.join(navigation)+'''<p id="no-match" class="no-match" hidden>目录中没有匹配条目。</p></nav></dialog>
<dialog id="score-view" class="score-dialog" aria-labelledby="score-title"><div class="dialog-tools"><strong id="score-title">谱例与插图</strong><button id="scale-mode">原图尺寸</button><button id="close-score">关闭</button></div><div id="score-stage" class="score-stage"><img id="score-image" alt=""></div></dialog><script>'''+script+'''</script></body></html>'''
    output=WORK/'exports/html-front/index.html';output.parent.mkdir(parents=True,exist_ok=True);output.write_text(document,encoding='utf-8')
    record={'output':str(output),'output_sha256':hashlib.sha256(output.read_bytes()).hexdigest(),'source_epub_sha256':sha,'scope':'书前文字、第一章和第二章；HTML试读，非全书HTML','chapters':records,'image_elements':image_count,'unique_images':len(resources),'resources':resources,'offline':True,'external_dependencies':0,'content_reused_from_verified_epub':True,'html_visual_review_complete':False}
    review=WORK/'review/html-front';review.mkdir(parents=True,exist_ok=True);(review/'build.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in record.items() if k not in ('resources','chapters')},ensure_ascii=False))

if __name__=='__main__':main()
