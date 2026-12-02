import importlib.util
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'/'legacy'))
from refine_native import CSS, styled, heading_presentation, omit_reading_metadata, semantic_multiline, continuation_markup

class RefinedLayoutTests(unittest.TestCase):
    def test_parameter_label_emphasis_is_scoped(self):
        u={'id':'p0199-b002-s00','kind':'text','pages':[199]}
        self.assertEqual(styled(u,'Dual Quaternion：保持体积。'),'<strong>Dual Quaternion：</strong>保持体积。')
        u['id']='ordinary'
        self.assertEqual(styled(u,'说明：普通正文。'),'说明：普通正文。')

    def test_split_sentence_keeps_both_anchors_and_paragraphs(self):
        u={'id':'a','kind':'text','source':'Note','pages':[145]}
        v={'id':'b','kind':'text','source':'OFF','pages':[145]}
        markup=continuation_markup(u,'第一条。\n\n将 Sticky',v,'设为 OFF。\n\n下一条。',' ')
        self.assertIn('id="a"',markup)
        self.assertIn('id="b"',markup)
        self.assertEqual(markup.count('<p '),3)
        self.assertIn('将 Sticky <span',markup)
        self.assertNotIn('</p><p class="text">设为 OFF',markup)

    def test_explicit_multiline_lists_keep_semantics_and_anchor(self):
        u={'id':'p0103-b000-s00','kind':'text','pages':[103]}
        markup=semantic_multiline(u,'Point = 平移\nOrient = 旋转')
        self.assertIn('<dl',markup)
        self.assertIn('id="p0103-b000-s00"',markup)
        self.assertIn('<dt>Point</dt><dd>平移</dd>',markup)
        u['id']='p0114-b003-s00'
        self.assertIn('<ol type="a"',semantic_multiline(u,'a. 0 = 低精度\nb. 1 = 中等精度'))
        u['id']='ordinary'
        self.assertIsNone(semantic_multiline(u,'普通段落\n不能自动变成列表'))

    def test_only_standalone_chapter_doi_is_hidden(self):
        self.assertTrue(omit_reading_metadata({'pages':[32],'source':'DOI: 10.1201/9781003431121-3'}))
        self.assertFalse(omit_reading_metadata({'pages':[7],'source':'DOI: 10.1201/9781003431121'}))
        self.assertFalse(omit_reading_metadata({'pages':[32],'source':'参考 DOI: 10.1201/9781003431121-3'}))
        self.assertFalse(omit_reading_metadata({'pages':[32],'source':'https://example.com/companion-data'}))

    def test_numbered_heading_hierarchy(self):
        units=[{'id':'c','kind':'heading','source':'CHAPTER','chapter_number':6,'font_size':30,'pages':[145]},
               {'id':'s','kind':'heading','source':'Section','font_size':25,'pages':[149]},
               {'id':'ss','kind':'heading','source':'Subsection','font_size':21.25,'pages':[150]},
               {'id':'ss2','kind':'heading','source':'Second','font_size':21.25,'pages':[151]},
               {'id':'next','kind':'heading','source':'Next','font_size':25,'pages':[152]},
               {'id':'rule','kind':'heading','source':'RULES COVERED','font_size':17,'pages':[152]}]
        labels,tags=heading_presentation(units,{u['id']:u['source'] for u in units})
        self.assertEqual(labels['ss'],'6.1.1 Subsection')
        self.assertEqual(labels['ss2'],'6.1.2 Second')
        self.assertEqual(labels['next'],'6.2 Next')
        self.assertEqual(labels['rule'],'RULES COVERED')
        self.assertEqual(tags['ss'],'h3')
        self.assertIn('#af1e23',CSS)

    def test_no_pdf_page_forced_breaks(self):
        self.assertNotIn('break-before:page',CSS)
        self.assertNotIn('break-inside:avoid',CSS)
        self.assertIn('white-space:pre-wrap',CSS)
        self.assertIn('figcaption',CSS)

    def test_inline_filename_not_heading(self):
        u={'id':'p0036-b004-s00','kind':'step','bold_terms':['Trophy_GEO'],'pages':[36]}
        markup=styled(u,'选择 Trophy_GEO。')
        self.assertEqual(markup,'选择 <strong>Trophy_GEO</strong>。')

    def test_footnote_link_is_semantic(self):
        u={'id':'p0070-b000-s00','kind':'text','pages':[70],'footnote_refs':['1']}
        markup=styled(u,'一排相连的边。〔注1〕')
        self.assertIn('epub:type="noteref"',markup)
        self.assertIn('href="#p0077-b004-s00"',markup)
        self.assertNotIn('〔注1〕',markup)

    def test_short_emphasis_does_not_corrupt_markup(self):
        u={'id':'test','kind':'text','pages':[32],'bold_terms':['on','Translate']}
        markup=styled(u,'将 Translate 设为 on。')
        self.assertEqual(markup,'将 <strong>Translate</strong> 设为 <strong>on</strong>。')

if __name__=='__main__':unittest.main()
