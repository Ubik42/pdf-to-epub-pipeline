"""Idempotent collection of registered self-made reading editions in D:\\text\\Selfmade.

HTML editions ([paths].html -> exports/html-front/index.html) get a Windows shortcut
`<selfmade_html_name>.lnk` (default name "<title>（HTML）") that opens index.html directly.
EPUB outputs ([paths].publish_epub) keep symbolic file links.
"""
import argparse
import json
import os
import subprocess
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SELFMADE = Path('D:/text/Selfmade')


def ensure_link(target, directory=SELFMADE, name=None, apply=False):
    target = Path(target).resolve(strict=True)
    if target.suffix.lower() != '.epub' or not target.is_file():
        raise ValueError('Not an EPUB file: ' + str(target))
    directory = Path(directory)
    if directory.is_symlink():
        raise ValueError('Collection directory must not be a symlink')
    name = name or target.name
    if Path(name).name != name or not name.lower().endswith('.epub') or any(c in name for c in '<>:"/\\|?*'):
        # Chinese fullwidth punctuation is intentionally allowed.
        raise ValueError('Invalid collection filename: ' + name)
    link = directory / name
    if os.path.lexists(link):
        if not link.is_symlink() or link.resolve() != target:
            raise FileExistsError('Refusing to overwrite existing file/link: ' + str(link))
        return {'link': str(link), 'target': str(target), 'status': 'unchanged'}
    if apply:
        directory.mkdir(parents=True, exist_ok=True)
        link.symlink_to(target, target_is_directory=False)
        if not link.is_symlink() or link.resolve(strict=True) != target:
            raise RuntimeError('Symbolic link verification failed: ' + str(link))
    return {'link': str(link), 'target': str(target), 'status': 'created' if apply else 'would_create'}


def _ps(script):
    r = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', script],
                       capture_output=True, text=True, encoding='utf-8')
    if r.returncode:
        raise RuntimeError(r.stderr.strip())
    return r.stdout.strip()


def _lnk_target(link):
    p = str(link).replace("'", "''")
    return _ps(f"[Console]::OutputEncoding=[Text.Encoding]::UTF8; (New-Object -ComObject WScript.Shell).CreateShortcut('{p}').TargetPath")


def ensure_html_shortcut(index, directory=SELFMADE, name=None, apply=False):
    """Windows shortcut (.lnk) straight to index.html.

    A symbolic link would make the browser resolve the page's relative assets against
    Selfmade instead of the edition folder, so HTML editions use a real shortcut.
    """
    index = Path(index).resolve(strict=True)
    if index.name != 'index.html':
        raise ValueError('Not an HTML edition entry: ' + str(index))
    directory = Path(directory)
    if directory.is_symlink():
        raise ValueError('Collection directory must not be a symlink')
    if Path(name).name != name or any(c in name for c in '<>:"/\\|?*'):
        raise ValueError('Invalid collection name: ' + name)
    link = directory / (name + '.lnk')
    old_dir_link = directory / name  # earlier layout: directory symlink to html-front
    status = 'unchanged'
    if os.path.lexists(link):
        if Path(_lnk_target(link)).resolve() != index:
            raise FileExistsError('Refusing to overwrite existing shortcut: ' + str(link))
    else:
        status = 'created' if apply else 'would_create'
        if apply:
            t, l, w = (str(x).replace("'", "''") for x in (index, link, index.parent))
            _ps(f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{l}');$s.TargetPath='{t}';"
                f"$s.WorkingDirectory='{w}';$s.Description='HTML 阅读版';$s.Save()")
            if Path(_lnk_target(link)).resolve() != index:
                raise RuntimeError('Shortcut verification failed: ' + str(link))
    if os.path.lexists(old_dir_link) and old_dir_link.is_symlink() and old_dir_link.resolve() == index.parent:
        if apply:
            os.rmdir(old_dir_link)  # removes only the directory symlink itself
        status += '+old_dir_link_removed' if apply else '+old_dir_link_would_remove'
    return {'link': str(link), 'target': str(index), 'status': status}


def sync(jobs, directory=SELFMADE, apply=False):
    results=[]
    for job in sorted(Path(jobs).glob('*.toml')):
        data=tomllib.loads(job.read_text(encoding='utf-8'))
        paths=data.get('paths',{});target=paths.get('publish_epub')
        html=paths.get('html')
        if html:
            folder=(ROOT/html).parent
            name=paths.get('selfmade_html_name') or data.get('title','')+'（HTML）'
            if (folder/'index.html').is_file():
                results.append({'job':data.get('id',job.stem),'format':'html',**ensure_html_shortcut(folder/'index.html',directory,name,apply)})
            else:
                results.append({'job':data.get('id',job.stem),'format':'html','status':'missing_output','target':str(folder)})
        if not target:continue
        if not Path(target).is_file():
            results.append({'job':data.get('id',job.stem),'status':'missing_output','target':target});continue
        results.append({'job':data.get('id',job.stem),**ensure_link(target,directory,paths.get('selfmade_name'),apply)})
    return results


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--jobs',type=Path,default=ROOT/'jobs')
    parser.add_argument('--directory',type=Path,default=SELFMADE);parser.add_argument('--apply',action='store_true')
    args=parser.parse_args();print(json.dumps(sync(args.jobs,args.directory,args.apply),ensure_ascii=False,indent=2))
