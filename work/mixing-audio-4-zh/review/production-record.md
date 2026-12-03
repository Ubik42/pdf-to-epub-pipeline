# 制作记录：混音指南（第4版）

本文件是本书唯一的状态与过程记录（docs/TASK_LAYOUT.md）。任务配置 `jobs/mixing-audio-4-zh.toml`，路线 `sbp-reconvert`（docs/JOB_CONFIG.md）。

## 当前交付

- 日期：2026-11-29
- SBP 源：`work/sbp-mixing-audio-4/source`
- lint：合计：0 error，9 warning
- epubcheck：{'fatal': 0, 'error': 0, 'warning': 0}
- EPUB：`D:\text\BookInbox\混音指南（第4版）--罗伊·伊扎吉--雷伟译--9787115651051.epub`
- HTML：`D:/Text/_tools/ebook-workbench/work/mixing-audio-4-zh/exports/html-front`

## 历史状态记录（原 jobs/mixing-audio-4-zh.status.md，2026-12-02 迁入）

## 《混音指南（第4版）》转换状态

### 2026-09-30 AI视觉修订（取代下方旧记录）

已对全书555个正文来源页生成完整窄屏截图，并逐批查看24张排版总览；异常和复杂页回看原扫描。最后另检查320/414像素窄屏、800像素宽屏和分页模拟。不是重新翻译或凭OCR直接交付，也不声称逐字读完557张扫描原页。

- 改为38个连续章节/书前及附录文档，Part与其首章同文档；正文保留原页容器和页码，71处脚注及往返链接完整。
- 709条正文目录，含全部实际编号小节及多级结构，另保留原书页码表。旧目录只认编号后有空格，漏了大量小节。
- 86处居中加粗竖线强调。修复中文强调误识成公式、大标题及两行拆块；MS/LR四条转换公式恢复为独立列表。
- 修复7个假代码/算法块、3张空白页的OCR模型说明、63处灰框错误边界；补回28处有明确结束边界的音轨框，规范214个小图标。图注居中，音轨标签加粗，长框不强制整块避分页。
- 附录数值不再拆行，较窄屏幕可横向滚动。1,665个节拍时值数值按公式核算无异常。
- 全部链接无断链，源页覆盖完整；重组前后正文除确认的空白页垃圾与语义等价排版规范化，无意外文字变化。EPUBCheck无错误警告。实际Koodo GUI逐页翻阅未执行，不能拿浏览器模拟冒充。

已于2026-09-30完成本地替换，BookInbox、Selfmade链接和Koodo三份既有书目文件指向此版本。文件大小46,192,292字节，MD5为`6d539fbb57f6a44bdc5b6df80518bfd2`。

旧EPUB、Koodo文件、缓存及数据库已备份至私有`work/mixing-audio-4-zh/local-backup-20260930-122527`，既有书目键和笔记不动，不触发云同步。已有阅读标签需关闭重开，结构变更后旧CFI进度可能需按章或原页重新定位。未新增或改写Obsidian书目；未修改Rig成品。

### 旧交付历史

- 源件：557 页中文扫描 PDF，SHA-256 `5d96a7cc9c63c65888d5c44f5e98f52bb9e59835d355eeefac5b26f26d076354`。
- 成品：逐页可重排 EPUB，557 个 XHTML 页面、628 张图、705 个导航链接；保留印刷页码表、脚注往返链接、居中竖线强调与灰框。
- 结构验收：EPUBCheck 5.4.0，0 fatal、0 error、0 warning；完整 557 页覆盖。
- 人工修订：版权页 ISBN 漏字、双栏印刷目录串栏、两处脚注上标、竖线强调中的等号，以及原书第 411 PDF 页误印的 `23.3.4` 小节号。具体记录在私有 `work/mixing-audio-4-zh/corrections.md`，不公开整书正文。
- 本机文件：`D:\text\BookInbox\混音指南（第4版）--罗伊·伊扎吉--雷伟译--9787115651051.epub`。仅个人学习使用，不公开分发。
- 边界：校验通过只证明结构有效，尚不能证明全书每个字与每张图都已人工复核。

## 任务配置中的历史检查结果（原 [quality]，2026-12-02 迁入）

```toml
[quality]
status = "ai_visual_refined_personal_study"
source_pdf_pages = 557
body_source_pages = 555
continuous_sections = 38
toc_entries = 709
footnotes = 71
bar_emphasis = 86
full_word_by_word_source_proofread = false
# AI layout triage, source-backed repairs and full narrow-screen checks;
# not a claim of complete word-by-word OCR proofreading or Koodo GUI testing.
```

## 2026-12-02 交付（sbp_deliver.py）

通用表格样式（sbp.css）：表格单元格加细线与间距，HTML 版此前没有表格样式。

- SBP 源：`work/sbp-mixing-audio-4/source`
- lint：合计：0 error，9 warning
- epubcheck：0 fatal、0 error、0 warning
- HTML：`work/mixing-audio-4-zh/exports/html-front`
- EPUB：`D:\text\BookInbox\混音指南（第4版）--罗伊·伊扎吉--雷伟译--9787115651051.epub`
- Selfmade：unchanged、unchanged
- Koodo：修订失败，需处理后运行 `node scripts/koodo_revise_book.mjs --job jobs/mixing-audio-4-zh.toml --apply`
- 旧成品备份：`work/mixing-audio-4-zh/archive/pre-sbp-2026-12-02`

- 补记：上条交付的 Koodo 修订因自动化启动偶发错误失败，随即重跑 `koodo_revise_book.mjs --apply` 成功（书号 1790702004707）。

## 2026-12-02 书库合并

一本书只留一条书目和一个 Koodo 阅读入口，入口为本书成品（obsidian-book-library）。书名改为「混音指南（第4版）」；原始 PDF 的 Koodo 书号 1791095312597 已移入回收站，原件留在 sources/。
