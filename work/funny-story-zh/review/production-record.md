# 制作记录：说来好笑（个人学习中译稿）

本文件是本书唯一的状态与过程记录（docs/TASK_LAYOUT.md）。任务配置 `jobs/funny-story-zh.toml`，路线 `epub-translation`（docs/JOB_CONFIG.md）。

## 2026-12-02 立项

- 原件：`work/funny-story-zh/sources/Funny Story (Emily Henry) (z-library.sk, 1lib.sk, z-lib.sk).epub`（来自 `D:\Downloads\Funny Story (Emily Henry) (z-library.sk, 1lib.sk, z-lib.sk).epub`）
- 下一步：样章范围与阅读样式（docs/WORKFLOW.md）

## 2026-12-03 交付（sbp_deliver.py）

首次交付：全书中译（主会话第1章，子代理其余各章），SBP 构建 HTML + EPUB

- SBP 源：`work/funny-story-zh/source`
- lint：合计：0 error，0 warning
- epubcheck：0 fatal、0 error、0 warning
- HTML：`work/funny-story-zh/exports/html-front`
- EPUB：`D:\text\BookInbox\说来好笑（个人学习中译稿）--Emily Henry.epub`
- Selfmade：created、created
- Koodo：未登记 koodo_key（未进 Koodo；新书按 ingest_book.py 入库）
- 旧成品备份：`work/funny-story-zh/archive/pre-sbp-2026-12-03`

## 2026-12-03 交付（sbp_deliver.py）

短信与群聊消息改用 x-fs-sms（无衬线、浅底），恢复原书的可见区分

- SBP 源：`work/funny-story-zh/source`
- lint：合计：0 error，0 warning
- epubcheck：0 fatal、0 error、0 warning
- HTML：`work/funny-story-zh/exports/html-front`
- EPUB：`D:\text\BookInbox\说来好笑（个人学习中译稿）--Emily Henry.epub`
- Selfmade：unchanged、unchanged
- Koodo：未登记 koodo_key（未进 Koodo；新书按 ingest_book.py 入库）
- 旧成品备份：`work/funny-story-zh/archive/pre-sbp-2026-12-03`

## 2026-12-03 译写与复核小结

- 范围：全书 41 个文档（献词、第1—38章、致谢、关于作者），5147 个单元全部译完并导入；版权页按原文保留（`sbp-original`）。封面、品牌页、作者其他作品、书评、书名页、企鹅关注页按 `[epub] skip_files` 不收。
- 分工：第1章 81 个单元由主会话（`claude_main_session`）译出，并写定术语表 `editing/glossary.md` 和译者说明 `editing/TRANSLATOR_BRIEF.md`。其余各章由 7 个同模型子代理（`claude_same_model_subagent`）按章分批译出，每章 `unit_translation.py check` 均为 ok，再由子代理对照原文回读。
- 主会话统一：
  - we-girl 与 wee lass 的双关，第16、30章统一为“们”女孩 / “闷”；
  - Whiny Babies 第11、19章统一为“爱哭鬼”；
  - Cherry Hill（樱桃山）、Dreaded Dress（可怕的裙子）、“瑞安·雷诺兹”暗号（第12、13、24章）已核对一致；
  - 子代理判断的两处原文笔误按正确名字译：chapter002-0021 Petra Collins → 科默，chapter038-0064 Elsa → 埃尔达。
- 结构（`jobs/funny-story-zh.sbp-map.toml`）：
  - 章号改为“第N章”；章首日期和倒计时用 `p[epub:type=subtitle]`；
  - 装饰图段落改为场景分隔 `hr`；
  - 第3章请柬拆成两行；
  - 短信和群聊消息用 `span.x-fs-sms`，主题扩展为 `templates/sbp-theme/ext/novel.css`。
- 复核：
  - `sbp_render_review.mjs` 生成 153 张复核图，manifest 中没有坏图，也没有横向溢出；
  - 主会话看过以下几页：第1章首页（章号、副标题、正文）、第3章请柬前后、第30章（场景分隔、短信）；
  - 抽查第4、5、10、21、26章各两段英中对照，语义和语气都对，标签也保留。
- 未做：主会话没有逐句读完子代理译出的全部章节，以上是抽查。

## 2026-12-03 交付（sbp_deliver.py）

献词页标题改为“献词”；sbp_from_job 现在会套用映射表的 insert/replace（本书没有）

- SBP 源：`work/funny-story-zh/source`
- lint：合计：0 error，0 warning
- epubcheck：0 fatal、0 error、0 warning
- HTML：`work/funny-story-zh/exports/html-front`
- EPUB：`D:\text\BookInbox\说来好笑（个人学习中译稿）--Emily Henry.epub`
- Selfmade：unchanged、unchanged
- Koodo：未登记 koodo_key（未进 Koodo；新书按 ingest_book.py 入库）
- 旧成品备份：`work/funny-story-zh/archive/pre-sbp-2026-12-03`

## 2026-12-03 交付（sbp_deliver.py）

novel 扩展样式更新后重建

- SBP 源：`work/funny-story-zh/source`
- lint：合计：0 error，0 warning
- epubcheck：0 fatal、0 error、0 warning
- HTML：`work/funny-story-zh/exports/html-front`
- EPUB：`D:\text\BookInbox\说来好笑（个人学习中译稿）--Emily Henry.epub`
- Selfmade：unchanged、unchanged
- Koodo：未登记 koodo_key（未进 Koodo；新书按 ingest_book.py 入库）
- 旧成品备份：`work/funny-story-zh/archive/pre-sbp-2026-12-03`
