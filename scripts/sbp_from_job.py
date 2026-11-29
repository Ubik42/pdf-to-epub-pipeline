"""Convert this project's translated publisher-EPUB book into an SBP source directory.

Usage: python scripts/sbp_from_job.py --job jobs/<id>.toml [--map jobs/<id>.sbp-map.toml] [--out DIR]

Inputs: extraction/units.json + editing/imported/*.json merged by epub_translation.py.
Output: work/<id>/source/ and review/sbp/convert-report.json. For any other EPUB use sbp_from_epub.py.
"""
import argparse
import tomllib
from pathlib import Path

from book_job import load_job
from epub_translation import translated_documents
import sbp_convert as C

JOB, WORK = load_job()
ROOT = Path(__file__).resolve().parents[1]
FIXED_TITLES = {'title.xhtml': '书名页', 'copyright.xhtml': 'Copyright', 'ack.xhtml': '致谢',
                'contributors.xhtml': '作者简介', 'abbreviation.xhtml': '术语表', 'Index.xhtml': '索引'}


def sbp_name(name):
    stem = name.rsplit('.', 1)[0].lower()
    return ('book-' + stem if stem in C.L.RESERVED else stem) + '.xhtml'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--map', type=Path)
    ap.add_argument('--out', type=Path)
    a = ap.parse_args()
    map_path = a.map or ROOT / 'jobs' / f"{JOB['id']}.sbp-map.toml"
    conf = C.load_map(map_path)
    out = a.out or WORK / 'source'
    C.clear_dir(out)
    _, docs, missing = translated_documents(WORK)
    labels = {d['name']: d['label'] for d in docs}

    def pre_hook(orig, body):
        num = body.find(f".//{C.q('span')}[@class='chnum']")
        label = labels.get(orig)
        if num is not None and label:
            for c in list(num):
                num.remove(c)
            num.text = label if label[-1].isalpha() else f'第{label}章'
        if orig == 'Index.xhtml':
            for i_el in body.iter(C.q('i')):
                t = (i_el.text or '').strip().lower()
                if t in ('see', 'see also'):
                    i_el.text = '见' if t == 'see' else '另见'

    lang = JOB.get('language', 'zh-CN')
    units = []
    for d in docs:
        for u in C.prepare(d['name'], d['tree'], conf.get('rule', []), lang, pre_hook):
            # translated text is in the job language; only preserved originals keep English
            u['lang'] = 'en' if 'sbp-original' in (u['top'].get('class') or '') else lang
            units.append(u)
    doc_rules = conf.get('doc', []) + [{'file': f, 'title': t} for f, t in FIXED_TITLES.items()]
    units = C.assemble(units, doc_rules, name_fn=lambda u, i: sbp_name(u['orig']))
    src_root = WORK / 'extraction' / 'epub' / 'OEBPS'

    def read_asset(p):
        f = src_root / p
        return f.read_bytes() if f.exists() else None

    C.rewrite_links_and_images(units, out, read_asset)
    author = JOB.get('author', '')
    role = 'edt' if '(editor)' in author else 'aut'
    proc = JOB.get('processing', {})
    book = {
        'title': JOB['title'], 'original_title': JOB.get('original_title', ''), 'language': lang,
        'creators': [{'name': author.replace('(editor)', '').strip(), 'role': role}],
        'publisher': JOB.get('publisher', ''),
        'identifier': 'urn:isbn:' + JOB['original_isbn'] if JOB.get('original_isbn') else '',
        'source': '原件：' + JOB['source'].get('kind', '') + '；译写：' + proc.get('translator', ''),
        'privacy': JOB.get('privacy', ''),
    }
    conversion = {}
    man = WORK / 'sources' / 'manifest.json'
    if man.exists():  # the archived original the translation was made from (SBP 9.5)
        import json as _json
        m = _json.loads(man.read_text(encoding='utf-8'))
        m = (m.get('files') or [m])[0] if isinstance(m, dict) else m[0]
        f = m.get('archived_path') or m.get('file')
        sha = m.get('sha256')
        if not sha and f and (WORK / 'sources' / Path(f).name).exists():
            import hashlib
            sha = hashlib.sha256((WORK / 'sources' / Path(f).name).read_bytes()).hexdigest()
        if sha:
            conversion = {'input': Path(f).name if f else '', 'input_sha256': sha}
    C.write_source(units, out, book, conf=conf, conversion=conversion, report_path=WORK / 'review' / 'sbp' / 'convert-report.json',
                   extra_report={'missing_units_by_file': missing, 'map': str(map_path)})
    print(C.summary())
    print(len(units), 'documents ->', out)


if __name__ == '__main__':
    main()
