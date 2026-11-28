# 严格语义书籍规范（SBP）v0.4

> 状态：工作草案，本工程内容层的现行规则。设计理由见 [SEMANTIC_BOOK_PROFILE_OUTLINE](drafts/SEMANTIC_BOOK_PROFILE_OUTLINE.md)；转换、检查与构建工具见 [SBP_PIPELINE](SBP_PIPELINE.md)。检查工具 `scripts/sbp_lint.py` 的 `--list-rules` 输出与第 9 节一致。
>
> 本规范只规定内容的语义结构。视觉表现由主题负责（本工程见 [PRESENTATION](PRESENTATION.md)），打包由构建器负责（第 10 节）。
>
> 用词：**必须**（MUST）、**应当**（SHOULD）、**可以**（MAY）按 RFC 2119 解释。

## 1. 源目录

一本书的 SBP 源是一个目录，构建器只从这个目录读取内容：

```
source/
  book.toml        书目元数据、阅读顺序、一致性等级
  *.xhtml          内容文档，每个文档一个顶层 section
  images/          图片原文件
```

- 源目录不放导航文档、OPF、样式表和脚本。导航由标题生成，页码表由 `pagebreak` 生成，样式由主题提供。
- 文件名必须匹配 `^[a-z0-9][a-z0-9-]*\.xhtml$`。`index`、`nav`、`toc`、`cover` 是构建器保留名，内容文档不得使用（书末索引用 `book-index.xhtml`）。
- 图片文件名必须在不区分大小写时唯一。

## 2. book.toml

```toml
[sbp]
version = "0.3"
level = 1                      # 声明达到的一致性等级：0–3

[book]
title = "书名"
language = "zh-CN"             # BCP 47
creators = [{ name = "作者", role = "aut" }]   # role 用 MARC relator 代码
publisher = "出版社"            # 可选
identifier = "urn:isbn:..."    # 可选
source = "来源说明"             # 原件、译写方式等
date = "1923"                  # 可选：原作出版年
original_title = "..."         # 可选：译作的原书名
privacy = "public-domain"      # public-domain | personal：personal 的书不得公开发布
extensions = { "x-mix-keypoint" = "原书用竖线标出的要点句" }   # 本书使用的 x- 扩展类名及含义

spine = ["title.xhtml", "ch1.xhtml"]   # 阅读顺序

[[lint.allow]]                 # 可选：经人工确认的例外
rule = "SBP-CTL-001"
file = "ch3.xhtml"
reason = "原书正文讨论“返回正文”按钮"
```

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

### 3.2 属性白名单

- 全局：`id`、`class`、`lang`、`xml:lang`、`epub:type`、`dir`、`title`。
- `a`：`href`。`img`：`src`、`alt`、`width`、`height`。`th`/`td`：`colspan`、`rowspan`、`scope`、`headers`。`ol`：`start`、`reversed`、`type`。`li`：`value`。`time`：`datetime`。`blockquote`/`q`：`cite`。`col`/`colgroup`：`span`。
- 禁止 `style`。

## 4. 语义词表

### 4.1 `epub:type`

| 位置 | 允许值 |
| --- | --- |
| 顶层 `section`（文档类型） | `titlepage` `halftitlepage` `copyright-page` `dedication` `epigraph` `foreword` `preface` `introduction` `prologue` `acknowledgments` `contributors` `part` `chapter` `conclusion` `epilogue` `afterword` `appendix` `glossary` `bibliography` `endnotes` `index` `colophon` |
| 嵌套 `section` | `subchapter` 或不写 |
| `body` | `frontmatter` `bodymatter` `backmatter` |
| `aside` | `sidebar` `tip` `notice` `pullquote` `footnote` `endnote` |
| `section`/`div`/`aside` | `example` |
| `blockquote` | `epigraph` `pullquote` |
| `a` | `noteref` |
| `span` | `pagebreak` `subtitle` `credit` |
| `p` | `subtitle` `credit` |
| 索引（只在 `index` 文档内） | `index-entry-list` `index-entry` `index-term` `index-locator` `index-locator-range` `index-locator-list` `index-xref-preferred` `index-xref-related` `index-group` `index-headnotes` |

有标准词时必须用 `epub:type`，不得用类名替代。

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

- 书籍专属扩展类名必须以 `x-<书名缩写>-` 开头，并在 book.toml 的 `extensions` 中说明含义。
- `sbp-autospace` 是构建器专用类名，源文件中不得出现。

## 5. 结构

- 每个 `section` 的第一个元素子节点必须是标题，或是包含标题的 `header`。`copyright-page`、`dedication`、`epigraph`、`colophon`、`halftitlepage` 可以没有标题。
- 标题级别必须等于 `section` 的嵌套深度：顶层 `section` 用 `h1`，下一层用 `h2`，依此类推，最深 `h4`。
- 一个 `section` 只有一个自己的标题。`aside`、`figure`、`blockquote`、`table` 内的标题不计入文档大纲，也不进入导航。
- `id` 在文档内唯一；所有内部链接必须指向存在的文档和锚点。
- `header` 内可以有 `p.sbp-byline`、`p.sbp-affiliation`、`p[epub:type=subtitle]`。

## 6. 图、表、公式、代码

- `img` 必须有 `alt` 属性。有可靠图注时 `alt` 可以重复图注要点；纯装饰图用空 `alt`。
- `figure` 最多一个 `figcaption`，且必须是第一个或最后一个子元素。
- `table` 的 `caption` 必须是第一个子元素；表头单元格用 `th`。
- 公式用 MathML；转换失败时在 `code` 中保留 LaTeX 原文。
- 代码块用 `pre` > `code`，保留原样字符。

## 7. 注释与页码

- 注号：`a[epub:type=noteref]`，`href` 指向本文档或 `endnotes` 文档中的注释。
- 注释：`aside[epub:type=footnote]` 或 `aside[epub:type=endnote]`（尾注也可以是 `endnotes` 文档内的 `li`）。每条注释至少被一个注号引用。
- 注释内容可以以原注号开头（纯文本、`sup` 或 `span.sbp-num`），不得有指回正文的链接。
- 页码锚点：空的 `span[epub:type=pagebreak]`，带 `id` 和 `title`（原书页码），正文中不可见。
- 正文不得出现制作控件：“本页注”“返回正文”“回到正文”“返回注号”“原页对照”等文字链接、指向原件页面的链接、批量包裹图片或段落的跳转链接。

## 8. 中文排版层（L2）

只对 `lang` 为 `zh*` 的文本检查；`code`、`pre`、`kbd`、`samp`、`a[href]` 的网址文字除外。

- 中文与西文、数字之间不写空格；中文标点前后不写空格。间距由构建器按目标生成。
- 中文语境中使用全角标点：`，；：？！（）`。
- 引号使用 `“”‘’`（或按书统一为 `「」『』`），不用直引号。
- 省略号用 `……`，破折号用 `——`。
- 不把斜体作为中文的唯一强调手段；`em`/`i` 的中文显示方式由主题决定（着重号、换字体或加粗）。

## 9. 一致性等级与规则表

| 等级 | 范围 |
| --- | --- |
| L0 | XML 良构、epubcheck 通过（打包后） |
| L1 | 第 1–7 节 |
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
| SBP-DOC-001 | 0 | error | XML 不良构 |
| SBP-DOC-002 | 1 | error | 根元素、命名空间或 `lang` 不符合要求 |
| SBP-DOC-003 | 1 | error | `head` 含有 `meta`、`title` 以外的元素 |
| SBP-DOC-004 | 1 | error | `body` 不是恰好一个顶层 `section` |
| SBP-DOC-005 | 1 | error | 顶层 `section` 缺少文档类型或类型不在词表中 |
| SBP-ELM-001 | 1 | error | 元素不在白名单中 |
| SBP-ELM-002 | 1 | error | 使用 `style` 属性 |
| SBP-ELM-003 | 1 | error | 属性不在白名单中 |
| SBP-ELM-004 | 1 | error | 类名不在 SBP 词表中，也不是 `x-` 扩展 |
| SBP-ELM-005 | 1 | error | 无语义的 `div`/`span` 包装 |
| SBP-ELM-006 | 1 | error | 源文件中出现 `role` 或 `aria-*` |
| SBP-ELM-007 | 1 | warning | 空段落或只有空白的块元素 |
| SBP-ELM-008 | 1 | error | `br` 出现在允许位置之外 |
| SBP-ELM-009 | 1 | error | `epub:type` 值不在词表中或用在错误的元素上 |
| SBP-ELM-010 | 1 | error | 源文件中出现构建器专用类名 `sbp-autospace` |
| SBP-STR-001 | 1 | error | `section` 的第一个元素不是标题 |
| SBP-STR-002 | 1 | error | 标题级别与 `section` 嵌套深度不一致 |
| SBP-STR-003 | 1 | error | 一个 `section` 有多个自己的标题 |
| SBP-STR-004 | 1 | error | `id` 重复 |
| SBP-STR-005 | 1 | error | 内部链接指向不存在的文档或锚点 |
| SBP-STR-006 | 1 | warning | `aside` 没有 `epub:type` |
| SBP-FIG-001 | 1 | error | `img` 缺少 `alt` 属性 |
| SBP-FIG-002 | 1 | error | `figcaption` 多于一个或位置错误 |
| SBP-FIG-003 | 1 | error | `caption` 不是 `table` 的第一个子元素 |
| SBP-FIG-004 | 1 | warning | `figure` 中没有图片、表格、公式或代码 |
| SBP-NOTE-001 | 1 | error | 注号不是 `a`，或指向的不是注释 |
| SBP-NOTE-002 | 1 | error | 注释没有被任何注号引用 |
| SBP-NOTE-003 | 1 | error | 注释中有指回正文的链接 |
| SBP-CTL-001 | 1 | error | 正文中出现制作控件文字 |
| SBP-CTL-002 | 1 | error | `pagebreak` 不为空，或缺少 `id`/`title` |
| SBP-CTL-003 | 1 | error | 链接指向原件页面（PDF 页码等） |
| SBP-ZH-001 | 2 | error | 中文与西文、数字之间或中文标点两侧有空格 |
| SBP-ZH-002 | 2 | warning | 中文语境中使用半角标点 |
| SBP-ZH-003 | 2 | warning | 中文语境中使用直引号 |
| SBP-ZH-004 | 2 | warning | 省略号、破折号写法不规范 |

## 10. 构建器生成的内容

下列内容由构建器根据源文件生成，源文件不得手写，以保证单一来源：

| 内容 | 生成依据 |
| --- | --- |
| DPUB-ARIA `role` | `epub:type`（`doc-endnote` 已废弃，尾注不加角色） |
| EPUB 导航文档（toc） | 各文档的标题；`h1` 为一级，`h2` 为二级；有 `sbp-num` 时显示在标题前 |
| 页码表（page-list） | `span[epub:type=pagebreak]` 的 `title` |
| landmarks | 第一个正文类型的文档 |
| 中西文间距 | HTML：CSS `text-autospace`；EPUB：在边界插入 `span.sbp-autospace`（内含 U+2005），并关闭 `text-autospace` 以免重复 |
| 无障碍元数据 | `accessMode`、`accessibilityFeature`（结构导航、目录、阅读顺序、有页码时加页码导航）、`accessibilityHazard`、`accessibilitySummary` |
| 样式表链接、图片懒加载等 | 主题与输出格式 |

## 11. 修订记录

- v0.4（2026-11-28）：增加 `sbp-indent-1`～`3`；book.toml 增加 `date`、`original_title`、`privacy`、`extensions`；新增第 10 节；“↩”计入制作控件（SBP-CTL-001）。
- v0.3（2026-11-28）：首个编号规则版本，41 条规则。

