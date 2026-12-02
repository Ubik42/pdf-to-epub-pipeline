"""Start a book task from one received file: task folder, archived original, task config, production record.

    python scripts/new_job.py "D:/Downloads/<file>.pdf" --id pop-piano-book-zh --title "流行钢琴（个人学习中译稿）" \
        --author "Mark Harrison" --original-title "The Pop Piano Book" --isbn 9780793598786 \
        --publisher "Hal Leonard" --published 2010 --translate            # plan only
    ... --apply                                                          # write

What it decides (docs/JOB_CONFIG.md):
- route: PDF → layout; EPUB in another language with --translate → epub-translation; other EPUB → epub.
- text_layer for a PDF: true when the first pages carry real text (pymupdf), else false (parse_book then uses OCR).
- translated = the current year with --translate; the original's ISBN stays in isbn (it goes to dc:source).
Then: book_job.py check, and the route's front end (docs/ARCHITECTURE.md, LAYOUT_BOOKS.md, TRANSLATION_WORKFLOW.md).
"""
import argparse
import datetime
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import book_job  # noqa: E402
from local_config import BOOK_INBOX  # noqa: E402

FOLDERS = ('sources', 'extraction', 'editing', 'review', 'exports', 'archive', 'temp')


def pdf_facts(path):
    import pymupdf
    doc = pymupdf.open(path)
    sample = range(min(len(doc), 20))
    chars = sum(len(doc[i].get_text().strip()) for i in sample)
    return {'pages': len(doc), 'text_layer': chars > 200 * max(1, len(sample)) // 4, 'sample_chars': chars}


def q(v):
    return json.dumps(v, ensure_ascii=False)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('file', type=Path)
    ap.add_argument('--id', required=True)
    ap.add_argument('--title', required=True, help='title of the made book (also its file name)')
    ap.add_argument('--author', default='')
    ap.add_argument('--original-title', default='')
    ap.add_argument('--isbn', default='')
    ap.add_argument('--publisher', default='')
    ap.add_argument('--published', default='')
    ap.add_argument('--language', default='zh-CN', help='language of the made book')
    ap.add_argument('--translate', action='store_true', help='this task translates the book')
    ap.add_argument('--privacy', default='personal', choices=sorted(book_job.PRIVACY))
    ap.add_argument('--route', choices=sorted(book_job.ROUTES))
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()

    src = a.file.resolve(strict=True)
    job_path = book_job.JOBS / f'{a.id}.toml'
    if job_path.exists():
        sys.exit(f'{job_path} exists')
    work_rel = f'work/{a.id}'
    work = ROOT / work_rel
    kind = src.suffix.lower().lstrip('.')
    if kind not in ('pdf', 'epub'):
        sys.exit('only .pdf and .epub')
    facts = pdf_facts(src) if kind == 'pdf' else {}
    route = a.route or ('layout' if kind == 'pdf' else 'epub-translation' if a.translate else 'epub')
    author_part = f'--{a.author}' if a.author else ''
    epub_out = (BOOK_INBOX / f'{a.title}{author_part}.epub').as_posix()
    archived = f'{work_rel}/sources/{src.name}'
    plan = {'job': str(job_path), 'work': work_rel, 'archive': archived, 'route': route, **facts, 'publish_epub': epub_out}
    if not a.apply:
        print(json.dumps({'plan': plan}, ensure_ascii=False, indent=1))
        return 0

    for f in FOLDERS:
        (work / f).mkdir(parents=True, exist_ok=True)
    out = subprocess.run([sys.executable, str(ROOT / 'scripts' / 'archive_sources.py'), '--work', str(work),
                          '--source', str(src), '--note', 'new_job.py'], capture_output=True, text=True,
                         encoding='utf-8', check=True).stdout
    info = json.loads(out.strip().splitlines()[-1])
    archived = Path(info['archived']).relative_to(ROOT).as_posix()
    year = str(datetime.date.today().year)
    lines = [f'id = {q(a.id)}', f'title = {q(a.title)}', f'language = {q(a.language)}', f'privacy = {q(a.privacy)}', '']
    for k, v in (('author', a.author), ('original_title', a.original_title), ('isbn', a.isbn),
                 ('publisher', a.publisher), ('published', a.published)):
        if v:
            lines.append(f'{k} = {q(v)}')
    if a.translate:
        lines.append(f'translated = {q(year)}')
    lines += ['', '[source]', f"{kind} = '{archived}'", f'sha256 = {q(info["sha256"])}', f'bytes = {info["bytes"]}']
    if kind == 'pdf':
        lines += [f'pages = {facts["pages"]}', f'kind = {q("text_layer" if facts["text_layer"] else "scan_only")}',
                  f'text_layer = {str(facts["text_layer"]).lower()}']
    else:
        lines.append('kind = "publisher_epub"')
    lines += [f"received_from = '{src}'", '', '[processing]', f'route = {q(route)}']
    if a.translate:
        lines.append('translator = "Claude 直接读译"   # 如实改写：主会话与子代理的分工')
    lines += ['remote_upload = false', '', '[paths]', f'work = {q(work_rel)}',
              f'html = {q(work_rel + "/exports/html-front/index.html")}', f"publish_epub = '{epub_out}'", '',
              '[sbp]', f'source = {q(work_rel + "/source")}', '']
    job_path.write_text('\n'.join(lines), encoding='utf-8')
    rec = work / 'review' / 'production-record.md'
    if not rec.exists():
        rec.write_text(f'# 制作记录：{a.title}\n\n本文件是本书唯一的状态与过程记录（docs/TASK_LAYOUT.md）。'
                       f'任务配置 `jobs/{a.id}.toml`，路线 `{route}`（docs/JOB_CONFIG.md）。\n\n'
                       f'## {datetime.date.today().isoformat()} 立项\n\n- 原件：`{archived}`（来自 `{src}`）\n'
                       + (f'- PDF {facts["pages"]} 页，文字层：{"有" if facts["text_layer"] else "无（扫描件）"}\n' if facts else '')
                       + '- 下一步：样章范围与阅读样式（docs/WORKFLOW.md）\n', encoding='utf-8')
    errors, warnings = book_job.validate(job_path)
    print(json.dumps({'job': str(job_path), 'errors': errors, 'warnings': warnings, **plan, 'archive': archived},
                     ensure_ascii=False, indent=1))
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
