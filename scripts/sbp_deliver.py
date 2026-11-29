"""Deliver a book from its SBP source: HTML reading edition and EPUB 3, the default pair of outputs.

Usage: python scripts/sbp_deliver.py --job jobs/<id>.toml [--apply]

Job keys:
  [sbp]   source = 'work/<sbp id>/source'   (required)   front = 'work/<id>/editing/front.html' (optional)
  [paths] html = '.../exports/html-front/index.html'      (default work/<id>/exports/html-front/index.html)
          publish_epub = 'D:/text/BookInbox/<name>.epub'  (default D:/text/BookInbox/<short_title or title>.epub)
Steps with --apply: lint (0 error required) → back up the current outputs to work/<id>/archive/pre-sbp-<date>/
→ build HTML into the html folder → build the EPUB to publish_epub and run epubcheck → write
work/<id>/review/sbp/delivery.json. Without --apply, print the plan only. Run sync_selfmade.py --apply afterwards.
"""
import argparse
import datetime
import json
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INBOX = Path('D:/text/BookInbox')


def run(args):
    r = subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True, encoding='utf-8',
                       env={**__import__('os').environ, 'PYTHONIOENCODING': 'utf-8'})
    return r.returncode, r.stdout + r.stderr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--job', type=Path, required=True)
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()
    job_path = a.job if a.job.is_absolute() else ROOT / a.job
    job = tomllib.loads(job_path.read_text(encoding='utf-8'))
    work = ROOT / job['paths'].get('work', f"work/{job['id']}")
    sbp = job.get('sbp', {})
    if 'source' not in sbp:
        sys.exit(f'{job_path.name}: missing [sbp] source')
    source = ROOT / sbp['source']
    html_dir = (ROOT / job['paths'].get('html', str(work / 'exports' / 'html-front' / 'index.html'))).parent
    name = job.get('short_title') or job['title']
    epub = Path(job['paths'].get('publish_epub') or INBOX / f'{name}.epub')
    front = ROOT / sbp['front'] if sbp.get('front') else None
    stamp = datetime.date.today().isoformat()
    backup = work / 'archive' / f'pre-sbp-{stamp}'
    plan = {'job': job['id'], 'source': str(source), 'html': str(html_dir), 'epub': str(epub),
            'front': str(front) if front else None, 'backup': str(backup)}
    if not a.apply:
        print(json.dumps({'plan': plan}, ensure_ascii=False, indent=1))
        return 0
    code, out = run(['scripts/sbp_lint.py', str(source)])
    lint_line = out.strip().splitlines()[-1] if out.strip() else ''
    if code:
        print(out[-2000:])
        sys.exit(f'{job["id"]}: lint has errors, not delivered')
    backup.mkdir(parents=True, exist_ok=True)
    if html_dir.exists() and not (backup / html_dir.name).exists():
        shutil.move(str(html_dir), str(backup / html_dir.name))
    elif html_dir.exists():
        shutil.rmtree(html_dir)  # already backed up today; rebuild from scratch
    if epub.exists() and not (backup / epub.name).exists():
        shutil.copy2(epub, backup / epub.name)
    args = ['scripts/sbp_build.py', str(source), '--format', 'html', '--out', str(html_dir)]
    if front:
        args += ['--front', str(front)]
    code, out = run(args)
    if code:
        sys.exit(out[-2000:])
    epub.parent.mkdir(parents=True, exist_ok=True)
    tmp = work / 'exports' / f'{job["id"]}.sbp.epub'
    code, out = run(['scripts/sbp_build.py', str(source), '--format', 'epub', '--epub', str(tmp), '--check'])
    if code:
        sys.exit(out[-2000:])
    check = json.loads(out[out.find('epubcheck:') + 10:]) if 'epubcheck:' in out else {}
    if check.get('fatal') or check.get('error'):
        sys.exit(f'{job["id"]}: epubcheck failed, EPUB not replaced: {check}')
    shutil.copy2(tmp, epub)
    record = {**plan, 'date': stamp, 'lint': lint_line, 'epubcheck': {k: check.get(k) for k in ('fatal', 'error', 'warning')}}
    (work / 'review' / 'sbp').mkdir(parents=True, exist_ok=True)
    (work / 'review' / 'sbp' / 'delivery.json').write_text(json.dumps(record, ensure_ascii=False, indent=1),
                                                          encoding='utf-8')
    print(json.dumps(record, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
