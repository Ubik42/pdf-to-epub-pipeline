"""Book-specific inspection and checkpoint setup; never alters raw OCR."""
import json, re, tomllib
from pathlib import Path

ROOT = Path('D:/text/_tools/ebook-workbench')
WORK = ROOT / 'work/sunbird-yuxiu-1776446074040'
job = '''id = "sunbird-yuxiu-1776446074040"
title = "太阳鸟"
author = "郁秀"
language = "zh-CN"
privacy = "personal_study_only"
[processing]
source_pdf = 'D:/text/KoodoLib/book/1776446074040.pdf'
source_sha256 = "55e544a8254c021beeb5b5cab7171ee65678a0f29c5759c3c16848b16bd0ea16"
source_pdf_pages = 442
translation_provenance = "original_chinese_novel"
direct_codex_full_translation = false
ocr_backend = "local_mineru_standard"
[paths]
work_dir = 'D:/text/_tools/ebook-workbench/work/sunbird-yuxiu-1776446074040'
publish_epub = 'D:/text/BookInbox/太阳鸟--郁秀--2000年版.epub'
selfmade_name = "太阳鸟--郁秀.epub"
obsidian_note = 'D:/Obsidian/Text/书库/太阳鸟.md'
koodo_key = "1776446074040"
[quality]
status = "ocr_running"
full_word_by_word_source_proofread = false
reader_verified = false
'''
tomllib.loads(job)
(ROOT / 'jobs/sunbird-yuxiu-1776446074040.toml').write_text(job, encoding='utf-8')
progress = json.loads((WORK / 'progress.json').read_text(encoding='utf-8-sig'))
progress['stage'] = 'ocr_running'
progress['ocr_completed_ranges'] = [json.loads(p.read_text(encoding='utf-8'))['pages'] for p in sorted((WORK/'extraction/segments').glob('*.json'))]
progress['next_action'] = '完成本地OCR，核对原目录并构建小说EPUB，随后完整读写总结'
(WORK/'progress.json').write_text(json.dumps(progress,ensure_ascii=False,indent=2),encoding='utf-8')
for p in sorted((WORK/'extraction/segments').glob('*.md')):
    text = re.sub(r'!\[[^\]]*\]\([^)]*\)', '', p.read_text(encoding='utf-8'))
    (WORK/'reading'/p.name).write_text(text,encoding='utf-8')
    print(p.name, len(text), 'characters')
    if p.name == 'pages-0001-0032.md':
        print(text[:13000])
