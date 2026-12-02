# 旧链脚本

2026-12-02 从 `scripts/` 移入。这些脚本属于 SBP 之前的制作链（native_book、agent_translation、build_html/build_epub、epub_to_html、html_qa）和单书适配脚本（adler_*、basic_music_*、mankiw_*、sunbird_*、art_rigging、mixing 等）。

- 新任务不使用。现行入口见 `docs/ARCHITECTURE.md` 的脚本表。
- 已交付的书已经转成 SBP 源（路线 `sbp-reconvert`），修订走 SBP 链。
- 保留它们是为了追溯旧成品的来历；任务记录和旧报告中的 `scripts/<名称>` 指本目录中的同名文件。
- 运行方式不变：`python scripts/legacy/<名称>.py ...`。根路径已改为 `parents[2]`；`build_html.py`、`html_qa.py` 会把 `scripts/` 加入导入路径，以使用现行的 `book_job`、`epub_translation`、`html_shell`。
