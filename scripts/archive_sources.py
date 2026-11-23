"""Archive unchanged source files in a book task and verify their manifest."""
import argparse
import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def fingerprint(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest(), path.stat().st_size

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True)
    parser.add_argument('--source')
    parser.add_argument('--role', default='primary')
    parser.add_argument('--note', default='')
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    work = Path(args.work).resolve()
    if not work.is_relative_to((ROOT / 'work').resolve()) or work == (ROOT / 'work').resolve():
        parser.error('--work must identify a book task under this project work directory')
    folder = work / 'sources'
    manifest = folder / 'manifest.json'
    data = json.loads(manifest.read_text(encoding='utf-8')) if manifest.exists() else {'schema_version': 1, 'files': []}
    if args.verify:
        if not data['files']:
            raise ValueError('No archived sources registered')
        for item in data['files']:
            target = (folder / item['archived_path']).resolve()
            if not target.is_relative_to(folder.resolve()):
                raise ValueError('Archive path leaves sources directory')
            sha, size = fingerprint(target)
            if (sha, size) != (item['sha256'], item['bytes']):
                raise ValueError(f'Archive verification failed: {target}')
        print(json.dumps({'passed': True, 'files': len(data['files']), 'manifest': str(manifest)}, ensure_ascii=False))
        return
    if not args.source:
        parser.error('--source is required when archiving')
    source = Path(args.source).resolve(strict=True)
    if not source.is_file():
        parser.error('--source must be a file')
    sha, size = fingerprint(source)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / source.name
    if target.exists() and fingerprint(target) != (sha, size):
        target = folder / sha / source.name
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        shutil.copy2(source, target)
    if fingerprint(target) != (sha, size) or fingerprint(source) != (sha, size):
        raise ValueError('Source or archive changed during copy')
    relative = target.relative_to(folder).as_posix()
    existing = next((x for x in data['files'] if x['archived_path'] == relative), None)
    if existing:
        if (existing['sha256'], existing['bytes']) != (sha, size):
            raise ValueError('Manifest conflicts with archive')
        if existing['role'] != args.role:
            raise ValueError('Existing source role differs; review manifest before changing it')
    else:
        data['files'].append({'role': args.role, 'original_path': str(source), 'archived_path': relative,
                              'sha256': sha, 'bytes': size, 'archived_at': datetime.now(timezone.utc).isoformat(), 'note': args.note})
    temporary = manifest.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temporary.replace(manifest)
    print(json.dumps({'archived': str(target), 'sha256': sha, 'bytes': size}, ensure_ascii=False))

if __name__ == '__main__':
    main()
