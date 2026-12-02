# HTML 阅读版

HTML 阅读版是本工程的两种默认成品之一（另一种是 EPUB，见 EPUB_STYLE_STANDARD）：静态网页，双击 `index.html` 即可阅读，无服务器、无框架、无联网依赖。

HTML 使用已核对的内容，不重新推断原文。新书的内容先整理为 SBP 源（[SBP_SPEC](SBP_SPEC.md)、[SBP_PIPELINE](SBP_PIPELINE.md)），再用 `scripts/sbp_build.py work/<id>/source --format html` 构建；内容样式来自 `templates/sbp-theme/sbp.css`，视觉方案见 [PRESENTATION](PRESENTATION.md)。助手在输出记录中注明来源指纹、实际章节、资源数量和已检查范围。前部样章不标成整书完成。

## 格式选择

| 内容特征 | 做法 |
| --- | --- |
| 正文为主的书（技术书、教材、小说、译稿） | HTML 多页版：`templates/html-book/`，每章一页 |
| 谱例、宽表、密集图解为主 | 先做样章比较：多页版，或单页切章版 `templates/html-reader/`（Adler 案例）；必要时附原页图 |
| 版面即内容（乐谱、图解手册） | HTML 中嵌原页图并配可检索文字，或保留原始 PDF 对照 |
| EPUB | 默认同时构建，与 HTML 用同一份 SBP 源（EPUB_STYLE_STANDARD） |

## 默认模板 html-book

模板文件：`templates/html-book/reader.css`、`reader.js`（外壳由 `scripts/html_shell.py` 生成）。构建入口：`scripts/sbp_build.py work/<id>/source --format html [--front work/<id>/editing/front.html]`；不给 `--front` 时，首页由 book.toml 和书名页生成。2026-11-28 以前的书由 `scripts/legacy/build_html.py --job jobs/<id>.toml` 构建，修订这些书时先用 `sbp_from_job.py` 转成 SBP 源。

输出结构：

```
exports/html-front/
  index.html          首页：封面、书名、原书信息、译本说明、完整目录
  <章>.html           每章一页；书末索引用 book-index.html（避免与 index.html 在 Windows 上重名）
  assets/reader.css, reader.js
  images/             原书插图，保持原文件
```

界面要求：

- 顶栏：目录按钮、书名（回首页）、字号 A−/A+、主题（浅色/护眼/深色，默认跟随系统）。设置存 localStorage，读写都包 try/catch。
- 目录：宽度 ≥1200px 时为左侧栏（不超过约四分之一宽度，可收起），窄屏为覆盖式抽屉，点条目后收起，Esc 关闭，焦点回到按钮。当前章展开其 h2 小节。
- 正文：中文行长约 40 字（`max-width: 42em`），正文衬线字体 Noto Serif SC 优先；标题、图注、侧栏框用无衬线。字体栈不要把只有 Heavy 字重的本机字体放在前面。
- 章首：章号（“第 5 章”/“插章 2A”）、章名、作者与单位，下方分隔线。小节号用 `<span class="secnum">`，目录中号与题之间留空格。
- 图：保持原比例，点击或回车打开全屏查看，可切换“适合窗口/原始尺寸”，关闭后焦点回到图片。图注在图下，“图 X.Y”加粗着色。
- 专栏、引文、对话、脚注、术语表、索引各有可见样式；索引双栏，子条目缩进，“见/另见”中文化，页码链接保留。
- 正文禁止制作页号、注释返回按钮与源页跳转包装（SBP-CTL）；分页锚点保留为不可见 `span`，供索引跳转。
- 每页底部“上一篇/下一篇”。所有按钮、提示用简体中文，支持键盘与清晰焦点。

## 旧链：已有 EPUB 的快速转换（2026-11-22，已停用）

现行做法：这些书已用 `sbp_from_job.py` 或 `sbp_from_epub.py` 转成 SBP 源（路线 `sbp-reconvert`），HTML 由 `sbp_deliver.py` 构建。下文只说明旧成品的来历。

当时已经交付过 EPUB 的书，用 `scripts/legacy/epub_to_html.py --epub <BookInbox 成品> --out work/<id>/exports/html-front --title <书名>` 生成 HTML，不重新阅读或译写：

- EPUB 原样解包到输出目录，每个 spine 文档旁生成同名 `.html`，图片、样式和书内链接的相对路径不变；封面页和 EPUB 目录页并入首页。
- 书内 CSS 改写为 `.book` 作用域，保留原书的标题、专栏、公式（MathML）和表格样式；阅读器外壳、目录、字号、主题和图片放大来自 `templates/html-book/`。
- 自动去掉旧 EPUB 的制作控件：脚注返回链接、“本页注”跳转段、“原页对照”页面。
- 深色主题下书内 CSS 写死的颜色可能对比不足；需要时在本书 CSS 中补充深色规则。
- 转换后运行链接与图片检查，并在宽屏（约 1400px）和较窄的桌面窗口（约 1000px）各抽查有特殊版式的章节。手机端窄屏不在本工程标准范围内。

2026-11-22 已把 11 本自制 EPUB 全部转换为 HTML，并在 Selfmade 建立 `<书名>（HTML）.lnk` 快捷方式。

## 样章与验收

助手先选真实复杂样章（含图、专栏、列表、脚注），检查 1400px 宽屏和约 1000px 桌面窗口、目录展开与收起、图片放大、主题和字号，实际查看截图并测量正文宽度。用户已授权整书时，样章通过后直接扩展全书。

整书完成后，`sbp_lint.py` 检查内容结构，`sbp_deliver.py` 构建并检查 EPUB，`node scripts/sbp_render_review.mjs work/<id>` 渲染 HTML 阅读版的全部文档并报告断图与溢出（结果在 `review/render/manifest.json`）。旧链的 `scripts/legacy/html_qa.py` 只用于 2026-11-28 以前的 HTML 成品。视觉检查按 VISUAL_QA。目录能跳转和图片能加载只证明功能；助手另外判断行长、图片清晰度、留白与图文关系。

本地预览可直接打开文件；需要浏览器工具检查时，用 `python -m http.server` 在 `exports/html-front` 起本地服务。
