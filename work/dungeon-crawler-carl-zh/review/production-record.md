# 制作记录：地牢闯关者卡尔（个人学习中译稿）

本文件是本书唯一的状态与过程记录（docs/TASK_LAYOUT.md）。任务配置 `jobs/dungeon-crawler-carl-zh.toml`，路线 `epub-translation`（docs/JOB_CONFIG.md）。

## 2026-12-02 立项

- 原件：`work/dungeon-crawler-carl-zh/sources/Dungeon Crawler Carl (Most grammatically correct version) (Matt Dinniman) (z-library.sk, 1lib.sk, z-lib.sk).epub`（来自 `D:\Downloads\Dungeon Crawler Carl (Most grammatically correct version) (Matt Dinniman) (z-library.sk, 1lib.sk, z-lib.sk).epub`）
- 下一步：样章范围与阅读样式（docs/WORKFLOW.md）

## 2026-12-03 交付（sbp_deliver.py）

首次交付：全书中译（主会话第1章，子代理其余各章），SBP 构建 HTML + EPUB

- SBP 源：`work/dungeon-crawler-carl-zh/source`
- lint：合计：0 error，0 warning
- epubcheck：0 fatal、0 error、0 warning
- HTML：`work/dungeon-crawler-carl-zh/exports/html-front`
- EPUB：`D:\text\BookInbox\地牢闯关者卡尔（个人学习中译稿）--Matt Dinniman.epub`
- Selfmade：created、created
- Koodo：未登记 koodo_key（未进 Koodo；新书按 ingest_book.py 入库）
- 旧成品备份：`work/dungeon-crawler-carl-zh/archive/pre-sbp-2026-12-03`

## 2026-12-03 交付（sbp_deliver.py）

聊天说话人名改为 x-dcc-speaker（下划线）

- SBP 源：`work/dungeon-crawler-carl-zh/source`
- lint：合计：0 error，0 warning
- epubcheck：0 fatal、0 error、0 warning
- HTML：`work/dungeon-crawler-carl-zh/exports/html-front`
- EPUB：`D:\text\BookInbox\地牢闯关者卡尔（个人学习中译稿）--Matt Dinniman.epub`
- Selfmade：unchanged、unchanged
- Koodo：未登记 koodo_key（未进 Koodo；新书按 ingest_book.py 入库）
- 旧成品备份：`work/dungeon-crawler-carl-zh/archive/pre-sbp-2026-12-03`

### 译写与审阅小结

- 制作分工：主会话写术语表与译者说明，译第1章（part0005，样章，`claude_main_session`），并做全书统稿；其余 57 个单元由 1 个同模型子代理串行译写并回读（`claude_same_model_subagent`）。
- 统稿复核（主会话）：主要人名与系统词全书核查一致（卡尔、甜甜圈、末底改、博兰特、辛迪加、闯关者、楼层坍塌、教学公会、比阿特丽斯/比娅、奥黛特、安全屋、战利品箱、首领、夸汀人）；“爬行者”只出现在怪物名“藤蔓爬行者”。子代理提的疑点：奥黛特故意叫错助理名（莱克西丝/普莱克西丝）分别音译；艾尔·麦吉本斯的界面截断名保留；Mongoliensis 沿用“蒙古伶盗龙”，velociraptor 作“迅猛龙”；第二部书名暂译《卡尔的末日剧本》；致谢里的 Patreon 读者名单保留英文。
- 结构：
  - 章号“[ 1 ]”在章首与目录写作“第1章”（页码锚点把文字分成两段，用两条 sub 与 `continue = true`）；部名去方括号。
  - 系统公告、成就、奖励、物品与技能说明 → `p.x-dcc-sys`（无衬线粗体、左侧竖线）；楼层、计时、观看数 → `p.x-dcc-sysc`（居中）；斜体独白段 → `p.x-dcc-thought`；队伍聊天的说话人名（原书下划线）→ `span.x-dcc-speaker`。SBP 不收 `u` 元素（会被当旧标签拆掉），所以改用带 class 的 span。
  - 章首手绘插图保留为 figure（装饰性，alt 为空）；横线图 → hr。
  - 致谢页原书没有标题：转换器新增 `[[insert]] into = ":body"`（Calibre 产物没有 id 时插到 body 开头），补 h1“致谢”。
  - 自出版本：job 补 publisher 与 ASIN。
- 视觉审阅：159 张审阅图，无断图、无溢出。已看第1章系统公告页、第23章闯关者属性面板与聊天、章首插图。
- 阅读覆盖：主会话完整阅读第1章，并按子代理列出的疑点、术语和人名表抽查；子代理逐章完整读译并回读。主会话未逐句通读全部子代理译文。
