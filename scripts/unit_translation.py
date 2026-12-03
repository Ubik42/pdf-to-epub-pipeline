"""Validate and import unit translations for an EPUB/XHTML-sourced book.

Usage: python scripts/unit_translation.py --job jobs/<id>.toml check|import|status [stems...]   (no stems: every batch)

Translation file: editing/translated/<stem>.json
  {"file": "ch2.xhtml", "producer": "...", "records": {id: html}, "merged_with_previous": [ids], "notes": [...]}
Checks every unit of the source batch is present, inline links/notes survive, and fragments parse.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
from book_job import load_job
JOB, WORK = load_job()
PRODUCERS = {'claude_main_session', 'claude_same_model_subagent'}


def sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def hrefs(html):
    return sorted(re.findall(r'href="([^"]*)"', html))


def parse_fragment(html):
    return etree.fromstring(f'<div xmlns="http://www.w3.org/1999/xhtml">{html}</div>')


def sups(html):
    """Superscripts that must survive translation: note references and the like. Ordinal suffixes
    (MAY 1<sup>ST</sup>) are typography only and have no place in Chinese dates."""
    return len([s for s in re.findall(r'<sup[^>]*>(.*?)</sup>', html, re.S)
                if not re.fullmatch(r'(?i)\s*(st|nd|rd|th)\s*', re.sub(r'<[^>]+>', '', s))])


def validate(stem):
    batch = json.loads((WORK / 'editing' / 'agent_batches' / f'source-{stem}.json').read_text(encoding='utf-8'))
    main = WORK / 'editing' / 'translated' / f'{stem}.json'
    parts = sorted((WORK / 'editing' / 'translated' / 'parts').glob(f'{stem}-*.json'))
    if main.exists():
        data = json.loads(main.read_text(encoding='utf-8'))
    elif parts:
        data = {'file': batch['file'], 'records': {}, 'merged_with_previous': [], 'notes': []}
        for p in parts:
            d = json.loads(p.read_text(encoding='utf-8'))
            data['producer'] = d.get('producer')
            dup = set(d['records']) & set(data['records'])
            if dup:
                raise ValueError(f'{p.name} repeats ids {sorted(dup)[:5]}')
            data['records'].update(d['records'])
            data['merged_with_previous'] += d.get('merged_with_previous', [])
            data['notes'] += d.get('notes', [])
    else:
        raise FileNotFoundError(f'no translation for {stem}')
    errors = []
    if data.get('producer') not in PRODUCERS:
        errors.append('producer must be one of ' + ', '.join(sorted(PRODUCERS)))
    recs, merged = data['records'], set(data.get('merged_with_previous', []))
    ids = [u['id'] for u in batch['units']]
    extra = set(recs) - set(ids)
    if extra:
        errors.append(f'unknown ids: {sorted(extra)[:10]}')
    for u in batch['units']:
        t = recs.get(u['id'])
        if t is None:
            errors.append(f"missing {u['id']}")
            continue
        if u['id'] in merged:
            if t.strip():
                errors.append(f"{u['id']} merged but not empty")
            continue
        if not t.strip():
            errors.append(f"{u['id']} empty translation")
            continue
        try:
            parse_fragment(t)
        except etree.XMLSyntaxError as e:
            errors.append(f"{u['id']} bad XML: {e}")
        if hrefs(t) != hrefs(u['source']):
            errors.append(f"{u['id']} links changed: {hrefs(u['source'])} -> {hrefs(t)}")
        if sups(t) != sups(u['source']):
            errors.append(f"{u['id']} <sup> count changed")
        def bare(s):
            return re.sub(r'[^A-Za-z0-9]', '', re.sub(r'<[^>]+>|&[a-z]+;', '', s))
        preserved = bare(t) == bare(u['source'])  # paths, filenames, code kept verbatim
        if u['kind'] not in ('index-term', 'author-name') and len(u['source']) > 40 \
                and not preserved and not re.search(r'[一-鿿]', t):
            errors.append(f"{u['id']} has no Chinese text")
    return batch, data, errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['check', 'import', 'status'])
    ap.add_argument('stems', nargs='*')
    a = ap.parse_args()
    if a.cmd == 'status':
        out = {}
        for p in sorted((WORK / 'editing' / 'agent_batches').glob('source-*.json')):
            stem = p.stem[7:]
            t = WORK / 'editing' / 'translated' / f'{stem}.json'
            imp = WORK / 'editing' / 'imported' / f'{stem}.json'
            parts = list((WORK / 'editing' / 'translated' / 'parts').glob(f'{stem}-*.json'))
            out[stem] = 'imported' if imp.exists() else 'translated' if t.exists() or parts else 'pending'
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return
    stems = a.stems or [p.stem[7:] for p in sorted((WORK / 'editing' / 'agent_batches').glob('source-*.json'))]
    for stem in stems:
        try:
            batch, data, errors = validate(stem)
        except FileNotFoundError as e:
            print(json.dumps({'stem': stem, 'ok': False, 'errors': [str(e)]}, ensure_ascii=False))
            continue
        if errors:
            print(json.dumps({'stem': stem, 'ok': False, 'errors': errors[:40], 'n_errors': len(errors)},
                             ensure_ascii=False, indent=1))
            continue
        result = {'stem': stem, 'ok': True, 'units': len(batch['units'])}
        if a.cmd == 'import':
            src = {u['id']: u for u in batch['units']}
            out = {'book_source_sha256': batch['book_source_sha256'], 'file': batch['file'],
                   'producer': data['producer'], 'notes': data.get('notes', []),
                   'records': [{'id': i, 'source_sha256': src[i]['source_sha256'],
                                'action': 'merged_with_previous' if i in data.get('merged_with_previous', [])
                                else 'translate', 'translation': data['records'][i]} for i in src]}
            (WORK / 'editing' / 'imported').mkdir(exist_ok=True)
            (WORK / 'editing' / 'imported' / f'{stem}.json').write_text(
                json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
            result['imported'] = True
        print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
