# 制作记录：盛大而美丽的一生（个人学习中译稿）

本文件是本书唯一的状态与过程记录（docs/TASK_LAYOUT.md）。任务配置 `jobs/great-big-beautiful-life-zh.toml`，路线 `epub-translation`（docs/JOB_CONFIG.md）。

## 2026-12-02 立项

- 原件：`work/great-big-beautiful-life-zh/sources/Great Big Beautiful Life (Emily Henry) (z-library.sk, 1lib.sk, z-lib.sk).epub`（来自 `D:\Downloads\Great Big Beautiful Life (Emily Henry) (z-library.sk, 1lib.sk, z-lib.sk).epub`）
- 下一步：样章范围与阅读样式（docs/WORKFLOW.md）

## 2026-12-03 交付（sbp_deliver.py）

首次交付：全书中译（主会话第3章，子代理其余各章），SBP 构建 HTML + EPUB

- SBP 源：`work/great-big-beautiful-life-zh/source`
- lint：合计：0 error，1 warning
- epubcheck：0 fatal、0 error、0 warning
- HTML：`work/great-big-beautiful-life-zh/exports/html-front`
- EPUB：`D:\text\BookInbox\盛大而美丽的一生（个人学习中译稿）--Emily Henry.epub`
- Selfmade：created、created
- Koodo：未登记 koodo_key（未进 Koodo；新书按 ingest_book.py 入库）
- 旧成品备份：`work/great-big-beautiful-life-zh/archive/pre-sbp-2026-12-03`

### 译写与审阅小结

- 制作分工：主会话译第3章（样章，`claude_main_session`）并做全书统稿；其余 48 个单元由同模型子代理译写并回读（`claude_same_model_subagent`）。前期多个子代理完成 20 个单元；剩余 28 个单元（第4–7、10、11、14–16、19–21、24、25、29、32–35章，7 篇“故事”，致谢，关于作者）由 1 个子代理按顺序串行完成。
- 统稿复核（主会话）：
  - 奥黛丽是艾丽斯的姐姐（第9章原文：大三岁），新批次中 14 处“我的姐妹”统一为“我姐姐”。
  - 路易斯与第9章一致译“哥哥”；原文未明说长幼。
  - 露丝·尼科莱特·艾夫斯·艾伦是祖父杰拉尔德之妹吉吉名下的女儿，对玛格丽特称“表姑”（原文 first cousin once removed）；第15章揭示她实为杰拉尔德亲生，译文照原文。
  - “animated suit of armor”两处统一为“一副会走路的盔甲”。
  - 人名用字全书核查一致（艾丽斯、海登、玛格丽特、科斯莫、塞西尔、乔迪、劳拉、尼科莱特、艾夫斯）；“爱丽丝”只出现在《爱丽丝梦游仙境》引用中。
  - 原文自身的含糊或不一致（第11篇“故事”州参议员的选法、第29章客厅/书房）照原文译出，未改动。
  - 致谢中的人名、机构名保留英文。
- 结构：章号“第N章”；11 篇“故事”插章标题保留原书同名“故事”（lint 1 条同名提示，接受）；段首标签“他们的版本/她的版本”为 strong；行内短信与邮件 `x-gbbl-sms`；整段短信分收到（`x-gbbl-msg`，靠左）与发出（`x-gbbl-msgout`，靠右）；便条落款用 `sbp-signature`；报纸标题 `x-gbbl-headline`；章首装饰图、“• • •”分隔文字删除，保留 hr。
- 视觉审阅：155 张审阅图，无断图、无溢出。已看第1篇“故事”首页、第17章结尾短信、第28章后“故事”中劳拉的信。
- 阅读覆盖：主会话完整阅读第3章，并按子代理列出的疑点和人名表抽查各章；子代理各自完整读译并回读。主会话未逐句通读全部子代理译文。
