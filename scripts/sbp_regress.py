"""SBP regression over every task in jobs/*.toml: reconvert by route, lint, optionally build and epubcheck.

    python scripts/sbp_regress.py                 # reconvert + lint all
    python scripts/sbp_regress.py --build         # also build the EPUB to temp and run epubcheck
    python scripts/sbp_regress.py --only faber-adult-piano-1 solfege-shcm-1
    python scripts/sbp_regress.py --no-convert    # lint the current SBP sources only

Tasks with [processing] regress = false are skipped unless named with --only.
Reconvert commands follow the route table in docs/JOB_CONFIG.md. The SBP sources are rewritten in place;
delivered HTML and EPUB change only when sbp_deliver.py runs. Exit code 1 when a book fails to convert
or has lint errors (or epubcheck findings with --build).
"""
import argparse
import collections
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import book_job  # noqa: E402

PY = sys.executable
ENV = {**os.environ, 'PYTHONIOENCODING': 'utf-8'}


def commands(job):
    route = job['processing'].get('route')
    jf = f"jobs/{job['id']}.toml"
    sbp_dir = Path(job['sbp']['source']).parent
    if route in ('epub', 'sbp-reconvert'):
        src = job['sbp'].get('input') if route == 'sbp-reconvert' else job['source'].get('epub')
        return [[PY, 'scripts/sbp_from_epub.py', src, '--id', sbp_dir.name]]
    if route == 'epub-translation':
        return [[PY, 'scripts/sbp_from_job.py', '--job', jf]]
    if route == 'layout':
        return [[PY, 'scripts/layout_assemble.py', '--job', jf], [PY, 'scripts/sbp_from_xhtml.py', '--job', jf]]
    if route == 'score':
        return [[PY, 'scripts/sbp_from_xhtml.py', '--job', jf]]
    return None


def run(cmd):
    p = subprocess.run(cmd, cwd=ROOT, env=ENV, capture_output=True, text=True, encoding='utf-8', errors='replace')
    return p.returncode, (p.stdout + p.stderr).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', nargs='*')
    ap.add_argument('--build', action='store_true')
    ap.add_argument('--no-convert', action='store_true')
    a = ap.parse_args()
    failed = 0
    for f in sorted(book_job.JOBS.glob('*.toml')):
        if f.name.endswith('.sbp-map.toml') or (a.only and f.stem not in a.only):
            continue
        job = book_job.load(f)
        if job['processing'].get('regress', True) is False and not a.only:
            continue
        src = ROOT / job['sbp']['source']
        line = f"{job['id']:38s} {job['processing'].get('route', '?'):16s}"
        if not a.no_convert:
            cmds = commands(job)
            if cmds is None:
                print(line, 'no route'); failed += 1; continue
            bad = next(((c, out) for c in cmds for rc, out in [run(c)] if rc), None)
            if bad:
                print(line, 'convert failed:', bad[0][1], bad[1].splitlines()[-1:] if bad[1] else '')
                failed += 1
                continue
        lint_json = src.parent / 'review' / 'sbp' / 'lint.json'
        lint_json.parent.mkdir(parents=True, exist_ok=True)
        run([PY, 'scripts/sbp_lint.py', str(src), '--json', str(lint_json), '--max-show', '0'])
        d = json.loads(lint_json.read_text(encoding='utf-8'))
        c = collections.Counter((x['rule'], x['severity'][0]) for x in d['findings'])
        err = sum(v for (_, s), v in c.items() if s == 'e')
        docs = len(list(src.glob('*.xhtml')))
        print(line, f'docs={docs:4d} E={err:3d}', dict(sorted((f'{k}{s}', v) for (k, s), v in c.items())))
        failed += err > 0
        if a.build:
            rc, out = run([PY, 'scripts/sbp_build.py', str(src), '--check'])
            i = out.find('epubcheck:')
            ec = json.loads(out[i + 10:]) if i >= 0 else {}
            n = sum(ec.get(k) or 0 for k in ('fatal', 'error', 'warning'))
            print(' ' * 56, 'epubcheck', ec.get('fatal'), ec.get('error'), ec.get('warning'), ec.get('messages', [])[:2])
            failed += rc != 0 or n > 0 or not ec
    print('failed:', failed)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
