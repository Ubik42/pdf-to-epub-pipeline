# 制作记录：电影与游戏制作管线基础（个人学习中译稿）

本文件是本书唯一的状态与过程记录（docs/TASK_LAYOUT.md）。任务配置 `jobs/production-pipeline-fundamentals-zh.toml`，路线 `epub-translation`（docs/JOB_CONFIG.md）。

评估与制作说明见本任务的 `README.md`。

## 当前交付

- 日期：2026-11-29
- SBP 源：`work/production-pipeline-fundamentals-zh/source`
- lint：合计：0 error，2 warning
- epubcheck：{'fatal': 0, 'error': 0, 'warning': 0}
- EPUB：`D:\text\BookInbox\电影与游戏制作管线基础（个人学习中译稿）.epub`
- HTML：`D:/Text/_tools/ebook-workbench/work/production-pipeline-fundamentals-zh/exports/html-front`

## 任务配置中的历史检查结果（原 [quality]，2026-12-02 迁入）

```toml
[quality]
status = "html_translation_complete_personal_study"
html_sha256 = "c3dbd38f762f44184e3a3333807d7507423206a4a94fd444cd56984588a07066"
```

## 2026-12-02 交付（sbp_deliver.py）

书目元数据改由任务配置生成：译本 urn:uuid 标识、译者 Claude（个人学习中译）、原书 ISBN 写入 dc:source。

- SBP 源：`work/production-pipeline-fundamentals-zh/source`
- lint：合计：0 error，0 warning
- epubcheck：0 fatal、0 error、0 warning
- HTML：`work/production-pipeline-fundamentals-zh/exports/html-front`
- EPUB：`D:\text\BookInbox\电影与游戏制作管线基础（个人学习中译稿）.epub`
- Selfmade：unchanged、unchanged
- 旧成品备份：`work/production-pipeline-fundamentals-zh/archive/pre-sbp-2026-12-02`

## 2026-12-02 撤销私有仓库发布

用户删除了 GitHub 私有仓库 `production-pipeline-fundamentals-zh`（已用 `gh repo view` 确认不存在）。任务配置去掉 `github_private`，旧发布记录 `review/github-private.json` 移至 `archive/2026-12-02-github-private-removed/`。本书只保留本地交付。
