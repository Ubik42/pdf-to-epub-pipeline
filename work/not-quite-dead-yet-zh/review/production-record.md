# 制作记录：还没死透（个人学习中译稿）

本文件是本书唯一的状态与过程记录（docs/TASK_LAYOUT.md）。任务配置 `jobs/not-quite-dead-yet-zh.toml`，路线 `epub-translation`（docs/JOB_CONFIG.md）。

## 2026-12-02 立项

- 原件：`work/not-quite-dead-yet-zh/sources/Not Quite Dead Yet (Holly Jackson) (z-library.sk, 1lib.sk, z-lib.sk).epub`（来自 `D:\Downloads\Not Quite Dead Yet (Holly Jackson) (z-library.sk, 1lib.sk, z-lib.sk).epub`）
- 下一步：样章范围与阅读样式（docs/WORKFLOW.md）

## 2026-12-03 交付（sbp_deliver.py）

首次交付：全书中译（主会话第2章与第32章手写信，子代理其余各章），SBP 构建 HTML + EPUB

- SBP 源：`work/not-quite-dead-yet-zh/source`
- lint：合计：0 error，1 warning
- epubcheck：0 fatal、0 error、0 warning
- HTML：`work/not-quite-dead-yet-zh/exports/html-front`
- EPUB：`D:\text\BookInbox\还没死透（个人学习中译稿）--Holly Jackson.epub`
- Selfmade：created、created
- Koodo：未登记 koodo_key（未进 Koodo；新书按 ingest_book.py 入库）
- 旧成品备份：`work/not-quite-dead-yet-zh/archive/pre-sbp-2026-12-03`

## 2026-12-03 交付（sbp_deliver.py）

911 通话记录改为 x-nqdy-transcript（说话人不换行、无格线）

- SBP 源：`work/not-quite-dead-yet-zh/source`
- lint：合计：0 error，1 warning
- epubcheck：0 fatal、0 error、0 warning
- HTML：`work/not-quite-dead-yet-zh/exports/html-front`
- EPUB：`D:\text\BookInbox\还没死透（个人学习中译稿）--Holly Jackson.epub`
- Selfmade：unchanged、unchanged
- Koodo：未登记 koodo_key（未进 Koodo；新书按 ingest_book.py 入库）
- 旧成品备份：`work/not-quite-dead-yet-zh/archive/pre-sbp-2026-12-03`

## 2026-12-03 译写与复核小结

- 范围：全书 46 个文档（献词、8 个部名页、“还没……”、第1—33章、附录歌词、致谢、关于作者），5307 个单元全部译完并导入。版权页按原文保留。
- 分工：
  - 第2章 88 个单元由主会话（`claude_main_session`）译出，并写定术语表和译者说明。
  - 其余各章由 7 个同模型子代理（`claude_same_model_subagent`）译出，每章 check 均为 ok。第 7 批子代理被停止前已经写完全部分片，check 同样为 ok。
  - 第32章末尾 18 页手写信图片（p388–p405）没有切成翻译单元，信文只在第一页图片的英文 alt 里。这部分由主会话对照图片和 alt 全文译出，用 `[[insert]] html` 排成 7 段 blockquote，结构为称呼、正文、落款 `p.sbp-signature`。原图只有英文手迹，已删去。alt 里 “to his mom” 的 his 是笔误，应为 her。
- 主会话统一：
  - 亨利是 JJ 的弟弟（原文第11、15章 little brother）。改正了 4 处译反的称呼：chapter003-0080、023-0035、024-0053、033-0077。术语表已同步。
  - Pleasant Street 统一为“普莱森特街”。第11章首句的双关补注为“普莱森特（Pleasant，意为‘宜人’）街”。
  - Dr Mandrake’s 统一为“曼德雷克医生小酒馆”，Cedar Delight 统一为“雪松之悦”。
- 结构（`jobs/not-quite-dead-yet-zh.sbp-map.toml`）：
  - 部名页：星期为标题，日期为副标题。导航标题写成“星期五　10月31日”，用来区分两个星期五。lint 仍对 part001 和 part007 的 h1 重复给出 1 个 warning，这是原书结构，保留。
  - 章号改为“第N章”。
  - 段前留白的场景分隔用新动作 `break_before` 改为 `hr`。
  - 911 通话记录用 `table.x-nqdy-transcript`：说话人不换行，不画格线。
  - 删除线、下划线改为 `s`、`u`。
- 复核：
  - 160 张复核图里没有坏图，也没有溢出。
  - 主会话看过第1章通话记录（改样式前后各一次）和第32章信件页。
  - 主会话没有逐句读完子代理译出的章节，靠子代理回报的 notes 和以上统一检查来把关。

## 2026-12-03 交付（sbp_deliver.py）

下划线词（u_italic）改为 em.x-nqdy-underline，SBP 不收 u 元素

- SBP 源：`work/not-quite-dead-yet-zh/source`
- lint：合计：0 error，1 warning
- epubcheck：0 fatal、0 error、0 warning
- HTML：`work/not-quite-dead-yet-zh/exports/html-front`
- EPUB：`D:\text\BookInbox\还没死透（个人学习中译稿）--Holly Jackson.epub`
- Selfmade：unchanged、unchanged
- Koodo：未登记 koodo_key（未进 Koodo；新书按 ingest_book.py 入库）
- 旧成品备份：`work/not-quite-dead-yet-zh/archive/pre-sbp-2026-12-03`

## 2026-12-03 修正：下划线词

- 映射表原把 span.u_italic 改为 `u`，SBP 转换器把 `u` 当旧标签拆掉，下划线丢失。改为 `em.x-nqdy-underline`，novel 扩展加下划线样式；重新交付，epubcheck 0/0/0。
