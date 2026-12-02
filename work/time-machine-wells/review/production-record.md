# 制作记录：The Time Machine

本文件是本书唯一的状态与过程记录（docs/TASK_LAYOUT.md）。任务配置 `jobs/time-machine-wells.toml`，路线 `epub`（docs/JOB_CONFIG.md）。

## 状态

SBP 测试样书，不交付。

## 2026-12-02 检查

作为回归样本重新转换时 lint 报 1 个 error（SBP-STR-001），只生成 1 个文档。原因在原件：`The Time Machine -- H. G. Wells.epub` 的 19 个 spine 文件是大写标签的 XHTML 1.1（`<HTML>`、`<DIV CLASS="chapter">`、`<BR />`），正文是一部编码错乱的中文小说，与书名不符。任务配置设为 `regress = false`，不进 SBP 回归；需要公版英文样本时另取古腾堡原件。
