"""Review sheets for a score book: original page beside every picture cut from it.

Usage: python scripts/score_review.py --job jobs/<id>.toml [--pages 11-20]

Reads work/<id>/extraction/xhtml/*.xhtml (output of score_book.py) and writes
work/<id>/review/sheets/pNNN.png: left, the deskewed page; right, the crops taken from that page in reading
order, each with its exercise number (or "示例") and the caption text. The reviewer compares the two halves:
every staff and label on the page must appear on the right exactly once, with the right number.
"""
import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import score_pages as P  # noqa: E402


def font(size):
    for f in ('C:/Windows/Fonts/msyh.ttc', 'C:/Windows/Fonts/simhei.ttf'):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--job', required=True)
    ap.add_argument('--pages')
    a = ap.parse_args()
    job, work, _ = P.job_paths(a.job)
    xdir = work / 'extraction' / 'xhtml'
    crops = defaultdict(list)  # page -> [(label, caption, image name)]
    for f in sorted(xdir.glob('*.xhtml')):
        s = f.read_text(encoding='utf-8')
        for m in re.finditer(r'<figure class="(x-solf-\w+)"[^>]*>(.*?)</figure>', s, re.S):
            num = re.search(r'<span class="sbp-label">(\d+)</span>([^<]*)', m.group(2))
            label = num.group(1) if num else '示例'
            cap = num.group(2) if num else ''
            for k, src in enumerate(re.findall(r'src="images/(p(\d+)-[^"]+)"', m.group(2))):
                crops[int(src[1])].append((label + ('' if k == 0 else ' 续'), cap, src[0]))
        for src in re.findall(r'<img src="images/(p(\d+)-[^"]+)"[^>]*class="x-solf-inline"', s):
            crops[int(src[1])].append(('行内', '', src[0]))
    n_pages = len(list((work / 'extraction' / 'pages').glob('p*.*')))
    pages = P.page_range(a.pages, n_pages)
    out = work / 'review' / 'sheets'
    out.mkdir(parents=True, exist_ok=True)
    f_lab = font(26)
    for n in pages:
        im, _ = P.load_page(work, n)
        page = im.convert('RGB')
        page.thumbnail((900, 1300))
        right_w = 900
        tiles = []
        for label, cap, name in crops.get(n, []):
            c = Image.open(xdir / 'images' / name).convert('RGB')
            scale = min(1.0, (right_w - 20) / c.width)
            c = c.resize((max(1, int(c.width * scale)), max(1, int(c.height * scale))))
            tiles.append((label, cap, c))
        h_right = sum(t[2].height + 44 for t in tiles) + 10
        sheet = Image.new('RGB', (900 + right_w + 20, max(page.height, h_right)), 'white')
        sheet.paste(page, (0, 0))
        d = ImageDraw.Draw(sheet)
        d.line([(905, 0), (905, sheet.height)], fill=(180, 180, 180), width=3)
        y = 6
        for label, cap, c in tiles:
            d.text((920, y), f'{label}  {cap}', fill=(200, 0, 0) if label[0].isdigit() else (0, 90, 200), font=f_lab)
            y += 36
            sheet.paste(c, (920, y))
            d.rectangle([919, y - 1, 920 + c.width, y + c.height], outline=(150, 150, 150))
            y += c.height + 8
        d.text((10, 6), f'PDF p{n}', fill=(0, 140, 0), font=f_lab)
        sheet.save(out / f'p{n:03d}.png')
    print(len(pages), 'sheets ->', out)


if __name__ == '__main__':
    sys.exit(main())
