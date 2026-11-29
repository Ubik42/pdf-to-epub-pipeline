"""Any ordered folder of XHTML documents (made by a page extractor) → SBP source.

Usage: python scripts/sbp_from_xhtml.py --job jobs/<id>.toml [--dir work/<id>/extraction/xhtml]

The folder holds NNN-*.xhtml documents (read in name order) and the images they reference. The conversion
input recorded in book.toml is the archived original from the job's [source] (SBP 9.5); the XHTML is an
intermediate product of this project's extractor. Book metadata comes from the job; the map
jobs/<id>.sbp-map.toml (optional) adds rules exactly as for EPUB input.
"""
import argparse
import hashlib
import sys
import tomllib
from pathlib import Path

from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sbp_convert as C  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--job', type=Path, required=True)
    ap.add_argument('--dir', type=Path)
    ap.add_argument('--level', type=int, default=2)
    a = ap.parse_args()
    job = tomllib.loads((ROOT / a.job).read_text(encoding='utf-8'))
    work = ROOT / job['paths'].get('work', f"work/{job['id']}")
    src_dir = a.dir or work / 'extraction' / 'xhtml'
    map_path = ROOT / 'jobs' / f"{job['id']}.sbp-map.toml"
    conf = C.load_map(map_path) if map_path.exists() else {}
    lang = job.get('language', 'zh-CN')
    out = work / 'source'
    C.clear_dir(out)
    units = []
    for f in sorted(src_dir.glob('*.xhtml')):
        tree = etree.parse(str(f))
        units.extend(C.prepare(f.name, tree, conf.get('rule', []), lang, conf=conf))
    units = C.assemble(units, conf.get('doc', []), default_type=conf.get('default_type', 'chapter'))

    def read_asset(p):
        f = src_dir / p
        return f.read_bytes() if f.exists() else None

    C.rewrite_links_and_images(units, out, read_asset)
    original = ROOT / job['source']['pdf']
    sha = job['source'].get('sha256') or hashlib.sha256(original.read_bytes()).hexdigest()
    book = {'title': job['title'], 'language': lang,
            'creators': [{'name': job.get('author', ''), 'role': job.get('author_role', 'aut')}],
            'publisher': job.get('publisher', ''), 'identifier': f"urn:isbn:{job['isbn']}" if job.get('isbn') else '',
            'date': job.get('published', ''), 'edition': job.get('edition', ''), 'source': job.get('source_note', f"{original.name}（扫描件）"),
            'privacy': job.get('privacy', 'personal'), **conf.get('book', {})}
    if not book.get('cover') and original.suffix.lower() == '.pdf':  # cover: the first page of the scan
        import sbp_cover
        data, ext = sbp_cover.pdf_cover(original, job.get('cover_page', 1))
        (out / f'cover{ext}').write_bytes(data)
        book['cover'] = f'cover{ext}'
    C.write_source(units, out, book, level=a.level, conf=conf,
                   conversion={'input': original.name, 'input_sha256': sha},
                   report_path=work / 'review' / 'sbp' / 'convert-report.json',
                   extra_report={'xhtml_dir': str(src_dir), 'map': map_path.name if conf else None})
    print(C.summary())
    print(len(units), 'documents ->', out)


if __name__ == '__main__':
    sys.exit(main())
