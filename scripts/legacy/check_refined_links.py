"""Check private EPUB links and unpack for actual-reader visual inspection."""
import argparse
import json
import posixpath
import zipfile
from collections import Counter
from pathlib import Path
from urllib.parse import unquote
from lxml import etree

parser = argparse.ArgumentParser()
parser.add_argument('epub', type=Path)
parser.add_argument('--extract', type=Path)
args = parser.parse_args()
with zipfile.ZipFile(args.epub) as archive:
    files = set(archive.namelist())
    docs = {name: etree.fromstring(archive.read(name)) for name in files if name.endswith('.xhtml')}
    ids = {name: set(tree.xpath('//@id')) for name, tree in docs.items()}
    errors = []
    for name, tree in docs.items():
        duplicates = [key for key, count in Counter(tree.xpath('//@id')).items() if count > 1]
        if duplicates:
            errors.append((name, 'duplicate-id', duplicates))
        for href in tree.xpath('//@href | //@src'):
            if href.startswith(('http:', 'https:', 'mailto:', 'data:')):
                continue
            base, _, fragment = href.partition('#')
            target = posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(base))) if base else name
            if target not in files or (fragment and target in ids and unquote(fragment) not in ids[target]):
                errors.append((name, href))
    epub_ns = '{http://www.idpf.org/2007/ops}type'
    counts = Counter(element.get(epub_ns) for tree in docs.values() for element in tree.iter() if element.get(epub_ns))
    result = {'xhtml': len(docs), 'link_errors': errors, 'semantic_types': dict(counts)}
    print(json.dumps(result, ensure_ascii=False))
    assert not errors, errors
    assert counts['pagebreak'] == 413 and counts['footnote'] == 3, counts
    if args.extract:
        archive.extractall(args.extract)
