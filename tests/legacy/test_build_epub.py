import unittest

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts' / 'legacy'))
from build_epub import (
    Section,
    add_navigation_targets,
    add_numbered_navigation_targets,
    normalize_chapter_headings,
    printed_toc,
    split_sections,
    style_semantic_blocks,
)


class EpubStructureTests(unittest.TestCase):
    def test_numbered_chapters_and_subchapter_bookmarks(self):
        source = "## 目录\n- 1 音乐与混音 2\n# 1 音乐与混音\n## 1.1 导言\n## 1.1.1 概念\n# 2 混音流程\n"
        normalized = normalize_chapter_headings(source)
        self.assertEqual([section.title for section in split_sections(normalized)], ["书前", "第1章 音乐与混音", "第2章 混音流程"])
        content, targets = add_numbered_navigation_targets("<h2>1.1 导言</h2><h2>1.1.1 概念</h2>", 1)
        self.assertEqual([anchor for anchor, _ in targets], ["sec-1-1", "sec-1-1-1"])
        self.assertIn('<h2 id="sec-1-1">', content)

    def test_appendices_are_separate_spine_sections(self):
        source = "# 第33章 实例\n内容\n# 附录 A 并轨\n附录文字\n# 附录 B 频率表\n表格"
        self.assertEqual([section.title for section in split_sections(source)], ["第33章 实例", "附录 A 并轨", "附录 B 频率表"])

    def test_printed_contents_define_navigation(self):
        source = (
            "- 第2章 线性规划 …… 17\n"
            "- 2.1 数学模型 …… 17\n"
            "- 2.2 标准型 …… 23\n"
            "- 习题 …… 68\n"
            "# 第1章 绪论\n"
        )
        self.assertEqual(printed_toc(source), {2: ["2.1", "2.2"]})

    def test_only_printed_sections_get_bookmarks(self):
        section = Section(
            "第2章 线性规划",
            "## 2.1 数学模型\n## 2.2 标准型\n## 2.13 习题题号\n## 习题",
        )
        content = "<h2>2.1 数学模型</h2><h2>2.2 标准型</h2><h2>2.13 习题题号</h2><h2>习题</h2>"
        result, targets = add_navigation_targets(content, section, ["2.1", "2.2"])
        self.assertEqual([anchor for anchor, _ in targets], ["sec-2-1", "sec-2-2", "exercises"])
        self.assertNotIn('id="sec-2-13"', result)

    def test_captions_and_example_labels(self):
        content = (
            '<p><img src="../images/a.jpg" alt=""/></p>\n<p>图2-6 计算步骤</p>\n'
            '<p>表2-1 资源消耗</p>\n<table><tr><td>值</td></tr></table>\n'
            '<p>例 2-1（生产安排） 设有两种产品。</p>\n'
            '<p>例2-1 和例2-2均为线性规划。</p>\n'
            '<p>(d)</p><p>图2-8</p><p>图9-7是一个无向图。</p>'
        )
        result = style_semantic_blocks(content)
        self.assertIn('<figcaption>图2-6 计算步骤</figcaption>', result)
        self.assertIn('alt="图2-6 计算步骤"', result)
        self.assertIn('<caption>表2-1 资源消耗</caption>', result)
        self.assertIn('<strong class="example-label">例 2-1</strong>', result)
        self.assertEqual(result.count('class="example-label"'), 1)
        self.assertIn('<p class="figure-caption">图2-8</p>', result)
        self.assertIn('<p>图9-7是一个无向图。</p>', result)

    def test_dotted_figure_number_and_inline_formula_caption(self):
        content = (
            '<p><img src="../images/a.jpg" alt=""/></p>\n'
            '<p>图17.34 输入信号 <span class="math-inline"><math><mi>x</mi></math></span> 的变化</p>\n'
            '<p>例17.2（压缩）说明如下。</p>'
        )
        result = style_semantic_blocks(content)
        self.assertIn('<figcaption>图17.34 输入信号', result)
        self.assertIn('class="example-label">例17.2</strong>', result)


if __name__ == "__main__":
    unittest.main()
