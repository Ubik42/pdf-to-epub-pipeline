# 制作记录：Rig It Right!：Maya 动画绑定概念（第3版）

本文件是本书唯一的状态与过程记录（docs/TASK_LAYOUT.md）。任务配置 `jobs/rig-it-right-3-zh.toml`，路线 `sbp-reconvert`（docs/JOB_CONFIG.md）。

## 当前交付

- 日期：2026-11-29
- SBP 源：`work/sbp-rig-it-right-3-zh/source`
- lint：合计：0 error，4 warning
- epubcheck：{'fatal': 0, 'error': 0, 'warning': 0}
- EPUB：`D:\text\BookInbox\Rig It Right!：Maya 动画绑定概念（第3版）--Tina OHailey--中译校对稿.epub`
- HTML：`D:/Text/_tools/ebook-workbench/work/rig-it-right-3-zh/exports/html-front`

## 历史状态记录（原 jobs/rig-it-right-3-zh.status.md，2026-12-02 迁入）

## Rig It Right! 第3版中译 EPUB 状态

### 当前交付：全书直接读译完成（2026-09-30）

- 当前助手完整读译书前部分、第1至20章、后记与索引；source-001至057全部提交，2,977/2,977单元覆盖，余0。版权、出版信息保留原文，代码和图像保持原件。最终版不再以历史机译补未译章节。
- 使用原PDF原生文本、字体和坐标，不做OCR；中文按Humanizer-zh润色。原书技术矛盾以明确译校注区分，未冒充Maya实测修正。历史Qwen初稿/模型校订记录独立保留，不能追溯性地标成助手直接翻译。
- 连续重排29个阅读文档、230目录项、244插图、815个计数列表项、10代码块、413源页入口、3处双向脚注。Part与首章合并，红色分级编号标题，正文不统一首行缩进；语义列表适度缩进、长图注左对齐、短图注居中。步骤拆句续接保留全部原文ID。
- 最终文件：`work/rig-it-right-3-zh/direct-revision-complete.epub`。EPUBCheck 5.4.0：0错误、0警告；本地链接无断链，9项排版回归通过。最终文字规则审计33项提示已逐项核对，无遗漏提示；提示来自等义中文数词、明示译校注、双语索引及英文复数转中文表达。
- 已更新既有BookInbox及Koodo两个副本，书目键1790706773921、1790706774649和笔记保留；Selfmade软链接仍指向同一BookInbox路径。25,148,037字节，MD5 `50d2b7b7237996a344569f7e3e52dd90`。旧文件、数据库和缓存备份：`work/rig-it-right-3-zh/local-backup-20260930-163313`。未触发云同步、公开上传或Git推送。
- 本轮目视抽查第17章模拟双页、第18章窄屏及索引，并与原PDF第350页对照；不声称逐屏验收全部重排页面。未执行Maya操作、未完成Koodo GUI实机验收。Koodo原阅读标签需关闭重开，若仍为旧内容则重启阅读器。
- 这是个人学习用AI直接译写校对版，非正式中文出版物、非出版审定。下面记录为已被本次交付取代的历史版本。

### 历史版本记录

### DOI阅读清理

已从阅读正文省略引言及20章开头的21行独立DOI，只保留版权页整书DOI；原始文本、译文记录、元数据和学习资料链接不变。重新构建、链接检查和EPUBCheck通过，并已替换BookInbox及两个Koodo本地副本。新版25,174,090字节，MD5 `a60af271957081d7d03aaba530dde1ba`；上一版备份 `work/rig-it-right-3-zh/local-backup-20260930-114558`，未触发云同步。

### 标题与Part版面更新

三个Part与对应首章共用阅读文档，不再独立占一页；总共29个章节/书前部分。采用源PDF深红色 `#AF1E23`，恢复60个原先未进入书签的小标题（包括与正文共块的Hierarchy），按章内层级加入如6.4和6.4.1的编号，正文/目录/书签共用标题，目录230项。RULES COVERED、脚注标题、Part不加小节编号。窄屏与双栏渲染检查完成，EPUBCheck无错误警告，本地链接无断链；保留413个原页入口、244处插图和3处脚注。已再次替换既有BookInbox及两个Koodo文件，上一版单独备份，云端不同步。下方32节/170目录及旧校验值为上一版记录。

### 2026-09-30 修订交付（取代下方旧记录）

旧逐页稿已退回并重新整理。仅修改本书，混音指南未动。

- 使用原 PDF 原生文本、字体和坐标，不做 OCR。完整本地 AI 英中对照编辑2,977文字单元，并进行全覆盖语义对应检查；主编辑另核全部标题、人工修订及模型确认修改。
- 32个连续章节/书前部分，170条目录、413源页锚点、244处插图、812列表项、10代码块、3处双向脚注链接。图注居中、菜单文件名加粗、正文左对齐、索引缩进。不强制屏幕分页对应PDF。
- 修正正文错入标题、重复夹带脚本、否定颠倒、轴向、文件引用、Dual Quaternion、Peel Heel、behind空间关系等。代码只校订排版，未在Maya执行。
- 最终全覆盖文字审计0项异常，全部本地链接无断链，EPUBCheck无错误警告。宽窄屏渲染已检查；未声称以Koodo GUI翻完所有页面。
- 本地既有路径与两个Koodo书目键保留，两个EPUB副本已替换。25,169,860字节，MD5 `fbfd91826375a845f4cb78fccebb240f`。笔记不动，旧EPUB、解析缓存和SQLite在私有 `work/rig-it-right-3-zh/local-backup-20260930-081106` 备份。旧阅读标签需关闭重开，不触发云端同步。

这是全书AI对照精修和疑点校勘后的个人学习版，不等于逐字人工出版审定。原始数据、旧译稿及旧版保留，不公开上传。

### 旧交付历史（已被以上修订取代）

- 源书：Tina O'Hailey，*Rig It Right! Maya Animation Rigging Concepts*，CRC Press，2024，第3版；PDF 413 页、26,064,229 字节，SHA-256 `6e4299993f2b4c9f39531b6117f38295144becfab8c5f4a69023ad54188723d9`。
- 路线：原生文本层逐页提取；本机离线模型逐块中译；保留原文、译文、人工校改和源页坐标。图片保持原书，Maya 界面与代码名称保持英文。
- 覆盖：2,083/2,083 个正文文本块和 170/170 条原书书签已有译文；244 个图像块、413 个 XHTML 页面与 413 个 PDF 页码入口齐全。第 338 页代码版面在源 PDF 中就有压叠，另附原页图作对照。
- 自动质量检查：无缺失译块或书签；相邻译文重复片段候选 0。数字差异提示 12 处，经核对为英文数字转中文数词或 `100%` 改成“百分之百/完全”；漏掉的图 5.1 引用、步骤 4 和脚注编号 1 已另行补回。
- 样页：对照原 PDF 与渲染页检查了第 1、8、32、50–51、124、250、338、390 页等代表页；修正了前期带上下文翻译造成的步骤重复，前 121 页已整体重译。图注居中、同页邻接图注绑定、步骤分行、章节号与章名合并显示。
- EPUBCheck 5.4.0：0 fatal、0 error、0 warning；封面、目录 170 链接、page-list 413 链接、图片和 XHTML 资源完整。
- 本机校对稿：`D:\text\BookInbox\Rig It Right!：Maya 动画绑定概念（第3版）--Tina OHailey--中译校对稿.epub`。仅供个人阅读，不公开分发。

仍需完成：全书逐段术语和语义校订、所有代码/菜单/图中英文的针对性核对，以及 Koodo 实机打开、字号与跳转抽查。当前文件是可阅读的中译校对稿，不是宣称全文已经人工审定的最终版。Koodo 云端同步不由此工程自动触发。

## 任务配置中的历史检查结果（原 [quality]，2026-12-02 迁入）

```toml
[quality]
status = "direct_translation_complete_local_delivered_reader_smoke_pending"
text_units_edited = 2977
source_page_anchors = 413
reader_sections = 29
toc_entries = 230
part_title_shares_first_chapter = true
heading_color = "#AF1E23"
numbered_section_headings = true
publication_grade_human_review = false
require_all_logical_units_edited = true
require_all_blocks_translated = true
require_epubcheck = true
require_manual_sample_pages = true
require_reader_smoke_test = true
```

## 2026-12-02 交付（sbp_deliver.py）

连续编号段落转为有序列表（映射表 options.numbered_to_list）。

- SBP 源：`work/sbp-rig-it-right-3-zh/source`
- lint：合计：0 error，4 warning
- epubcheck：0 fatal、0 error、0 warning
- HTML：`work/rig-it-right-3-zh/exports/html-front`
- EPUB：`D:\text\BookInbox\Rig It Right!：Maya 动画绑定概念（第3版）--Tina OHailey--中译校对稿.epub`
- Selfmade：unchanged、unchanged
- Koodo：书号 1790706774649 已修订为本次 EPUB
- 旧成品备份：`work/rig-it-right-3-zh/archive/pre-sbp-2026-12-02`

## 2026-12-02 书库合并

一本书只留一条书目和一个 Koodo 阅读入口，入口为本书成品（obsidian-book-library）。书名改为「Rig It Right!（第3版·个人学习中译稿）」；英文原版 PDF 的 Koodo 书号 1791095319470 已移入回收站，原件留在 sources/。
