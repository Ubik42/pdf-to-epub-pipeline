"""Move loose, unreferenced files from work/<id>/ roots into archive/<date>-top-level/ (TASK_LAYOUT).

Kept at the root: Markdown notes, small task manifests, local .py adapters, and any file whose
name appears in project scripts/jobs or in another root-level text file of the same task.
Every move is logged to work/<id>/archive/relocations.json.

  python scripts/tidy_task_root.py            # report only
  python scripts/tidy_task_root.py --apply
"""
import argparse
import json
import re
import shutil
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEEP = re.compile(r'(task-state|progress|chapter-manifest|source-inventory|bibliography|source)\.json$')
TEXT = {'.py', '.mjs', '.cjs', '.js', '.json', '.md', '.toml', '.txt', '.html', '.ps1', '.cmd'}


def corpus():
    parts = []
    for folder in ('scripts', 'jobs'):
        for p in (ROOT / folder).rglob('*'):
            if p.is_file() and p.suffix in TEXT:
                parts.append(p.read_text(encoding='utf-8', errors='ignore'))
    return '\n'.join(parts)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()
    global_refs = corpus()
    stamp = date.today().isoformat()
    report = {}
    for task in sorted((ROOT / 'work').iterdir()):
        if not task.is_dir():
            continue
        files = [f for f in task.iterdir() if f.is_file()]
        local = '\n'.join(f.read_text(encoding='utf-8', errors='ignore') for f in files
                          if f.suffix in {'.py', '.mjs', '.cjs', '.js', '.md', '.toml'} or KEEP.match(f.name))
        moves = []
        for f in files:
            if f.suffix in {'.md', '.py', '.mjs', '.cjs'} or KEEP.match(f.name):
                continue
            if f.name in global_refs or f.name in local:
                continue
            moves.append(f)
        if not moves:
            continue
        dest = task / 'archive' / f'{stamp}-top-level'
        report[task.name] = [m.name for m in moves]
        if a.apply:
            dest.mkdir(parents=True, exist_ok=True)
            log_path = task / 'archive' / 'relocations.json'
            log = json.loads(log_path.read_text(encoding='utf-8')) if log_path.exists() else []
            for m in moves:
                shutil.move(str(m), dest / m.name)
                log.append({'date': stamp, 'from': m.name, 'to': f'archive/{stamp}-top-level/{m.name}',
                            'reason': 'unreferenced loose file at task root (TASK_LAYOUT tidy)'})
            log_path.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({t: len(v) for t, v in report.items()}, ensure_ascii=False))
    if not a.apply:
        print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
