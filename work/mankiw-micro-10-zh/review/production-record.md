# 制作记录：经济学原理（第10版）：微观经济学分册

本文件是本书唯一的状态与过程记录（docs/TASK_LAYOUT.md）。任务配置 `jobs/mankiw-micro-10-zh.toml`，路线 `sbp-reconvert`（docs/JOB_CONFIG.md）。

## 当前交付

- 日期：2026-11-29
- SBP 源：`work/sbp-mankiw-micro-10/source`
- lint：合计：0 error，256 warning
- epubcheck：{'fatal': 0, 'error': 0, 'warning': 0}
- EPUB：`D:\text\BookInbox\经济学原理（第10版）微观经济学分册（校对稿） -- 曼昆 -- 2025 -- 9787301361238.epub`
- HTML：`D:/Text/_tools/ebook-workbench/work/mankiw-micro-10-zh/exports/html-front`

## 历史状态记录（原 jobs/mankiw-micro-10-zh.status.md，2026-12-02 迁入）

## 经济学原理（第10版）：微观经济学分册 — 制作任务

目标：完成 566 页中文正式译本的可重排 EPUB，保留 23 章、图表、公式、侧栏术语、章末复习题与索引。主源 74dc0100d1d84782f5bb5dd1548369e9；辅助 b1f99d358ec466d5a8f4627fd9668c8a 仅用于目录和对照，不混写源记录。

执行：连续大批量推进，不以几分钟的抽查或计划代替完整成品。扫描解析用本机 MinerU 4.0.7，每批 64 页；校勘与构建按整章处理。每批保存来源指纹、完整页范围、原始解析和资源，完成后再原子更新状态。只重试失败批次，不重复成功工作。文本识别与当前助手校勘分别记载，不称逐字全文审定。

原页为最终依据。中文不重译、不摘要、不扩写；不确定公式/表格保留清晰原图，不猜测。完整保留边栏术语和脚注。章首编号与标题以原书目录核对；EPUB导航、正文标题和源页锚点共同生成。前言、版权、索引不漏。

按已有工程规范使用唯一制作入口。持续完成：本地解析 → 结构恢复 → 排版 → 全量覆盖/资源/导航校验 → 代表页原扫描与窄屏/双栏对照 → EPUBCheck → BookInbox + Selfmade → 正常阅读入库。重排不直接按 PDF 每页强制换屏；避免过度测试，仅在失败、改动或未解决风险时重验。不得把未运行的阅读器验证记为完成。来源和构建状态在 work/mankiw-micro-10-zh 保存。

任务未完成时继续实质工作，遇到真正阻断才明确说明；交付可标本机校对稿，不能将未经逐字复核的 OCR 稿称出版级校订本。不自动云同步和公开上传。

## 交付状态（2026-10-04）

已完成全部 9 批、566 个源页面的本地解析和全书构建。结构检查通过，EPUBCheck 为 0 fatal / 0 error / 0 warning；已完成代表页原图、窄屏及双栏阅读核对。成品为校对稿，未逐字审定全文。

成品已发布至任务 TOML 指定的 BookInbox 路径；Selfmade 为真实文件软链接。已通过正常流程导入 Koodo，保留书号 1791134949804，实际导入文件与交付文件 SHA256 一致；Obsidian 书目类型已登记为自制，封面有效。无云同步。

完整证据：work/mankiw-micro-10-zh/delivery-report.json。后续修订沿用此书号，先备份旧稿与阅读数据，不再次新建版本记录。

## 2026-12-02 交付（sbp_deliver.py）

连续编号段落转为有序列表（映射表 options.numbered_to_list）。

- SBP 源：`work/sbp-mankiw-micro-10/source`
- lint：合计：0 error，254 warning
- epubcheck：0 fatal、0 error、0 warning
- HTML：`work/mankiw-micro-10-zh/exports/html-front`
- EPUB：`D:\text\BookInbox\经济学原理（第10版）微观经济学分册（校对稿） -- 曼昆 -- 2025 -- 9787301361238.epub`
- Selfmade：unchanged、unchanged
- Koodo：书号 1791134949804 已修订为本次 EPUB
- 旧成品备份：`work/mankiw-micro-10-zh/archive/pre-sbp-2026-12-02`

## 2026-12-02 书库合并

一本书只留一条书目和一个 Koodo 阅读入口，入口为本书成品（obsidian-book-library）。书名改为「经济学原理（第10版）：微观经济学分册」；同一译本的下载 EPUB（Koodo 书号 1791132300427）已移入回收站。
