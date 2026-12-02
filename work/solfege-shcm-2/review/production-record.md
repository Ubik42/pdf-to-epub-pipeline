# 制作记录（2026-11-29）

- 原件：work/solfege-shcm-2/sources/（sha256 见 manifest.json），186 页 1 位扫描。
- 流程：score_pages.py extract/analyse/restaff → score_book.py → score_review.py → sbp_from_xhtml.py → sbp_deliver.py（docs/SCORE_BOOKS.md）。
- 编号：745–1109，连续无缺（number-log.txt 记录编号计划的调整）。
- 文字页：书名页、版权页、序言、音乐术语由主会话对照原页整页转写（jobs 的 [[score.page]]）；教学法建议 OCR 后逐句对照原页校对，修正写在映射表 [[replace]]，行内节奏型见 [[score.inline]]。
- 乐谱页：同模型子代理两轮逐页目视复核，报告 review/visual-*.json（第一轮）、review/visual2-*.json（第二轮）；图注修正写在 [score.captions]。
- 第二轮之后的修正（分界取严格空白行、记号归近邻谱行、编号左边距、页顶出处、【】括号）只抽查了报告列出的页，没有再做第三轮全书复核。
- 已知限制：图注出处来自 OCR 加自动清理和复核修正，未逐条复核的部分仍可能有个别错字；原页出处始终印在谱例图里，可以对照。
