# 制作记录：她们（个人学习中译稿）

本文件是本书唯一的状态与过程记录（docs/TASK_LAYOUT.md）。任务配置 `jobs/the-women-zh.toml`，路线 `layout`（docs/JOB_CONFIG.md）。

## 2026-12-02 立项

- 原件：`work/the-women-zh/sources/The Women (Kristin Hannah) (z-library.sk, 1lib.sk, z-lib.sk).pdf`（来自 `D:\Downloads\The Women (Kristin Hannah) (z-library.sk, 1lib.sk, z-lib.sk).pdf`）
- PDF 281 页，文字层：有
- 下一步：样章范围与阅读样式（docs/WORKFLOW.md）

## 2026-12-03 提取与样章

- 版面解析：`.venv/Scripts/python.exe scripts/parse_book.py --job jobs/the-women-zh.toml`（MinerU 文字层，281 页，9 段全部完成）；页包 p001–p281 已生成。
- 原件性质：Aspose.PDF 从出版社电子书转出的单栏 PDF，无印刷页码。封面被切到第 1–3 页，完整封面是 PDF 内嵌图 xref 8（1600×2400），任务配置 `cover_xref = 8`（为此 `sbp_cover.pdf_cover` 与 `sbp_from_xhtml.py` 增加内嵌封面支持）。第 272 页越南妇女纪念碑照片是唯一正文插图；版权页提到的两张部名页照片在这份 PDF 中没有保留。
- MinerU 文字块不带斜体：用 `temp/italics.py` 从文字层字体标志导出每页斜体清单 `extraction/italics.txt`，供逐页标注。
- 结构：p8 第一部、p9–166 第一至二十二章、p167 第二部、p168–271 第二十三至三十五章、p272 纪念碑照片、p273 作者附记、p274–275 致谢、p277 作者简介。丢弃：p1–6（封面切片、书名页、广告、使用声明）、p276（同作者书目）、p278–280（广告、电子书目录）。
- 样章（主会话 `claude_main_session`，看原页逐块译写并回读）：p7 献词、p8 第一部题词、p9–13 第一章；p281 版权页保留英文原文。`layout_assemble --check` 0 problems；样章拼装转换后 lint 0 error、0 warning。
- 术语表 `editing/glossary.md`、译写须知 `editing/TRANSLATOR_BRIEF.md`（含本书文字层的常见问题：块吞下一段、星号分隔漏检或识别成图、信件称呼与正文并块）。
- 下一步：《万众之志》子代理完成后，同模型子代理按须知逐批写 p14–p275（一次一个子代理）。

## 2026-12-03 暂停

- 与《万众之志》同一理由（受版权保护作品的全文译写），只完成样章，子代理批次未启动，等用户决定。

## 2026-12-05 回归检查

- `sbp_regress.py` 报 1 个 error：`004-copyright-page.xhtml` 第 13 行 SBP-ELM-008（br 出现在允许位置之外）。暂停中，恢复制作时先处理。
