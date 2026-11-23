"""Publish a finished HTML reading edition to a PRIVATE GitHub repository.

Run only when the user explicitly asks for it. The script refuses to push to a public
or internal repository, and never enables GitHub Pages.

  python scripts/publish_github_private.py --job jobs/<id>.toml --repo <name> [--create] [--dry-run]

Working copy: a throwaway clone in work/<id>/temp/github-private/, deleted after the push,
so exports/ keeps a single copy of the edition.
Content: exports/html-front/ copied to the repo root, plus a short README.
"""
import argparse
import json
import os
import stat
import shutil
import subprocess
import tomllib
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(cmd, cwd=None, check=True):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding='utf-8')
    if check and r.returncode:
        raise RuntimeError(f'{" ".join(cmd)}\n{r.stdout}\n{r.stderr}')
    return r


def visibility(full):
    r = run(['gh', 'repo', 'view', full, '--json', 'visibility', '-q', '.visibility'], check=False)
    return r.stdout.strip() if r.returncode == 0 else None


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--job', required=True, type=Path)
    ap.add_argument('--repo', required=True, help='repository name (owner taken from gh auth)')
    ap.add_argument('--create', action='store_true', help='create the private repo if missing')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    job = tomllib.loads(a.job.read_text(encoding='utf-8'))
    work = ROOT / job['paths']['work']
    html_dir = ROOT / Path(job['paths']['html']).parent
    if not (html_dir / 'index.html').is_file():
        raise SystemExit(f'HTML edition missing: {html_dir}')
    owner = run(['gh', 'api', 'user', '-q', '.login']).stdout.strip()
    full = f'{owner}/{a.repo}'
    vis = visibility(full)
    if vis is None:
        if not a.create:
            raise SystemExit(f'{full} does not exist; pass --create to create it as private')
        if not a.dry_run:
            run(['gh', 'repo', 'create', full, '--private', '--description',
                 f'{job["title"]}（个人学习，私有）'])
            vis = visibility(full)
    if not a.dry_run and vis != 'PRIVATE':
        raise SystemExit(f'Refusing to push: {full} visibility is {vis}')
    repo_dir = work / 'temp' / 'github-private'
    if a.dry_run:
        print(json.dumps({'repo': full, 'visibility': vis, 'source': str(html_dir), 'working_copy': str(repo_dir)},
                         ensure_ascii=False))
        return
    if repo_dir.exists():
        shutil.rmtree(repo_dir, onerror=lambda f, p, e: (os.chmod(p, stat.S_IWRITE), f(p)))
    repo_dir.parent.mkdir(parents=True, exist_ok=True)
    empty = run(['gh', 'api', f'repos/{full}', '-q', '.size']).stdout.strip() == '0'
    if empty:
        repo_dir.mkdir()
        run(['git', 'init', '-b', 'main'], cwd=repo_dir)
        run(['git', 'remote', 'add', 'origin', f'https://github.com/{full}.git'], cwd=repo_dir)
    else:
        run(['git', 'clone', '--depth', '1', f'https://github.com/{full}.git', str(repo_dir)])
    remote = run(['git', 'remote', 'get-url', 'origin'], cwd=repo_dir).stdout.strip()
    if not remote.rstrip('/').removesuffix('.git').endswith(full):
        raise SystemExit(f'Working copy points to {remote}, expected {full}')
    for item in repo_dir.iterdir():
        if item.name == '.git':
            continue
        shutil.rmtree(item) if item.is_dir() else item.unlink()
    shutil.copytree(html_dir, repo_dir, dirs_exist_ok=True)
    (repo_dir / 'README.md').write_text(
        f'# {job["title"]}\n\n'
        f'原书：{job["original_title"]}（{job["author"]}，{job["publisher"]}）。\n\n'
        '个人学习用中文 HTML 阅读版，仅保存在私有仓库，不公开分发。原书版权归原出版社所有。\n\n'
        '阅读：clone 后用浏览器打开 `index.html`。\n', encoding='utf-8')
    run(['git', 'add', '-A'], cwd=repo_dir)
    if run(['git', 'status', '--porcelain'], cwd=repo_dir).stdout.strip():
        run(['git', 'commit', '-q', '-m', f'HTML reading edition {date.today().isoformat()}'], cwd=repo_dir)
    run(['git', 'push', '-u', 'origin', 'main'], cwd=repo_dir)
    head = run(['git', 'rev-parse', 'HEAD'], cwd=repo_dir).stdout.strip()
    shutil.rmtree(repo_dir, onerror=lambda f, p, e: (os.chmod(p, stat.S_IWRITE), f(p)))
    record = {'repo': full, 'url': f'https://github.com/{full}', 'visibility': visibility(full),
              'commit': head, 'date': date.today().isoformat(), 'source': str(html_dir)}
    (work / 'review' / 'github-private.json').write_text(json.dumps(record, ensure_ascii=False, indent=1),
                                                       encoding='utf-8')
    print(json.dumps(record, ensure_ascii=False))


if __name__ == '__main__':
    main()
