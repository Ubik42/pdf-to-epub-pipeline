# 制作记录：成人钢琴启蒙全能教程 第 1 册

## 样章（2026-12-01）

范围：PDF 第 1–28 页（原书封面、版权页、欢迎第 2–3 页、目录、钢琴第 6–7 页、第 1 单元第 8–27 页）。

| 项目 | 结果 |
| --- | --- |
| 版面解析 | 全书 185 页 MinerU middle_json 完成（`extraction/mineru/`，6 段，每段约 70 秒） |
| 页包 | 第 1–28 页（`extraction/pages/pNNN/`：原页、编号块框叠加图、切图、文字块） |
| 阅读与目视 | 主会话逐页看叠加图（原页）与文字块，28 页全部 |
| 译写 | 主会话直接读译，`editing/pages/p001–p028.xhtml`；`editing/translation-records.jsonl` 246 条（块 ID、英文原文、sha256、中文、producer） |
| 块覆盖 | `layout_assemble.py --check`：28 页 0 问题（每个块都已使用或说明丢弃原因） |
| 手工补读 | MinerU 漏检的说明文字（照片下标注、探索栏、二重奏标题、曲名与署名等）按原页补写，写在 `data-en` |
| 手工裁切 | 漏检的图（第 10 页双手指法照片）、带进标题或切断文字的图，用 `crop:` 坐标重裁 |
| SBP | 4 个文档；lint 0 error / 0 warning |
| 构建 | HTML（`exports/sbp-html/`）与 EPUB（`exports/faber-adult-piano-1.epub`，约 6 MB）；epubcheck 0/0/0 |
| 目视验收 | HTML 1400px 宽：第 1 单元全文逐屏查看；EPUB 解包后在浏览器中抽查单元页 |

验收中修正的问题：单元标题编号与标题挤在一起（改为 header > h1 > span.sbp-num）；图片撑满栏宽（改为按原页宽度比例写 width）；成对小图上下排列（加 x-fpa-row 并排）；“探索”栏无框（主题扩展 faber.css）；两首《快乐地划船》标题重复（加 C-D-E / F-G-A）；乐理小标题编号间距；三度示意图上沿带进标题。

未完成：PDF 第 29–185 页（第 2–16 单元、大小调五指音阶与交叉琶音、音乐术语词典）。

## 全书（2026-12-01 交付）

| 项目 | 结果 |
| --- | --- |
| 译写 | PDF 第 29–185 页按单元分 9 批，同模型子代理逐页看原页直接译写（`producer=claude_same_model_subagent`）；说明 `editing/TRANSLATOR_BRIEF.md`，各批笔记 `editing/notes/`。主会话逐批审阅回报、抽查原页（如 p099），决定术语与曲名并写入 `editing/glossary.md` |
| 统一替换 | “X on __?”→“X 指在哪个音上？”；parallel motion→平行进行；lift→抬手；Treble Clef G→高音谱号 G；《弦乐小夜曲》；曲名《小号即兴曲》《狮子今晚睡了》《康城赛马（前谱版/五线谱版）》 |
| 歌词 | alt 中抄录的歌词全部替换为“配有歌词”（两册共 81 处）；说明中增加禁止抄录歌词的规则 |
| 块覆盖 | 185 页 0 问题；翻译来源记录 1646 条（`editing/translation-records.jsonl`） |
| 目视复核 | `scripts/sbp_render_review.mjs` 生成 1100px 宽复核图（118 张）；两个复核子代理对照原页逐张检查（`review/visual-qa-001-011.json`、`visual-qa-012-022.json`）：共 96 处问题，修 83 处（多为裁切）；词典 129 条逐条核对无遗漏 |
| 已知小瑕疵 | 2026-12-02 用 `data-mask` 修正 p017、p018、p123 的裁切与 p052、p055 的署名残留；其余页的署名在图注中说明，未逐页复查 |
| 成品 | lint 0/0；epubcheck 0/0/0；HTML `exports/html-front/`；EPUB `D:\text\BookInbox\成人钢琴启蒙全能教程 第 1 册（个人学习中译稿）--Nancy Faber, Randall Faber.epub`（46 MB，771 张图）；Selfmade 链接已建 |

## 2026-12-02 交付（sbp_deliver.py）

页码引用链接（page_refs，正文“见第 N 页”链接到印刷页码锚点）；书目元数据改由任务配置生成：译本 urn:uuid 标识、译者 Claude（个人学习中译）、日期 2026。

- SBP 源：`work/faber-adult-piano-1/source`
- lint：合计：0 error，0 warning
- epubcheck：0 fatal、0 error、0 warning
- HTML：`work/faber-adult-piano-1/exports/html-front`
- EPUB：`D:\text\BookInbox\成人钢琴启蒙全能教程 第 1 册（个人学习中译稿）--Nancy Faber, Randall Faber.epub`
- Selfmade：unchanged、unchanged
- 旧成品备份：`work/faber-adult-piano-1/archive/pre-sbp-2026-12-02`

## 2026-12-02 交付（sbp_deliver.py）

谱例裁切修正：新增 data-mask 遮盖，修正说明框与圈码被切、署名残留、速度词缺失（页码见上表）。

- SBP 源：`work/faber-adult-piano-1/source`
- lint：合计：0 error，0 warning
- epubcheck：0 fatal、0 error、0 warning
- HTML：`work/faber-adult-piano-1/exports/html-front`
- EPUB：`D:\text\BookInbox\成人钢琴启蒙全能教程 第 1 册（个人学习中译稿）--Nancy Faber, Randall Faber.epub`
- Selfmade：unchanged、unchanged
- Koodo：未登记 koodo_key（未进 Koodo；新书按 ingest_book.py 入库）
- 旧成品备份：`work/faber-adult-piano-1/archive/pre-sbp-2026-12-02`

## 2026-12-02 交付（sbp_deliver.py）

通用表格样式（sbp.css）：表格单元格加细线与间距，HTML 版此前没有表格样式。

- SBP 源：`work/faber-adult-piano-1/source`
- lint：合计：0 error，0 warning
- epubcheck：0 fatal、0 error、0 warning
- HTML：`work/faber-adult-piano-1/exports/html-front`
- EPUB：`D:\text\BookInbox\成人钢琴启蒙全能教程 第 1 册（个人学习中译稿）--Nancy Faber, Randall Faber.epub`
- Selfmade：unchanged、unchanged
- Koodo：未登记 koodo_key（未进 Koodo；新书按 ingest_book.py 入库）
- 旧成品备份：`work/faber-adult-piano-1/archive/pre-sbp-2026-12-02`
