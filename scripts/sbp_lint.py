"""Lint an SBP (Semantic Book Profile) source directory. Spec: docs/SBP_SPEC.md.

Usage:
  python scripts/sbp_lint.py <source_dir> [--level N] [--json out.json] [--max-show 5]
  python scripts/sbp_lint.py --list-rules

Exit code 1 when any error at or below the target level remains (after book.toml lint.allow).
"""
import argparse
import json
import re
import sys
import tomllib
from collections import Counter, defaultdict
from pathlib import Path

from lxml import etree

XH = 'http://www.w3.org/1999/xhtml'
EP = 'http://www.idpf.org/2007/ops'
XML_LANG = '{http://www.w3.org/XML/1998/namespace}lang'
EP_TYPE = f'{{{EP}}}type'
FOREIGN_NS = ('http://www.w3.org/1998/Math/MathML', 'http://www.w3.org/2000/svg')

# id: (level, severity, message) — keep in sync with SBP_SPEC.md section 10.
RULES = {
    'SBP-PKG-001': (1, 'error', 'book.toml 缺失或缺少必填字段'),
    'SBP-PKG-002': (1, 'error', 'spine 中的文件不存在'),
    'SBP-PKG-003': (1, 'error', '文件名不符合命名规则或使用保留名'),
    'SBP-PKG-004': (1, 'error', '图片引用的文件不存在'),
    'SBP-PKG-005': (1, 'warning', 'images/ 中有未被引用的文件'),
    'SBP-PKG-006': (1, 'warning', '源目录中有 spine 之外的内容文档'),
    'SBP-PKG-007': (1, 'error', 'corrections.toml 格式不符：每条修正需要 original、corrected、basis'),
    'SBP-PKG-008': (1, 'warning', '书目元数据不全：缺少 publisher、date、identifier、description、category 或 cover'),
    'SBP-PKG-009': (1, 'error', '书目元数据无效：cover 文件不存在或格式不符，category 不在 docs/zlib-categories.tsv 中'),
    'SBP-DOC-001': (0, 'error', 'XML 不良构'),
    'SBP-DOC-002': (1, 'error', '根元素、命名空间或 lang 不符合要求'),
    'SBP-DOC-003': (1, 'error', 'head 含有 meta、title 以外的元素'),
    'SBP-DOC-004': (1, 'error', 'body 不是恰好一个顶层 section'),
    'SBP-DOC-005': (1, 'error', '顶层 section 缺少文档类型或类型不在词表中'),
    'SBP-ELM-001': (1, 'error', '元素不在白名单中'),
    'SBP-ELM-002': (1, 'error', '使用 style 属性'),
    'SBP-ELM-003': (1, 'error', '属性不在白名单中'),
    'SBP-ELM-004': (1, 'error', '类名不在 SBP 词表中，也不是 x- 扩展'),
    'SBP-ELM-005': (1, 'error', '无语义的 div/span 包装'),
    'SBP-ELM-006': (1, 'error', '源文件中出现 role 或 aria-*'),
    'SBP-ELM-007': (1, 'warning', '空段落或只有空白的块元素'),
    'SBP-ELM-008': (1, 'error', 'br 出现在允许位置之外'),
    'SBP-ELM-009': (1, 'error', 'epub:type 值不在词表中或用在错误的元素上'),
    'SBP-ELM-010': (1, 'error', '源文件中出现构建器专用类名 sbp-autospace'),
    'SBP-ELM-011': (1, 'error', '只能包含行内内容的元素（p、h1–h4、dt、caption）中嵌套了块元素'),
    'SBP-ELM-012': (1, 'error', 'class 属性为空'),
    'SBP-STR-001': (1, 'error', 'section 的第一个元素不是标题'),
    'SBP-STR-002': (1, 'error', '标题级别与 section 嵌套深度不一致'),
    'SBP-STR-003': (1, 'error', '一个 section 有多个自己的标题'),
    'SBP-STR-004': (1, 'error', 'id 重复'),
    'SBP-STR-005': (1, 'error', '内部链接指向不存在的文档或锚点'),
    'SBP-STR-006': (1, 'warning', 'aside 没有 epub:type'),
    'SBP-STR-007': (1, 'warning', '文档标题重复（含编号）'),
    'SBP-FIG-001': (1, 'error', 'img 缺少 alt 属性'),
    'SBP-FIG-002': (1, 'error', 'figcaption 多于一个或位置错误'),
    'SBP-FIG-003': (1, 'error', 'caption 不是 table 的第一个子元素'),
    'SBP-FIG-004': (1, 'warning', 'figure 中没有图片、表格、公式或代码'),
    'SBP-FIG-005': (1, 'warning', 'alt 是占位文字、书眉或页码，没有说明图的内容'),
    'SBP-LIST-001': (1, 'warning', 'ol 的条目文字开头又写了标号（编号重复）'),
    'SBP-LIST-002': (1, 'warning', '连续三个以上段落以顺序标号开头，疑似未写成列表'),
    'SBP-LIST-003': (1, 'error', 'ol 或 ul 的直接子元素不是 li（XHTML 内容模型不允许）'),
    'SBP-NOTE-001': (1, 'error', '注号不是 a，或指向的不是注释'),
    'SBP-NOTE-002': (1, 'error', '注释没有被任何注号引用'),
    'SBP-NOTE-003': (1, 'error', '注释中有指回正文的链接'),
    'SBP-NOTE-004': (1, 'error', '尾注不在 endnotes 文档的 ol > li 中'),
    'SBP-CTL-001': (1, 'error', '正文中出现制作控件文字'),
    'SBP-CTL-002': (1, 'error', 'pagebreak 不为空，或缺少 id/title'),
    'SBP-CTL-003': (1, 'error', '链接指向原件页面（PDF 页码等）'),
    'SBP-CTL-004': (1, 'error', 'pagebreak 的 title 不是印刷页码'),
    'SBP-CTL-005': (1, 'error', 'alt 或 title 中含有制作信息（PDF 页码、原页等）'),
    'SBP-SRC-001': (1, 'warning', '转换时删除了未经复核的出版社 class（book.toml [conversion]）'),
    'SBP-SRC-002': (1, 'error', '正文中有 OCR 或程序的原始数据（如 {\'bbox\': …}）'),
    'SBP-SRC-003': (1, 'warning', '段落疑似在原书换页处被切断'),
    'SBP-SRC-004': (1, 'warning', '位置由转换器推断（sbp-inferred），需要人工复核'),
    'SBP-SRC-005': (1, 'warning', '[conversion] 没有记录原件的 input_sha256'),
    'SBP-ZH-001': (2, 'error', '中文与西文、数字之间或中文标点两侧有空格'),
    'SBP-ZH-002': (2, 'warning', '中文语境中使用半角标点'),
    'SBP-ZH-003': (2, 'warning', '中文语境中使用直引号'),
    'SBP-ZH-004': (2, 'warning', '省略号、破折号写法不规范'),
    'SBP-ZH-005': (2, 'warning', '文字中间有孤立的全角空格（可能是转码缺字或注号残留）'),
    'SBP-ZH-006': (2, 'warning', '成对括号宽度不一致（一半全角、一半半角）'),
}

STRUCT = {'section', 'header', 'h1', 'h2', 'h3', 'h4', 'aside'}
BLOCK = {'p', 'blockquote', 'figure', 'figcaption', 'ul', 'ol', 'li', 'dl', 'dt', 'dd', 'pre', 'hr', 'address',
         'table', 'caption', 'colgroup', 'col', 'thead', 'tbody', 'tfoot', 'tr', 'th', 'td', 'div'}
INLINE = {'a', 'b', 'i', 'em', 'strong', 'cite', 'q', 'abbr', 'dfn', 'code', 'kbd', 'samp', 'var', 'sub', 'sup',
          'small', 's', 'mark', 'time', 'bdi', 'span', 'br', 'img', 'ruby', 'rt', 'rp'}
BODY_ELEMENTS = STRUCT | BLOCK | INLINE
HEADINGS = {'h1': 1, 'h2': 2, 'h3': 3, 'h4': 4}
GLOBAL_ATTRS = {'id', 'class', 'lang', XML_LANG, EP_TYPE, 'dir', 'title'}
ELEMENT_ATTRS = {
    'a': {'href'}, 'img': {'src', 'alt', 'width', 'height'}, 'th': {'colspan', 'rowspan', 'scope', 'headers'},
    'td': {'colspan', 'rowspan', 'headers'}, 'ol': {'start', 'reversed', 'type'}, 'li': {'value'},
    'time': {'datetime'}, 'blockquote': {'cite'}, 'q': {'cite'}, 'col': {'span'}, 'colgroup': {'span'},
}
SBP_CLASSES = {'sbp-num', 'sbp-label', 'sbp-byline', 'sbp-affiliation', 'sbp-verse', 'sbp-line', 'sbp-drama',
               'sbp-speech', 'sbp-speaker', 'sbp-direction', 'sbp-original',
               'sbp-indent-1', 'sbp-indent-2', 'sbp-indent-3', 'sbp-keypoint', 'sbp-terms', 'sbp-signature', 'sbp-inferred',
               'sbp-verbatim', 'sbp-labeled'}
CODE_LANG = re.compile(r'^language-[a-z0-9+#-]+$')
DOC_TYPES = {'titlepage', 'halftitlepage', 'copyright-page', 'dedication', 'epigraph', 'foreword', 'preface',
             'introduction', 'prologue', 'acknowledgments', 'contributors', 'part', 'chapter', 'conclusion',
             'epilogue', 'afterword', 'appendix', 'glossary', 'bibliography', 'endnotes', 'index', 'colophon'}
HEADINGLESS_OK = {'copyright-page', 'dedication', 'epigraph', 'colophon', 'halftitlepage'}
INDEX_TYPES = {'index-entry-list', 'index-entry', 'index-term', 'index-locator', 'index-locator-range',
               'index-locator-list', 'index-xref-preferred', 'index-xref-related', 'index-group', 'index-headnotes'}
TYPES_BY_TAG = {
    'body': {'frontmatter', 'bodymatter', 'backmatter'},
    'aside': {'sidebar', 'tip', 'notice', 'pullquote', 'footnote', 'example'},
    'div': {'example', 'practice'}, 'blockquote': {'epigraph', 'pullquote'}, 'a': {'noteref'},
    'span': {'pagebreak', 'subtitle', 'credit'}, 'p': {'subtitle', 'credit'},
}
NOTE_TYPES = {'footnote', 'endnote'}
NAME_RE = re.compile(r'^[a-z0-9][a-z0-9-]*\.xhtml$')
RESERVED = {'index', 'nav', 'toc', 'cover'}
PRODUCTION_INFO = re.compile(r'PDF\s*第?\s*\d+\s*页|原PDF|原页|源页|source page', re.I)
PAGE_LABEL = re.compile(r'^(?:[0-9]+[a-z]?|[ivxlcdm]+|[A-Z]{0,2}-?[0-9]+)$', re.I)
OCR_LEAK = re.compile(r"\{'(?:bbox|content|type|block_type)'\s*:|\{\"(?:bbox|content)\"\s*:")
IDEO_SPACE = re.compile(rf'(?<=[^\s\u3000])\u3000+(?=[^\s\u3000])')
SENTENCE_END = re.compile(r'[。！？…”’」』）)\].!?:：;；—\-]$')
CONTROL_WORDS = ('本页注', '返回正文', '回到正文', '返回注号', '原页对照', '返回原文', '↩')
HAN = r'㐀-䶿一-鿿豈-﫿'
ZH_PUNCT = r'　-〿！-／：-＠［-｀｛-･“”‘’—…·'
ZH001 = re.compile(rf'(?<=[{HAN}{ZH_PUNCT}])[ \t]+(?=\S)|(?<=\S)[ \t]+(?=[{HAN}{ZH_PUNCT}])')
ZH002 = re.compile(rf'(?<=[{HAN}])[,;:?!()]|[,;:?!(](?=[{HAN}])')
ZH003 = re.compile(rf'(?<=[{HAN}])["\']|["\'](?=[{HAN}])')
ZH004 = re.compile(r'\.\.\.|。。。|(?<!-)--(?!-)')
TEXT_EXCLUDE = {'code', 'kbd', 'samp', 'pre'}
INLINE_ONLY = {'p', 'h1', 'h2', 'h3', 'h4', 'dt', 'caption'}
ALT_PLACEHOLDER = re.compile(r'^\s*(?:原书|本书)?(?:插图|图片|图像|配图|示意图|谱例|公式|记号|图|或|、|\s)+\s*$'
                             r'|^\s*(?:image|img|figure|picture|illustration|photo)\s*\d*\s*$', re.I)
ALT_FOLIO = re.compile(r'^\s*\d{1,4}\s+\S|\S\s+\d{1,4}\s*$')
LIST_LABEL = re.compile(r'^\s*(?:[（(]\s*(\d+|[a-zA-Z])\s*[）)]|(\d+|[a-zA-Z]|[ivxIVX]+)\s*[.．、)）](?!\d))')
ZH006 = re.compile(r'（[^（）()]*\)|\([^（）()]*）')  # a bracket pair with mixed widths
TEXT_BLOCKS = {'p', 'li', 'dt', 'dd', 'h1', 'h2', 'h3', 'h4', 'figcaption', 'caption', 'td', 'th', 'address'}


def local(el):
    return etree.QName(el).localname if isinstance(el.tag, str) else None


def ns(el):
    return etree.QName(el).namespace if isinstance(el.tag, str) else None


def types(el):
    return (el.get(EP_TYPE) or '').split()


class Linter:
    def __init__(self, src, level):
        self.src = Path(src)
        self.level = level
        self.findings = []
        self.allow = []

    def add(self, rule, file, el=None, detail=''):
        lvl, sev, msg = RULES[rule]
        if self.level is not None and lvl > self.level:
            return
        for a in self.allow:
            if a.get('rule') == rule and a.get('file') in (None, file):
                return
        f = {'rule': rule, 'severity': sev, 'level': lvl, 'message': msg, 'file': file}
        if el is not None:
            f['line'] = el.sourceline
            f['path'] = el.getroottree().getpath(el)
        if detail:
            f['detail'] = detail[:160]
        self.findings.append(f)

    # ---------- package ----------
    def run(self):
        meta_path = self.src / 'book.toml'
        if not meta_path.exists():
            self.add('SBP-PKG-001', 'book.toml', detail='文件不存在')
            return self.findings
        meta = tomllib.loads(meta_path.read_text(encoding='utf-8'))
        self.allow = meta.get('lint', {}).get('allow', [])
        if self.level is None:
            self.level = int(meta.get('sbp', {}).get('level', 1))
        book = meta.get('book', {})
        for key in ('title', 'language', 'creators', 'spine'):
            if not book.get(key):
                self.add('SBP-PKG-001', 'book.toml', detail=f'缺少 book.{key}')
        if not meta.get('sbp', {}).get('version'):
            self.add('SBP-PKG-001', 'book.toml', detail='缺少 sbp.version')
        self.check_bibliographic(book)
        spine = book.get('spine', [])
        docs = {}
        for name in spine:
            if not NAME_RE.match(name) or name.rsplit('.', 1)[0] in RESERVED:
                self.add('SBP-PKG-003', name, detail=name)
            p = self.src / name
            if not p.exists():
                self.add('SBP-PKG-002', name)
                continue
            try:
                docs[name] = etree.parse(str(p))
            except etree.XMLSyntaxError as e:
                self.add('SBP-DOC-001', name, detail=str(e))
        for p in self.src.glob('*.xhtml'):
            if p.name not in spine:
                self.add('SBP-PKG-006', p.name)
        corr = self.src / 'corrections.toml'
        if corr.exists():
            try:
                items = tomllib.loads(corr.read_text(encoding='utf-8')).get('correction', [])
                for k, c in enumerate(items, 1):
                    need = ('action', 'target', 'basis') if c.get('kind') == 'structure' else ('original', 'corrected', 'basis')
                    if not all(c.get(f) is not None for f in need):
                        self.add('SBP-PKG-007', 'corrections.toml', detail=f'第 {k} 条缺少字段')
            except tomllib.TOMLDecodeError as e:
                self.add('SBP-PKG-007', 'corrections.toml', detail=str(e))
        for k in meta.get('conversion', {}).get('unreviewed', []):
            self.add('SBP-SRC-001', 'book.toml', detail=k)
        if 'conversion' in meta and not meta['conversion'].get('input_sha256'):
            self.add('SBP-SRC-005', 'book.toml')
        self.book_title = book.get('title', '')
        self.docs = docs
        self.ids = {n: {el.get('id') for el in t.iter() if isinstance(el.tag, str) and el.get('id')}
                    for n, t in docs.items()}
        self.doc_type = {}
        self.used_images = set()
        self.noterefs = defaultdict(set)   # (file, id) of note -> referencing files
        self.notes = {}
        for name, tree in docs.items():
            self.check_doc(name, tree)
        for name, tree in docs.items():
            self.check_links(name, tree)
        seen_titles = defaultdict(list)
        for name, tree in docs.items():
            top = tree.find(f'{{{XH}}}body/{{{XH}}}section')
            h = self.own_heading(top) if top is not None else None
            if h is not None:
                seen_titles[' '.join(h.xpath('string()').split())].append(name)
        for t, names in seen_titles.items():
            if t and len(names) > 1:
                self.add('SBP-STR-007', names[1], detail=f'{t}：{", ".join(names[:4])}')
        for key, el in self.notes.items():
            if key not in self.noterefs:
                self.add('SBP-NOTE-002', key[0], el, detail=key[1])
        img_dir = self.src / 'images'
        if img_dir.exists():
            seen = Counter(p.name.lower() for p in img_dir.rglob('*') if p.is_file())
            for n, c in seen.items():
                if c > 1:
                    self.add('SBP-PKG-003', 'images/', detail=f'大小写冲突：{n}')
            for p in img_dir.rglob('*'):
                if p.is_file() and p.resolve() not in self.used_images:
                    self.add('SBP-PKG-005', p.relative_to(self.src).as_posix())
        return self.findings

    def check_bibliographic(self, book):
        missing = [k for k in ('publisher', 'date', 'identifier', 'description', 'category', 'cover') if not book.get(k)]
        if missing:
            self.add('SBP-PKG-008', 'book.toml', detail='缺少 ' + '、'.join(missing))
        cover = book.get('cover')
        if cover and (not (self.src / cover).is_file() or Path(cover).suffix.lower() not in ('.jpg', '.jpeg', '.png')):
            self.add('SBP-PKG-009', 'book.toml', detail=f'cover = {cover}')
        cat = book.get('category')
        tsv = Path(__file__).resolve().parents[1] / 'docs' / 'zlib-categories.tsv'
        if cat and tsv.is_file():
            names = set()
            for line in tsv.read_text(encoding='utf-8').splitlines()[1:]:
                _, top, sub = line.split('	')
                names.add(f'{top} / {sub}' if sub else top)
            if cat not in names:
                self.add('SBP-PKG-009', 'book.toml', detail=f'category = {cat}')

    # ---------- document ----------
    def check_doc(self, name, tree):
        root = tree.getroot()
        if local(root) != 'html' or ns(root) != XH or not (root.get('lang') or root.get(XML_LANG)):
            self.add('SBP-DOC-002', name, root)
        head = root.find(f'{{{XH}}}head')
        body = root.find(f'{{{XH}}}body')
        if head is not None:
            for el in head:
                if isinstance(el.tag, str) and local(el) not in ('meta', 'title'):
                    self.add('SBP-DOC-003', name, el, detail=local(el))
        if body is None:
            self.add('SBP-DOC-004', name, root)
            return
        kids = [c for c in body if isinstance(c.tag, str)]
        top = kids[0] if len(kids) == 1 and local(kids[0]) == 'section' else None
        if top is None:
            self.add('SBP-DOC-004', name, body, detail=' '.join(local(c) for c in kids))
        dtype = [t for t in types(top) if t in DOC_TYPES] if top is not None else []
        if top is not None and not dtype:
            self.add('SBP-DOC-005', name, top, detail=top.get(EP_TYPE) or '')
        self.doc_type[name] = dtype[0] if dtype else None
        for t in types(body):
            if t not in TYPES_BY_TAG['body']:
                self.add('SBP-ELM-009', name, body, detail=t)
        seen_ids = Counter()
        for el in body.iter():
            if not isinstance(el.tag, str) or el is body:
                continue
            if ns(el) in FOREIGN_NS:
                continue  # MathML / SVG subtrees are checked by epubcheck
            tag = local(el)
            if el.get('id'):
                seen_ids[el.get('id')] += 1
            self.check_element(name, el, tag, top)
        for i, c in seen_ids.items():
            if c > 1:
                self.add('SBP-STR-004', name, detail=i)
        for sec in body.iter(f'{{{XH}}}section'):
            self.check_section(name, sec)
        self.check_label_runs(name, body)
        for h in body.iter(*(f'{{{XH}}}{t}' for t in HEADINGS)):
            owner = next((a for a in h.iterancestors() if local(a) in
                          ('section', 'aside', 'figure', 'blockquote', 'table', 'li', 'dd')), None)
            if owner is not None and local(owner) == 'section' and h is not self.own_heading(owner):
                self.add('SBP-STR-003', name, h, detail=h.xpath('string()').strip())
        self.check_text(name, body)

    def check_element(self, name, el, tag, top):
        if tag not in BODY_ELEMENTS and tag not in ('math', 'svg'):
            self.add('SBP-ELM-001', name, el, detail=tag)
        if tag == 'svg' and not any(local(a) == 'figure' for a in el.iterancestors()):
            self.add('SBP-ELM-001', name, el, detail='svg 不在 figure 内')
        allowed = GLOBAL_ATTRS | ELEMENT_ATTRS.get(tag, set())
        for attr in el.attrib:
            if attr == 'style':
                self.add('SBP-ELM-002', name, el)
            elif attr == 'role' or attr.startswith('aria-'):
                self.add('SBP-ELM-006', name, el, detail=attr)
            elif attr not in allowed:
                self.add('SBP-ELM-003', name, el, detail=f'{tag}@{etree.QName(attr).localname}')
        if 'class' in el.attrib and not el.get('class').strip():
            self.add('SBP-ELM-012', name, el)
        if tag in INLINE_ONLY:
            for d in el.iterdescendants():
                if isinstance(d.tag, str) and ns(d) == XH and local(d) in (BLOCK | STRUCT):
                    self.add('SBP-ELM-011', name, el, detail=f'{tag} > {local(d)}')
                    break
        if tag in ('ol', 'ul'):
            for c in el:
                if isinstance(c.tag, str) and local(c) not in ('li', 'script', 'template'):
                    self.add('SBP-LIST-003', name, c, detail=f'{tag} > {local(c)}')
                    break
        if tag == 'li' and el.getparent() is not None and local(el.getparent()) == 'ol' \
                and 'sbp-labeled' not in (el.getparent().get('class') or '').split() \
                and 'endnotes' != self.doc_type.get(name) and LIST_LABEL.match(el.text or ''):
            self.add('SBP-LIST-001', name, el, detail=(el.text or '')[:30])
        for c in (el.get('class') or '').split():
            if c == 'sbp-autospace':
                self.add('SBP-ELM-010', name, el)
            elif c not in SBP_CLASSES and not c.startswith('x-') and not (tag == 'code' and CODE_LANG.match(c)):
                self.add('SBP-ELM-004', name, el, detail=c)
        if 'sbp-inferred' in (el.get('class') or '').split():
            self.add('SBP-SRC-004', name, el, detail=el.xpath('string()').strip())
        if tag in ('div', 'span') and not (el.get('class') or el.get(EP_TYPE) or el.get('id')
                                            or el.get('lang') or el.get(XML_LANG)):
            self.add('SBP-ELM-005', name, el)
        if tag in ('p', 'li', 'dt', 'dd', 'h1', 'h2', 'h3', 'h4', 'figcaption') and \
                not el.xpath('string()').strip() and not el.xpath('.//*[local-name()="img" or local-name()="math"]'):
            self.add('SBP-ELM-007', name, el)
        if tag == 'br' and not any(local(a) in ('address', 'td', 'th') or 'sbp-verse' in (a.get('class') or '')
                                   for a in el.iterancestors()):
            self.add('SBP-ELM-008', name, el)
        for t in types(el):
            self.check_type(name, el, tag, t, top)
        if tag == 'span' and 'pagebreak' in types(el):
            if len(el) or (el.text or '').strip() or not el.get('id') or not el.get('title'):
                self.add('SBP-CTL-002', name, el)
            elif not PAGE_LABEL.match(el.get('title')):
                self.add('SBP-CTL-004', name, el, detail=el.get('title'))
        for attr in ('alt', 'title'):
            v = el.get(attr)
            if v and PRODUCTION_INFO.search(v) and not (tag == 'span' and 'pagebreak' in types(el)):
                self.add('SBP-CTL-005', name, el, detail=f'{attr}={v}')
        if tag == 'aside' and not types(el):
            self.add('SBP-STR-006', name, el)
        if tag == 'img':
            alt = el.get('alt')
            if alt is None:
                self.add('SBP-FIG-001', name, el, detail=el.get('src') or '')
            elif alt.strip() and (ALT_PLACEHOLDER.match(alt) or (self.book_title and self.book_title[:6] in alt
                                                                 and ALT_FOLIO.search(alt))):
                self.add('SBP-FIG-005', name, el, detail=f'{alt}（{el.get("src") or ""}）')
            src = el.get('src')
            if src:
                p = (self.src / name).parent.joinpath(src).resolve()
                if not p.exists():
                    self.add('SBP-PKG-004', name, el, detail=src)
                self.used_images.add(p)
        if tag == 'figure':
            caps = [c for c in el if local(c) == 'figcaption']
            kids = [c for c in el if isinstance(c.tag, str)]
            if len(caps) > 1 or (caps and caps[0] is not kids[0] and caps[0] is not kids[-1]):
                self.add('SBP-FIG-002', name, el)
            if not el.xpath('.//*[local-name()="img" or local-name()="svg" or local-name()="math" '
                            'or local-name()="table" or local-name()="pre"]'):
                self.add('SBP-FIG-004', name, el)
        if tag == 'table':
            kids = [c for c in el if isinstance(c.tag, str)]
            caps = [c for c in kids if local(c) == 'caption']
            if caps and caps[0] is not kids[0]:
                self.add('SBP-FIG-003', name, el)
        if tag in ('aside', 'li') and set(types(el)) & NOTE_TYPES and el.get('id'):
            self.notes[(name, el.get('id'))] = el
        if 'endnote' in types(el) and not (tag == 'li' and self.doc_type.get(name) == 'endnotes'
                                            and any(local(a) == 'ol' for a in el.iterancestors())):
            self.add('SBP-NOTE-004', name, el, detail=f'{tag}[endnote]')

    def check_type(self, name, el, tag, t, top):
        if self.doc_type.get(name) == 'index' and t in INDEX_TYPES:
            return
        if tag == 'section':
            ok = (t in DOC_TYPES) if el is top else t in ('subchapter', 'example', 'practice', 'practices',
                                                          'learning-objectives', 'summary')
        elif tag == 'li':
            ok = t == 'endnote'
        else:
            ok = t in TYPES_BY_TAG.get(tag, set())
        if not ok:
            self.add('SBP-ELM-009', name, el, detail=f'{tag}[{t}]')

    @staticmethod
    def own_heading(sec):
        kids = [c for c in sec if isinstance(c.tag, str)]
        if not kids:
            return None
        first = kids[0]
        if local(first) in HEADINGS:
            return first
        if local(first) == 'header':
            return next((c for c in first if local(c) in HEADINGS), None)
        return None

    def check_section(self, name, sec):
        depth = 1 + sum(1 for a in sec.iterancestors() if local(a) == 'section')
        h = self.own_heading(sec)
        if h is None:
            stype = set(types(sec))
            if not (stype & HEADINGLESS_OK):
                self.add('SBP-STR-001', name, sec)
            return
        if HEADINGS[local(h)] != depth:
            self.add('SBP-STR-002', name, h, detail=f'{local(h)} 位于第 {depth} 层')

    # ---------- links & notes ----------
    def check_links(self, name, tree):
        for a in tree.iter(f'{{{XH}}}a'):
            href = a.get('href')
            is_ref = 'noteref' in types(a)
            if not href:
                if is_ref:
                    self.add('SBP-NOTE-001', name, a)
                continue
            if re.search(r'\.pdf(#|$)|#page=', href, re.I):
                self.add('SBP-CTL-003', name, a, detail=href)
                continue
            if re.match(r'^[a-z][a-z0-9+.-]*:', href, re.I):
                continue
            file, _, frag = href.partition('#')
            file = file or name
            if file not in self.docs:
                self.add('SBP-STR-005', name, a, detail=href)
                continue
            if frag and frag not in self.ids[file]:
                self.add('SBP-STR-005', name, a, detail=href)
                continue
            target = self.docs[file].xpath(f'//*[@id="{frag}"]') if frag else []
            in_note = next((x for x in a.iterancestors() if set(types(x)) & NOTE_TYPES), None)
            if is_ref:
                if not target or not (set(types(target[0])) & NOTE_TYPES):
                    self.add('SBP-NOTE-001', name, a, detail=href)
                else:
                    self.noterefs[(file, frag)].add(name)
            elif in_note is not None and target and 'noteref' in types(target[0]):
                self.add('SBP-NOTE-003', name, a, detail=href)

    # ---------- text ----------
    def check_text(self, name, body):
        for el in body.iter():
            if not isinstance(el.tag, str):
                continue
            text = None
            if local(el) in TEXT_BLOCKS:
                text = self.inline_text(el)
                if any(w in text for w in CONTROL_WORDS):
                    self.add('SBP-CTL-001', name, el, detail=text)
                if OCR_LEAK.search(text):
                    self.add('SBP-SRC-002', name, el, detail=text)
                if local(el) == 'p':
                    self.check_split(name, el, text)
            if self.level < 2 or text is None or not self.lang(el).startswith('zh'):
                continue
            if self.doc_type.get(name) == 'copyright-page' or any(
                    'sbp-verbatim' in (a.get('class') or '').split() for a in [el, *el.iterancestors()]):
                continue  # 8.1 verbatim zone
            for rule, rx in (('SBP-ZH-001', ZH001), ('SBP-ZH-002', ZH002), ('SBP-ZH-003', ZH003),
                             ('SBP-ZH-004', ZH004), ('SBP-ZH-005', IDEO_SPACE), ('SBP-ZH-006', ZH006)):
                m = rx.search(text)
                if m:
                    s = max(0, m.start() - 12)
                    self.add(rule, name, el, detail=f'{len(rx.findall(text))} 处：…{text[s:m.end() + 12]}…')

    @staticmethod
    def label_value(text):
        m = LIST_LABEL.match(text or '')
        if not m:
            return None
        v = m.group(1) or m.group(2)
        if v.isdigit():
            return ('n', int(v))
        if len(v) == 1 and v.isalpha():
            return ('a', ord(v.lower()) - 96)
        return None

    def check_label_runs(self, name, body):
        """Three or more sibling paragraphs that start 1. 2. 3. (or a. b. c.) are probably a list."""
        for parent in body.iter():
            if not isinstance(parent.tag, str):
                continue
            run, prev = [], None
            for c in list(parent) + [None]:
                v = self.label_value(c.text) if c is not None and isinstance(c.tag, str) and local(c) == 'p' else None
                if v and prev and v[0] == prev[0] and v[1] == prev[1] + 1:
                    run.append(c)
                else:
                    if len(run) >= 3:
                        self.add('SBP-LIST-002', name, run[0], detail=f'{len(run)} 段：' + (run[0].text or '')[:24])
                    run = [c] if v and v[1] == 1 else []
                prev = v if run else None

    def check_split(self, name, el, text):
        """A paragraph that stops mid-sentence right before a page marker and a following paragraph."""
        t = text.rstrip()
        if not t or SENTENCE_END.search(t) or len(t) < 20:
            return
        last = el[-1] if len(el) and not (el[-1].tail or '').strip() else None
        nxt = el.getnext()
        marker = last is not None and 'pagebreak' in types(last)
        while nxt is not None and isinstance(nxt.tag, str) and 'pagebreak' in types(nxt):
            marker = True
            nxt = nxt.getnext()
        if marker and nxt is not None and local(nxt) == 'p':
            self.add('SBP-SRC-003', name, el, detail='…' + t[-24:])

    def inline_text(self, el):
        out = [el.text or '']
        own_lang = self.lang(el)
        for c in el:
            if isinstance(c.tag, str):
                tag = local(c)
                foreign = (c.get('lang') or c.get(XML_LANG) or own_lang)[:2] != own_lang[:2]
                if foreign or tag in TEXT_EXCLUDE or tag in TEXT_BLOCKS or tag in ('ul', 'ol', 'dl', 'table', 'blockquote', 'figure') \
                        or (tag == 'a' and (c.xpath('string()').strip().startswith(('http', 'www.')))) \
                        or ns(c) in FOREIGN_NS:
                    out.append('￼')
                else:
                    out.append(self.inline_text(c))
            out.append(c.tail or '')
        return ''.join(out)

    @staticmethod
    def lang(el):
        for a in [el, *el.iterancestors()]:
            v = a.get('lang') or a.get(XML_LANG)
            if v:
                return v.lower()
        return ''


def report(findings, max_show):
    by_rule = defaultdict(list)
    for f in findings:
        by_rule[f['rule']].append(f)
    errors = sum(1 for f in findings if f['severity'] == 'error')
    warns = sum(1 for f in findings if f['severity'] == 'warning')
    for rule in sorted(by_rule):
        fs = by_rule[rule]
        print(f"{rule} [{fs[0]['severity']}] {fs[0]['message']}：{len(fs)} 处")
        for f in fs[:max_show]:
            loc = f"{f['file']}:{f.get('line', '')}"
            print(f"    {loc}  {f.get('detail', '')}")
    print(f'合计：{errors} error，{warns} warning')
    return errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('source', nargs='?', type=Path)
    ap.add_argument('--level', type=int)
    ap.add_argument('--json', type=Path)
    ap.add_argument('--max-show', type=int, default=5)
    ap.add_argument('--list-rules', action='store_true')
    a = ap.parse_args()
    if a.list_rules:
        print('| 规则 | 等级 | 严重程度 | 内容 |\n| --- | --- | --- | --- |')
        for k, (lvl, sev, msg) in RULES.items():
            print(f'| {k} | {lvl} | {sev} | {msg} |')
        return 0
    if a.source is None:
        ap.error('需要 source 目录')
    lint = Linter(a.source, a.level)
    findings = lint.run()
    if a.json:
        a.json.parent.mkdir(parents=True, exist_ok=True)
        a.json.write_text(json.dumps({'source': str(a.source), 'level': lint.level, 'findings': findings},
                                     ensure_ascii=False, indent=1), encoding='utf-8')
    errors = report(findings, a.max_show)
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
