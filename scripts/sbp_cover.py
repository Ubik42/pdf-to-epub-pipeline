"""Extract the cover of an archived original into an SBP source and record it in book.toml.

EPUB: the manifest item with properties="cover-image", else the item named by <meta name="cover">,
else the first image whose name contains "cover". PDF: page 1 rendered at 150 dpi.

    python scripts/sbp_cover.py work/<id>/source [--original work/<id>/sources/<file>] [--page 1]
"""
import argparse
import re
import sys
import tomllib
import zipfile
from pathlib import Path, PurePosixPath

from lxml import etree


def epub_cover(path):
    z = zipfile.ZipFile(path)
    opf_path = etree.fromstring(z.read('META-INF/container.xml')).xpath('//*[local-name()="rootfile"]/@full-path')[0]
    opf = etree.fromstring(z.read(opf_path))
    items = opf.xpath('//*[local-name()="item"]')
    images = [i for i in items if (i.get('media-type') or '').startswith('image/')]
    pick = next((i for i in images if 'cover-image' in (i.get('properties') or '').split()), None)
    if pick is None:
        ref = opf.xpath('//*[local-name()="meta"][@name="cover"]/@content')
        pick = next((i for i in images if ref and i.get('id') == ref[0]), None)
    if pick is None:
        pick = next((i for i in images if 'cover' in i.get('href', '').lower() and 'back' not in i.get('href', '').lower()), None)
    if pick is None:
        return None, None
    href = str(PurePosixPath(opf_path).parent / pick.get('href')).lstrip('./')
    href = re.sub(r'%20', ' ', href)
    return z.read(href), Path(href).suffix.lower()


def pdf_cover(path, page, xref=None):
    import fitz
    doc = fitz.open(path)
    if xref:  # an embedded cover image (an ebook converted to PDF that slices the cover across pages)
        im = doc.extract_image(xref)
        return im['image'], '.' + ('jpg' if im['ext'] in ('jpeg', 'jpg') else im['ext'])
    return doc[page - 1].get_pixmap(dpi=150).tobytes('jpeg'), '.jpg'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('source')
    ap.add_argument('--original')
    ap.add_argument('--page', type=int, default=1)
    a = ap.parse_args()
    src = Path(a.source)
    toml_path = src / 'book.toml'
    meta = tomllib.loads(toml_path.read_text(encoding='utf-8'))
    orig = Path(a.original) if a.original else None
    if orig is None:
        name = meta.get('conversion', {}).get('input', '')
        archive = src.parent / 'sources'
        cands = [archive / name] if name and (archive / name).exists() else sorted(
            p for p in archive.glob('*') if p.suffix.lower() in ('.epub', '.pdf'))
        orig = cands[0] if cands else None
    if orig is None:
        sys.exit('no archived original found')
    data, ext = pdf_cover(orig, a.page) if orig.suffix.lower() == '.pdf' else epub_cover(orig)
    if data is None:
        sys.exit(f'no cover image in {orig.name}')
    ext = '.jpg' if ext == '.jpeg' else ext
    for old in src.glob('cover.*'):
        old.unlink()
    (src / f'cover{ext}').write_bytes(data)
    text = toml_path.read_text(encoding='utf-8')
    line = f'cover = "cover{ext}"'
    if re.search(r'(?m)^cover = ', text):
        text = re.sub(r'(?m)^cover = .*$', line, text)
    else:
        text = re.sub(r'(?m)^(spine = )', line + '\n' + r'\1', text, count=1)
    toml_path.write_text(text, encoding='utf-8', newline='\n')
    print(f'{src}: cover{ext} ({len(data)} bytes) from {orig.name}')


if __name__ == '__main__':
    main()
