# 制作记录：成人钢琴启蒙全能教程 第 2 册（2026-12-01 交付）

流程与第 1 册相同（见 `work/faber-adult-piano-1/review/production-record.md`、`README.md`）。

| 项目 | 结果 |
| --- | --- |
| 版面解析 | MinerU middle_json 全书 201 页；页包 `extraction/pages/` |
| 译写 | 书前页 p001–p006 主会话；p007–p201 按单元分 10 批由同模型子代理逐页看原页直接译写（第 11–12 单元一批因歌词引用被内容过滤中断，另起子代理接续）；笔记 `editing/notes/` |
| 统一 | 术语表两册共用（`work/faber-adult-piano-1/editing/glossary.md`，含“第 2 册新增”）；高音谱号 C、《狮子今晚睡了》、自动竖琴、小调调名大写、lead sheet→旋律和弦谱；alt 不抄歌词 |
| 块覆盖 | 201 页 0 问题；翻译来源记录约 1665 条 |
| 目视复核 | 复核图 126 张（1100px）；两个复核子代理对照原页（`review/visual-qa-001-011.json`、`visual-qa-012-022.json`）：120 处问题，修约 108 处（裁切、alt 音高与和弦错误、重复标题、署名重复、列表写法）；词典 101 条逐条核对无遗漏 |
| 主会话验收 | 重建后核对复核子代理留下的项：p104、p146 图正常（此前空白为截图时机）；成对图并排；词典跨页列宽对齐（faber.css 固定列宽） |
| 已知小瑕疵 | 2026-12-02 用 `data-mask` 修正 p117、p153、p161、p166（速度词回到谱例内，同高的曲名与署名被遮掉）；个别指法与相邻小节号方框交错处留有残片 |
| 成品 | lint 0/0；epubcheck 0/0/0；HTML `exports/html-front/`；EPUB `D:\text\BookInbox\成人钢琴启蒙全能教程 第 2 册（个人学习中译稿）--Nancy Faber, Randall Faber.epub`（30 MB）；Selfmade 链接已建 |

## 2026-12-02 交付（sbp_deliver.py）

页码引用链接（page_refs，正文“见第 N 页”链接到印刷页码锚点）；书目元数据改由任务配置生成：译本 urn:uuid 标识、译者 Claude（个人学习中译）、日期 2026。

- SBP 源：`work/faber-adult-piano-2/source`
- lint：合计：0 error，0 warning
- epubcheck：0 fatal、0 error、0 warning
- HTML：`work/faber-adult-piano-2/exports/html-front`
- EPUB：`D:\text\BookInbox\成人钢琴启蒙全能教程 第 2 册（个人学习中译稿）--Nancy Faber, Randall Faber.epub`
- Selfmade：unchanged、unchanged
- 旧成品备份：`work/faber-adult-piano-2/archive/pre-sbp-2026-12-02`

## 2026-12-02 交付（sbp_deliver.py）

谱例裁切修正：新增 data-mask 遮盖，修正说明框与圈码被切、署名残留、速度词缺失（页码见上表）。

- SBP 源：`work/faber-adult-piano-2/source`
- lint：合计：0 error，0 warning
- epubcheck：0 fatal、0 error、0 warning
- HTML：`work/faber-adult-piano-2/exports/html-front`
- EPUB：`D:\text\BookInbox\成人钢琴启蒙全能教程 第 2 册（个人学习中译稿）--Nancy Faber, Randall Faber.epub`
- Selfmade：unchanged、unchanged
- Koodo：未登记 koodo_key（未进 Koodo；新书按 ingest_book.py 入库）
- 旧成品备份：`work/faber-adult-piano-2/archive/pre-sbp-2026-12-02`

## 2026-12-02 交付（sbp_deliver.py）

通用表格样式（sbp.css）：表格单元格加细线与间距，HTML 版此前没有表格样式。

- SBP 源：`work/faber-adult-piano-2/source`
- lint：合计：0 error，0 warning
- epubcheck：0 fatal、0 error、0 warning
- HTML：`work/faber-adult-piano-2/exports/html-front`
- EPUB：`D:\text\BookInbox\成人钢琴启蒙全能教程 第 2 册（个人学习中译稿）--Nancy Faber, Randall Faber.epub`
- Selfmade：unchanged、unchanged
- Koodo：未登记 koodo_key（未进 Koodo；新书按 ingest_book.py 入库）
- 旧成品备份：`work/faber-adult-piano-2/archive/pre-sbp-2026-12-02`
