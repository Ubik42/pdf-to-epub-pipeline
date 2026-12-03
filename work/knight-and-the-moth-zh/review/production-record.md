# 制作记录：骑士与飞蛾（个人学习中译稿）

本文件是本书唯一的状态与过程记录（docs/TASK_LAYOUT.md）。任务配置 `jobs/knight-and-the-moth-zh.toml`，路线 `epub-translation`（docs/JOB_CONFIG.md）。

## 2026-12-02 立项

- 原件：`work/knight-and-the-moth-zh/sources/The Knight and the Moth (Rachel Gillig) (z-library.sk, 1lib.sk, z-lib.sk).epub`（来自 `D:\Downloads\The Knight and the Moth (Rachel Gillig) (z-library.sk, 1lib.sk, z-lib.sk).epub`）
- 下一步：样章范围与阅读样式（docs/WORKFLOW.md）

## 2026-12-03 交付（sbp_deliver.py）

首次交付：全书中译（主会话第五章，子代理其余各章），SBP 构建 HTML + EPUB

- SBP 源：`work/knight-and-the-moth-zh/source`
- lint：合计：0 error，0 warning
- epubcheck：0 fatal、0 error、0 warning
- HTML：`work/knight-and-the-moth-zh/exports/html-front`
- EPUB：`D:\text\BookInbox\骑士与飞蛾（个人学习中译稿）--Rachel Gillig.epub`
- Selfmade：created、created
- Koodo：未登记 koodo_key（未进 Koodo；新书按 ingest_book.py 入库）
- 旧成品备份：`work/knight-and-the-moth-zh/archive/pre-sbp-2026-12-03`

### 译写与审阅小结

- 制作分工：主会话译第五章（文件 chapter006，样章，`claude_main_session`）并做全书统稿；其余各单元由同模型子代理译写并回读（`claude_same_model_subagent`）。前期并行子代理留下 chapter001/007/012/015/026 的前半；之后由 1 个子代理串行补完这 5 章后半，并译完其余 30 个单元。
- 统稿复核（主会话）：
  - chime 统一为“风铃”（chapter001-0009 原作“钟”已改）；地名 the Chiming Wood 保留“鸣钟林”。
  - take up the mantle 统一为“夺取权柄”（chapter026 两处原作“接过重任”）。
  - 塞赫特信条统一为“唯有墨水与善辩之笔，方能写出真实”，与其他乡区信条“唯有……方能……”句式一致（chapter011 扉页已改）。
  - 子代理自查时把 the Seacht 的误译“七重之地”全部改回“塞赫特”，织机石统一为“织机坠石”。
  - 术语表 Benji 条目改正：本吉即本尼迪克特·卡斯特国王，幼时由莫德家收养。
  - chapter037-0097 martyring myself 改为“把自己当作祭品”。
  - 主要人名、地名和神兆用语全书核查一致（罗里、罗德里克·明达西厄斯、莫德、本吉、哈默林、巴塞洛缪、艾斯林、特劳姆、塞赫特、西比尔、卡斯特、石像鬼、神兆、占卜师）。
  - 双关处理：bad apple/mad apple 译为“害群之驴/害群之马”；seat of my skirts/pants 译为“见鸡行事/见机行事”。性爱描写按原文完整译出（第二十五章等）。原文笔误 signed→sighed（chapter036-0042）按“叹了口气”。
- 结构：章号 h1“第N章”，章名作副标题；七个部名页（艾斯林大教堂序曲与六个乡区）为 part，题词为 epigraph；罗里的便条为 blockquote，落款 `sbp-signature`，划掉的词用 s；歌谣为 blockquote；章首装饰图删除，场景分隔装饰为 hr。
- 地图页：job 配置原把 preface002 列入 skip_files，改为保留（units.json spine 角色同步改为 preserve）。主会话看图后补标题“地图”、中文 alt 与地名对照图注（原图英文地名保留）。
- 视觉审阅：152 张审阅图，无断图、无溢出。已看地图页、部名页（库尔森集市）、第四章正文与场景分隔。
- 阅读覆盖：主会话完整阅读第五章，并按子代理列出的疑点、术语和人名表抽查；子代理各自完整读译并回读。主会话未逐句通读全部子代理译文。
