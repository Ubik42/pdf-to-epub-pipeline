"""Idempotent symbolic-link collection of registered self-made reading editions.

HTML editions ([paths].html -> exports/html-front/index.html) get a directory link named
`selfmade_html_name` (default: "<title>（HTML）"). EPUB outputs ([paths].publish_epub) keep file links.
"""
import argparse
import json
import os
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


def ensure_dir_link(target, directory=SELFMADE, name=None, apply=False):
    target = Path(target).resolve(strict=True)
    if not (target / 'index.html').is_file():
        raise ValueError('Not an HTML edition directory: ' + str(target))
    directory = Path(directory)
    if directory.is_symlink():
        raise ValueError('Collection directory must not be a symlink')
    if Path(name).name != name or any(c in name for c in '<>:"/\\|?*'):
        raise ValueError('Invalid collection name: ' + name)
    link = directory / name
    if os.path.lexists(link):
        if not link.is_symlink() or link.resolve() != target:
            raise FileExistsError('Refusing to overwrite existing file/link: ' + str(link))
        return {'link': str(link), 'target': str(target), 'status': 'unchanged'}
    if apply:
        link.symlink_to(target, target_is_directory=True)
        if not link.is_symlink() or link.resolve(strict=True) != target:
            raise RuntimeError('Symbolic link verification failed: ' + str(link))
    return {'link': str(link), 'target': str(target), 'status': 'created' if apply else 'would_create'}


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
                results.append({'job':data.get('id',job.stem),'format':'html',**ensure_dir_link(folder,directory,name,apply)})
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
