"""Restartable asset externalization and chapter evidence inventory for Mankiw.

Raw OCR is immutable. This does not mark OCR text as proofread or invent page maps.
"""
import base64
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'work/mankiw-macro-10-zh'
SEGMENTS = WORK / 'extraction/segments'
IMAGE = re.compile(r'data:image/([\w.+-]+);base64,([A-Za-z0-9+/=\s]+)(?=\))')


def main():
    source = json.loads((WORK / 'source-inventory.json').read_text(encoding='utf-8'))
    normalized = WORK / 'normalized'
    assets = normalized / 'assets'
    assets.mkdir(parents=True, exist_ok=True)
    results = []
    for meta in sorted(SEGMENTS.glob('pages-*.json')):
        info = json.loads(meta.read_text(encoding='utf-8'))
        if info['source_sha256'] != source['sha256']:
            raise ValueError(f'Source fingerprint mismatch: {meta}')
        md = meta.with_suffix('.md')
        raw = md.read_text(encoding='utf-8')
        raw_hash = hashlib.sha256(raw.encode()).hexdigest()
        manifest = normalized / f'{md.stem}.json'
        target = normalized / md.name
        if manifest.exists() and target.exists():
            previous = json.loads(manifest.read_text(encoding='utf-8'))
            if previous['raw_sha256'] == raw_hash and all((normalized / p).exists() for p in previous['assets']):
                results.append(previous)
                continue
        image_files = []

        def externalize(match):
            suffix = {'jpeg':'jpg','svg+xml':'svg'}.get(match[1], match[1])
            if suffix not in {'png','jpg','webp','gif','svg'}:
                raise ValueError(f'Unrecognized image format: {suffix}')
            blob = base64.b64decode(re.sub(r'\s+', '', match[2]), validate=True)
            name = f'assets/{hashlib.sha256(blob).hexdigest()[:24]}.{suffix}'
            if not (normalized / name).exists():
                (normalized / name).write_bytes(blob)
            image_files.append(name)
            return name

        text = IMAGE.sub(externalize, raw)
        # Preserve OCR wording and hierarchy. Heading repair is a later evidenced edit.
        target.write_text(text, encoding='utf-8')
        headings = [{'level':len(m[1]), 'title':m[2], 'offset':m.start()} for m in re.finditer(r'(?m)^(#{1,6})\s+(.+)$', text)]
        result = {'segment':md.name,'pages':info['pages'],'source_sha256':info['source_sha256'],
                  'raw_sha256':raw_hash,'normalized_sha256':hashlib.sha256(text.encode()).hexdigest(),
                  'assets':sorted(set(image_files)),'headings':headings,'text_chars':len(text),
                  'source_proofread':False,'mapping_precision':'segment_only'}
        manifest.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        results.append(result)
    (WORK / 'segment-inventory.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
    (normalized / 'available.md').write_text('\n\n'.join((normalized/r['segment']).read_text(encoding='utf-8') for r in results), encoding='utf-8')
    progress = json.loads((WORK / 'progress.json').read_text(encoding='utf-8'))
    progress['stage'] = 'extraction_in_progress' if sum(r['pages'][1]-r['pages'][0]+1 for r in results) < source['pages'] else 'extracted_needs_review'
    progress['ocr_completed_ranges'] = [r['pages'] for r in results]
    progress['normalized_segments'] = [r['segment'] for r in results]
    progress['assets_externalized'] = len({p for r in results for p in r['assets']})
    progress['next_action'] = '继续全书解析；运行mankiw_prepare.py接收新段；核对印刷目录并按24至38章建立语义结构'
    (WORK/'progress.json').write_text(json.dumps(progress,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'segments':len(results),'pages':sum(r['pages'][1]-r['pages'][0]+1 for r in results),'assets':progress['assets_externalized']},ensure_ascii=False))


if __name__ == '__main__':
    main()
