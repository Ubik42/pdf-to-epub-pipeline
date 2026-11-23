"""Export chapters of a finished HTML reading edition as Zhihu draft material.

Run only when the user explicitly names the chapters to send to Zhihu. Output follows the
social-platform-publisher convention: one Markdown file per chapter in D:/Obsidian/Work/分享,
with its images in a same-name folder. Uploading and saving the draft is done afterwards
through the social-platform-publisher skill (draft only unless the user asks to publish).

  python scripts/export_zhihu_draft.py --job jobs/<id>.toml --pages ch6.html [ch7.html ...]
"""
import argparse
import re
import shutil
import tomllib
from pathlib import Path

from lxml import html as LH

ROOT = Path(__file__).resolve().parents[1]
SHARE = Path('D:/Obsidian/Work/分享')


def text(el):
    out = el.text or ''
    for c in el:
        tag = c.tag if isinstance(c.tag, str) else ''
        inner = text(c)
        if tag == 'b' or tag == 'strong':
            inner = f'**{inner.strip()}**' if inner.strip() else inner
        elif tag == 'a' and c.get('href', '').startswith('http'):
            inner = f'[{inner}]({c.get("href")})'
        elif c.get('class') == 'secnum':
            inner = inner.strip() + ' '
        elif tag == 'sup':
            inner = f'^{inner}'
        out += inner + (c.tail or '')
    return re.sub(r'\s+', ' ', out)


def convert(main, img_dir, img_rel, src_dir):
    lines = []

    def walk(el, quote=False):
        for c in el:
            if not isinstance(c.tag, str) or c.get('class') in ('pager',) or c.tag == 'nav':
                continue
            pre = '> ' if quote else ''
            if c.tag == 'header':
                walk(c, quote)
                continue
            if c.tag == 'h1' and c.find('.//span[@class="chtitle"]') is not None:
                lines.append(f'{pre}# {text(c.find(".//span[@class=\'chtitle\']")).strip()}')
            elif c.tag in ('h1', 'h2', 'h3', 'h4'):
                level = {'h1': '#', 'h2': '##', 'h3': '###', 'h4': '####'}[c.tag]
                lines.append(f'{pre}{level} {text(c).strip()}')
            elif c.tag == 'p':
                t = text(c).strip()
                if t:
                    lines.append(pre + t)
            elif c.tag in ('ul', 'ol'):
                for i, li in enumerate(c.findall('li'), 1):
                    mark = f'{i}.' if c.tag == 'ol' else '-'
                    lines.append(f'{pre}{mark} {text(li).strip()}')
                    for sub in li.findall('ul'):
                        for sli in sub.findall('li'):
                            lines.append(f'{pre}    - {text(sli).strip()}')
            elif c.tag == 'dl':
                for d in c:
                    if d.tag == 'dt':
                        lines.append(f'{pre}**{text(d).strip()}**')
                    elif d.tag == 'dd':
                        lines.append(pre + text(d).strip())
            elif c.tag == 'figure':
                img = c.find('.//img')
                cap = c.find('.//figcaption')
                if img is not None:
                    name = Path(img.get('src')).name
                    shutil.copy2(src_dir / img.get('src'), img_dir / name)
                    lines.append(f'{pre}![{text(cap).strip() if cap is not None else ""}]({img_rel}/{name})')
            elif c.tag in ('aside', 'blockquote'):
                walk(c, quote=True)
            else:
                walk(c, quote)
            lines.append('>' if quote else '')

    walk(main)
    md = '\n'.join(lines)
    return re.sub(r'\n{3,}', '\n\n', md).strip() + '\n'


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--job', required=True, type=Path)
    ap.add_argument('--pages', nargs='+', required=True)
    ap.add_argument('--out', type=Path, default=SHARE)
    a = ap.parse_args()
    job = tomllib.loads(a.job.read_text(encoding='utf-8'))
    src_dir = (ROOT / job['paths']['html']).parent
    for page in a.pages:
        root = LH.parse(str(src_dir / page)).getroot()
        title = root.findtext('.//title').split(' · ')[0].strip()
        stem = re.sub(r'[<>:"/\\|?*]', '_', f'{job["title"].split("（")[0]}-{title}')
        img_dir = a.out / stem
        img_dir.mkdir(parents=True, exist_ok=True)
        main_el = root.find('.//main')
        body = convert(main_el, img_dir, stem, src_dir)
        note = (f'> 摘自《{job["title"]}》，原书 {job["original_title"]}（{job["publisher"]}）。'
                '个人学习译稿，版权归原出版社。\n\n')
        (a.out / f'{stem}.md').write_text(note + body, encoding='utf-8')
        print(a.out / f'{stem}.md')


if __name__ == '__main__':
    main()
