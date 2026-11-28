# 严格语义书籍规范（暂定名 SBP）草案大纲

> 状态：大纲 v0.1（2026-11-28）。本文件是提案，不是本工程现行规则；现行规则仍以 `EPUB_STYLE_STANDARD.md` 和 `HTML_READING.md` 为准。
>
> 定位：EPUB 3.4 的一个严格子集（profile），加一套可机器检查的规则，加一条 AI 规范化流水线。规范只约束内容的语义结构；视觉表现由可替换的主题负责。

---

## 0. 元信息

- 名称：暂定 Semantic Book Profile（SBP）。中文名待定。
- 版本规则：语义化版本。规则 ID 一经发布不复用。
- 基础标准：EPUB 3.4（W3C CR，2026）、EPUB Accessibility 1.2、DPUB-ARIA 1.1、W3C clreq（中文排版需求）。
- 许可：规范文本 CC BY 4.0；工具代码 MIT。
- 用词：MUST / SHOULD / MAY 按 RFC 2119 解释。每条规则带 ID，例如 `SBP-NOTE-003`。

## 1. 动机与范围

1.1 问题陈述
- 出版社导出链路产生无语义的 class 和 span（例：本工程 `production-pipeline-fundamentals-zh` 导出中仍保留出版社的 `class="red bot3"`、`float-right`）。
- 阅读器 CSS 支持碎片化，制作方只写最保守的样式。
- epubcheck 只证明文件合法，不证明语义正确或排版可读。
- AI 能识别结构，但输出不稳定；没有目标规范，就无法验证 AI 的清洗结果。

1.2 目标
- 一本书的语义可以被程序完整读出：每段文字都有明确的内容角色。
- 同一源文件输出 EPUB 和 HTML 阅读版，两者语义一致。
- 中文排版规则可检查。

1.3 非目标
- 固定版式（画册、乐谱、漫画）。这类书在附录中只给降级建议。
- DRM、商店分发、元数据交换（ONIX）。
- 规定唯一的视觉风格。

## 2. 设计原则

1. **语义与表现分离**：内容文档只写语义；所有视觉决定在主题 CSS 中。
2. **单一源**：规范 HTML 是源格式；EPUB 和 HTML 阅读版都是构建产物。
3. **可机器检查**：每条 MUST 规则都有对应的 lint 检查；无法自动检查的规则标为“人工/视觉复核”。
4. **AI 生成、程序验证**：AI 负责结构识别和角色分类，确定性程序负责序列化和检查。
5. **优雅降级**：阅读器不支持某项特性时，内容仍可正常阅读（例：弹出注释退化为尾注）。
6. **可追溯**：每个内容单元可以回溯到原件位置（页码或原 XHTML 节点）。
7. **中文优先，多语言可扩展**：中文规则单独成层，其他语言可以加自己的排版层。

## 3. 一致性等级

| 等级 | 名称 | 要求 | 检查方式 |
| --- | --- | --- | --- |
| L0 | 合法 | epubcheck 零 fatal/error/warning | epubcheck |
| L1 | 结构 | 元素白名单、语义词表、导航、注释模型 | SBP lint |
| L2 | 排版 | 中文排版层规则 | SBP lint + 视觉复核 |
| L3 | 无障碍 | EPUB Accessibility 1.2 + WCAG 2.2 AA | DAISY Ace + 人工 |

一本书声明自己达到的最高等级，写入 OPF 元数据。

## 4. 包结构

- 目录布局：`OEBPS/text/`、`styles/`、`images/`、`fonts/` 的固定位置。
- 文件命名：小写 ASCII、连字符；禁止只靠大小写区分的文件名（来源：Windows 上 `Index.html` 与 `index.html` 冲突的实际案例）。
- 一章一个内容文档；超长章节的拆分规则。
- OPF 必填元数据：书名、作者、语言、出版信息、来源说明、SBP 版本与等级、无障碍元数据。
- 导航文档：层级来源（印刷目录优先，原生书签核对）、每个链接必须指向存在的锚点。
- `page-list`：保留原书页码锚点，正文不可见。

## 5. 内容文档：语义词表

5.1 元素白名单
- 列出允许的 HTML 元素；`div` 和 `span` 只在有语义属性时允许。
- 禁止内联 `style`；禁止出版社遗留的表现型 class。
- class 只能取自 SBP 词表（例 `sbp-epigraph`），或带书名前缀的扩展词（例 `x-adler-score`）。

5.2 内容角色表（草案）

| 角色 | 标记 | `epub:type` | DPUB-ARIA |
| --- | --- | --- | --- |
| 部 / 章 / 节 | `section` + `h1`–`h4` | `part` / `chapter` / `subchapter` | `doc-part` / `doc-chapter` |
| 章首题词 | `blockquote` | `epigraph` | `doc-epigraph` |
| 引文 | `blockquote` + `cite` | — | — |
| 诗 / 韵文 | `div.sbp-verse` 内按行 `span` | — | — |
| 对话 / 剧本 | 待定 | — | — |
| 专栏、提示、定义 | `aside` | `sidebar` / `tip` | `doc-tip` |
| 例题与解答 | `section.sbp-example` | — | `doc-example` |
| 图与图注 | `figure` + `figcaption` | — | — |
| 表与表题 | `table` + `caption` | — | — |
| 公式 | MathML；失败时保留 LaTeX 原文 | — | — |
| 代码 | `pre` + `code` | — | — |
| 注号 / 注释 | `a` + `aside` | `noteref` / `footnote` / `endnote` | `doc-noteref` / `doc-footnote` |
| 术语表 | `dl` | `glossary` | `doc-glossary` |
| 索引 | 嵌套 `ul` | `index` | `doc-index` |
| 版权、前言、后记 | `section` | `copyright-page` / `preface` / `afterword` | 对应角色 |

5.3 编号
- 章节号、图号、表号用独立元素标出（例 `span.sbp-num`），便于目录和交叉引用生成。
- 步骤号、题号、注号不算标题编号。

5.4 禁止项（从本工程现行标准迁移）
- 制作页号、源页跳转、“本页注”“返回正文”等制作控件。
- 批量把图片或段落包成链接。
- 把制作说明分散到正文。

## 6. 注释模型

- 注号保留原形态（数字、符号、圈码）。
- 弹出注释：`noteref` + `footnote`；阅读器不支持时，注释作为章末尾注正常显示。
- 禁止可见的反向链接。
- 注释跨章引用、一注多引的处理规则。

## 7. 中文排版层（L2）

- 标点：符合 GB/T 15834；全角标点；引号形态（`“”` 或 `「」`，按书统一）。
- 数字：符合 GB/T 15835。
- 中西文间距：由 CSS `text-autospace` 处理，源文件中禁止手动插入空格（规则待讨论）。
- 标点挤压：`text-spacing-trim`；行首行尾禁则。
- 强调：着重号用 `text-emphasis`，禁止把中文斜体作为唯一强调手段。
- 注音：`ruby` / `rt` / `rp`。
- 直排：`writing-mode: vertical-rl` 的适用条件与降级。
- 字体：正文、标题、引文、辅助说明的字体类别建议；授权检查；回退字体栈。
- 参考：W3C clreq。

## 8. 表现层：主题契约

- 主题只能通过 SBP 词表中的语义选择器写样式。
- 主题必须提供：浅色 / 深色（可选护眼），用 CSS 自定义属性定义颜色。
- 相邻标题层级至少在字号、字重、字形、间距、位置中有两项可见差异（迁移自现行标准）。
- 阅读器覆盖字体、字号、行距后，层级仍然可辨。
- 与 Readium CSS 的关系：说明哪些属性交给阅读器，哪些由主题负责。
- 提供一个参考主题（基于本工程 `templates/html-book/reader.css`）。

## 9. 规范化流水线

```
原件（杂乱 EPUB / PDF / HTML）
  → 解包与提取（确定性）
  → 结构识别与角色分类（AI）
  → 序列化为 SBP HTML（确定性）
  → lint（确定性）→ 不通过则回到 AI 修正
  → 视觉复核（AI 视觉 + 人工抽查）
  → 构建 EPUB / HTML 阅读版
```

- AI 的职责边界：只决定结构和角色，不改写正文文字。
- 每个修改记录来源节点和理由，形成可审阅的 diff。
- 模型无关：流水线只规定输入输出格式，不绑定某个模型。

## 10. 检查工具（`sbp-lint`）

- 规则 ID、等级、严重程度、自动修复能力的字段定义。
- 输出格式：人类可读报告 + JSON（供 AI 读取并自我修正）。
- 组合：epubcheck（L0）+ sbp-lint（L1/L2）+ Ace（L3）。

## 11. 评测方法（论文部分）

- 数据集：一批来源杂乱的中文 EPUB（公版书），人工标注标准答案。
- 指标：标题层级准确率、内容角色分类 F1、注释配对准确率、epubcheck / Ace 通过率、多阅读器渲染一致性。
- 基线：Calibre 直接转换；纯规则清洗；LLM 清洗 + lint 回路。
- 消融：去掉 lint 回路、去掉视觉复核后的差异。
- 候选发表渠道：ACM DocEng；先发 arXiv。

## 12. 相关工作

- Standard Ebooks Manual of Style 与 `se` 工具链：最接近的先例，英文公版书，Chicago 体例。
- EPUB 3.4、EPUB Accessibility 1.2、DAISY Ace。
- DPUB-ARIA、EPUB Structural Semantics Vocabulary。
- W3C clreq；Readium CSS。
- TEI（学术文本编码，粒度更细，面向研究而非阅读）。
- bindery-cli、allmark 等确定性清洗工具。

## 13. 推广路线

- 仓库结构：`spec/`、`lint/`、`themes/`、`pipeline/`、`examples/`。
- 示范书：只用公版中文书（版权保护的书和本工程自译稿不得公开）。展示清洗前后对比。
- 社区：中文电子书读者社区；W3C Publishing Maintenance WG 的 GitHub issue（CJK 语义与样式问题）；EPUB 3.5 的讨论。

## 14. 未决问题

1. 规范 HTML 用 XHTML 序列化还是 HTML5 序列化？
2. 中西文间距交给 CSS 还是写进源文件？主流阅读器对 `text-autospace` 的支持程度需要实测。
3. 诗、剧本、对话等文学结构的标记方案。
4. 与本工程现有 `EPUB_STYLE_STANDARD.md` 的关系：合并、替代，还是作为其上游？
5. 名称与中文名。
