"""Replace existing local Rig or Mixing editions, preserving keys and annotations.

Never imports new books, removes records, or triggers cloud synchronisation.
The source, old reader files, parsed caches and SQLite are recoverably backed up.
"""
import argparse
import hashlib
import json
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path
from sync_selfmade import ensure_link


def publish(candidate, work, book='rig'):
    targets={
        'rig': ('Rig It Right!', 'Rig It Right!：Maya 动画绑定概念（第3版）--Tina OHailey--中译校对稿.epub',('1790706774649',)),
        'mixing': ('混音指南（第4版', '混音指南（第4版）--罗伊·伊扎吉--雷伟译--9787115651051.epub',('1790702004707',)),
    }
    expected_title,filename,keys=targets[book]
    target = Path('D:/text/BookInbox') / filename
    library = Path('D:/text/KoodoLib')
    db = library / 'config/books.db'
    candidate = candidate.resolve(strict=True)
    if candidate.suffix.lower() != '.epub' or candidate.stat().st_size < 1000000:
        raise ValueError('Invalid candidate')
    link_name = ('混音指南（第4版）.epub' if book == 'mixing' else
                 'Rig It Right!：Maya 动画绑定概念（第3版）.epub')
    ensure_link(target,name=link_name,apply=False)
    connection = sqlite3.connect(db)
    try:
        rows = connection.execute('SELECT key,name,path FROM books WHERE key IN ('+','.join('?' for _ in keys)+')', keys).fetchall()
        if len(rows) != len(keys) or any(expected_title not in row[1] or Path(row[2]).resolve() != target.resolve() for row in rows):
            raise ValueError('Unexpected existing library records; refusing replacement')
        backup = work.resolve() / ('local-backup-' + datetime.now().strftime('%Y%m%d-%H%M%S'))
        backup.mkdir(parents=True, exist_ok=False)
        with sqlite3.connect(backup / 'books.db') as copy:
            connection.backup(copy)
        paths = [target] + [library / 'book' / (key + '.epub') for key in keys]
        for index, path in enumerate(paths):
            if not path.is_file():
                raise FileNotFoundError(path)
            shutil.copy2(path, backup / (f'{index}-' + path.name))
        for path in paths:
            shutil.copy2(candidate, path)
        digest = hashlib.md5(candidate.read_bytes()).hexdigest()
        size = candidate.stat().st_size
        with connection:
            connection.executemany('UPDATE books SET md5=?,size=? WHERE key=?', [(digest, size, key) for key in keys])
        for key in keys:
            cache = library / 'book' / ('cache-' + key + '.zip')
            if cache.is_file():
                shutil.move(str(cache), str(backup / cache.name))
        if any(hashlib.md5(path.read_bytes()).hexdigest() != digest for path in paths):
            raise ValueError('Post-copy checksum mismatch')
        link=ensure_link(target,name=link_name,apply=True)
        report = {'published': str(target), 'reader_keys': keys, 'backup': str(backup), 'bytes': size, 'md5': digest, 'cloud_sync': False,'selfmade':link}
        (backup / 'replacement.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps(report, ensure_ascii=False))
    finally:
        connection.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('candidate', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--book',choices=['rig','mixing'],default='rig')
    args = parser.parse_args()
    publish(args.candidate, args.work,args.book)
