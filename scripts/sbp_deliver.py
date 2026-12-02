"""Deliver a book from its SBP source: HTML reading edition and EPUB 3, the default pair of outputs.

Usage: python scripts/sbp_deliver.py --job jobs/<id>.toml [--apply]

Job keys:
  [sbp]   source = 'work/<sbp id>/source'   (required)   front = 'work/<id>/editing/front.html' (optional)
  [paths] html = '.../exports/html-front/index.html'      (default work/<id>/exports/html-front/index.html)
          publish_epub = '<BookInbox>/<name>.epub'        (default <book_inbox in config/local.toml>/<short_title or title>.epub)
Steps with --apply: lint (0 error required) → build the EPUB into exports/ and run epubcheck (stop on any finding)
→ back up the current outputs to work/<id>/archive/pre-sbp-<date>/ → build HTML into the html folder → copy
the EPUB to publish_epub → write
Selfmade links (sync_selfmade.py) → work/<id>/review/sbp/delivery.json → revise the Koodo book
([paths] koodo_key, koodo_revise_book.mjs). Without --apply, print the plan only.
The EPUB is replaced only with 0 fatal, 0 error and 0 warning from epubcheck. Jobs with deliver = false stop.
Koodo step: with koodo_key the book keeps its key and gets the new file; Koodo Reader must be closed, otherwise
the step is skipped and the command to run later is recorded. Without koodo_key the step only reports Koodo
records that point at publish_epub; it never imports (new books go through ingest_book.py).
"""
import argparse
import datetime
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import book_job  # noqa: E402
from local_config import BOOK_INBOX as INBOX, KOODO_LIBRARY  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def koodo_running():
    r = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq Koodo Reader.exe', '/NH'], capture_output=True, text=True)
    return 'Koodo Reader.exe' in r.stdout


def koodo_records_for(epub):
    db = KOODO_LIBRARY / 'config' / 'books.db'
    if not db.is_file():
        return []
    con = sqlite3.connect(f'file:{db.as_posix()}?mode=ro', uri=True)
    try:
        rows = con.execute('SELECT key, name, path FROM books').fetchall()
    finally:
        con.close()
    want = os.path.normcase(os.path.abspath(epub))
    return [str(k) for k, _, p in rows if p and os.path.normcase(os.path.abspath(p)) == want]


def revise_koodo(job_path, job, epub):
    key = str(job['paths'].get('koodo_key') or '')
    command = f'node scripts/koodo_revise_book.mjs --job {job_path.relative_to(ROOT).as_posix()} --apply'
    if not key:
        found = koodo_records_for(epub)
        return {'status': 'unbound', 'records_with_this_path': found,
                'hint': '确认原书书号后写入 [paths] koodo_key' if found else '未进 Koodo；新书按 ingest_book.py 入库'}
    if koodo_running():
        return {'key': key, 'status': 'skipped_koodo_running', 'command': command}
    r = subprocess.run(['node', '--no-warnings', 'scripts/koodo_revise_book.mjs', '--job', str(job_path), '--apply'],
                       cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
    last = (r.stdout.strip().splitlines() or [''])[-1]
    if r.returncode or not last.startswith('{'):
        return {'key': key, 'status': 'failed', 'command': command, 'error': (r.stderr or r.stdout)[-800:]}
    return {'key': key, **json.loads(last)}


def run(args):
    r = subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True, encoding='utf-8',
                       env={**__import__('os').environ, 'PYTHONIOENCODING': 'utf-8'})
    return r.returncode, r.stdout + r.stderr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--job', type=Path, required=True)
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--note', default='', help='one line for the production record: what changed and why')
    a = ap.parse_args()
    job_path = a.job if a.job.is_absolute() else ROOT / a.job
    job = book_job.load(job_path)
    errors, _ = book_job.validate(job_path)
    if errors:
        sys.exit(f'{job_path.name}: task config has errors: {errors}')
    if job.get('processing', {}).get('deliver', True) is False:
        sys.exit(f'{job_path.name}: deliver = false (test book), not delivered')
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
        key = job['paths'].get('koodo_key')
        plan['koodo'] = ({'key': str(key), 'koodo_running': koodo_running()} if key
                         else {'key': None, 'records_with_this_path': koodo_records_for(epub)})
        print(json.dumps({'plan': plan}, ensure_ascii=False, indent=1))
        return 0
    code, out = run(['scripts/sbp_lint.py', str(source)])
    lint_line = out.strip().splitlines()[-1] if out.strip() else ''
    if code:
        print(out[-2000:])
        sys.exit(f'{job["id"]}: lint has errors, not delivered')
    # EPUB first, into the task folder: a failed epubcheck stops before either delivered output changes
    tmp = work / 'exports' / f'{job["id"]}.sbp.epub'
    tmp.parent.mkdir(parents=True, exist_ok=True)
    code, out = run(['scripts/sbp_build.py', str(source), '--format', 'epub', '--epub', str(tmp), '--check'])
    if code:
        sys.exit(out[-2000:])
    check = json.loads(out[out.find('epubcheck:') + 10:]) if 'epubcheck:' in out else {}
    if not check or check.get('fatal') or check.get('error') or check.get('warning'):
        sys.exit(f'{job["id"]}: epubcheck failed, nothing delivered: {check}')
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
    shutil.copy2(tmp, epub)
    code, out = run(['scripts/sync_selfmade.py', '--job', str(job_path), '--apply'])
    if code:
        sys.exit(f'{job["id"]}: HTML and EPUB delivered, Selfmade links failed:\n{out[-1500:]}')
    links = [r.get('status') for r in json.loads(out)]
    record = {**plan, 'date': stamp, 'lint': lint_line, 'epubcheck': {k: check.get(k) for k in ('fatal', 'error', 'warning')},
              'selfmade': links}
    (work / 'review' / 'sbp').mkdir(parents=True, exist_ok=True)
    delivery = work / 'review' / 'sbp' / 'delivery.json'
    delivery.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding='utf-8')
    record['koodo'] = koodo = revise_koodo(job_path, job, epub)  # reads delivery.json as its gate
    delivery.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding='utf-8')
    koodo_line = {'revised': f"书号 {koodo.get('key')} 已修订为本次 EPUB", 'already_current': f"书号 {koodo.get('key')} 已是本次 EPUB",
                  'skipped_koodo_running': f"Koodo 正在运行，未修订；关闭后运行 `{koodo.get('command')}`",
                  'failed': f"修订失败，需处理后运行 `{koodo.get('command')}`",
                  'unbound': f"未登记 koodo_key（{koodo.get('hint')}）"}[koodo['status']]
    rec = work / 'review' / 'production-record.md'  # the book's one record (docs/TASK_LAYOUT.md)
    head = '' if rec.exists() else f"# 制作记录：{job['title']}\n"
    lines = [f'\n## {stamp} 交付（sbp_deliver.py）\n']
    if a.note:
        lines.append(f'{a.note}\n')
    lines += [f'- SBP 源：`{source.relative_to(ROOT).as_posix()}`', f'- lint：{lint_line}',
              f"- epubcheck：{check.get('fatal')} fatal、{check.get('error')} error、{check.get('warning')} warning",
              f'- HTML：`{html_dir.relative_to(ROOT).as_posix()}`', f'- EPUB：`{epub}`',
              f"- Selfmade：{'、'.join(str(s) for s in links)}", f'- Koodo：{koodo_line}',
              f'- 旧成品备份：`{backup.relative_to(ROOT).as_posix()}`']
    with rec.open('a', encoding='utf-8') as fh:
        fh.write(head + '\n'.join(lines) + '\n')
    print(json.dumps(record, ensure_ascii=False, indent=1))
    return 1 if koodo['status'] == 'failed' else 0


if __name__ == '__main__':
    sys.exit(main())
