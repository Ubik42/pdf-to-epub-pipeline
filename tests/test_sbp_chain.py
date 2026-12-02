"""Small sample tests for the current chain: job config, book metadata, page assembly, conversion, lint.

    python -m unittest discover -s tests            # current chain
    python -m unittest discover -s tests/legacy     # old chain (scripts/legacy)
"""
import sys
import tempfile
import unittest
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import book_job  # noqa: E402
import sbp_convert as C  # noqa: E402
import sbp_lint  # noqa: E402

XH = 'http://www.w3.org/1999/xhtml'


class BookJobTests(unittest.TestCase):
    def test_old_keys_are_aliased(self):
        job = book_job.normalize({'id': 'x', 'title': 'X', 'original_isbn': '978', 'privacy': 'personal_study_only',
                                  'source': {'original_pdf': 'D:/in/x.pdf'}, 'paths': {'work_dir': 'work/x'}})
        self.assertEqual(job['isbn'], '978')
        self.assertEqual(job['privacy'], 'personal')
        self.assertEqual(job['source']['received_from'], 'D:/in/x.pdf')
        self.assertEqual(job['paths']['work'], 'work/x')

    def test_all_jobs_valid(self):
        for f in sorted(book_job.JOBS.glob('*.toml')):
            if f.name.endswith('.sbp-map.toml'):
                continue
            errors, _ = book_job.validate(f)
            self.assertEqual(errors, [], f.name)


class BookFromJobTests(unittest.TestCase):
    JOB = {'id': 'demo-zh', 'title': '示例', 'original_title': 'Demo', 'language': 'zh-CN', 'privacy': 'personal',
           'author': 'A. Writer, B. Writer', 'publisher': 'P', 'isbn': '9780000000000', 'published': '2016',
           'translated': '2026'}

    def test_translation_identity(self):
        b = C.book_from_job(self.JOB, {'book': {'identifier': 'urn:isbn:1', 'category': '音乐'}})
        self.assertTrue(b['identifier'].startswith('urn:uuid:'))
        self.assertEqual(b['date'], '2026')
        self.assertIn('ISBN 9780000000000', b['source'])
        self.assertEqual([c['role'] for c in b['creators']], ['aut', 'aut', 'trl'])
        self.assertEqual(b['category'], '音乐')       # display key from the map
        self.assertNotEqual(b['identifier'], 'urn:isbn:1')  # identity keys come from the job only

    def test_original_keeps_isbn(self):
        job = {k: v for k, v in self.JOB.items() if k != 'translated'}
        b = C.book_from_job(job)
        self.assertEqual(b['identifier'], 'urn:isbn:9780000000000')
        self.assertEqual(b['date'], '2016')


class LayoutAssembleTests(unittest.TestCase):
    def test_continued_paragraph_and_list(self):
        sys.path.insert(0, str(ROOT / 'scripts'))
        import layout_assemble as A
        prev = etree.fromstring('<p>开头<b>粗</b>尾</p>')
        A.join_continuation(prev, etree.fromstring('<p>接着<i>斜</i></p>'))
        self.assertEqual(etree.tostring(prev, encoding='unicode'), '<p>开头<b>粗</b>尾接着<i>斜</i></p>')
        ul = etree.fromstring('<ul><li>1</li></ul>')
        A.join_continuation(ul, etree.fromstring('<ul><li>2</li></ul>'))
        self.assertEqual(len(ul), 2)


def xhtml(body):
    return (f'<html xmlns="{XH}" xmlns:epub="http://www.idpf.org/2007/ops" lang="zh-CN"><head><title>t</title></head>'
            f'<body>{body}</body></html>')


class ConvertAndLintTests(unittest.TestCase):
    """The sbp_from_xhtml steps on two tiny pages, then lint the result."""

    def build(self, pages, conf=None):
        conf = conf or {}
        C.STATS.clear()
        C.STATS.update(C.new_stats())
        units = []
        for name, body in pages:
            units.extend(C.prepare(name, etree.fromstring(xhtml(body)).getroottree(), [], 'zh-CN', conf=conf))
        units = C.assemble(units, [], default_type='chapter')
        out = Path(self.tmp.name) / 'source'
        out.mkdir()
        C.rewrite_links_and_images(units, out, lambda p: None)
        book = C.book_from_job({'id': 'demo', 'title': '示例', 'language': 'zh-CN', 'privacy': 'personal',
                                'author': '作者', 'published': '2026'})
        C.write_source(units, out, book, level=2, conf=conf)
        return out

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_page_refs_and_lint(self):
        out = self.build([
            ('001.xhtml', '<h1>第一章</h1><p><span id="page-5" epub:type="pagebreak" title="5"/>正文。</p>'
                          '<p>参看第 9 页；另见第5、9页和第8–9页；第1册第5页不链接。</p>'),
            ('002.xhtml', '<h1>第二章</h1><p><span id="page-9" epub:type="pagebreak" title="9"/>回看第5页。</p>'),
        ])
        docs = sorted(out.glob('*.xhtml'))
        one, two = (d.read_text(encoding='utf-8') for d in docs)
        self.assertIn(f'参看第<a href="{docs[1].name}#page-9">9</a>页', one)  # spaces removed by the converter
        self.assertIn(f'第<a href="#page-5">5</a>、<a href="{docs[1].name}#page-9">9</a>页', one)
        self.assertIn('第8–9页', one)                     # no anchor for page 8: stays text
        self.assertIn('第1册第5页不链接', one)
        self.assertIn(f'<a href="{docs[0].name}#page-5">5</a>', two)
        errors = [f for f in sbp_lint.Linter(out, None).run() if f['severity'] == 'error']
        self.assertEqual(errors, [])

    def test_numbered_paragraphs_to_list(self):
        out = self.build([('001.xhtml', '<h1>练习</h1><p>1.什么是曲式？</p>'
                                        '<p>2.什么是乐段？<span id="page-7" epub:type="pagebreak" title="7"/></p>'
                                        '<span id="page-8" epub:type="pagebreak" title="8"/><p>3.什么是乐句？</p>'
                                        '<p>（1）甲</p><p>（2）乙</p><p>5.不连续的编号不并入</p>')],
                         conf={'options': {'numbered_to_list': True}})
        tree = etree.parse(str(next(out.glob('*.xhtml'))))
        ns = {'x': XH}
        ols = tree.findall('.//x:ol', ns)
        self.assertEqual([len(o.findall('x:li', ns)) for o in ols], [3, 2])
        self.assertEqual(ols[0].find('x:li', ns).text, '什么是曲式？')          # marker became list numbering
        self.assertTrue(all(etree.QName(c).localname == 'li' for o in ols for c in o))   # page marker inside an item
        self.assertEqual([f for f in sbp_lint.Linter(out, None).run() if f['severity'] == 'error'], [])

    def test_lint_rejects_non_li_in_list(self):
        out = self.build([('001.xhtml', '<h1>章</h1><p>正文。</p>')])
        doc = next(out.glob('*.xhtml'))
        doc.write_text(doc.read_text(encoding='utf-8').replace('<p>正文。</p>', '<ol><li>甲</li><p>乙</p></ol>'),
                       encoding='utf-8')
        self.assertIn('SBP-LIST-003', [f['rule'] for f in sbp_lint.Linter(out, None).run()])

    def test_page_refs_off(self):
        out = self.build([('001.xhtml', '<h1>章</h1><p><span id="page-5" epub:type="pagebreak" title="5"/>见第5页。</p>')],
                         conf={'options': {'page_refs': False}})
        self.assertNotIn('#page-5"', next(out.glob('*.xhtml')).read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
