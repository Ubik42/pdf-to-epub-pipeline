"""Book-specific spread/column evidence extraction; never calls a translator.

Native evidence remains untouched in source.json. This adapter retains source
IDs, original lines, fonts, colors and geometry for visual/manual correction.
Column order is provisional until each spread is visually reviewed.
"""
import argparse
import hashlib
import html
import json
import re
import tomllib
from pathlib import Path

import pymupdf
from native_book import join_lines
from agent_translation import load_direct, check
from ebooklib import epub

CHAPTER_PAGES = {4: 1, 21: 2, 31: 3, 46: 4, 74: 5, 108: 6}

CONTINUATIONS = {
    'p0002-b041': ('p0002-b002', ''),
    'p0002-b042': ('p0002-b003', ''),
    'p0005-b041': ('p0005-b002', ''),
    'p0006-b036': ('p0006-b010', ''),
    'p0007-b039': ('p0007-b003', ''),
    'p0007-b038': ('p0008-b002', ''),
    'p0008-b040': ('p0008-b000', ''),
    'p0008-b038': ('p0009-b001', ''),
    'p0009-b043': ('p0009-b006', ' '),
    'p0009-b044': ('p0009-b002', ''),
    'p0009-b024': ('p0009-b029', ''),
    'p0009-b037': ('p0009-b038', ' '),
    'p0010-b008': ('p0010-b012', ''),
    'p0010-b028': ('p0010-b030', ' '),
    'p0010-b000': ('p0010-b003', ' '),
    'p0010-b040': ('p0011-b002', ' '),
    'p0011-b009': ('p0011-b016', ' '),
    'p0012-b031': ('p0012-b005', ''),
    'p0012-b033': ('p0013-b002', ''),
    'p0013-b022': ('p0013-b027', ' '),
    'p0013-b036': ('p0014-b004', ''),
    'p0014-b034': ('p0014-b001', ''),
    'p0014-b035': ('p0014-b007', ''),
    'p0014-b019': ('p0014-b024', ' '),
    'p0014-b036': ('p0014-b000', ''),
    'p0014-b016': ('p0014-b020', ' '),
    'p0015-b001': ('p0015-b005', ' '),
    'p0015-b045': ('p0015-b003', ''),
    'p0016-b059': ('p0016-b006', ''),
    'p0016-b060': ('p0016-b002', ''),
    'p0017-b039': ('p0017-b001', ''),
    'p0017-b038': ('p0017-b002', ''),
    'p0018-b005': ('p0018-b007', ' '),
    'p0018-b039': ('p0019-b001', ''),
    'p0022-b020': ('p0022-b023', ' '),
    'p0022-b031': ('p0022-b003', ''),
    'p0023-b014': ('p0023-b019', ' '),
    'p0023-b025': ('p0023-b001', ''),
    'p0023-b024': ('p0024-b002', ' '),
    'p0025-b011': ('p0025-b030', ''),
    'p0025-b030': ('p0025-b002', ''),
    'p0025-b002': ('p0025-b004', ''),
    'p0025-b004': ('p0025-b020', ''),
    'p0026-b001': ('p0026-b008', ' '),
    'p0026-b012': ('p0026-b017', ' '),
    'p0026-b023': ('p0026-b002', ''),
    'p0026-b024': ('p0027-b003', ''),
    'p0027-b002': ('p0027-b005', ' '),
    'p0027-b026': ('p0027-b001', ' '),
    'p0027-b028': ('p0028-b008', ' '),
    'p0028-b075': ('p0029-b007', ''),
    'p0029-b060': ('p0029-b002', ''),
    'p0030-b013': ('p0030-b001', ''),
    'p0032-b040': ('p0032-b043', ''),
    'p0032-b022': ('p0032-b026', ' '),
    'p0032-b046': ('p0032-b001', ''),
    'p0032-b020': ('p0032-b024', ' '),
    'p0033-b007': ('p0033-b009', ' '),
    'p0033-b009': ('p0033-b015', ' '),
    'p0034-b031': ('p0034-b003', ''),
    'p0034-b032': ('p0034-b001', ''),
    'p0034-b030': ('p0034-b034', ' '),
    'p0034-b002': ('p0034-b005', ' '),
    'p0034-b033': ('p0035-b000', ''),
    'p0035-b006': ('p0035-b009', ' '),
    'p0035-b015': ('p0035-b016', ' '),
    'p0035-b008': ('p0035-b010', ' '),
    'p0035-b003': ('p0035-b005', ' '),
    'p0036-b019': ('p0036-b023', ' '),
    'p0036-b037': ('p0036-b001', '\n'),
    'p0036-b032': ('p0036-b036', ' '),
    'p0037-b016': ('p0037-b025', ' '),
    'p0038-b034': ('p0038-b000', ''),
    'p0039-b046': ('p0039-b000', ''),
    'p0039-b047': ('p0040-b000', ''),
    'p0040-b045': ('p0040-b001', ''),
    'p0040-b046': ('p0041-b000', ''),
    'p0041-b050': ('p0041-b005', ''),
    'p0041-b043': ('p0041-b047', ''),
    'p0043-b038': ('p0043-b000', ''),
    'p0043-b036': ('p0043-b003', ''),
    'p0044-b039': ('p0044-b001', ''),
    'p0044-b040': ('p0044-b003', ''),
    'p0044-b031': ('p0045-b000', ''),
    'p0045-b030': ('p0045-b001', ''),
    'p0045-b031': ('p0045-b002', ''),
    'p0046-b009': ('p0046-b002', ''),
    'p0047-b027': ('p0047-b003', ''),
    'p0047-b028': ('p0047-b004', ''),
    'p0048-b013': ('p0048-b015', ''),
    'p0048-b033': ('p0048-b001', ''),
    'p0048-b032': ('p0048-b002', ''),
    'p0049-b027': ('p0049-b003', ''),
    'p0049-b026': ('p0049-b011', ''),
    'p0050-b027': ('p0050-b003', ''),
    'p0050-b028': ('p0050-b001', ''),
    'p0051-b027': ('p0051-b000', ''),
    'p0051-b025': ('p0051-b004', ''),
    'p0051-b026': ('p0051-b001', ''),
    'p0055-b039': ('p0055-b005', ''),
    'p0060-b030': ('p0060-b002', ''),
    'p0060-b029': ('p0061-b002', ''),
    'p0061-b039': ('p0062-b001', ''),
    'p0062-b027': ('p0062-b030', ''),
    'p0062-b032': ('p0063-b001', ''),
    'p0063-b031': ('p0063-b002', ''),
    'p0063-b034': ('p0063-b003', ''),
    'p0063-b030': ('p0063-b033', ''),
    'p0064-b030': ('p0064-b004', ''),
    'p0064-b029': ('p0064-b031', ''),
    'p0064-b031': ('p0064-b002', ''),
    'p0064-b015': ('p0064-b021', ''),
    'p0064-b032': ('p0065-b001', ''),
    'p0065-b022': ('p0065-b025', ''),
    'p0065-b013': ('p0065-b017', ''),
    'p0065-b035': ('p0066-b000', ''),
    'p0066-b035': ('p0066-b002', ''),
    'p0066-b036': ('p0066-b003', ''),
    'p0066-b037': ('p0066-b001', ''),
    'p0066-b038': ('p0067-b000', ''),
    'p0067-b029': ('p0067-b002', ''),
    'p0067-b028': ('p0068-b003', ''),
    'p0068-b038': ('p0068-b000', ''),
    'p0068-b041': ('p0068-b004', ''),
    'p0068-b018': ('p0068-b020', ''),
    'p0068-b039': ('p0068-b002', ''),
    'p0068-b040': ('p0069-b000', ''),
    'p0070-b035': ('p0070-b003', ''),
    'p0070-b027': ('p0070-b030', ''),
    'p0070-b036': ('p0071-b000', ''),
    'p0071-b032': ('p0071-b001', ''),
    'p0072-b034': ('p0072-b001', ''),
    'p0072-b021': ('p0072-b028', ''),
    'p0075-b019': ('p0075-b002', ''),
    'p0076-b016': ('p0076-b003', ''),
    'p0076-b014': ('p0076-b000', ''),
    'p0076-b015': ('p0077-b001', ''),
    'p0077-b048': ('p0077-b007', ''),
    'p0078-b042': ('p0078-b000', ''),
    'p0078-b043': ('p0078-b006', ''),
    'p0079-b033': ('p0079-b012', ''),
    'p0079-b034': ('p0079-b003', ''),
    'p0079-b032': ('p0080-b007', ''),
    'p0080-b036': ('p0080-b005', ''),
    'p0082-b040': ('p0082-b002', ''),
    'p0083-b047': ('p0084-b003', ''),
    'p0084-b046': ('p0084-b000', ''),
    'p0085-b027': ('p0085-b001', ''),
    'p0085-b028': ('p0086-b027', ''),
    'p0086-b030': ('p0086-b009', ''),
    'p0087-b041': ('p0087-b009', ''),
    'p0088-b041': ('p0088-b001', ''),
    'p0088-b038': ('p0088-b011', ''),
    'p0089-b034': ('p0089-b005', ''),
    'p0089-b035': ('p0090-b005', ''),
    'p0090-b041': ('p0090-b002', ''),
    'p0090-b042': ('p0091-b000', ''),
    'p0092-b026': ('p0092-b000', ''),
    'p0094-b032': ('p0094-b000', ''),
    'p0094-b031': ('p0095-b002', ''),
    'p0095-b049': ('p0095-b001', ''),
    'p0096-b049': ('p0096-b000', ''),
    'p0096-b050': ('p0096-b001', ''),
    'p0096-b051': ('p0096-b004', ''),
    'p0098-b045': ('p0098-b005', ''),
    'p0098-b046': ('p0098-b000', ''),
    'p0099-b046': ('p0099-b000', ''),
    'p0099-b045': ('p0099-b002', ''),
    'p0100-b049': ('p0100-b001', ''),
    'p0100-b048': ('p0100-b002', ''),
    'p0102-b048': ('p0102-b002', ''),
    'p0102-b049': ('p0102-b000', ''),
    'p0102-b050': ('p0102-b003', ''),
    'p0103-b045': ('p0103-b008', ''),
    'p0103-b047': ('p0103-b002', ''),
    'p0104-b047': ('p0104-b004', ''),
    'p0104-b048': ('p0105-b000', ''),
    'p0105-b041': ('p0105-b004', ''),
    'p0106-b038': ('p0106-b004', ''),
    'p0109-b034': ('p0109-b001', ''),
    'p0109-b033': ('p0109-b002', ''),
    'p0109-b035': ('p0109-b006', ''),
    'p0111-b030': ('p0111-b005', ''),
    'p0111-b031': ('p0111-b000', ''),
    'p0112-b025': ('p0112-b002', ''),
    'p0112-b026': ('p0112-b001', ''),
    'p0112-b024': ('p0113-b004', ''),
    'p0113-b040': ('p0113-b002', ''),
    'p0113-b039': ('p0113-b001', ''),
    'p0113-b038': ('p0114-b003', ''),
    'p0114-b039': ('p0114-b001', ''),
    'p0114-b040': ('p0114-b000', ''),
    'p0114-b041': ('p0115-b002', ''),
    'p0115-b036': ('p0115-b000', ''),
    'p0115-b035': ('p0116-b001', ''),
    'p0116-b039': ('p0116-b002', ''),
    'p0116-b038': ('p0116-b003', ''),
    'p0117-b033': ('p0117-b001', ''),
    'p0117-b034': ('p0117-b004', ''),
    'p0117-b035': ('p0118-b000', ''),
    'p0118-b029': ('p0118-b003', ''),
    'p0119-b033': ('p0119-b002', ''),
    'p0119-b031': ('p0119-b003', ''),
    'p0119-b032': ('p0120-b000', ''),
    'p0120-b020': ('p0120-b002', ''),
    'p0120-b021': ('p0120-b003', ''),
    'p0120-b022': ('p0121-b004', ''),
    'p0123-b036': ('p0123-b002', ''),
    'p0123-b037': ('p0123-b000', ''),
    'p0124-b038': ('p0124-b003', ''),
    'p0124-b039': ('p0124-b000', ''),
    'p0125-b048': ('p0125-b000', ''),
    'p0125-b047': ('p0125-b003', ''),
    'p0125-b049': ('p0126-b001', ''),
    'p0127-b051': ('p0127-b002', ''),
    'p0127-b052': ('p0127-b000', ''),
}

# These are parameter descriptions, not navigation headings. Source evidence
# and translations keep their IDs; only the display role changes.
PROSE_HEADINGS = {'p0012-b033', 'p0016-b001', 'p0016-b005',
                  'p0032-b003','p0032-b018','p0069-b003'}
# Verified against PDF3 and the body. Font size alone cannot establish the
# relationship between a topic, an exercise and the procedures inside it.
HEADING_DEPTH = {
    'p0005-b000':3, 'p0027-b019':2,
    'p0045-b025':2, 'p0052-b001':3, 'p0056-b001':3,
    'p0055-b000':4, 'p0055-b036':4, 'p0055-b021':4,
    'p0075-b000':2, 'p0075-b006':2, 'p0076-b005':3,
    'p0078-b029':3, 'p0085-b020':2, 'p0094-b023':2, 'p0102-b049':2,
    'p0109-b030':2, 'p0113-b012':4, 'p0113-b022':4, 'p0114-b021':4,
    'p0117-b027':2, 'p0119-b026':3, 'p0121-b024':3,
    'p0121-b011':4, 'p0121-b021':4, 'p0121-b013':4,
    'p0122-b029':4, 'p0122-b044':4, 'p0122-b022':4,
    'p0123-b018':4, 'p0123-b004':4, 'p0123-b027':4, 'p0123-b010':4,
    'p0124-b035':3, 'p0124-b030':4, 'p0124-b023':4, 'p0125-b006':4,
    'p0127-b037':4, 'p0128-b020':4,
}
VIRTUAL_HEADINGS = {
    'p0015-b036': ('过程与命令', 3),
    'p0086-b024': ('jcSaveAnimFile 过程', 3),
}
MIXED_CODE = {'p0018-b037', 'p0018-b012', 'p0018-b035',
              'p0019-b003', 'p0020-b013', 'p0025-b031', 'p0022-b032', 'p0037-b009', 'p0041-b043', 'p0044-b026', 'p0071-b022', 'p0091-b004', 'p0104-b022', 'p0105-b010', 'p0105-b040', 'p0125-b014'}
FOOT_TABLES = {
    'p0013-b007': ('standTip → toePivotGrp', ['p0013-b009'], [(0,0),(10,40)]),
    'p0013-b010': ('twistHeel → heelPivotGrp', ['p0013-b012','p0013-b013'], [(0,0),(-10,-50),(10,50)]),
    'p0013-b015': ('twistToe → toePivotGrp', ['p0013-b018','p0013-b020'], [(0,0),(-10,50),(10,-45)]),
}

# Visually reviewed PDF52–55. Print columns become illustrated linear entries.
# The source deliberately has no picture for AU14/17; never invent one.
FACS_ROWS = [
    (52,4,[],8,7,26),(52,9,[],12,11,27),(52,16,[15],19,18,28),
    (52,22,[23],26,25,29),(52,29,[],32,31,30),(52,35,[36],41,40,31),
    (52,3,[],6,5,32),(52,10,[],14,13,33),(52,17,[],21,20,34),
    (52,24,[],28,27,35),(52,30,[],34,33,36),(52,37,[38,39],None,None,None),
    (53,3,[],6,4,38),(53,9,[],13,11,39),(53,14,[15,17],None,None,None),
    (53,20,[],23,22,41),(53,24,[],29,28,42),(53,30,[],35,34,43),
    (53,2,[],7,5,44),(53,8,[],12,10,45),(53,16,[],19,18,46),
    (53,21,[],26,25,47),(53,27,[],32,31,48),(53,33,[],37,36,49),
    (54,3,[],8,6,50),(54,10,[],14,13,51),(54,16,[],19,17,52),
    (54,21,[23],27,26,53),(54,30,[],31,38,54),(54,36,[35],40,38,55),
    (54,2,[4],7,5,56),(54,9,[],12,11,57),(54,15,[],20,18,58),
    (54,22,[],25,24,59),(54,28,[29],33,32,60),(54,34,[],39,37,61),
    (55,2,[3],7,6,62),(55,8,[9],13,12,63),(55,14,[15],18,17,64),
    (55,20,[],24,22,65),(55,26,[27],30,29,66),(55,32,[33],38,37,67),
]
FACS_HEADERS = ['p0052-b002','p0052-b000','p0053-b000','p0053-b001',
                'p0054-b000','p0054-b001','p0055-b001']

# PDF56–60: every source table row is one illustrated, reflowable entry.
# Mixed caption/name/prose blocks are separated only in the display layer.
SHAPE_ROWS = [
    (56,4,[5,6,11],8,3,68),(56,16,[],13,16,69),
    (56,18,[],19,18,70),(56,9,[],7,9,80),
    (56,10,[14],12,10,81),(56,15,[20],17,15,82),
    (57,6,[],4,6,83),(57,7,[13],10,7,84),
    (57,14,[18],17,14,85),(57,2,[5],3,2,86),
    (57,8,[9],11,8,87),(57,12,[16],15,12,88),
    (58,2,[5],7,2,89),(58,9,[13],11,9,90),
    (58,15,[17],19,15,91),(58,3,[6],4,3,92),
    (58,8,[12],10,8,93),(58,14,[18],16,14,94),
    (59,2,[6],4,2,95),(59,7,[11],12,7,96),
    (59,16,[],17,16,97),(59,3,[],5,3,98),
    (59,8,[],9,8,99),(59,10,[13],14,10,100),
    (59,15,[18],19,15,101),(60,6,[],7,6,102),
    (60,11,[],13,11,103),(60,16,[19,23,25,28],20,16,104),
]
SHAPE_HEADERS = ['p0056-b002','p0056-b000','p0057-b000','p0057-b001',
                 'p0058-b000','p0058-b001','p0059-b000','p0059-b001','p0060-b001']

CSS = '''body{line-height:1.65;margin:0 4%;font-family:serif;color:inherit}
p{margin:.55em 0 .85em;text-indent:0;text-align:left}
h1,h2,h3,h4{line-height:1.35;break-after:avoid;text-align:left}
h1{font-size:1.55em;border-bottom:3px solid #f88b2a;padding-bottom:.35em}
h2{font-size:1.18em;border-left:.28em solid #f88b2a;padding:.35em .6em;background:rgba(248,139,42,.12);margin:1.35em 0 .6em}
h3{font-size:1.05em;margin:1.15em 0 .55em}
h4{font-size:1em;margin:1em 0 .45em;color:#bd640f}
figure{margin:.8em 0 1.2em}figure img{display:block;max-width:100%;max-height:70vh;width:auto;height:auto;margin:auto}
figcaption{text-align:center;font-size:.86em;margin:.4em 0 .6em;opacity:.8}
ol,ul{padding-left:1.5em;margin:.6em 0}li{padding-left:.15em;margin:.4em 0}
.index-entries{list-style:none;padding-left:0;margin:.6em 0}.index-entries li{padding-left:0;margin:.18em 0;overflow-wrap:anywhere}
.step{border-left:2px solid #f88b2a;padding-left:.65em}
.callout,.review-note{border-left:3px solid #75a264;padding:.5em .75em;background:rgba(117,162,100,.08)}
.review-note{font-size:.9em}.page-anchor{display:inline;font-size:0;line-height:0}
pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:.85em;line-height:1.45;padding:.7em;border:1px solid #aaa}code{font-family:monospace}
table{border-collapse:collapse;width:100%;font-size:.9em;margin:.8em 0 1.1em}caption{font-weight:bold;padding:.35em}th,td{border:1px solid #aaa;padding:.35em .5em;text-align:left}th{background:rgba(248,139,42,.12)}
.opener img{max-height:50vh}.parameters{border-left:2px solid #aaa;padding-left:.7em}
.action-entry{border-top:1px solid #aaa;margin:1.2em 0;padding-top:.6em}
.action-title{color:#c56013;font-weight:bold;break-after:avoid;margin:.3em 0}
.action-entry figure{margin:.6em 0 .9em}.action-entry img{max-width:14em;max-height:17em}
'''


def extract(work):
    source = json.loads((work / 'source.json').read_text(encoding='utf-8'))
    doc = pymupdf.open(source['source_pdf'])
    units, warnings, pages = [], [], []
    chapter = 0
    for number, page in enumerate(doc, 1):
        chapter = CHAPTER_PAGES.get(number, chapter)
        blocks = []
        for index, block in enumerate(page.get_text('dict', sort=True)['blocks']):
            bbox = [round(v, 2) for v in block['bbox']]
            unit_id = f'p{number:04d}-b{index:03d}'
            # Footer glyphs can decode to control characters. Preserve separately.
            if bbox[1] >= 768:
                pages.append({'pdf_page': number, 'id': unit_id,
                              'footer': ''.join(s['text'] for l in block.get('lines', []) for s in l['spans']),
                              'bbox': bbox})
                continue
            lane = 0 if page.rect.width < 900 else sum(bbox[0] >= x for x in [320, 648, 980])
            entry = {'id': unit_id, 'pages': [number], 'bbox': bbox,
                     'column': lane, 'chapter': chapter}
            if block['type'] == 1:
                digest = hashlib.sha256(block['image']).hexdigest()
                entry.update(kind='image', source='', asset=f"{digest[:20]}.{block.get('ext','png')}")
            else:
                spans = [s for line in block['lines'] for s in line['spans']]
                lines = [''.join(s['text'] for s in line['spans']) for line in block['lines']]
                text = join_lines(lines)
                if not text:
                    continue
                bold = any('bold' in s['font'].lower() for s in spans)
                mono_chars = sum(len(s['text']) for s in spans
                                 if any(v in s['font'].lower() for v in ['courier', 'mono']))
                # Inline menu labels use Courier too: do not exclude their prose
                # from translation just because one span is monospaced.
                mono = mono_chars / max(1, sum(len(s['text']) for s in spans)) >= .65
                size = max(s['size'] for s in spans)
                kind = 'text'
                if number == 3:
                    # Keep print contents as evidence; generate new nav from actual headings.
                    kind = 'contents'
                elif mono:
                    kind = 'code'
                    text = '\n'.join(lines)
                elif re.fullmatch(r'Figure\s+[\d.]+\s*', text, re.I):
                    kind = 'figure-caption'
                elif re.match(r'^\d+[.)]\s', text):
                    kind = 'step'
                elif bold and len(text) < 180 and size >= 9:
                    kind = 'heading'
                if number in CHAPTER_PAGES and re.match(r'^Chapter\s+\d', text):
                    kind = 'heading'
                    entry['chapter_number'] = chapter
                entry.update(kind=kind, source=text, original_lines=lines,
                             fonts=sorted({s['font'] for s in spans}),
                             colors=sorted({s['color'] for s in spans}),
                             font_size=round(size, 2), bold=bold)
                if any(ord(c) < 32 and c not in '\n\t\r' for c in text):
                    warnings.append({'id': unit_id, 'issue': 'control-glyph-in-content'})
            if bbox[2] - bbox[0] > 330 and page.rect.width > 900:
                warnings.append({'id': unit_id, 'issue': 'wide-block-review', 'bbox': bbox})
            blocks.append(entry)
        blocks.sort(key=lambda b: (b['column'], b['bbox'][1], b['bbox'][0]))
        units.extend(blocks)
    payload = {'schema': 1, 'source_sha256': source['source_sha256'],
               'page_count': len(doc), 'units': units, 'warnings': warnings,
               'footer_evidence': pages, 'visual_reviewed_pdf_pages': [1, 2, 4, 5, 65],
               'column_order_status': 'provisional_requires_per_spread_visual_review',
               'chapter_start_pdf_pages': CHAPTER_PAGES}
    path = work / 'structured.json'
    if path.exists():
        raise FileExistsError('Do not overwrite manual structural corrections: ' + str(path))
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'units': len(units), 'warnings': len(warnings),
                      'native_characters': sum(len(u['source']) for u in units)}))


def build_preview(work, through, candidate=False):
    """Build privately; candidate requires full translation, never publishes."""
    data = json.loads((work / 'structured.json').read_text(encoding='utf-8'))
    raw = json.loads((work / 'source.json').read_text(encoding='utf-8'))
    records = load_direct(work)
    if candidate:
        if through!=data['page_count']:raise ValueError('Candidate must include every source page')
        check(work,require_complete=True)
    job=tomllib.loads((Path(__file__).resolve().parents[2]/'jobs/art-of-rigging-vol1-zh.toml').read_text(encoding='utf-8'))
    units = [u for u in data['units'] if u['pages'][0] <= through and u['kind'] != 'contents']
    # The index spans three columns; native column ordering puts F before its
    # heading. Use the visually verified reading order, retaining source IDs.
    index_order={'p0129-b000':0,'p0129-b003':1,'p0129-b004':2,'p0129-b002':3,'p0129-b001':4}
    units.sort(key=lambda u:(u['pages'][0],index_order.get(u['id'],0) if u['pages'][0]==129 else 0))
    missing = [u['id'] for u in units if u['kind'] not in ('image','code') and u['id'] not in records]
    if missing:
        raise ValueError('Incomplete excerpt: '+str(missing[:10]))
    by_id = {u['id']:u for u in units}
    doc = pymupdf.open(raw['source_pdf'])
    directory = work / 'preview'; directory.mkdir(exist_ok=True)
    image_dir = directory / 'images'; image_dir.mkdir(exist_ok=True)
    book = epub.EpubBook()
    book.set_identifier('urn:sha256:'+data['source_sha256']+(':zh-personal-study' if candidate else ':zh-preview'))
    book.set_title(job['title'] if candidate else '绑定的艺术：第一卷（未完成排版样章）')
    book.set_language('zh-CN')
    for index,author in enumerate(['Kiaran Ritchie','Jake Callery','Karim Biri'],1):
        book.add_author(author,uid=f'author-{index}')
    book.add_metadata('DC','rights','原书版权归原权利人；个人学习用AI中译校对稿，不作公开分发。')
    book.add_metadata('DC','publisher',job['publisher'])
    book.add_metadata('DC','source','ISBN '+job['original_isbn']+'; '+job['original_title'])
    book.add_metadata('DC','description','讲解Maya角色绑定、挤压与拉伸、重叠动作、面部绑定、动画制作流程及肌肉和脂肪变形。当前Codex直接读译，保留原图与代码；非正式中文出版物。' if candidate else f'仅含已直接读译的PDF第1至{through}页内容，非全书成品。')
    book.add_item(epub.EpubItem(uid='style',file_name='style/book.css',media_type='text/css',content=CSS))
    (directory/'book.css').write_text(CSS,encoding='utf-8')
    cover = doc[0].get_pixmap(matrix=pymupdf.Matrix(2,2)).tobytes('png')
    book.set_cover('cover.png',cover,create_page=candidate)
    paired, consumed, images = {}, set(), []
    for u in units:
        if u['kind'] != 'image' or u['pages'][0] < 5:
            continue
        candidates=[c for c in units if c['pages']==u['pages'] and c['kind']=='figure-caption'
                    and abs(c['bbox'][0]-u['bbox'][0])<20
                    and 0 <= u['bbox'][1]-c['bbox'][1] < 24]
        if candidates:
            caption=min(candidates,key=lambda c:abs(c['bbox'][1]-u['bbox'][1]))
            paired[caption['id']]=u;consumed.add(u['id'])
    # Figure 1.10 caption and adjacent prose share one PDF text block.
    if 'p0006-b017' in by_id:
        paired['p0006-b005']=by_id['p0006-b017'];consumed.add('p0006-b017')
    # A native block merges the third-column caption with fourth-column code.
    # Keep the caption at its figure, and move the code after its actual prefix.
    if 'p0041-b011' in by_id:
        paired['p0041-b001']=by_id['p0041-b011'];consumed.add('p0041-b011')
    if 'p0042-b004' in by_id:
        consumed.update({'p0042-b002','p0042-b004'})
    if 'p0066-b024' in by_id:
        consumed.update({'p0066-b024','p0066-b030','p0066-b013'})
        for caption in ('p0066-b023','p0066-b025','p0066-b007','p0066-b010'):
            paired.pop(caption,None)
    if 'p0110-b014' in by_id:
        consumed.update({'p0110-b014','p0110-b003'})
        paired.pop('p0110-b000',None)
    if 'p0108-b009' in by_id:consumed.add('p0108-b009')
    skip={v[0] for k,v in CONTINUATIONS.items() if k in by_id and v[0] in by_id}
    if 'p0066-b024' in by_id:skip.update({'p0066-b025','p0066-b010'})
    if 'p0071-b005' in by_id:skip.add('p0071-b005')
    if 'p0072-b013' in by_id:skip.add('p0072-b035')
    skip.update(v for k,(_,ids,_) in FOOT_TABLES.items() if k in by_id for v in ids)
    facs={};facs_anchors=set()
    def fid(page,block):return f'p{page:04d}-b{block:03d}'
    for page,head,others,img,cap,number in FACS_ROWS:
        if page>through:continue
        key=fid(page,head)
        facs[key]=(page,others,img,cap,number)
        skip.update(fid(page,i) for i in others)
        if img is not None:consumed.add(fid(page,img));skip.add(fid(page,cap))
    shapes={}
    for page,head,others,img,cap,number in SHAPE_ROWS:
        if page>through:continue
        key=fid(page,head);shapes[key]=(page,others,img,cap,number)
        skip.update(fid(page,i) for i in others)
        consumed.add(fid(page,img))
        if cap!=head:skip.add(fid(page,cap))
    # PDF text blocks often split every comment, declaration or closing brace.
    # Adjacent code units belong to one readable block, not dozens of boxes.
    code_runs={};run=[]
    for unit in units+[{'kind':'sentinel'}]:
        if unit['kind']=='code':run.append(unit)
        elif run:
            code_runs[run[0]['id']]=run[:]
            skip.update(v['id'] for v in run[1:]);run=[]
    # This body shares a native code run with the opener we moved below.
    # Do not let generic run consumption suppress the manually joined block.
    if 'p0072-b013' in by_id:skip.discard('p0072-b013')
    sections={};toc=[];page_links=[];heading_counts={}
    def emit_heading(parts, uid, title, depth, ch, filename):
        if 1 <= ch <= 6 and depth>1:
            counts=heading_counts.setdefault(ch,[0,0,0])
            index=depth-2
            counts[index]+=1
            for k in range(index+1,len(counts)):counts[k]=0
            if any(v==0 for v in counts[:index+1]):
                raise ValueError('Heading missing parent: '+uid)
            label='.'.join(map(str,[ch]+counts[:index+1]))+' '+title
        else:label=title
        parts.append(f'<h{depth} id="{uid}">'+html.escape(label)+f'</h{depth}>')
        toc.append((epub.Link(filename+'#'+uid,label,uid),depth))
        return label
    def joined(uid):
        text=records[uid]['translation'] if uid in records else by_id[uid]['source']
        anchors=[];seen={uid}
        while uid in CONTINUATIONS and CONTINUATIONS[uid][0] in by_id:
            following,separator=CONTINUATIONS[uid]
            if following in seen:raise ValueError('Continuation cycle: '+following)
            seen.add(following);anchors.append(f'<span id="{following}"/>')
            continuation=records[following]['translation'] if following in records else by_id[following]['source']
            if following=='p0076-b003':continuation=continuation.split('\n',1)[1]
            text+=separator+continuation
            uid=following
        return text,''.join(anchors)
    def figure(image, caption, caption_unit):
        n=image['pages'][0];bbox=pymupdf.Rect(image['bbox'])
        # Keep the complete original gray figure tag, which can overlap the
        # embedded bitmap. Starting at bitmap y0 would slice its text in half.
        bbox.y0=min(bbox.y0,caption_unit['bbox'][1]-4)
        # Render the original region, including vector overlays, not just its JPEG.
        pixels=doc[n-1].get_pixmap(matrix=pymupdf.Matrix(2,2),clip=bbox)
        name=image['id']+'.png';content=pixels.tobytes('png')
        (image_dir/name).write_bytes(content)
        book.add_item(epub.EpubItem(uid=image['id'],file_name='images/'+name,media_type='image/png',content=content))
        images.append(name)
        return '<figure id="'+image['id']+'"><img src="images/'+name+'" alt="'+html.escape(caption,quote=True)+'"/><figcaption>'+html.escape(caption)+'</figcaption></figure>'
    for u in units:
        uid=u['id'];n=u['pages'][0];ch=7 if n==129 else u['chapter'];parts=sections.setdefault(ch,[])
        filename=f'chapter-{ch:02d}.xhtml'
        if not any(p[0]==n for p in page_links):
            parts.append(f'<span class="page-anchor" epub:type="pagebreak" id="pdf-{n}" title="PDF {n}"/>')
            page_links.append((n,filename+f'#pdf-{n}'))
        if uid in consumed or uid in skip:continue
        if u['kind']=='image':
            # Chapter opener is a whole-spread background; do not duplicate text
            # or huge empty gutters. Keep it as evidence until a dedicated crop.
            continue
        text,extra=joined(uid)
        if uid in VIRTUAL_HEADINGS:
            title,depth=VIRTUAL_HEADINGS[uid]
            emit_heading(parts,uid+'-heading',title,depth,ch,filename)
        if uid in ('p0078-b029','p0102-b049'):
            title,text=text.split('\n',1)
            emit_heading(parts,uid,title,HEADING_DEPTH[uid],ch,filename)
        if uid=='p0110-b000':
            large=dict(by_id['p0110-b014']);large['bbox']=[28,0,648,781.36]
            parts.append(f'<span id="{uid}"/>'+figure(large,'图 6.5。',{'bbox':[28,29,648,781]})+figure(by_id['p0110-b003'],'图 6.7。',{'bbox':[691.2,29,885.6,286]}))
            continue
        if uid in FACS_HEADERS or uid in SHAPE_HEADERS:
            parts.append(f'<span id="{uid}"/>')
            continue
        if uid in shapes:
            page,others,img,cap,number=shapes[uid]
            lines=text.splitlines()
            if lines and re.match(r'^图\s*4\.',lines[0]):lines.pop(0)
            title=lines.pop(0)
            for i in others:lines.extend(records[fid(page,i)]['translation'].splitlines())
            parts.append(f'<section class="action-entry" id="{uid}"><p class="action-title">'+html.escape(title)+'</p>'+''.join(f'<span id="{fid(page,i)}"/>' for i in others))
            for line in lines:
                role='review-note' if line.startswith('译校注：') else 'shape-description'
                parts.append(f'<p class="{role}">'+html.escape(line)+'</p>')
            if cap!=int(uid.split('-b')[1]):parts.append(f'<span id="{fid(page,cap)}"/>')
            image=by_id[fid(page,img)]
            # Retain the gray original tag above the bitmap, not the entire
            # mixed text block's extent (it can run through a whole column).
            box=image['bbox'][:];box[1]-=10
            parts.append(figure(image,f'图 4.{number}。',{'bbox':box}))
            parts.append('</section>')
            continue
        if uid=='p0066-b018':
            # One native block merged Perlin prose and the next column's tag.
            # The tag belongs to Zuckafa's rig illustration, not the applet.
            text=text.rsplit('\n图 4.138。',1)[0]
        if uid=='p0066-b036' and 'p0066-b024' in by_id:
            parts.append(figure(by_id['p0066-b024'],'图 4.138。',{'bbox':[330,405,607,584]}))
        if uid in ('p0066-b023','p0066-b007'):
            image_id,other,label=(('p0066-b030','p0066-b025','图 4.140、4.141：看向左侧与右侧。') if uid=='p0066-b023' else ('p0066-b013','p0066-b010','图 4.142、4.143：看向上方与下方。'))
            parts.append(f'<span id="{uid}"/><span id="{other}"/>'+figure(by_id[image_id],label,u))
            continue
        if uid=='p0071-b004':
            tail,prose=records['p0071-b005']['translation'].split('\n',1)
            code=text.removesuffix('-')+tail
            parts.append(f'<pre id="{uid}"><code>'+html.escape(code)+'</code></pre><span id="p0071-b005"/><p>'+html.escape(prose)+'</p>')
            continue
        if uid=='p0072-b013':
            prefix=by_id['p0072-b035']['source']
            code='\n'.join(line for line in (prefix+'\n'+text).splitlines() if line.strip())
            parts.append(f'<span id="p0072-b035"/><pre id="{uid}"><code>'+html.escape(code)+'</code></pre>')
            continue
        if uid in ('p0075-b001','p0075-b010','p0076-b016'):
            # These interface mockups are vector artwork, not embedded images.
            page,box,number={'p0075-b001':(75,[691.2,29,966,472],1),
                             'p0075-b010':(75,[992.7,309,1188,774],2),
                             'p0076-b016':(76,[330.3,29,606,472],3)}[uid]
            vector={'id':f'vector-figure-5-{number}','pages':[page],'bbox':box}
            parts.append(f'<span id="{uid}-figure"/>'+figure(vector,f'图 5.{number}。',{'bbox':box}))
            if uid!='p0076-b016':parts.append(f'<span id="{uid}"/>');continue
        if uid in facs:
            page,others,img,cap,number=facs[uid]
            lines=text.splitlines();title=lines.pop(0)
            for i in others:
                other=fid(page,i);addition=records[other]['translation']
                if page==55 and i in (3,9,27):lines[-1]+=addition
                else:lines.extend(addition.splitlines())
            ordinary=[x for x in lines if not x.startswith(('涉及肌肉：','涉及结构：','译校注：'))]
            muscles=[x for x in lines if x.startswith(('涉及肌肉：','涉及结构：'))]
            notes=[x for x in lines if x.startswith('译校注：')]
            parts.append(f'<section class="action-entry" id="{uid}"><p class="action-title">'+html.escape(title)+'</p>'+''.join(f'<span id="{fid(page,i)}"/>' for i in others)+''.join('<p>'+html.escape(x)+'</p>' for x in ordinary+muscles))
            if img is not None:
                image=by_id[fid(page,img)];caption=fid(page,cap)
                if caption not in facs_anchors:parts.append(f'<span id="{caption}"/>');facs_anchors.add(caption)
                # The vertical gray tag overlaps the bitmap by a few pixels.
                # Include it whole rather than leaving clipped white glyphs.
                box=image['bbox'][:]
                box[0]=min(box[0],by_id[caption]['bbox'][0]-2)
                image={**image,'bbox':box}
                box=box[:];box[1]+=4
                parts.append(figure(image,f'图 4.{number}。',{'bbox':box}))
            parts.extend('<aside class="review-note">'+html.escape(x)+'</aside>' for x in notes)
            parts.append('</section>')
            continue
        if uid=='p0042-b000':
            parts.append(f'<span id="{uid}"/>'+figure(by_id['p0042-b002'],'图 3.53。',u))
            continue
        if uid=='p0042-b006':
            parts.append(figure(by_id['p0042-b004'],'图 3.54。',{'bbox':[330.3,25.83,524.21,210.39]}))
        if uid=='p0044-b040':
            prose,code=text.split('\n//Evaluate',1)
            parts.append(f'<p id="{uid}">'+html.escape(prose)+'</p>'+extra+'<pre><code>'+html.escape('//Evaluate'+code)+'</code></pre>')
            continue
        if uid=='p0049-b025':
            parts.append(f'<aside id="{uid}" epub:type="footnote" class="review-note"><p>'+html.escape(text)+' <a href="#p0049-b014-note">返回正文</a></p></aside>')
            continue
        if uid in FOOT_TABLES:
            label,ids,rows=FOOT_TABLES[uid]
            parts.append(f'<table id="{uid}"><caption>'+html.escape(label)+'</caption><thead><tr><th>驱动值</th><th>被驱动 RotateX</th></tr></thead><tbody>'+''.join(f'<tr><td>{a}</td><td>{b}</td></tr>' for a,b in rows)+'</tbody></table>'+''.join(f'<span id="{i}"/>' for i in ids))
            continue
        if uid in MIXED_CODE:
            # Code prefix is retained, then the Chinese explanation has its own
            # semantic paragraph. Do not render prose inside a code block.
            if uid=='p0022-b032':prefix,body=text.split('\n10. ',1);body='10. '+body
            elif uid=='p0019-b003':
                lines=text.splitlines();prefix='\n'.join(lines[:4]);body='\n'.join(lines[4:])
            elif uid=='p0037-b009':
                lines=text.splitlines();prefix='\n'.join(lines[:5]);body='\n'.join(lines[5:])
            elif uid=='p0041-b043':
                lines=text.splitlines();prefix='\n'.join(lines[:2]);body='\n'.join(lines[2:])
            elif uid=='p0044-b026':
                lines=text.splitlines();prefix='\n'.join(lines[:5]);body='\n'.join(lines[5:])
            elif uid=='p0071-b022':
                lines=text.splitlines();prefix='\n'.join(lines[:4]);body='\n'.join(lines[4:])
            else:prefix,body=text.split('\n',1)
            prefix='\n'.join(line for line in prefix.splitlines() if line.strip())
            parts.append(f'<pre id="{uid}"><code>'+html.escape(prefix)+'</code></pre>')
            text=body
        if uid=='p0040-b006':
            lead,code=text.split('\n',1)
            parts.append(f'<p id="{uid}">'+html.escape(lead)+'</p><pre id="'+uid+'-code"><code>'+html.escape(code)+'</code></pre>')
            continue
        if uid=='p0089-b027':
            prose,code=text.rsplit('\n',1)
            parts.append(f'<div id="{uid}">'+''.join('<p>'+html.escape(line)+'</p>' for line in prose.splitlines())+'</div><pre id="'+uid+'-code"><code>'+html.escape(code)+'</code></pre>'+extra)
            continue
        if uid=='p0116-b010':
            prose,matrix=text.split('\n',1)
            matrix,note=matrix.split('\n译校注：',1)
            parts.append(f'<p id="{uid}">'+html.escape(prose)+'</p><pre class="matrix"><code>'+html.escape(matrix)+'</code></pre><aside class="review-note">译校注：'+html.escape(note)+'</aside>'+extra)
            continue
        if uid in ('p0121-b034','p0121-b000','p0123-b025','p0124-b029'):
            parts.append(f'<pre id="{uid}"><code>'+html.escape(text)+'</code></pre>'+extra)
            continue
        if uid=='p0119-b020':
            lead,*rows=text.splitlines()
            parts.append(f'<p class="step" id="{uid}">'+html.escape(lead)+'</p><table><thead><tr><th>部位 / 关节</th><th>刚度</th></tr></thead><tbody>'+''.join('<tr><td>'+html.escape(row.split(' = ')[0])+'</td><td>'+html.escape(row.split(' = ')[1])+'</td></tr>' for row in rows)+'</tbody></table>'+extra)
            continue
        if uid in ('p0129-b003','p0129-b004','p0129-b002'):
            parts.append(f'<ul class="index-entries" id="{uid}">'+''.join('<li>'+html.escape(row)+'</li>' for row in text.splitlines())+'</ul>'+extra)
            continue
        if uid in paired:
            label=text.split('\n')[0]
            caption_id=uid+'-caption' if uid=='p0006-b005' else uid
            parts.append(f'<span id="{caption_id}"/>'+figure(paired[uid],label,u))
            if uid=='p0006-b005':text='\n'.join(text.split('\n')[1:])
            else:continue
        escaped=html.escape(text)
        if u['kind']=='heading' and uid not in ('p0001-b001','p0001-b002') and uid not in PROSE_HEADINGS:
            if 'chapter_number' in u:
                depth=1
            elif ch==0:
                depth=1 if uid=='p0001-b000' else 2 if uid in ('p0002-b000','p0002-b035') else 4 if uid in ('p0002-b031','p0002-b038','p0002-b004','p0002-b012','p0002-b020','p0002-b030') else 3
            elif ch==7:
                depth=1 if uid=='p0129-b000' else 2
            else:
                depth=HEADING_DEPTH.get(uid,2 if u['font_size']>=12 else 3)
            label,note=(text.split('\n译校注：',1)+[''])[:2] if '\n译校注：' in text else (text,'')
            emit_heading(parts,uid,label,depth,ch,filename)
            if note:parts.append('<aside class="review-note">译校注：'+html.escape(note)+'</aside>')
            if uid=='p0004-b000':
                name='chapter-01-opener.png'
                content=doc[3].get_pixmap(matrix=pymupdf.Matrix(1.5,1.5),clip=pymupdf.Rect(0,0,648,792)).tobytes('png')
                (image_dir/name).write_bytes(content)
                book.add_item(epub.EpubItem(uid='chapter-01-opener',file_name='images/'+name,media_type='image/png',content=content))
                images.append(name)
                parts.append('<figure class="opener" id="p0004-b007"><img src="images/'+name+'" alt="原书第1章Zuckafa角色与控制骨架插画"/></figure>')
            if uid=='p0031-b000':
                name='chapter-03-opener.jpeg'
                content=(work/'assets'/by_id['p0031-b008']['asset']).read_bytes()
                (image_dir/name).write_bytes(content)
                book.add_item(epub.EpubItem(uid='chapter-03-opener',file_name='images/'+name,media_type='image/jpeg',content=content))
                images.append(name)
                parts.append('<figure class="opener" id="p0031-b008"><img src="images/'+name+'" alt="原书第3章生物尾巴与动态关节链插画"/></figure>')
            if uid=='p0021-b000':
                # The source opener uses a full-spread background. Isolate its
                # left-page character illustration without repeating prose.
                name='chapter-02-opener.png'
                pixels=doc[20].get_pixmap(matrix=pymupdf.Matrix(1.5,1.5),clip=pymupdf.Rect(0,0,670,792))
                content=pixels.tobytes('png');(image_dir/name).write_bytes(content)
                book.add_item(epub.EpubItem(uid='chapter-02-opener',file_name='images/'+name,media_type='image/png',content=content))
                images.append(name)
                parts.append('<figure class="opener"><img src="images/'+name+'" alt="原书第2章开篇生物插画"/></figure>')
            if uid=='p0046-b000':
                name='chapter-04-opener.png'
                pixels=doc[45].get_pixmap(matrix=pymupdf.Matrix(1.5,1.5),clip=pymupdf.Rect(0,0,640,792))
                content=pixels.tobytes('png');(image_dir/name).write_bytes(content)
                book.add_item(epub.EpubItem(uid='chapter-04-opener',file_name='images/'+name,media_type='image/png',content=content))
                images.append(name)
                parts.append('<figure class="opener"><img src="images/'+name+'" alt="原书第4章开篇面部角色插画"/></figure>')
            if uid=='p0074-b000':
                name='chapter-05-opener.png'
                pixels=doc[73].get_pixmap(matrix=pymupdf.Matrix(1.5,1.5),clip=pymupdf.Rect(0,180,790,792))
                content=pixels.tobytes('png');(image_dir/name).write_bytes(content)
                book.add_item(epub.EpubItem(uid='chapter-05-opener',file_name='images/'+name,media_type='image/png',content=content))
                images.append(name)
                parts.append('<figure class="opener"><img src="images/'+name+'" alt="原书第5章开篇机械臂插画"/></figure>')
            if uid=='p0108-b000':
                # Native bitmap contains the complete rig illustration without
                # the chapter banner layered over it in the PDF.
                name='chapter-06-opener.jpeg'
                content=(work/'assets'/by_id['p0108-b009']['asset']).read_bytes()
                (image_dir/name).write_bytes(content)
                book.add_item(epub.EpubItem(uid='chapter-06-opener',file_name='images/'+name,media_type='image/jpeg',content=content))
                images.append(name)
                parts.append('<figure class="opener" id="p0108-b009"><img src="images/'+name+'" alt="原书第6章Dassak角色与骨架插画"/></figure>')
        elif u['kind']=='code' or uid=='p0032-b045':
            run=code_runs.get(uid,[u])
            # Remove extraction-only tab/empty lines, retaining every nonblank
            # code/comment line and its indentation in the untouched source.
            code='\n'.join(line for v in run for line in v['source'].splitlines() if line.strip())
            if any(v['id']=='p0041-b049' for v in run):
                code+='\n'+'\n'.join(by_id['p0041-b001']['source'].splitlines()[1:])
            if any(v['id']=='p0042-b034' for v in run):
                code+='\n'+'\n'.join(by_id['p0042-b000']['source'].splitlines()[2:])
            parts.append(f'<pre id="{uid}"><code>'+html.escape(code)+'</code></pre>'+''.join(f'<span id="{v["id"]}"/>' for v in run[1:]))
        elif text.startswith('• ') and all(line.startswith('• ') for line in text.splitlines()):
            parts.append(f'<ul id="{uid}">'+''.join('<li>'+html.escape(line[2:])+'</li>' for line in text.splitlines())+'</ul>'+extra)
        elif uid in ('p0004-b006','p0021-b005','p0031-b007','p0035-b022','p0046-b006','p0108-b008'):parts.append(f'<ul id="{uid}">'+''.join('<li>'+html.escape(x)+'</li>' for x in text.splitlines())+'</ul>')
        elif '\n1. ' in text and '\n2. ' in text:
            lead,items=text.split('\n1. ',1)
            items=re.split(r'\n(?=\d+\. )','1. '+items)
            parts.append(f'<p id="{uid}">'+html.escape(lead)+'</p><ol>'+''.join('<li>'+html.escape(re.sub(r'^\d+\. ','',x))+'</li>' for x in items)+'</ol>'+extra)
        elif re.match(r'^1\. ',text) and '\n2. ' in text:
            items=re.split(r'\n(?=\d+\. )',text)
            parts.append(f'<ol id="{uid}">'+''.join('<li>'+html.escape(re.sub(r'^\d+\. ','',x))+'</li>' for x in items)+'</ol>'+extra)
        else:
            klass='step' if re.match(r'^\d+\. ',text) else 'callout' if uid=='p0005-b005' else 'body'
            paragraph,note=(text.split('\n译校注：',1)+[''])[:2] if '\n译校注：' in text else (text,'')
            paragraph_id=uid+'-explanation' if uid in MIXED_CODE or uid in ('p0078-b029','p0102-b049') else uid
            if uid in PROSE_HEADINGS:klass='parameters'
            # Split combined numbered steps rather than make a wall of text.
            if uid=='p0049-b014':
                paragraph=html.escape(paragraph).replace('mental ray*','mental ray<a id="p0049-b014-note" epub:type="noteref" href="#p0049-b025">*</a>')
                parts.append(f'<p id="{uid}">'+paragraph+'</p>'+extra)
                continue
            if uid=='p0048-b027':
                parts.append(f'<p id="{uid}"><strong>'+html.escape(paragraph)+'</strong></p>')
                continue
            # Direct chapter-5 translations intentionally use paragraph breaks
            # for long explanations; they are not PDF linebreaks to flatten.
            chunks=paragraph.splitlines() if n>=78 or uid in ('p0076-b012','p0076-b016','p0076-b014') else re.split(r'\n(?=\d+\. )',paragraph)
            parts.append(''.join(f'<p class="{klass}"'+(f' id="{paragraph_id}"' if i==0 else '')+'>'+html.escape(chunk).replace(chr(10),'<br/>')+'</p>' for i,chunk in enumerate(chunks))+extra)
            if note:parts.append('<aside class="review-note">译校注：'+html.escape(note)+'</aside>')
    if through>=3:
        sections.setdefault(0,[]).append('<span class="page-anchor" epub:type="pagebreak" id="pdf-3" title="PDF 3"/><p><a href="nav.xhtml">查看本书分层目录</a>（对应原PDF第3页目录，按正文标题定位；原目录印刷页码不作为EPUB页码。）</p>')
        page_links.append((3,'chapter-00.xhtml#pdf-3'))
        page_links.sort(key=lambda pair:pair[0])
    chapters=[]
    for ch,parts in sections.items():
        title='书前部分' if ch==0 else '索引与原书空白笔记页' if ch==7 else f'第{ch}章'
        chapter=epub.EpubHtml(title=title,file_name=f'chapter-{ch:02d}.xhtml',lang='zh-CN')
        if not candidate:parts.insert(0,f'<p class="review-note">未完成排版样章：仅收录PDF第1至{through}页已读译内容，不是全书成品。</p>')
        body=''.join(parts)
        chapter.content='<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><head><title>'+title+'</title></head><body>'+body+'</body></html>'
        chapter.add_link(href='style/book.css',rel='stylesheet',type='text/css')
        book.add_item(chapter);chapters.append(chapter)
        (directory/chapter.file_name).write_text('<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><head><title>'+title+'</title><meta charset="utf-8"/><link rel="stylesheet" href="book.css"/></head><body>'+body+'</body></html>',encoding='utf-8')
        if ch==1:
            start=body.find('<h2 id="p0007-b029"')
            end=body.find('<h2 id="p0008-b022"')
            if start>=0 and end>start:
                # Same actual output/CSS; excerpt makes the selected section
                # observable in the two-column simulator without horizontal scroll.
                excerpt=body[start:end]
                (directory/'controls.xhtml').write_text('<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><head><title>控制器样章</title><link rel="stylesheet" href="book.css"/></head><body>'+excerpt+'</body></html>',encoding='utf-8')
    roots=[];stack=[]
    for link,depth in toc:
        node=[link,[]]
        while stack and stack[-1][0]>=depth:stack.pop()
        (stack[-1][1][1] if stack else roots).append(node)
        stack.append((depth,node))
    def nested(nodes):
        return [(link,nested(children)) if children else link for link,children in nodes]
    if candidate:
        info=epub.EpubHtml(title='本学习稿与来源',file_name='study-edition.xhtml',lang='zh-CN')
        info.content='<html xmlns="http://www.w3.org/1999/xhtml"><head><title>本学习稿与来源</title></head><body><h1>本学习稿与来源</h1><p>本书为个人学习用AI中译校对稿。中文书名是本稿的工作译名，不是正式出版译名。</p><p>原书：'+html.escape(job['original_title'])+'</p><p>作者：Kiaran Ritchie、Jake Callery、Karim Biri。出版社：CG Toolkit。源版本ISBN：9780976800309（0976800306）。此ISBN标识英文源版，不是本中文稿的出版ISBN。</p><p>书目核验（2026-10-02）：Google Books记录2006年、252页，WorldCat记录[2005]。本PDF没有可核对年份的独立版权页，因此不指定确定出版年；PDF生成日期不作为出版年。</p><p><a href="https://books.google.com/books?id=eBZbAAAACAAJ">Google Books来源</a> · <a href="https://search.worldcat.org/title/61729758">WorldCat来源</a></p><p>译写方式：当前Codex完整读取原生英文文本、对照PDF页面直接译写并校订，未调用其他翻译API或本地翻译模型。原图、软件标识与代码保留，译校注与作者正文分开。代码未在Maya运行验证；原书的旧版本、性能及功能判断按当时语境理解。配套DVD文件不包含在本稿中。</p><p>全书连续重排，橙色层级与图文关系保留；PDF展开页通过页面列表定位，不强制每页换屏。索引中的页码沿用原书，不能作为当前阅读器页码。原书末尾Notes为空白笔记页，仅保留其标题。</p><p>原书版权归原权利人。本稿仅用于个人学习，不作公开分发。封面取自本PDF原封面。</p></body></html>'
        info.add_link(href='style/book.css',rel='stylesheet',type='text/css')
        book.add_item(info)
        book.toc=[epub.Link('cover.xhtml','原书封面','original-cover'),epub.Link(info.file_name,'本学习稿与来源','study-edition')]+nested(roots)
        book.spine=['cover',info,'nav']+chapters
    else:
        book.toc=nested(roots);book.spine=['nav']+chapters
    book.pages=[epub.Link(href,f'PDF {n}',f'pdf-{n}') for n,href in page_links]
    book.add_item(epub.EpubNav());book.add_item(epub.EpubNcx())
    output=work/('candidate.epub' if candidate else 'layout-preview.epub');epub.write_epub(str(output),book,{})
    print(json.dumps({'output':str(output),'through_pdf_page':through,'images':len(images),'headings':len(toc),'private_preview_only':True}))


def audit_code_prose(work):
    """Flag native sans-serif prose hidden inside mostly monospaced blocks.

    This is a review queue, never automatic reclassification or translation.
    """
    data=json.loads((work/'structured.json').read_text(encoding='utf-8'))
    raw=json.loads((work/'source.json').read_text(encoding='utf-8'))
    doc=pymupdf.open(raw['source_pdf']);cache={};issues=[]
    for u in data['units']:
        if u['kind']!='code':continue
        n=u['pages'][0]
        if n not in cache:cache[n]=doc[n-1].get_text('dict',sort=True)['blocks']
        block=cache[n][int(u['id'].split('-b')[1])]
        prose=' '.join(s['text'] for line in block.get('lines',[]) for s in line['spans']
                       if not any(v in s['font'].lower() for v in ['courier','mono']))
        if len(re.findall('[A-Za-z]',prose))>=40:
            issues.append({'id':u['id'],'pdf_page':n,'non_monospace_text':prose,'review_status':'pending'})
    report={'source_sha256':data['source_sha256'],'kind':'candidate_only_not_content_review','candidates':issues}
    (work/'code-prose-review-queue.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['extract','preview','candidate','audit-code-prose'])
    parser.add_argument('work', type=Path)
    parser.add_argument('--through',type=int,default=9)
    args = parser.parse_args()
    if args.command=='extract':extract(args.work)
    elif args.command in ('preview','candidate'):build_preview(args.work,args.through,args.command=='candidate')
    else:audit_code_prose(args.work)
