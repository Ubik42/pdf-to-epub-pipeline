"""Convert any EPUB (2 or 3) into an SBP source directory. Spec: docs/SBP_SPEC.md.

Usage:
  python scripts/sbp_from_epub.py <book.epub> --id <book_id> [--map jobs/<id>.sbp-map.toml]
         [--work DIR] [--out DIR] [--lang zh-CN] [--privacy personal|public-domain]
Maps are looked up as jobs/<id>.sbp-map.toml, then maps/<id>.sbp-map.toml.

Archives the EPUB to work/<id>/sources/ (with sha256 manifest), reads OPF metadata and spine, converts
every spine document with sbp_convert, and writes work/<id>/source/ plus review/sbp/convert-report.json.
Navigation and cover-only documents are skipped; [[doc]] rules in the map can skip or retype the rest.
"""
import argparse
import hashlib
import json
import posixpath
import re
import shutil
import sys
import tomllib
import zipfile
from pathlib import Path

from lxml import etree, html as lhtml

import sbp_convert as C

ROOT = Path(__file__).resolve().parents[1]
OPF = 'http://www.idpf.org/2007/opf'
DC = 'http://purl.org/dc/elements/1.1/'
RELATOR = {'aut', 'edt', 'trl', 'ill', 'ctb', 'nrt', 'pbl', 'ann', 'aui', 'com'}


def archive(epub, work):
    src = work / 'sources'
    src.mkdir(parents=True, exist_ok=True)
    dest = src / epub.name
    if epub.resolve() != dest.resolve():
        if dest.exists() and dest.read_bytes() != epub.read_bytes():
            sys.exit(f'{dest} already holds a different original; convert from it, or remove it first '
                     '(a delivered SBP EPUB must never replace the archived source)')
        shutil.copy2(epub, dest)
    digest = hashlib.sha256(dest.read_bytes()).hexdigest()
    man = src / 'manifest.json'
    if epub.resolve() == dest.resolve() and man.exists():
        return dest, digest  # reconverting from the archived copy: keep the record of the original location
    man.write_text(json.dumps(
        {'file': dest.name, 'original_path': str(epub), 'sha256': digest, 'bytes': dest.stat().st_size},
        ensure_ascii=False, indent=1), encoding='utf-8')
    return dest, digest


def lowercase_names(root):
    """Old Tidy output uses <HTML>/<BODY>/CLASS=; XHTML names are lowercase."""
    changed = False
    for el in root.iter():
        if not isinstance(el.tag, str):
            continue
        qn = etree.QName(el)
        if qn.namespace in (None, C.XH) and qn.localname != qn.localname.lower():
            el.tag = C.q(qn.localname.lower())
            changed = True
        for k in list(el.attrib):
            if not k.startswith('{') and k != k.lower():
                v = el.attrib.pop(k)
                el.set(k.lower(), v)
                changed = True
    return changed


def parse_doc(data):
    """Strict XHTML first, then a recovering XML parse, then the HTML parser (re-namespaced)."""
    root, mode = None, 'xml'
    try:
        root = etree.fromstring(data, etree.XMLParser(huge_tree=True))
    except etree.XMLSyntaxError:
        try:
            root = etree.fromstring(data, etree.XMLParser(recover=True, huge_tree=True))
            mode = 'xml-recovered'
        except etree.XMLSyntaxError:
            root = None
    if root is None or C.local(root).lower() != 'html' or C.L.ns(root) != C.XH:
        root = lhtml.fromstring(data)
        mode = 'html-reparsed'
        for el in root.iter():
            if isinstance(el.tag, str) and not el.tag.startswith('{'):
                el.tag = C.q(el.tag.split(':')[-1].lower())
    if lowercase_names(root):
        mode += '+lowercased'
    return root.getroottree(), mode


def read_package(z):
    container = etree.fromstring(z.read('META-INF/container.xml'))
    opf_path = container.xpath('//*[local-name()="rootfile"]/@full-path')[0]
    opf = etree.fromstring(z.read(opf_path))
    base = posixpath.dirname(opf_path)
    manifest = {}
    for it in opf.iter(f'{{{OPF}}}item'):
        manifest[it.get('id')] = {'href': posixpath.normpath(posixpath.join(base, it.get('href'))),
                                  'type': it.get('media-type'), 'props': (it.get('properties') or '').split()}
    spine = [manifest[i.get('idref')] for i in opf.iter(f'{{{OPF}}}itemref') if i.get('idref') in manifest]
    md = opf.find(f'{{{OPF}}}metadata')
    refines = {}
    for m in md.iter(f'{{{OPF}}}meta'):
        if m.get('property') == 'role' and m.get('refines'):
            refines[m.get('refines').lstrip('#')] = (m.text or '').strip()
    creators = []
    for c in md.iter(f'{{{DC}}}creator', f'{{{DC}}}contributor'):
        role = c.get(f'{{{OPF}}}role') or refines.get(c.get('id') or '', '')
        if not role:
            role = 'aut' if C.local(c) == 'creator' else 'ctb'
        name = ' '.join((c.text or '').split())
        if name:
            creators.append({'name': name, 'role': role if role in RELATOR else 'ctb'})
    first = lambda tag: ' '.join((md.findtext(f'{{{DC}}}{tag}') or '').split())
    meta = {'title': first('title'), 'language': first('language'), 'creators': creators,
            'publisher': first('publisher'), 'identifier': first('identifier'), 'date': first('date')}
    return meta, spine


def is_cover_like(tree):
    body = tree.find(C.q('body'))
    if body is None:
        return True
    text = body.xpath('string()').strip()
    return not text and bool(body.xpath('.//*[local-name()="img" or local-name()="svg"]'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('epub', type=Path)
    ap.add_argument('--id', required=True)
    ap.add_argument('--map', type=Path)
    ap.add_argument('--out', type=Path)
    ap.add_argument('--lang')
    ap.add_argument('--privacy', default='personal')
    ap.add_argument('--level', type=int, default=2)
    ap.add_argument('--work', type=Path, default=ROOT / 'work', help='parent of the per-book work folders')
    a = ap.parse_args()
    work = a.work / a.id
    epub, digest = archive(a.epub, work)
    candidates = [ROOT / d / f'{a.id}.sbp-map.toml' for d in ('jobs', 'maps')]
    map_path = a.map or next((c for c in candidates if c.exists()), candidates[0])
    conf = C.load_map(map_path)
    out = a.out or work / 'source'
    C.clear_dir(out)
    parse_modes = {}
    with zipfile.ZipFile(epub) as z:
        meta, spine = read_package(z)
        lang = a.lang or conf.get('book', {}).get('language') or meta['language'] or 'und'
        units = []
        for item in spine:
            if 'nav' in item['props'] or 'html' not in (item['type'] or ''):
                C.STATS['skipped_documents'].append(f"{item['href']}：导航或非 XHTML")
                continue
            tree, mode = parse_doc(z.read(item['href']))
            parse_modes[item['href']] = mode
            if is_cover_like(tree) and not conf.get('keep_cover'):
                C.STATS['skipped_documents'].append(f"{item['href']}：只有图片")
                continue
            units.extend(C.prepare(item['href'], tree, conf.get('rule', []), lang, conf=conf))
        units = C.assemble(units, conf.get('doc', []), default_type=conf.get('default_type', 'chapter'))
        names = set(z.namelist())
        C.rewrite_links_and_images(units, out, lambda p: z.read(p) if p in names else None)
    book = {**{k: v for k, v in meta.items() if v}, **conf.get('book', {})}
    book['language'] = lang
    book.setdefault('source', f'{epub.name}（sha256 {digest[:12]}）')
    book['privacy'] = conf.get('book', {}).get('privacy', a.privacy)
    import sbp_cover
    data, ext = sbp_cover.epub_cover(epub)
    if data:
        ext = '.jpg' if ext == '.jpeg' else ext
        (out / f'cover{ext}').write_bytes(data)
        book['cover'] = f'cover{ext}'
    C.write_source(units, out, book, level=a.level, conf=conf, conversion={'input': epub.name, 'input_sha256': digest},
                   report_path=work / 'review' / 'sbp' / 'convert-report.json',
                   extra_report={'epub': epub.name, 'sha256': digest, 'map': (map_path.relative_to(ROOT).as_posix() if map_path.is_relative_to(ROOT) else map_path.name) if conf else None,
                                 'parse_modes': {k: v for k, v in parse_modes.items() if v != 'xml'}})
    print(C.summary())
    print(len(units), 'documents ->', out)


if __name__ == '__main__':
    main()
