# 工程入口与制作路线

本工程把用户提供的本地文档（PDF、EPUB 等）制作成可读、可追溯的阅读版。**默认同时输出 HTML 阅读版和 EPUB**，两者从同一份 SBP 语义源构建；用户明确只要一种时才只出一种。每本书共用原件、提取内容和修订依据，各输出格式使用各自的外壳和打包方式。

## 一条制作链

```
原件归档 → 提取 → 阅读与原页核对 → （英文书）直接译写 → 内容修订
        → SBP 语义源（转换 + lint + 文字覆盖） → HTML 阅读版 + EPUB（sbp_deliver.py）
        → 阅读验收 → 本地交付 → （用户指定时）发布
```

SBP 语义源（`work/<id>/source/`）是两种输出的唯一内容来源：内容问题在映射表或 SBP 源中修改，再重新构建，不在成品 HTML 或 EPUB 中修改。内容规则见 SBP_SPEC.md，展示规则见 PRESENTATION.md。

助手先用真实复杂内容制作一段样章，确认正文、插图、表格或谱例适合阅读，再扩展到整书。用户指定格式时按指定格式做；用户要求另一格式的试读时，保留已交付文件，独立制作试读版。

## 输出格式

| 格式 | 地位 | 何时使用 | 标准 |
| --- | --- | --- | --- |
| HTML 阅读版 | 默认 | 所有书 | HTML_READING.md |
| EPUB 3 | 默认 | 所有书；与 HTML 同一份 SBP 源 | EPUB_STYLE_STANDARD.md |
| 原始 PDF 对照 | 补充 | 版面本身就是内容（图解手册、乐谱）且重排会损失信息 | HTML_READING.md 的格式选择一节 |

## 按任务读哪份规则

| 当前任务 | 规则来源 |
| --- | --- |
| 接收主文件或补充文件 | SOURCE_ARCHIVE.md |
| 新建任务、整理目录或完成收尾 | TASK_LAYOUT.md |
| 提取、来源类型、版本和书目核对 | WORKFLOW.md |
| 阅读、内容修订与原页核对 | CONTENT_READING.md |
| 整理语义结构、转换为 SBP 源、lint | SBP_SPEC.md、SBP_PIPELINE.md |
| 扫描乐谱书（视唱、练习曲集：谱例按图片切分） | SCORE_BOOKS.md |
| 视觉方案、编辑约定（两种输出共用） | PRESENTATION.md |
| 英文译写 | TRANSLATION_WORKFLOW.md；中文书跳过 |
| HTML 外壳与验收 | HTML_READING.md |
| EPUB 打包与验收 | EPUB_STYLE_STANDARD.md |
| 本地交付（HTML + EPUB） | DELIVERY.md；`sbp_deliver.py` |
| 成品检查 | VISUAL_QA.md；只检查当前格式和范围 |
| 本地交付、GitHub 私有仓库、知乎草稿 | DELIVERY.md |
| 历史经验 | CASE_STUDIES.md（只作参考，不替代现行规则） |

助手按本轮工作加载对应文件，阶段转换时补读下一阶段文件。`CLAUDE.md` 约束行为，Skill 只定位工程；两者都不复制各标准全文。

## 目录与脚本

每本书的目录和保留规则见 TASK_LAYOUT。脚本在 `scripts/`，任务参数在 `jobs/<book_id>.toml`，公共模板在 `templates/`。

| 类别 | 现有入口 | 说明 |
| --- | --- | --- |
| 原件归档 | `archive_sources.py` | 所有书通用 |
| PDF 提取 | `native_book.py`（文本层）、`parse_book.py`（扫描件，MinerU） | 所有 PDF 书通用 |
| 杂志式版面扫描书 | `layout_pages.py`（MinerU middle_json → 页包：原页、块框叠加图、切图）、`layout_assemble.py`（逐页中文片段 → 块覆盖校验、拼装、翻译来源记录） | 图文混排的教材；`parse_book.py --format middle_json` 先出全书版面块；首例 Faber 成人钢琴教程 |
| 扫描乐谱书 | `score_pages.py`（谱线检测、编号）、`score_book.py`（编号计划、切图、文字）、`score_review.py`（复核图）、`sbp_from_xhtml.py`（中间 XHTML → SBP） | 见 SCORE_BOOKS；首例《单声部视唱教程》上下册 |
| EPUB/XHTML 提取 | `epub_extract.py --job jobs/<id>.toml` | 出版社语义化 EPUB，无需 OCR；首例为《电影与游戏制作管线基础》 |
| 直接译写 | `unit_translation.py`（XHTML 单元）、`agent_translation.py`（PDF 结构单元） | 只做来源与完整性校验，不调用模型 |
| HTML 构建（旧链） | `build_html.py` + `templates/html-book/` | 2026-11-28 以前的书；新书用 `sbp_build.py` |
| 已有 EPUB → HTML | `epub_to_html.py --epub ... --out work/<id>/exports/html-front` | 自制 EPUB 的快速转换：内容原样，书内 CSS 限定在 `.book` 下，套用 html-book 外壳；去掉旧 EPUB 的返回注号、本页注、原页对照页 |
| HTML 单页切章 | `adler_html_front.py` + `templates/html-reader/` | 谱例书的单页切章变体 |
| HTML 静态检查 | `html_qa.py` | 链接、残留英文、图注 |
| SBP 转换 | `sbp_from_epub.py`（任意 EPUB）、`sbp_from_job.py`（本工程译稿）；库 `sbp_convert.py` | 映射表 `jobs/<id>.sbp-map.toml`，共用规则 `jobs/shared/`；见 SBP_PIPELINE |
| SBP 检查与构建 | `sbp_lint.py`、`sbp_coverage.py`（文字覆盖）、`sbp_build.py`（HTML/EPUB，`--check` 跑 epubcheck） | 主题 `templates/sbp-theme/`，外壳 `html_shell.py` |
| SBP 交付 | `sbp_deliver.py --job jobs/<id>.toml --apply` | 读 `[sbp] source`；备份旧成品，构建 HTML 与 EPUB，epubcheck 通过才替换 BookInbox 成品 |
| SBP 回归 | `bash scripts/sbp_all.sh [build]` | 全部 SBP 书重转、lint（可选构建与 epubcheck） |
| EPUB 构建（旧链） | `build_epub.py` 与各书适配器 | 新书用 `sbp_build.py --format epub` |
| 任务目录整理 | `tidy_task_root.py` | 把任务根目录未被引用的零散文件归档 |
| 本地书库链接 | `sync_selfmade.py` | HTML 建指向 index.html 的 `.lnk` 快捷方式，EPUB 建文件符号链接 |
| 发布（仅用户指定） | `publish_github_private.py`、`export_zhihu_draft.py` | 见 DELIVERY |

带书名前缀的脚本（`adler_*`、`mankiw_*`、`basic_music_*`、`sunbird_*`、`art_rigging*`）是单书适配器。其中 `*_koodo_revision.mjs`、`*_reader_qa.mjs`、`*_live_reader.mjs`、`reader_smoke_*.mjs` 等通过 `koodo_sync_automation` 的隐藏 Koodo runtime 做 EPUB 阅读器验收与书库修订。新书先复用通用入口；确实需要专用处理时再建适配器，不为统一接口另建框架。

## 状态记录

任务状态按实际结果记录：原件就绪、已提取、阅读中、内容已核对、排版中、已验收、已交付、已发布。每种输出分别记录范围和检查结果。临时渲染、校验通过与完整阅读分别记录。历史模型稿保留真实来源；旧任务不能追溯标记为已满足新的全书要求。
