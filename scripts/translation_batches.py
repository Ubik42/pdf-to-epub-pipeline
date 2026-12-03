"""Group a book's untranslated EPUB documents into batches for same-model subagents (TRANSLATION_WORKFLOW).

    python scripts/translation_batches.py --job jobs/<id>.toml [--chars 80000]

A document is pending when it has no editing/translated/<stem>.json, no parts and no imported file.
Batches keep spine order and close when the next document would pass --chars (one large document
may form a batch alone). Prints JSON: [{"stems": [...], "units": n, "chars": n}, ...].
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import book_job  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--job', type=Path, required=True)
    ap.add_argument('--chars', type=int, default=80000)
    a = ap.parse_args()
    job = book_job.load(a.job if a.job.is_absolute() else ROOT / a.job)
    work = ROOT / job['paths'].get('work', f"work/{job['id']}")
    batches_dir, tr = work / 'editing' / 'agent_batches', work / 'editing' / 'translated'
    spine = json.loads((work / 'extraction' / 'units.json').read_text(encoding='utf-8'))['spine']
    out, cur = [], {'stems': [], 'units': 0, 'chars': 0}
    for f in spine:
        stem = next((p.stem[7:] for p in batches_dir.glob('source-*.json')
                     if json.loads(p.read_text(encoding='utf-8'))['file'] == f['file']), None)
        if not stem or (tr / f'{stem}.json').exists() or list((tr / 'parts').glob(f'{stem}-*.json')) \
                or (work / 'editing' / 'imported' / f'{stem}.json').exists():
            continue
        units = json.loads((batches_dir / f'source-{stem}.json').read_text(encoding='utf-8'))['units']
        chars = sum(len(u['source']) for u in units)
        if cur['stems'] and cur['chars'] + chars > a.chars:
            out.append(cur)
            cur = {'stems': [], 'units': 0, 'chars': 0}
        cur['stems'].append(stem)
        cur['units'] += len(units)
        cur['chars'] += chars
    if cur['stems']:
        out.append(cur)
    print(json.dumps(out, ensure_ascii=False))


if __name__ == '__main__':
    main()
