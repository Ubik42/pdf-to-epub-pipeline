"""Preview one fully extracted chapter; no delivery or reading-completion claim."""
from pathlib import Path
from markdown_it import MarkdownIt
import re
from sunbird_build import WORK,CSS,clean_page

def main():
    pages=[]
    for n in range(14,37):
        p=WORK/f'reading/source-page-{n:04d}.md'
        text=clean_page(p.read_text(encoding='utf-8'))
        if n==14:
            text=re.sub(r'^## 第一章\s*','',text,count=1)
        markup=MarkdownIt().render(text)
        pages.append(f'<span id="pdf-page-{n}"></span>'+markup)
    body='\n'.join(pages)
    body=re.sub(r'([^。！？.!?：:…\u201d\u2019])</p>\s*(<span[^>]+></span>)<p>',r'\1\2',body)
    (WORK/'review/chapter-01-preview.html').write_text('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><style>'+CSS+'</style><body><h1>第一章</h1>'+body+'</body></html>',encoding='utf-8')
    print('Chapter one provisional layout ready')

if __name__=='__main__':
    main()
