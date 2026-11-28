"""Static reading-edition shell (templates/html-book): page frame, sidebar TOC, pager, home page.

Shared by build_html.py (legacy job builds) and sbp_build.py (SBP source builds).
pages: [{'file', 'page', 'label', 'title', 'heads': [{'id', 'text'}], 'content', 'kind', 'home_only'?}]
"""
import html

DEFAULT_STYLES = '<link rel="stylesheet" href="assets/reader.css">'


def nav_html(pages, current):
    items = []
    for p in pages:
        if p['file'] in ('title.xhtml',) or p.get('home_only'):
            continue
        cls = ' class="current"' if p is current else ''
        lab = f'<span class="toc-num">{html.escape(p["label"])}</span>' if p['label'] else ''
        sub = ''
        if p is current and p['heads']:
            sub = '<ol>' + ''.join(f'<li><a href="#{h["id"]}">{html.escape(h["text"])}</a></li>'
                                   for h in p['heads']) + '</ol>'
        items.append(f'<li{cls}><a href="{p["page"]}"'
                     f'{" aria-current=\"page\"" if p is current else ""}>{lab}{html.escape(p["title"])}</a>{sub}</li>')
    return '<ol class="toc">' + ''.join(items) + '</ol>'


SHELL = '''<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
{styles}
<script>try{{var s=JSON.parse(localStorage.getItem('ppf-reader')||'{{}}');if(s.theme)document.documentElement.dataset.theme=s.theme;if(s.size)document.documentElement.style.setProperty('--fs',s.size+'px');}}catch(e){{}}</script>
</head>
<body class="{bodyclass}">
<a class="skip" href="#main">跳到正文</a>
<header class="bar">
  <button class="btn" id="toc-toggle" aria-expanded="false" aria-controls="sidebar" title="目录">目录</button>
  <a class="bar-title" href="index.html">{book}</a>
  <span class="bar-spacer"></span>
  <button class="btn" id="font-dec" title="缩小字号" aria-label="缩小字号">A−</button>
  <button class="btn" id="font-inc" title="放大字号" aria-label="放大字号">A+</button>
  <button class="btn" id="theme" title="切换主题">主题</button>
</header>
<nav id="sidebar" class="sidebar" aria-label="目录">{nav}</nav>
<div class="scrim" id="scrim" hidden></div>
<main id="main" class="page">
{content}
{pager}
</main>
<dialog id="lightbox" aria-label="图片查看">
  <div class="lb-bar"><button class="btn" id="lb-mode">原始尺寸</button><span class="bar-spacer"></span><button class="btn" id="lb-close">关闭</button></div>
  <div class="lb-stage"><img id="lb-img" alt=""></div>
  <p id="lb-cap"></p>
</dialog>
<script src="assets/reader.js"></script>
</body>
</html>
'''


def pager(pages, i):
    prev = pages[i - 1] if i > 0 else None
    nxt = pages[i + 1] if i + 1 < len(pages) else None
    a = f'<a class="prev" href="{prev["page"]}"><small>上一篇</small>{html.escape(prev["title"])}</a>' if prev else '<span></span>'
    b = f'<a class="next" href="{nxt["page"]}"><small>下一篇</small>{html.escape(nxt["title"])}</a>' if nxt else '<span></span>'
    return f'<nav class="pager" aria-label="翻页">{a}{b}</nav>'


def write_pages(out, pages, book_title, intro, lang='zh-CN', styles=DEFAULT_STYLES):
    """Write one page per readable document plus index.html; intro may use {{toc}} and {{first}}."""
    BOOK_TITLE = book_title
    readable = [p for p in pages if p['file'] != 'title.xhtml' and not p.get('home_only')]
    for i, p in enumerate(readable):
        body_class = 'doc-' + p['page'].rsplit('.', 1)[0].lower()
        if p['kind'] == 'preserve':
            body_class += ' doc-original'
        (out / p['page']).write_text(SHELL.format(
            lang=lang, styles=styles, title=html.escape(f'{p["title"]} · {BOOK_TITLE}'), book=BOOK_TITLE, bodyclass=body_class,
            nav=nav_html(pages, p), content=p['content'], pager=pager(readable, i)), encoding='utf-8')
    first = readable[0]['page'] if readable else 'index.html'
    toc = nav_html(pages, None)
    home = intro.replace('{{toc}}', toc).replace('{{first}}', first)
    (out / 'index.html').write_text(SHELL.format(
        lang=lang, styles=styles, title=BOOK_TITLE, book=BOOK_TITLE, bodyclass='doc-home', nav=toc, content=home, pager=''), encoding='utf-8')
