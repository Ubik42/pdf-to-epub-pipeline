# 制作记录：运筹学（第5版）

本文件是本书唯一的状态与过程记录（docs/TASK_LAYOUT.md）。任务配置 `jobs/operations-research-5.toml`，路线 `sbp-reconvert`（docs/JOB_CONFIG.md）。

## 当前交付

- 日期：2026-11-29
- SBP 源：`work/sbp-operations-research-5/source`
- lint：合计：0 error，110 warning
- epubcheck：{'fatal': 0, 'error': 0, 'warning': 0}
- EPUB：`D:\text\BookInbox\运筹学（第5版） -- 《运筹学》教材编写组 -- 2021 -- 清华大学出版社 -- 9787302590811.epub`
- HTML：`D:/Text/_tools/ebook-workbench/work/operations-research-5/exports/html-front`

## 历史状态记录（原 jobs/operations-research-5.status.md，2026-12-02 迁入）

## 运筹学（第5版）转换状态

- 源 PDF：526 页纯扫描；SHA-256 `f050cc66bed7362ccda9e98e269e5c4ab243ddacb152b71f001d38eb8c7b7687`
- 解析：MinerU 4 standard，本地运行；17 个页段覆盖第 1–526 页
- EPUB：书前、14 章、参考文献共 16 个正文单元；导航 106 个入口（14 章、90 个节与习题、书前、参考文献）；238 张图片，10,779 处 MathML，257 张 XHTML 表格
- 排版：166 处图文相邻内容采用 `figure`/`figcaption`；243 处表题与表格采用 `caption`；分隔开的短图题、表题按居中样式处理；例题编号加粗。细则见 `docs/EPUB_STYLE_STANDARD.md`
- 结构校验：EPUBCheck 5.4.0，0 fatal / 0 error / 0 warning
- 人工抽样：已查看 PDF 第 45、172、197、200、350、510 页；第 172 页表头与第 197 页公式已修订，见同名 `corrections.md`
- Koodo：2026-09-26 复查发现默认同步服务为百度网盘，Koodo 在新书导入过程中即时上传；后台流程改为导入时暂停即时上传，结束后恢复同步设置。新版 EPUB 已本地入库（book key `1790456734071`），云端未发布
- 2026-09-26：重建并替换工作区输出及 `D:\text\BookInbox` 中的 EPUB；导航目标检查无失效链接，EPUBCheck 仍为 0 fatal / 0 error / 0 warning。新版已完成本地导入，尚未完成阅读器显示验收；旧版同名记录保留，元数据自动编辑因重名而需人工区分

### 后续

1. 在 Koodo 或另一阅读器实测章节、图片、字号和搜索；打开延迟可能还受到大量 MathML 排版影响，不能仅凭入库成功判定显示性能。
2. 对公式、表格和图注做更多源页抽样；自动结构校验不能替代逐项内容校对。
3. 区分 Koodo 中同名旧版与新版的书目记录；阅读器检查通过后再更新书库笔记中的状态。

## 2026-12-02 交付（sbp_deliver.py）

连续编号段落转为有序列表（映射表 options.numbered_to_list）。

- SBP 源：`work/sbp-operations-research-5/source`
- lint：合计：0 error，35 warning
- epubcheck：0 fatal、0 error、0 warning
- HTML：`work/operations-research-5/exports/html-front`
- EPUB：`D:\text\BookInbox\运筹学（第5版） -- 《运筹学》教材编写组 -- 2021 -- 清华大学出版社 -- 9787302590811.epub`
- Selfmade：unchanged、unchanged
- Koodo：书号 1790456734071 已修订为本次 EPUB
- 旧成品备份：`work/operations-research-5/archive/pre-sbp-2026-12-02`

## 2026-12-02 交付（sbp_deliver.py）

连续编号段落转为有序列表（options.numbered_to_list）；分页锚点放入条目内。

- SBP 源：`work/sbp-operations-research-5/source`
- lint：合计：0 error，35 warning
- epubcheck：0 fatal、0 error、0 warning
- HTML：`work/operations-research-5/exports/html-front`
- EPUB：`D:\text\BookInbox\运筹学（第5版） -- 《运筹学》教材编写组 -- 2021 -- 清华大学出版社 -- 9787302590811.epub`
- Selfmade：unchanged、unchanged
- Koodo：书号 1790456734071 已修订为本次 EPUB
- 旧成品备份：`work/operations-research-5/archive/pre-sbp-2026-12-02`

## 2026-12-02 交付（sbp_deliver.py）

通用表格样式（sbp.css）：表格单元格加细线与间距，HTML 版此前没有表格样式。

- SBP 源：`work/sbp-operations-research-5/source`
- lint：合计：0 error，35 warning
- epubcheck：0 fatal、0 error、0 warning
- HTML：`work/operations-research-5/exports/html-front`
- EPUB：`D:\text\BookInbox\运筹学（第5版） -- 《运筹学》教材编写组 -- 2021 -- 清华大学出版社 -- 9787302590811.epub`
- Selfmade：unchanged、unchanged
- Koodo：书号 1790456734071 已修订为本次 EPUB
- 旧成品备份：`work/operations-research-5/archive/pre-sbp-2026-12-02`
