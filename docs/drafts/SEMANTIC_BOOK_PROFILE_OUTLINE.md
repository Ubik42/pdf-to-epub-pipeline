# 严格语义书籍规范（暂定名 SBP）草案大纲

> 状态：大纲 v0.2（2026-11-28）。v0.1 的待定问题已在第 14 节定案。本文件仍是草案；按第 15 节完成迁移前，本工程现行规则仍以 `EPUB_STYLE_STANDARD.md` 和 `HTML_READING.md` 为准。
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

- 源文件序列化：XHTML 语法的 HTML5（polyglot）。同一份文件既能被 XML 解析器读取，也是合法的 HTML5；EPUB 直接打包，HTML 阅读版直接套外壳。理由见 14.1。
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
| 诗 / 韵文 | `div.sbp-verse` > 每节一个 `p` > 每行一个 `span.sbp-line`，行间 `br` | — | — |
| 小说对话 | 普通 `p`，不加标记 | — | — |
| 剧本台词 | `div.sbp-drama` > `p.sbp-speech` > `b.sbp-speaker` + 台词；舞台说明 `p.sbp-direction` | — | — |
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
- 中西文间距：源文件中禁止手动插入空格。构建时按目标处理：HTML 阅读版使用 CSS `text-autospace`；EPUB 默认由构建器在中西文边界插入 `span.sbp-autospace`（主题给它定宽度），因为多数 EPUB 阅读器的排版引擎较旧。理由见 14.2。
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

## 14. 决策记录

14.1 源文件序列化：XHTML 语法的 HTML5
- EPUB 内容文档必须是 XHTML。源文件直接用 XHTML 语法，打包时不需要转换，也不会在转换中引入差异。
- 浏览器可以直接打开同一文件，HTML 阅读版不需要第二种源格式。
- lint 可以用 lxml 等 XML 工具严格解析；格式错误在源头暴露，不被 HTML 解析器的容错掩盖。

14.2 中西文间距：源文件不写空格，构建时按目标处理
- 空格是表现，不是语义。写进源文件会让同一本书无法换排版策略，也会干扰检索和 AI 处理。
- 浏览器端已有 `text-autospace`；EPUB 阅读器的引擎普遍落后，所以 EPUB 构建时用可由主题控制宽度的 `span` 兜底。阅读器支持情况在实现阶段实测后更新本条。

14.3 文学结构
- 诗：参照 Standard Ebooks 的做法，节用 `p`，行用 `span`，保证窄屏换行时行界仍可辨认。
- 小说对话不单独标记：对话在中文小说中是普通段落，额外标记只增加 AI 误判的机会。
- 剧本：说话人与台词分开标记，便于主题做悬挂缩进或表格式排版。

14.4 与本工程现有标准的关系：SBP 作为上游
- 现有 `EPUB_STYLE_STANDARD.md` 同时规定内容结构和视觉表现，两类规则混在一起；`HTML_READING.md` 主要规定阅读器外壳。
- 定案：SBP 规定内容层（语义、结构、注释、中文排版规则）；`HTML_READING.md` 和 `EPUB_STYLE_STANDARD.md` 收缩为输出层，只规定各自的外壳、打包和阅读器适配。
- 迁移步骤见第 15 节。

14.5 名称
- 暂用 Semantic Book Profile（SBP），中文名“严格语义书籍规范”。公开发布前再定正式名称。

## 15. 迁移计划（本工程内）

> 进度（2026-11-28）：第 1–5 步完成。第 1–3 步结果见 15.1，第 4–5 步结果见 15.2。现行规范已移到 `docs/SBP_SPEC.md`（v0.5，2026-11-28 按 8 本书的结果修订，见其修订记录）。

1. **规范定稿 v0.3**：补全元素白名单和角色表的全部词条，给每条 MUST 规则编号。
2. **lint 原型**：在 `scripts/` 新增 `sbp_lint.py`，先实现 L1 的白名单、词表和注释模型检查，输出 JSON。
3. **试点一本书**：选《电影与游戏制作管线基础》（来源是语义化 EPUB，转换成本最低），生成 SBP 源文件，通过 lint，再用它构建 HTML 阅读版，与现有成品比对。
4. **构建器改为读 SBP 源**：`build_html.py` 和 `build_epub.py` 都从 `work/<id>/source/`（SBP HTML）构建；`epub_to_html.py` 改为“旧 EPUB → SBP 源”的转换器，不再保留出版社 class。
5. **拆分现行标准**：把 `EPUB_STYLE_STANDARD.md` 中的内容层规则（导航、标题层级、图表、注释与禁止项）移入 SBP；该文件只保留 EPUB 打包与阅读器适配。同步更新 `ARCHITECTURE.md` 的规则路由表。
6. **对外仓库**：工程内跑通两到三本书后，把 `spec/`、`sbp_lint`、参考主题和一本公版中文示范书整理成独立的公开仓库。本工程的书籍内容不进入公开仓库。

### 15.1 试点结果：《电影与游戏制作管线基础》

- **规范**：`SBP_SPEC.md` v0.3，41 条规则，每条有编号、等级和严重程度。
- **工具**：`sbp_lint.py`（检查，输出文本与 JSON）；`sbp_from_epub.py`（转换）；`sbp_preview.py`（预览构建）；`templates/sbp-theme/sbp.css`（只用语义选择器的参考主题）。翻译合并逻辑从 `build_html.py` 抽到 `epub_translation.py`，重构后 HTML 成品哈希不变。
- **分工**：出版社 class 的语义判断写在 `jobs/production-pipeline-fundamentals-zh.sbp-map.toml`（22 条规则，每条注明理由），属于 AI 决策；其余步骤是确定性程序。约 40 种出版社 class 组合中，有语义的映射为 SBP 词，纯表现的直接删除并计入转换报告。
- **AI 判断纠正了原标记的例子**：`blockquote.speech` 外观像对话，内容是“里程碑：定义”，改为 `dl`；`p.para.red.font1-5` 实际是人名标题，改为 `h3`；第 9A 章 h1 直接跳到 h3，按嵌套深度改为 h2。
- **通用处理**：补 35 个 `section` 层级，拆 2 个无标题包装层，恢复 358 个页码锚点，推断出翻译中丢失的注号并去掉注释回链，删除 4,926 个中西文之间的空格。
- **结果**：26 个文档在 L2 下 0 error、2 warning（品牌名 `Yahoo!`、索引中的英文括号，属合理例外）。25 个文档的文字与现有成品逐字一致（忽略空白）。预览在 1400px 和 375px 下检查了章首、专栏、图注、脚注、作者简介、术语表和索引；Chrome 的 `text-autospace` 生效。
- **发现的问题**：索引条目与页码之间的空格是内容分隔，删除后需要主题补间距（已在主题中处理），规范应考虑改为显式分隔符；专栏作者行需要 `only_child` 匹配条件，说明映射规则需要比 class 更丰富的条件。

### 15.2 构建器、多书转换与标准拆分

- **构建器**：`sbp_build.py` 从 SBP 源输出 HTML 阅读版和 EPUB 3；HTML 外壳抽成 `html_shell.py`，旧书重建后逐字节不变。
- **转换器**：`sbp_convert.py` 为通用库，前端 `sbp_from_epub.py`（任意 EPUB）与 `sbp_from_job.py`（本工程译稿）。映射表支持共用规则（`include`）。
- **8 本书**全部 lint 0 error、epubcheck 0 fatal/error/warning：

| 书 | 来源类型 | 文档数 | 主要修复 |
| --- | --- | --- | --- |
| 电影与游戏制作管线基础 | 出版社 EPUB + 本工程译稿 | 26 | 试点 |
| 吶喊（公版） | 古登堡，纯文本硬换行 | 15 | 重排 1,507 行；删除 1981 年版编者注释；对照维基文库修正 4 处乱码、15 处缺字；按通行本排序 |
| Frankenstein（公版） | 古登堡 HTML | 31 | 书名页、诗行缩进、插图与说明、尾注 |
| 混音指南 | 本工程自制 EPUB（扫描书） | 43 | 删除可见页码与 ↩ 回链；图注、表题归位；3 个部分页 |
| 运筹学 | 本工程自制 EPUB（扫描书） | 16 | 无映射表；删除 1,893 个空段落 |
| 经济学原理（微观） | 本工程自制 EPUB（扫描书） | 35 | 合并 286 处跨页切断的段落；修复 78 处 OCR 原始数据泄漏；页边术语转 `dl`；7 个篇名页 |
| 太阳鸟 | 本工程自制 EPUB | 24 | 无映射表 |
| 天才基本法 | 网络来源 MOBI 转 EPUB | 230 | 识别 230 个章节；删除推广文字和书内目录 |

- **lint 发现的原成品缺陷**：自制《经济学原理》中有 78 处 OCR 原始数据 `{'bbox': …, 'content': …}` 写进正文；自制书普遍残留可见页码和“返回注号”控件。这些缺陷在原 HTML/EPUB 成品中仍然存在，SBP 版已修复。
- **标准拆分**：内容层 → `SBP_SPEC.md`；展示层与编辑约定 → `PRESENTATION.md`；EPUB 打包与验收 → `EPUB_STYLE_STANDARD.md`；工具 → `SBP_PIPELINE.md`。

