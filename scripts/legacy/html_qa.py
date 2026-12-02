"""Static QA for the PPF Chinese HTML edition: links, leftover English, captions, headings."""
import json, re, sys
from pathlib import Path
from lxml import html as LH
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # current shared modules (book_job, epub_translation, html_shell)
ROOT = Path(__file__).resolve().parents[2]
from book_job import load_job
JOB, WORK = load_job()
OUT = WORK / 'exports' / 'html-front'
pages = {p.name: LH.parse(str(p)).getroot() for p in OUT.glob('*.html')}
ids = {n: set(r.xpath('//@id')) for n, r in pages.items()}
bad_links, english, captions, heads = [], [], [], {}
for n, r in pages.items():
    for a in r.xpath('//a[@href]'):
        h = a.get('href')
        if h.startswith(('http', 'mailto')): continue
        f, _, frag = h.partition('#'); f = f or n
        if f not in pages or (frag and frag not in ids[f]): bad_links.append((n, h))
    for el in r.xpath('//main//p|//main//li[not(.//p)]|//main//dd|//main//h2|//main//h3|//main//figcaption'):
        t = el.text_content().strip()
        if n in ('copyright.html', 'book-index.html'): continue
        if len(re.findall(r'[A-Za-z]{3,}', t)) > 6 and not re.search(r'[一-鿿]', t):
            english.append((n, t[:100]))
    for fc in r.xpath('//figcaption'):
        t = fc.text_content()
        if 'Figure' in t or 'Interlude' in t: captions.append((n, t[:60]))
    heads[n] = [h.text_content().strip()[:30] for h in r.xpath('//main//h2')][:3]
for n in ('index.html',): pass
print(json.dumps({'pages': len(pages), 'bad_links': bad_links[:30], 'n_bad_links': len(bad_links),
  'english_blocks': english[:40], 'n_english': len(english), 'caption_leftovers': captions,
  'h2_samples': heads}, ensure_ascii=False, indent=1))
