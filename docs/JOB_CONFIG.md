# 任务配置 `jobs/<id>.toml`

每本书一个任务配置，记“这是什么任务、原件在哪、走哪条路线、成品去哪、原书是谁”。写进成品的编目与展示信息（简介、主题、分类、丛书、封面、主题扩展）在映射表 `jobs/<id>.sbp-map.toml` 的 `[book]`。校验：

```
python scripts/book_job.py check [jobs/<id>.toml ...]      # 不给文件时检查全部；有 error 时退出码 1
python scripts/book_job.py migrate [jobs/<id>.toml ...] --apply   # 把旧键名改成现行键名（保留注释）
```

所有入口脚本经 `book_job.load()` 读取任务配置；读取时旧键名自动映射，所以旧文件不改也能用，但新建和修改的配置一律用现行键名。

## 新建

收到原件后运行 `python scripts/new_job.py <原件> --id <id> --title <成品书名> [--author … --original-title … --isbn … --publisher … --published …] [--translate]`，先看计划，再加 `--apply`。脚本建任务目录，用 `archive_sources.py` 归档原件，判断 PDF 有无文字层，按下表选路线，写出任务配置和制作记录，并运行校验。其余键（`short_title`、`original_date`、`selfmade_name` 等）按模板手补。

## 模板

```toml
id = "faber-adult-piano-1"                     # 与文件名一致；work/<id>/
title = "成人钢琴启蒙全能教程 第 1 册（个人学习中译稿）"   # 成品书名，也用于成品文件名
short_title = "…"                              # 可选：成品文件名用短名
language = "zh-CN"                             # 成品语言
privacy = "personal"                           # personal（个人学习，不公开）| public-domain
cover_page = 1                                 # 可选，PDF 路线：取第几页作封面（默认 1）
cover_xref = 8                                 # 可选，PDF 路线：改取 PDF 内嵌的这张图作封面（电子书转出的 PDF 把封面切到几页时）

# 原书身份（写进成品 OPF 与书目信息页）
author = "Nancy Faber, Randall Faber"
translator = "…"                               # 可选：原书译者（中文译本）
original_title = "Adult Piano Adventures All-in-One Piano Course Book 1"   # 外文书
isbn = "9781616773021"                         # 归档原件那一版的 ISBN
publisher = "Faber Piano Adventures / Hal Leonard"
published = "2016"                             # 归档原件那一版的出版日期
original_date = "2001"                         # 作品首次出版
edition = "…"                                  # 可选

[source]                                       # 归档原件（SOURCE_ARCHIVE）
pdf = "work/faber-adult-piano-1/sources/<文件>.pdf"   # 或 epub = "…"；相对路径、正斜杠，位于 work/<id>/sources/
sha256 = "…"
bytes = 47906339
pages = 185
kind = "scan_only"                             # 简述，例：scan_only、text_layer、publisher_epub
text_layer = false                             # PDF 必写：false 时 parse_book 用 OCR
received_from = 'D:\Downloads\<文件>.pdf'       # 用户给的原始位置，只作记录

[processing]
route = "layout"                               # epub | epub-translation | layout | score | sbp-reconvert
translator = "Claude 直接读译：主会话译样章，其余由同模型子代理分批"   # 英文书；如实写
remote_upload = false
deliver = true                                 # false：测试样书，不交付、不建书库链接
regress = true                                 # false：不进 SBP 回归（sbp_regress.py），须在制作记录写明原因

[paths]
work = "work/faber-adult-piano-1"
html = "work/faber-adult-piano-1/exports/html-front/index.html"
publish_epub = "D:/text/BookInbox/<书名>--<作者>.epub"
selfmade_name = "<书名>.epub"                  # 可选：Selfmade 中 EPUB 链接名
selfmade_html_name = "<书名>（HTML）"           # 可选：Selfmade 中 HTML 快捷方式名
koodo_key = "<Koodo 书号>"                     # 首次入库后登记：每次交付按此书号修订 Koodo（DELIVERY.md）

[sbp]
source = "work/faber-adult-piano-1/source"
input = "work/sbp-<id>/sources/<文件>.epub"     # 仅 sbp-reconvert：作为输入的已交付 EPUB 归档副本
front = "work/<id>/editing/front.html"         # 可选：HTML 首页附加内容
```

前端专用的表照常放在任务配置里：`[epub]`（epub_extract 的 `skip_files`、`preserve_files`）、`[score]`（SCORE_BOOKS）。

## 路线

| route | 输入 | 前端 | 重新转换（回归用） |
| --- | --- | --- | --- |
| `epub` | 出版社 EPUB，中文或不译 | — | `sbp_from_epub.py <source.epub> --id <SBP 目录名>` |
| `epub-translation` | 出版社 EPUB，英文 | `epub_extract` → 译写 → `unit_translation import` | `sbp_from_job.py --job` |
| `layout` | PDF | `parse_book` → `layout_pages` → 页片段 | `layout_assemble.py --job` → `sbp_from_xhtml.py --job` |
| `score` | 扫描乐谱书 | `score_pages` → `score_book` | `sbp_from_xhtml.py --job` |
| `sbp-reconvert` | 本工程以前交付的 EPUB | — | `sbp_from_epub.py <sbp.input> --id <SBP 目录名>` |

## 规则

- **一处来源**：书名、作者、出版社、日期、ISBN、隐私只写在任务配置。`layout`、`score`、`epub-translation` 路线由转换器从任务配置写进成品，映射表 `[book]` 不重复这些键（校验会提示）。`epub`、`sbp-reconvert` 路线以原 EPUB 的 OPF 为准，映射表 `[book]` 只写需要覆盖或补充的项。
- **路径**：工程内路径一律相对工程根目录、正斜杠；只有工程外的位置（BookInbox、用户给的原件）写绝对路径。
- **原件**：`[source]` 指向 `work/<id>/sources/` 中的归档副本，不指向下载目录或书库。
- **状态与结果**：不写进任务配置。制作过程、检查结果、交付记录写 `work/<id>/review/production-record.md`（TASK_LAYOUT）。旧任务的 `[quality]` 已在 2026-12-02 迁入各书的制作记录，校验器对新出现的 `[quality]` 给出警告。
- **其他键**：旧任务里的 `[bibliography]`、`[library]` 与 `[paths]` 中的历史路径（`units`、`translations` 等）保留原样，校验只作提示。

## 旧键名

| 旧 | 现行 |
| --- | --- |
| `original_isbn` | `isbn` |
| `[paths] work_dir`（绝对路径） | `[paths] work`（相对路径） |
| `[source] original_pdf`、`original_path` | `[source] received_from` |
| `privacy = "personal_study_only"` | `privacy = "personal"` |
| `[processing] route`（描述文字） | `[processing] route_note`；`route` 只取上表的值 |
