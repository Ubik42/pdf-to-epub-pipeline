# EPUB 输出标准

> EPUB 与 HTML 阅读版（[HTML_READING](HTML_READING.md)）是两种默认成品，从同一份 SBP 源构建，由 `sbp_deliver.py` 一起交付。

EPUB 从 SBP 源构建，内容结构只在 SBP 源中修改：

- 内容层（标题层级、图表、注释、禁止的制作控件、中文排版）：[SBP_SPEC](SBP_SPEC.md)
- 展示层（视觉方案、编辑约定、阅读器覆盖）：[PRESENTATION](PRESENTATION.md)
- 工具：[SBP_PIPELINE](SBP_PIPELINE.md)

本文件只规定 EPUB 打包、导航与验收。

## 构建

`python scripts/sbp_build.py work/<id>/source --format epub --check`。构建器生成：

- EPUB 3.3 包：`mimetype`（不压缩，第一个条目）、`META-INF/container.xml`、`OEBPS/content.opf`、`OEBPS/nav.xhtml`、`OEBPS/css/book.css`、内容文档和 `OEBPS/images/`。
- OPF：书名、语言、作者及 MARC 角色、出版者、出版时间、ISBN、来源、分类与主题、简介、丛书、版次、封面（字段见 SBP_SPEC 第 2 节）、`dcterms:modified`、无障碍元数据；含 MathML 的文档声明 `mathml` 属性。
- 导航：每个文档一级、`h2` 二级，章号显示在标题前；有页码锚点时生成 page-list；landmarks 指向第一个正文文档。导航中的每个链接都指向存在的文档或锚点。
- 样式：`epub-base.css` + `sbp.css`（`epub|type` 命名空间选择器）+ 本书补充样式。

不在 EPUB 中直接修书。发现内容问题时，修改映射表或 SBP 源，重新构建。

## 原页对照

原页对照默认保存在工程目录，不进入 EPUB。用户明确要求内置时，集中放在全书末尾，设为非连续阅读内容（`linear="no"`），正文中不放跳转入口。

## 验收

1. `sbp_lint.py`：error 为 0。
2. epubcheck 5.4（`--check`）：0 fatal、0 error、0 warning。
3. 按 [CONTENT_READING](CONTENT_READING.md) 完成全文阅读和原页检查；按 [VISUAL_QA](VISUAL_QA.md) 完成全书检查，并在真实阅读器中检查桌面宽屏和双页（手机端窄屏不在标准范围内）。
4. 记录出版方样式和阅读器用户样式的实际设置。各项结果分别记录。

规范依据：[EPUB 3.3](https://www.w3.org/TR/epub-33/)；EPUB 3.4 候选推荐（2026）的变更在发布正式版后同步。
