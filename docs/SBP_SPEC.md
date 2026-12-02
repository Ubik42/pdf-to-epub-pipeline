# 严格语义书籍规范（SBP）v0.6

> 状态：工作草案，本工程内容层的现行规则。设计理由见 [SEMANTIC_BOOK_PROFILE_OUTLINE](drafts/SEMANTIC_BOOK_PROFILE_OUTLINE.md)；转换、检查与构建工具见 [SBP_PIPELINE](SBP_PIPELINE.md)。检查工具 `scripts/sbp_lint.py` 的 `--list-rules` 输出与第 10 节一致。
>
> 本规范只规定内容的语义结构。视觉表现由主题负责（本工程见 [PRESENTATION](PRESENTATION.md)），打包由构建器负责（第 10 节）。
>
> 用词：**必须**（MUST）、**应当**（SHOULD）、**可以**（MAY）按 RFC 2119 解释。

## 1. 源目录

一本书的 SBP 源是一个目录，构建器只从这个目录读取内容：

```
source/
  book.toml        书目元数据、阅读顺序、一致性等级、转换复核
  corrections.toml 文字修正与结构修正记录（有修正时必须提供）
  *.xhtml          内容文档，每个文档一个顶层 section
  images/          图片原文件
```

- 源目录不放导航文档、OPF、样式表和脚本。导航由标题生成，页码表由 `pagebreak` 生成，样式由主题提供。
- 文件名必须匹配 `^[a-z0-9][a-z0-9-]*\.xhtml$`。`index`、`nav`、`toc`、`cover` 是构建器保留名，内容文档不得使用（书末索引用 `book-index.xhtml`）。
- 图片文件名必须在不区分大小写时唯一。
- 对原文文字的每一处修正（转码乱字、缺字、OCR 泄漏等）必须记入 `corrections.toml`，见第 9 节。

## 2. book.toml

```toml
[sbp]
version = "0.6"
level = 1                      # 声明达到的一致性等级：0–3

[book]
title = "书名"
language = "zh-CN"             # BCP 47
creators = [{ name = "作者", role = "aut" }]   # role 用 MARC relator 代码
publisher = "出版社"            # 建议
identifier = "urn:isbn:..."    # 建议：有 ISBN 时必须写 urn:isbn
source = "来源说明"             # 原件、译写方式等
date = "2024-10"               # 建议：本版出版时间；自译稿写译稿完成年
original_date = "2021"         # 可选：译作或重排本的原书出版年
original_title = "..."         # 可选：译作的原书名
edition = "第4版"              # 可选：版次，按原书写法
series = "音频技术与录音艺术译丛"  # 可选：丛书名，按封面或版权页
series_index = "1"             # 可选：丛书中的序号
category = "Arts / Music"      # 建议：取自 docs/zlib-categories.tsv，写“大类”或“大类 / 小类”
subjects = ["混音", "录音工程"]  # 可选：自由主题词
description = "一到三句的内容简介"  # 建议：讲书的内容，不写制作说明
cover = "cover.jpg"            # 建议：源目录根下的封面图（jpg/png）；sbp_from_epub 自动从原件提取，其他来源用 scripts/sbp_cover.py
privacy = "public-domain"      # public-domain | personal：personal 的书不得公开发布
extensions = { "x-mix-keypoint" = "原书用竖线标出的要点句" }   # 本书使用的 x- 扩展类名及含义

spine = ["title.xhtml", "ch1.xhtml"]   # 阅读顺序

[[lint.allow]]                 # 可选：经人工确认的例外
rule = "SBP-CTL-001"
file = "ch3.xhtml"
reason = "原书正文讨论“返回正文”按钮"
```

`[conversion]` 由转换器写入（`dropped_class_kinds`、`unreviewed`、`input`、`input_sha256`），含义见 9.1 和 9.5。

书目字段写进 EPUB 的 OPF：`category` 与 `subjects` 写成 `dc:subject`（`category` 在前），`description` 写成 `dc:description`，`series` 同时写成 EPUB 3 的 `belongs-to-collection` 和 Calibre 的 `calibre:series`，`edition` 写成 `schema:bookEdition`，`cover` 写成 `properties="cover-image"` 的清单项和 `<meta name="cover">`。书籍网站和 Calibre 按这些字段自动识别书目；缺少时它们会改用文件名或按 ISBN 联网抓取，结果不一定准确。HTML 首页显示封面、版次、丛书和简介。

## 3. 内容文档

- 序列化：XHTML 语法的 HTML5，UTF-8，无 BOM。根元素 `html` 位于 XHTML 命名空间，带 `lang`（或 `xml:lang`），声明 `epub` 命名空间。
- `head` 只含 `meta charset` 和 `title`。
- `body` 只含一个顶层 `section`，其 `epub:type` 取自 4.1 的文档类型。`body` 可以带 `frontmatter`、`bodymatter`、`backmatter`。
- 源文件不写 `role` 和 `aria-*`。构建器按 `epub:type` 生成对应的 DPUB-ARIA 角色。

### 3.1 元素白名单

| 类别 | 元素 |
| --- | --- |
| 结构 | `section` `header` `h1` `h2` `h3` `h4` `aside` |
| 块 | `p` `blockquote` `figure` `figcaption` `ul` `ol` `li` `dl` `dt` `dd` `pre` `hr` `address` `table` `caption` `colgroup` `col` `thead` `tbody` `tfoot` `tr` `th` `td` `div` |
| 行内 | `a` `b` `i` `em` `strong` `cite` `q` `abbr` `dfn` `code` `kbd` `samp` `var` `sub` `sup` `small` `s` `mark` `time` `bdi` `span` `br` `img` `ruby` `rt` `rp` |
| 外部词表 | `math`（MathML 子树整体允许）、`svg`（只能在 `figure` 内） |

- `div` 和 `span` 必须带 SBP 类名、`epub:type`、`id` 或 `lang` 之一，无属性的包装元素不允许。
- `br` 只能出现在 `span.sbp-line` 之间、`address` 内和表格单元格内。
- 内容模型按 HTML：`p`、`h1`–`h4`、`dt`、`caption` 只能包含行内元素，不得嵌套块元素（例如 `p` 内的 `p`、`ul`、`table`）。
- `class` 属性不得为空。

### 3.2 属性白名单

- 全局：`id`、`class`、`lang`、`xml:lang`、`epub:type`、`dir`、`title`。
- `a`：`href`。`img`：`src`、`alt`、`width`、`height`。`th`/`td`：`colspan`、`rowspan`、`scope`、`headers`。`ol`：`start`、`reversed`、`type`。`li`：`value`。`time`：`datetime`。`blockquote`/`q`：`cite`。`col`/`colgroup`：`span`。
- 禁止 `style`。

## 4. 语义词表

### 4.1 `epub:type`

| 位置 | 允许值 |
| --- | --- |
| 顶层 `section`（文档类型） | `titlepage` `halftitlepage` `copyright-page` `dedication` `epigraph` `foreword` `preface` `introduction` `prologue` `acknowledgments` `contributors` `part` `chapter` `conclusion` `epilogue` `afterword` `appendix` `glossary` `bibliography` `endnotes` `index` `colophon` |
| 嵌套 `section` | `subchapter` `example` `practice` `practices` `learning-objectives` `summary` 或不写 |
| `body` | `frontmatter` `bodymatter` `backmatter` |
| `aside` | `sidebar` `tip` `notice` `pullquote` `footnote` `example` |
| `div` | `example` `practice` |
| `li`（只在 `endnotes` 文档的 `ol` 内） | `endnote` |
| `blockquote` | `epigraph` `pullquote` |
| `a` | `noteref` |
| `span` | `pagebreak` `subtitle` `credit` |
| `p` | `subtitle` `credit` |
| 索引（只在 `index` 文档内） | `index-entry-list` `index-entry` `index-term` `index-locator` `index-locator-range` `index-locator-list` `index-xref-preferred` `index-xref-related` `index-group` `index-headnotes` |

有标准词时必须用 `epub:type`，不得用类名替代。`practice`、`practices`、`learning-objectives` 来自 EDUPUB 词表，用于教材的练习、章末习题和学习目标。

### 4.2 SBP 类名

只有 EPUB 词表中没有对应词时才使用类名。

| 类名 | 用法 |
| --- | --- |
| `sbp-num` | 标题、图注、表题中的编号（`第1章`、`8A`、`1.2`） |
| `sbp-label` | 图注、表题开头的标签整体（`图 1.1`） |
| `sbp-byline` | 章首或专栏中的作者行 |
| `sbp-affiliation` | 作者单位、职务 |
| `sbp-verse` / `sbp-line` | 诗：`div.sbp-verse` > 每节一个 `p` > 每行一个 `span.sbp-line`，行间 `br` |
| `sbp-indent-1`～`3` | 诗行的缩进层级（格律的一部分），与 `sbp-line` 同用 |
| `sbp-drama` / `sbp-speech` / `sbp-speaker` / `sbp-direction` | 剧本：说话人、台词、舞台说明 |
| `sbp-original` | 按原文保留、不译的段落或文档（例：英文版权页） |
| `sbp-keypoint` | 原书特别标出的要点句（竖线、色块等标记） |
| `sbp-terms` | 页边术语框：`aside.sbp-terms` 内用 `dl` 列出术语与释义 |
| `sbp-signature` | 信件、序言末尾的落款 |
| `sbp-inferred` | 位置或结构由转换器推断、原书没有直接证据（见 9.3） |
| `sbp-verbatim` | 原样保留区：按原书字符保留，不做第 8 节的规范化（见 8.1） |
| `sbp-labeled` | `ul`/`ol` 的条目标号是原书文字（不规则标号），写在每个 `li` 开头的 `span.sbp-num` 中，主题不再生成列表符号（见 6.1） |

- `code` 可以使用 HTML 通行的 `language-<语言>` 类名（例 `language-python`），表示代码语言。

- 书籍专属扩展类名必须以 `x-<书名缩写>-` 开头，并在 book.toml 的 `extensions` 中说明含义。
- `sbp-autospace` 是构建器专用类名，源文件中不得出现。

## 5. 结构

- 每个 `section` 的第一个元素子节点必须是标题，或是包含标题的 `header`。`copyright-page`、`dedication`、`epigraph`、`colophon`、`halftitlepage` 可以没有标题。
- 标题级别必须等于 `section` 的嵌套深度：顶层 `section` 用 `h1`，下一层用 `h2`，依此类推，最深 `h4`。
- 一个 `section` 只有一个自己的标题。`aside`、`figure`、`blockquote`、`table` 内的标题不计入文档大纲，也不进入导航。
- `id` 在文档内唯一；所有内部链接必须指向存在的文档和锚点。
- `header` 内可以有 `p.sbp-byline`、`p.sbp-affiliation`、`p[epub:type=subtitle]`。
- 各文档的完整标题（含编号）应当互不相同，否则目录中无法区分。

## 6. 图、表、公式、代码

- `img` 必须有 `alt` 属性。`alt` 必须说明图的内容，或者为空：
  - 图在 `figure` 内且 `figcaption` 已说明图的内容时，`alt` 可以为空，也可以补充图注没有说的内容。
  - 纯装饰图用空 `alt`。
  - 不得使用占位文字（“原书插图”“图片”“谱例、公式或记号”“image”）、书眉、页码或附近正文的 OCR 文字（SBP-FIG-005）。没有图注的内容图，由人或 AI 看图后写说明，并记入结构修正（9.2）。
  - `alt` 和 `title` 中不得写制作信息（“原书第 32 页”“PDF 第 71 页”）。
- `figure` 最多一个 `figcaption`，且必须是第一个或最后一个子元素。
- `table` 的 `caption` 必须是第一个子元素；表头单元格用 `th`。
- 公式用 MathML；行间公式必须写 `display="block"`，不得靠外层类名显示成独立一行。转换失败时在 `code` 中保留 LaTeX 原文。
- 代码块用 `pre` > `code`，保留原样字符。正文中夹写的代码（命令、函数调用、坐标）用行内 `code`，第 8 节的标点规则不作用于 `code`。

### 6.1 列表

- 原书标号规则、连续（`1. 2. 3.`、`a. b. c.`、`i. ii.`、`（1）（2）`）时，必须用 `ol` 表示，标号由列表生成：`type` 取 `1`、`a`、`A`、`i`、`I`，不从 1 开始时写 `start`，中途跳号时写 `li` 的 `value`。`li` 的文字中不得再写标号（SBP-LIST-001）。
- 原书标号不规则或带文字（“第一，”“甲、”“步骤 A：”），或标号是内容的一部分时，用 `ul.sbp-labeled` 或 `ol.sbp-labeled`，标号写在每个 `li` 开头的 `span.sbp-num` 中。
- 无标号的条目（`·`、`•`、`-`）用 `ul`，不保留符号字符。
- 分级条目用嵌套列表：子列表放在上一级 `li` 内。
- 连续三个以上以顺序标号开头的段落，应当写成列表（SBP-LIST-002）；原书确实是带编号的正文段落（例如编号定理、逐条论述）时，写入 `[[lint.allow]]` 并说明。

## 7. 注释与页码

- 注号：`a[epub:type=noteref]`，`href` 指向本文档或 `endnotes` 文档中的注释。
- 脚注：`aside[epub:type=footnote]`，放在注号所在段落附近。
- 尾注：集中在 `section[epub:type=endnotes]` 文档中，写成 `ol > li[epub:type=endnote]`。`aside[epub:type=endnote]` 不再使用（对应的 DPUB 角色 `doc-endnote` 已废弃）。
- 每条注释至少被一个注号引用。原书注号丢失、只能推断位置时，注号加 `sbp-inferred`（9.3）。
- 注释内容可以以原注号开头（纯文本、`sup` 或 `span.sbp-num`），不得有指回正文的链接。
- 页码锚点：空的 `span[epub:type=pagebreak]`，带 `id` 和 `title`，正文中不可见。`title` 只能是印刷页码（`37`、`xv`、`A-3`）；扫描件的 PDF 页序不是页码，不得写成 `pagebreak`，需要保留链接目标时写成普通的 `span[id]`。
- 正文不得出现制作控件：“本页注”“返回正文”“回到正文”“返回注号”“原页对照”等文字链接、指向原件页面的链接、批量包裹图片或段落的跳转链接。

## 8. 中文排版层（L2）

只对 `lang` 为 `zh*` 的文本检查，原样保留区（8.1）除外；`code`、`pre`、`kbd`、`samp`、`a[href]` 的网址文字除外。中文段落中的外文片段（例如歌名 *Hey Ya!*、品牌名 `Yahoo!`）用带 `lang` 的 `span` 或 `cite` 标出，按其语言的规则处理，不必列入例外。

- 中文与西文、数字之间不写空格；中文标点前后不写空格。间距由构建器按目标生成。
- 中文语境中使用全角标点：`，；：？！（）`。
- 引号使用 `“”‘’`（或按书统一为 `「」『』`），不用直引号。
- 省略号用 `……`，破折号用 `——`。
- 不把斜体作为中文的唯一强调手段；`em`/`i` 的中文显示方式由主题决定（着重号、换字体或加粗）。
- 文字中间不得有孤立的全角空格；全角空格常常是转码缺字或注号残留的痕迹（ZH-005）。
- 索引中页码之间的分隔是内容，写成全角逗号 `，`；条目与第一个页码之间的间距由主题生成。
- 成对的括号、引号必须使用同一宽度（不得出现 `（0,6,0)`，SBP-ZH-006）。
- 中文语境中，`code` 之外的代码片段（`cgTkDynChain；`、`acos（dot）`）应当改为行内 `code` 并恢复半角标点。代码与行文中的名称无法由程序可靠区分，由转换映射表标出（`code_pattern`），lint 不检查。

### 8.1 原样保留区

下列内容是书目数据或原书的特意写法，按原书字符保留，转换器不做标点、空格、省略号的规范化，lint 不做第 8 节的检查：

- `copyright-page` 文档全文（含 CIP 数据、版次印次、“版权所有 翻版必究”等行内间隔）；
- 带 `sbp-verbatim` 类名的元素及其内容（例如其他文档中引用的 CIP 数据、原书题字、手写体复制件的转写）。

原样保留区仍然适用第 1–7 节和第 9 节：文字修正同样记录，制作控件同样禁止。

## 9. 来源遗留与转换复核

9.1 转换复核
- 转换器删除出版社的 class 时，必须把删除的种类写入 `book.toml` 的 `[conversion]`：`dropped_class_kinds`（种类数）和 `unreviewed`（尚未复核的种类）。
- 每一种被删除的 class 都必须由人或 AI 判断：只控制外观的，列入转换映射表的复核清单；有语义的，写映射规则转成 SBP 语义。`unreviewed` 不为空时 lint 报 SBP-SRC-001。
- 理由：lint 只能检查留下来的内容，看不到被删掉的语义。0 error 只证明“剩下的都合规”，不证明“没有丢东西”。

9.2 修正记录 `corrections.toml`

```toml
[[correction]]
original = "我因為耳朵已經諾南熳帕耍\u3000昧心，"   # 原文，或匹配原文的正则
corrected = "我因為耳朵已經喤喤的響著了，用了心，"
basis = "社戲：转码乱字，对照维基文库《社戲》"     # 依据：对照来源或判断理由
count = 1                                        # 实际修正次数（可选）
kind = "regex"                                   # text | regex（可选）
```

- 修正记录随 SBP 源一起分发，读者不需要转换工具也能知道哪些字被改过。
- 删除非公版内容（例如编者注释）、删除注号残留也是修正，同样记录。

结构修正：原件结构有误、需要补回或改写结构时（OCR 丢失的标题、并在一起的两个元素、看图后重写的图片说明），写成 `kind = "structure"` 的记录：

```toml
[[correction]]
kind = "structure"
action = "insert"                 # insert | split | wrap | alt | merge | type
target = "002-part.xhtml#p0012"    # 输出文档与锚点（转换器写入）
corrected = "第一篇　导言"           # 补回或改写后的内容
basis = "原书 PDF 第 12 页篇名页"   # 对照来源
```

- 结构修正必须写 `basis`：对照的原书页，或看图判断（`alt`）。
- 映射表中的 `[[insert]]`、`split_at`、`set_alt` 由转换器自动写成结构修正记录。

9.3 推断
- 原书证据不足、由转换器推断的位置或结构（例如 OCR 丢失注号后，注号放在前一段末尾），必须加 `sbp-inferred`，lint 以 SBP-SRC-004 列出供复核。复核确认后可以去掉该类名。

9.4 来源遗留
- 正文中不得有 OCR 或程序的原始数据（`{'bbox': …, 'content': …}` 等，SBP-SRC-002）。
- 在原书换页处被切断的段落必须合并（SBP-SRC-003）：判断依据是段落在句中结束、后面紧跟页码锚点和下一段。

9.5 原件不可变
- 转换的输入必须是归档在任务目录 `sources/` 中的原件，并记录 sha256（`[conversion] input`、`input_sha256`）。
- 交付目录（成品 EPUB、阅读版链接目录）中的文件不得作为输入：成品由 SBP 源构建，用成品重新转换会丢失原件中的信息，并可能覆盖归档。
- 归档中已有同名而内容不同的文件时，转换器必须停止，不得覆盖。

## 10. 一致性等级与规则表

| 等级 | 范围 |
| --- | --- |
| L0 | XML 良构、epubcheck 通过（打包后） |
| L1 | 第 1–7 节、第 9 节 |
| L2 | 第 8 节 |
| L3 | EPUB Accessibility 1.2（DAISY Ace 检查） |

严重程度：`error` 使该等级不通过；`warning` 需要复核，不影响通过；`info` 只作提示。

| 规则 | 等级 | 严重程度 | 内容 |
| --- | --- | --- | --- |
| SBP-PKG-001 | 1 | error | book.toml 缺失或缺少必填字段 |
| SBP-PKG-002 | 1 | error | spine 中的文件不存在 |
| SBP-PKG-003 | 1 | error | 文件名不符合命名规则或使用保留名 |
| SBP-PKG-004 | 1 | error | 图片引用的文件不存在 |
| SBP-PKG-005 | 1 | warning | images/ 中有未被引用的文件 |
| SBP-PKG-006 | 1 | warning | 源目录中有 spine 之外的内容文档 |
| SBP-PKG-007 | 1 | error | corrections.toml 格式不符：每条修正需要 original、corrected、basis |
| SBP-PKG-008 | 1 | warning | 书目元数据不全：缺少 publisher、date、identifier、description、category 或 cover |
| SBP-PKG-009 | 1 | error | 书目元数据无效：cover 文件不存在或格式不符，category 不在 docs/zlib-categories.tsv 中 |
| SBP-DOC-001 | 0 | error | XML 不良构 |
| SBP-DOC-002 | 1 | error | 根元素、命名空间或 lang 不符合要求 |
| SBP-DOC-003 | 1 | error | head 含有 meta、title 以外的元素 |
| SBP-DOC-004 | 1 | error | body 不是恰好一个顶层 section |
| SBP-DOC-005 | 1 | error | 顶层 section 缺少文档类型或类型不在词表中 |
| SBP-ELM-001 | 1 | error | 元素不在白名单中 |
| SBP-ELM-002 | 1 | error | 使用 style 属性 |
| SBP-ELM-003 | 1 | error | 属性不在白名单中 |
| SBP-ELM-004 | 1 | error | 类名不在 SBP 词表中，也不是 x- 扩展 |
| SBP-ELM-005 | 1 | error | 无语义的 div/span 包装 |
| SBP-ELM-006 | 1 | error | 源文件中出现 role 或 aria-* |
| SBP-ELM-007 | 1 | warning | 空段落或只有空白的块元素 |
| SBP-ELM-008 | 1 | error | br 出现在允许位置之外 |
| SBP-ELM-009 | 1 | error | epub:type 值不在词表中或用在错误的元素上 |
| SBP-ELM-010 | 1 | error | 源文件中出现构建器专用类名 sbp-autospace |
| SBP-ELM-011 | 1 | error | 只能包含行内内容的元素（p、h1–h4、dt、caption）中嵌套了块元素 |
| SBP-ELM-012 | 1 | error | class 属性为空 |
| SBP-STR-001 | 1 | error | section 的第一个元素不是标题 |
| SBP-STR-002 | 1 | error | 标题级别与 section 嵌套深度不一致 |
| SBP-STR-003 | 1 | error | 一个 section 有多个自己的标题 |
| SBP-STR-004 | 1 | error | id 重复 |
| SBP-STR-005 | 1 | error | 内部链接指向不存在的文档或锚点 |
| SBP-STR-006 | 1 | warning | aside 没有 epub:type |
| SBP-STR-007 | 1 | warning | 文档标题重复（含编号） |
| SBP-FIG-001 | 1 | error | img 缺少 alt 属性 |
| SBP-FIG-002 | 1 | error | figcaption 多于一个或位置错误 |
| SBP-FIG-003 | 1 | error | caption 不是 table 的第一个子元素 |
| SBP-FIG-004 | 1 | warning | figure 中没有图片、表格、公式或代码 |
| SBP-FIG-005 | 1 | warning | alt 是占位文字、书眉或页码，没有说明图的内容 |
| SBP-LIST-001 | 1 | warning | ol 的条目文字开头又写了标号（编号重复） |
| SBP-LIST-002 | 1 | warning | 连续三个以上段落以顺序标号开头，疑似未写成列表 |
| SBP-LIST-003 | 1 | error | ol 或 ul 的直接子元素不是 li（XHTML 内容模型不允许） |
| SBP-NOTE-001 | 1 | error | 注号不是 a，或指向的不是注释 |
| SBP-NOTE-002 | 1 | error | 注释没有被任何注号引用 |
| SBP-NOTE-003 | 1 | error | 注释中有指回正文的链接 |
| SBP-NOTE-004 | 1 | error | 尾注不在 endnotes 文档的 ol > li 中 |
| SBP-CTL-001 | 1 | error | 正文中出现制作控件文字 |
| SBP-CTL-002 | 1 | error | pagebreak 不为空，或缺少 id/title |
| SBP-CTL-003 | 1 | error | 链接指向原件页面（PDF 页码等） |
| SBP-CTL-004 | 1 | error | pagebreak 的 title 不是印刷页码 |
| SBP-CTL-005 | 1 | error | alt 或 title 中含有制作信息（PDF 页码、原页等） |
| SBP-SRC-001 | 1 | warning | 转换时删除了未经复核的出版社 class（book.toml [conversion]） |
| SBP-SRC-002 | 1 | error | 正文中有 OCR 或程序的原始数据（如 {'bbox': …}） |
| SBP-SRC-003 | 1 | warning | 段落疑似在原书换页处被切断 |
| SBP-SRC-004 | 1 | warning | 位置由转换器推断（sbp-inferred），需要人工复核 |
| SBP-SRC-005 | 1 | warning | [conversion] 没有记录原件的 input_sha256 |
| SBP-ZH-001 | 2 | error | 中文与西文、数字之间或中文标点两侧有空格 |
| SBP-ZH-002 | 2 | warning | 中文语境中使用半角标点 |
| SBP-ZH-003 | 2 | warning | 中文语境中使用直引号 |
| SBP-ZH-004 | 2 | warning | 省略号、破折号写法不规范 |
| SBP-ZH-005 | 2 | warning | 文字中间有孤立的全角空格（可能是转码缺字或注号残留） |
| SBP-ZH-006 | 2 | warning | 成对括号宽度不一致（一半全角、一半半角） |

## 11. 构建器生成的内容

下列内容由构建器根据源文件生成，源文件不得手写，以保证单一来源：

| 内容 | 生成依据 |
| --- | --- |
| DPUB-ARIA `role` | `epub:type`（尾注所在的 `section` 为 `doc-endnotes`；`li` 不加角色） |
| EPUB 导航文档（toc） | 各文档的标题；`h1` 为一级，`h2` 为二级；有 `sbp-num` 时显示在标题前 |
| 页码表（page-list） | `span[epub:type=pagebreak]` 的 `title` |
| landmarks | 第一个正文类型的文档 |
| 中西文间距 | HTML：CSS `text-autospace`；EPUB：在边界插入 `span.sbp-autospace`（内含 U+2005），并关闭 `text-autospace` 以免重复 |
| 无障碍元数据 | `accessMode`、`accessibilityFeature`（结构导航、目录、阅读顺序、有页码时加页码导航）、`accessibilityHazard`、`accessibilitySummary` |
| 样式表链接、图片懒加载等 | 主题与输出格式 |
| 有序列表的标号 | `ol` 的 `type`、`start`、`li@value` |

## 12. 修订记录

- v0.6.1（2026-11-29）：书目元数据。book.toml 增加 `edition`、`series`、`series_index`、`category`、`subjects`、`description`、`cover`、`original_date`；`date` 明确为本版出版时间；构建器写入 OPF 与 HTML 首页；新增 SBP-PKG-008、009（共 60 条）。
- v0.6（2026-11-29）：根据 Selfmade 14 本书的转换结果修订。新增原样保留区（8.1，`sbp-verbatim`，`copyright-page` 全文）；新增列表规则（6.1，`sbp-labeled`）；`alt` 不得用占位文字和书眉，有图注时可以为空；新增结构修正记录（9.2 `kind = "structure"`）和原件不可变规则（9.5）；成对括号同宽，`code` 外的代码片段改为 `code`；内容模型与空 `class` 检查；新增 7 条规则（共 58 条）。
- v0.5（2026-11-28）：根据 8 本书的试用结果修订。新增第 9 节（转换复核、修正记录、推断、来源遗留）；尾注改为 `endnotes` 文档内的 `ol > li`；`pagebreak` 只写印刷页码；`alt`/`title` 不得含制作信息；行间公式写 `display="block"`；词表增加 `practice`、`practices`、`learning-objectives`、`summary`、`sbp-keypoint`、`sbp-terms`、`sbp-signature`、`sbp-inferred` 与 `code` 的 `language-*`；中文规则跳过标了外文 `lang` 的片段；新增 10 条规则（共 51 条）。
- v0.4（2026-11-28）：增加 `sbp-indent-1`～`3`；book.toml 增加 `date`、`original_title`、`privacy`、`extensions`；新增第 10 节；“↩”计入制作控件（SBP-CTL-001）。
- v0.3（2026-11-28）：首个编号规则版本，41 条规则。

