# PDF 书：版面链（页包 → 页片段 → SBP）

本文件说明 PDF 原件（扫描件或文字层，正文书、教材、图文混排）怎样变成 SBP 源。首例：Faber《成人钢琴启蒙全能教程》第 1、2 册（2026-12-01，386 页，图文混排的英文教材，全文中译）。内容规则仍按 [SBP_SPEC](SBP_SPEC.md)，转换与构建按 [SBP_PIPELINE](SBP_PIPELINE.md)，译写按 [TRANSLATION_WORKFLOW](TRANSLATION_WORKFLOW.md)。

## 1. 何时走这条链

- 原件是 PDF，不论有无文字层，不论正文为主还是图文混排。
- 例外：谱例为主、按编号切图的扫描乐谱书走 [SCORE_BOOKS](SCORE_BOOKS.md)；出版社 EPUB 走 SBP_PIPELINE 的 EPUB 前端。
- 中文书同样走这条链，页片段照录原文（不译），不产生翻译记录。

## 2. 流程

```
原件归档（work/<id>/sources/，SOURCE_ARCHIVE）→ jobs/<id>.toml（JOB_CONFIG）
  → parse_book.py --job            MinerU 版面块，全书        extraction/mineru/pages-NNNN-MMMM.middle.json
  → layout_pages.py --job --pages  页包                       extraction/pages/pNNN/
  → 逐页阅读并写页片段（主会话样章，同模型子代理分批）        editing/pages/pNNN.xhtml
  → layout_assemble.py --check     块覆盖校验（每批都跑，直到 0 problems）
  → layout_mark_english.py         中文里带 ! ? 的英文提示语标 lang（按需）
  → layout_assemble.py             拼装文档 + 翻译来源记录     extraction/xhtml/、editing/translation-records.jsonl
  → sbp_from_xhtml.py --job        SBP 源                     source/
  → sbp_lint.py → sbp_render_review.mjs → 目视复核 → 修片段，重跑拼装与转换
  → sbp_deliver.py --job --apply
```

| 命令 | 用途 |
| --- | --- |
| `python scripts/parse_book.py --job jobs/<id>.toml` | 全书版面解析；可重跑，已完成的段跳过；扫描件 OCR、文字层直接取字（`[source] text_layer`） |
| `python scripts/layout_pages.py --job jobs/<id>.toml --pages 1-28` | 页包：`page.jpg`（提亮的原页）、`overlay.jpg`（编号块框）、`blocks.json/txt`、`crops/` |
| `python scripts/layout_assemble.py --job jobs/<id>.toml --check [--pages A-B]` | 只校验覆盖 |
| `python scripts/layout_assemble.py --job jobs/<id>.toml` | 拼装全部页片段 |
| `python scripts/layout_mark_english.py work/<id>/editing/pages [--dry-run]` | 标注中文里的英文提示语 |
| `python scripts/sbp_from_xhtml.py --job jobs/<id>.toml` | 中间 XHTML → SBP；映射表 `jobs/<id>.sbp-map.toml` 照常生效 |
| `node scripts/sbp_render_review.mjs work/<id>` | 复核图 `review/render/`，`manifest.json` 记录每张图覆盖的印刷页 |

## 3. 页片段

正式定义在 `scripts/layout_assemble.py` 文件头。要点：

```xml
<page xmlns:epub="http://www.idpf.org/2007/ops" pdf="13" printed="12" producer="claude_main_session"
      drop="x01 x02 t07" why="t07: text inside i02">
  <h2 data-src="t01">节奏</h2>
  <p data-src="t02 t03">……</p>
  <figure data-src="i01"><img src="i01" alt="……"/><figcaption>……</figcaption></figure>
  <p data-cont="" data-src="t08">（接上页的段落）……</p>
</page>
```

- **覆盖**：本页每个块编号（t 文字、i 图、x 页眉页脚）恰好出现一次，在 `data-src` 或 `drop` 中。`--check` 不过不拼装。
- **补读**：OCR 漏检或识读错的文字，按原页写进 `data-en="原文"`，翻译记录以它为原文。
- **裁切**：`img src="crop:x0,y0,x1,y1"`（0–1 页面坐标）重裁；图块的宽度按原页比例自动写入。
- **遮盖**：`img data-mask="x0,y0,x1,y1;…"`（0–1 页面坐标）在裁切前用周围的纸色盖住这些区域。用于与谱例或插图同高、矩形裁切分不开的文字（曲名、副标题、署名）：裁切放宽到包住整个谱例与速度词，再遮掉这些文字。被遮的文字已在正文或图注中出现。
- **跨页**：页首的段落、列表、表格接上页时加 `data-cont`，拼装时并入上一页最后一个同类元素，页码锚点留在合并后的元素里。
- **文档切分**：每个 `h1`（或含 h1 的 header）开始一个新文档。
- **印刷页码**：`printed` 生成不可见的页码锚点 `span#page-N[epub:type=pagebreak]`；正文里“见第 N 页”在 SBP 转换时链接到它（SBP_PIPELINE 的 `page_refs`）。
- `producer`：主会话 `claude_main_session`，子代理 `claude_same_model_subagent`。

## 4. 翻译来源记录

`layout_assemble.py` 写 `editing/translation-records.jsonl`，每行一个元素：

```json
{"page": 13, "ids": ["t02", "t03"], "source": "English as printed", "source_sha256": "…", "translation": "中文", "producer": "claude_same_model_subagent"}
```

`ids` 为 `["page-read"]` 表示原文由读页补写（`data-en`）。这是 TRANSLATION_WORKFLOW 的第三种记录格式，与 `unit_translation`（EPUB 单元）并列。

## 5. 分工与批次

- 主会话：看原件定路线，做样章（含最复杂的页型），定书名、术语表 `editing/glossary.md`、主题扩展，写本书的译写须知。
- 译写须知：复制 `templates/layout-translator-brief.md` 到 `editing/TRANSLATOR_BRIEF.md`，补本书约定（页码换算、结构约定、图内文字处理、术语）。子代理只读须知、术语表、样章片段和自己负责的页包。
- 批次：按单元或约 15–20 页一批，一次交给一个同模型子代理。每批回报页范围、`--check` 结果、笔记 `editing/notes/pA-B.md` 和待决事项；主会话审阅并抽查原页，统一术语后再拼装。
- 复核：复核图按约 10 个文档一组交给复核子代理，对照原页逐张检查，结果写 `review/visual-qa-*.json`；主会话按报告修片段、重建，并核对子代理留下的项。

## 6. 版面与主题

- 图文混排的书通常需要主题扩展 `templates/sbp-theme/ext/<名>.css`（`[book] theme_ext`），例如成对小图并排 `x-fpa-row`、栏目框、词典固定列宽。
- 图宽按原页比例写入（`PAGE_PX`），避免小图撑满栏宽。
- 图内的教学文字在图注里给“图中文字：”译文，英文原样放进 `data-en`。
- 版权保护的歌词不在 alt、图注、笔记中抄录（alt 写“配有歌词”）；整句英文歌词会触发内容过滤，使子代理中断。

## 7. 经验（首例）

- MinerU 常漏：照片下的短说明、栏目图标旁的文字、二重奏标题、右对齐的曲名与署名、斜体提示。片段作者必须逐页看 `overlay.jpg` 找漏检，这是最常见的错误来源。
- MinerU 的 `page_idx` 是全书页序，分段解析时不能按段内序号对页（`layout_pages.py` 已处理）。
- 第一轮复核的问题多数是裁切（带进标题、切掉小节号或速度词、残留相邻署名），按 `crop:` 重裁；标题或署名与谱例同高时加 `data-mask`。
- 扫描底色偏灰的书，页包与切图统一提亮为白底。
- 两册各约 190 页、3 万词：全书译写约 9–10 批子代理，复核两组，交付前问题约 100 处，修九成，剩余的小瑕疵写进制作记录。
