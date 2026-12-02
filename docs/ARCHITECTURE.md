# 工程入口与制作路线

本工程把用户提供的本地文档（PDF、EPUB 等）制作成可读、可追溯的阅读版。**默认同时输出 HTML 阅读版和 EPUB**，两者从同一份 SBP 语义源构建；用户明确只要一种时才只出一种。每本书共用原件、提取内容和修订依据，各输出格式使用各自的外壳和打包方式。

## 制作链：不同前端，同一后段

每本书只走一条前端，把原件变成 SBP 语义源；之后所有书走同一后段。

```
原件归档（archive_sources.py）→ 新建任务（jobs/<id>.toml，book_job.py 校验）
  → 前端（按输入类型选一条，见下表）→ SBP 语义源 work/<id>/source/
  → sbp_lint.py（0 error）→ 目视复核（sbp_render_review.mjs）
  → sbp_deliver.py --apply（HTML + EPUB、epubcheck、BookInbox、Selfmade 链接、交付记录）
  → （用户指定时）发布
```

| 输入 | 前端 | 阅读与译写的产物 | 翻译来源记录 | 进入 SBP | 标准 |
| --- | --- | --- | --- | --- | --- |
| 出版社 EPUB，中文 | — | 映射表规则 | — | `sbp_from_epub.py` | SBP_PIPELINE |
| 出版社 EPUB，英文 | `epub_extract.py` → 逐单元译写 → `unit_translation.py import` | `editing/translated/*.json` | 同左（每单元的原文与译文） | `sbp_from_job.py` | SBP_PIPELINE、TRANSLATION_WORKFLOW |
| PDF（文字层或扫描；正文书、教材、图文混排） | `parse_book.py --job`（MinerU 版面块）→ `layout_pages.py` 页包 → 逐页阅读并写页片段 | `editing/pages/pNNN.xhtml` | `layout_assemble.py` 写 `editing/translation-records.jsonl` | `layout_assemble.py` → `sbp_from_xhtml.py` | LAYOUT_BOOKS |
| 扫描乐谱书（谱例为主、按编号切图） | `score_pages.py` → `score_book.py` | 中间 XHTML | —（中文书） | `sbp_from_xhtml.py` | SCORE_BOOKS |
| 本工程以前交付的 EPUB（重做为 SBP） | — | 映射表规则 | 沿用原任务记录 | `sbp_from_epub.py` | SBP_PIPELINE |

中文 PDF 走同一条版面链，页片段照录原文，不产生翻译记录。电子排版的乐谱 PDF（矢量）需要 MusicXML/MIDI 时，用 `D:\Music\_tools\score-omr` 识谱，不在本工程处理。

SBP 语义源（`work/<id>/source/`）是两种输出的唯一内容来源：内容问题在映射表、页片段或 SBP 源中修改，再重新构建，不在成品 HTML 或 EPUB 中修改。内容规则见 SBP_SPEC.md，展示规则见 PRESENTATION.md。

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
| 新建任务、写任务配置 | JOB_CONFIG.md；`scripts/new_job.py <原件> --id … --title … [--translate] --apply` 一步建目录、归档原件、写任务配置与制作记录 |
| 任务目录、制作记录、收尾 | TASK_LAYOUT.md |
| 提取、来源类型、版本和书目核对 | WORKFLOW.md |
| 阅读、内容修订与原页核对 | CONTENT_READING.md |
| 整理语义结构、转换为 SBP 源、lint | SBP_SPEC.md、SBP_PIPELINE.md |
| PDF 书（版面链：页包、页片段、拼装） | LAYOUT_BOOKS.md |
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

| 类别 | 入口 | 说明 |
| --- | --- | --- |
| 原件归档 | `archive_sources.py` | 所有书通用 |
| 任务配置 | `book_job.py`（`python scripts/book_job.py check [jobs/<id>.toml ...]`） | 读取与校验任务配置，所有入口脚本经它加载；规范见 JOB_CONFIG |
| PDF 版面解析 | `parse_book.py --job jobs/<id>.toml` | MinerU 版面块（middle_json），扫描件用 OCR，文字层直接取文字 |
| PDF 版面链 | `layout_pages.py`（页包）、`layout_assemble.py`（覆盖校验、拼装、翻译来源记录）、`layout_mark_english.py`（中文里的英文提示语标注 lang） | 见 LAYOUT_BOOKS；首例 Faber 成人钢琴教程 |
| 扫描乐谱书 | `score_pages.py`、`score_book.py`、`score_review.py` | 见 SCORE_BOOKS；首例《单声部视唱教程》 |
| EPUB 提取与译写 | `epub_extract.py`、`unit_translation.py` | 出版社 EPUB 的英文书 |
| SBP 前端 | `sbp_from_epub.py`（任意 EPUB）、`sbp_from_job.py`（EPUB 译稿）、`sbp_from_xhtml.py`（版面链与乐谱链的中间 XHTML）；库 `sbp_convert.py` | 映射表 `jobs/<id>.sbp-map.toml`，共用规则 `jobs/shared/`；见 SBP_PIPELINE |
| SBP 检查 | `sbp_lint.py`、`sbp_coverage.py`（EPUB 输入的文字覆盖） | |
| 目视复核图 | `node scripts/sbp_render_review.mjs work/<id>` | 桌面宽度逐屏渲染交付的 HTML，记录每张图覆盖的印刷页 |
| 构建与交付 | `sbp_build.py`（单独构建）、`sbp_deliver.py --job ... --apply`（交付） | 交付含备份、HTML、EPUB、epubcheck、BookInbox、Selfmade 链接、交付记录 |
| 回归 | `python scripts/sbp_regress.py [--build] [--only <id>…]`（`bash scripts/sbp_all.sh` 是它的包装）、`python -m unittest discover -s tests` | 回归从 jobs/*.toml 按路线收集全部 SBP 书（`regress = false` 的除外）；`tests/` 是现行链的小样例，旧链测试在 `tests/legacy/` |
| 任务目录整理 | `tidy_task_root.py` | 把任务根目录未被引用的零散文件归档 |
| 本地书库链接 | `sync_selfmade.py` | 由 `sbp_deliver.py` 调用；也可单独运行 |
| 公开仓库同步 | `sbp_sync_public.py` | 把规范、工具与公版映射表同步到公开仓库 |
| 发布（仅用户指定） | `publish_github_private.py`、`export_zhihu_draft.py` | 见 DELIVERY |

本机路径（书库目录、epubcheck、Java、Playwright）集中在 `config/local.toml`，脚本不写死。

`scripts/legacy/` 存放 SBP 之前的旧链（`native_book.py`、`agent_translation.py`、`build_html.py`、`build_epub.py`、`epub_to_html.py` 等）和单书适配器（`adler_*`、`mankiw_*`、`basic_music_*`、`sunbird_*`、`art_rigging*` 等）。它们只用于复查旧书的历史产物，新任务不使用；旧书重做一律经 `sbp_from_epub.py` 转为 SBP。确实需要专用处理时，先在通用入口加选项或映射表规则，不新建单书脚本。

## 状态记录

每本书的状态与过程只记在 `work/<id>/review/production-record.md`（格式见 TASK_LAYOUT）。任务状态按实际结果记录：原件就绪、已提取、阅读中、内容已核对、排版中、已验收、已交付、已发布。每种输出分别记录范围和检查结果。临时渲染、校验通过与完整阅读分别记录。历史模型稿保留真实来源；旧任务不能追溯标记为已满足新的全书要求。
