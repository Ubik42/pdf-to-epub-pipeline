"""Extract translation units from an archived publisher EPUB (semantic XHTML, no OCR).

Usage: python scripts/epub_extract.py --job jobs/<id>.toml
Optional job keys: [epub] skip_files = [...], preserve_files = [...] (spine hrefs).
Source EPUB: the first file in work/<id>/sources/manifest.json. Each translatable leaf block becomes one unit.
Pagebreak spans are removed from unit text and kept as anchor ids for the builder.
"""
import hashlib
import html
import json
import re
import sys
import zipfile
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
from book_job import load_job
JOB, WORK = load_job()
XH = 'http://www.w3.org/1999/xhtml'
EP = 'http://www.idpf.org/2007/ops'
NS = {'x': XH, 'epub': EP}
BLOCK = {'p', 'h1', 'h2', 'h3', 'h4', 'li', 'dt', 'dd', 'figcaption', 'td', 'th'}
SKIP_FILES = set(JOB.get('epub', {}).get('skip_files', ['cover.xhtml', 'halftitle.xhtml', 'Toc.xhtml', 'nav.xhtml']))
PRESERVE_FILES = set(JOB.get('epub', {}).get('preserve_files', ['copyright.xhtml']))
DROP_ATTRS = {'role', 'aria-label', f'{{{EP}}}type', 'title'}


def sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def local(el):
    return etree.QName(el).localname if isinstance(el.tag, str) else None


def is_pagebreak(el):
    return local(el) == 'span' and el.get(f'{{{EP}}}type') == 'pagebreak'


def inner_html(el):
    """Serialize children of el, dropping pagebreak spans and noisy attributes."""
    clone = etree.fromstring(etree.tostring(el))
    anchors = []
    for pb in clone.iter(f'{{{XH}}}span'):
        pass
    for pb in list(clone.iter()):
        if pb is clone or not isinstance(pb.tag, str):
            continue
        if is_pagebreak(pb):
            anchors.append(pb.get('id'))
            parent = pb.getparent()
            tail = pb.tail or ''
            prev = pb.getprevious()
            if prev is not None:
                prev.tail = (prev.tail or '') + tail
            else:
                parent.text = (parent.text or '') + tail
            parent.remove(pb)
    for node in clone.iter():
        if isinstance(node.tag, str):
            for attr in list(node.attrib):
                if attr in DROP_ATTRS:
                    del node.attrib[attr]
    etree.cleanup_namespaces(clone)
    parts = [html.escape(clone.text or '', quote=False)]
    for child in clone:
        parts.append(etree.tostring(child, encoding='unicode', with_tail=True))
    text = ''.join(parts)
    text = re.sub(r'\s+xmlns(:\w+)?="[^"]*"', '', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text, anchors


def has_block_desc(el):
    return any(local(d) in BLOCK for d in el.iterdescendants() if isinstance(d.tag, str))


def units_for(name, tree):
    body = tree.find(f'.//{{{XH}}}body')
    out = []
    if name == 'Index.xhtml':
        for term in body.iter(f'{{{XH}}}span'):
            if term.get(f'{{{EP}}}type') == 'index-term':
                out.append(('index-term', term))
        for h in body.iter(f'{{{XH}}}h1'):
            out.insert(0, ('heading', h))
        return out
    for el in body.iter():
        tag = local(el)
        if tag not in BLOCK:
            continue
        cls = el.get('class') or ''
        if tag == 'h1':
            title = el.find(".//x:span[@class='chtitle']", NS)
            out.append(('chapter-title', title if title is not None else el))
            continue
        if has_block_desc(el):
            direct = (el.text or '').strip() or any((c.tail or '').strip() for c in el)
            if direct:
                raise ValueError(f'mixed inline/block content in {name}: {etree.tostring(el)[:200]}')
            continue
        if 'doi' in cls.split():
            kind = 'doi'
        elif 'ch-au' in cls.split():
            kind = 'author-name'
        elif 'fni' in cls.split():
            kind = 'footnote'
        elif tag in ('h2', 'h3', 'h4'):
            kind = 'heading'
        else:
            kind = tag
        out.append((kind, el))
    return out


STEMS = {}


def file_stem(name):
    """Unit-id prefix and batch name: the spine file's base name without folders (xhtml/ch01.xhtml -> ch01);
    the folder path joined with _ when two spine files share a base name."""
    return STEMS.get(name) or Path(name).stem


def main():
    manifest = json.loads((WORK / 'sources' / 'manifest.json').read_text(encoding='utf-8'))
    item = manifest['files'][0]
    src = WORK / 'sources' / item['archived_path']
    book_sha = item['sha256']
    target = WORK / 'extraction' / 'epub'
    if not target.exists():
        with zipfile.ZipFile(src) as z:
            z.extractall(target)
    opf = etree.parse(str(target / 'OEBPS' / 'content.opf')) if (target / 'OEBPS' / 'content.opf').exists() else None
    if opf is None:
        opf_path = next(target.rglob('*.opf'))
        opf = etree.parse(str(opf_path))
    else:
        opf_path = target / 'OEBPS' / 'content.opf'
    ons = {'o': 'http://www.idpf.org/2007/opf'}
    manifest_items = {i.get('id'): i.get('href') for i in opf.findall('.//o:manifest/o:item', ons)}
    spine = [manifest_items[r.get('idref')] for r in opf.findall('.//o:spine/o:itemref', ons)]
    base = opf_path.parent
    short = [Path(n).stem for n in spine]
    STEMS.update({n: Path(n).stem if short.count(Path(n).stem) == 1 else n.rsplit('.', 1)[0].replace('/', '_')
                  for n in spine})
    units, files = [], []
    for name in spine:
        tree = etree.parse(str(base / name))
        title = tree.findtext(f'.//{{{XH}}}title')
        files.append({'file': name, 'title': title, 'role': 'skip' if name in SKIP_FILES else
                      'preserve' if name in PRESERVE_FILES else 'translate'})
        if name in SKIP_FILES:
            continue
        stem = file_stem(name)
        for n, (kind, el) in enumerate(units_for(name, tree), 1):
            source, anchors = inner_html(el)
            if not source:
                continue
            if name in PRESERVE_FILES:
                kind = 'copyright'
            extra = {}
            if kind == 'index-term':
                extra['index_level'] = 'sub' if len(el.xpath('ancestor::x:li', namespaces=NS)) > 1 else 'main'
            units.append({**extra, 'id': f'{stem}-{n:04d}', 'file': name, 'kind': kind,
                          'path': tree.getpath(el), 'anchors': anchors,
                          'source': source, 'source_sha256': sha(source)})
    data = {'book_source_sha256': book_sha, 'spine': files, 'units': units}
    (WORK / 'extraction' / 'units.json').write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
    excluded = {'doi', 'copyright'}
    batch_dir = WORK / 'editing' / 'agent_batches'
    batch_dir.mkdir(parents=True, exist_ok=True)
    stats = {}
    for f in files:
        us = [u for u in units if u['file'] == f['file'] and u['kind'] not in excluded]
        if not us:
            continue
        payload = {'book_source_sha256': book_sha, 'file': f['file'], 'title': f['title'],
                   'units': [{k: u[k] for k in ('id', 'kind', 'source', 'source_sha256', 'index_level') if k in u}
                             for u in us]}
        (batch_dir / f"source-{file_stem(f['file'])}.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
        stats[f['file']] = {'units': len(us), 'chars': sum(len(u['source']) for u in us)}
    print(json.dumps({'units': len(units), 'translatable': sum(s['units'] for s in stats.values()),
                      'files': stats}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    sys.exit(main())
