# 制作记录：万众之志（个人学习中译稿）

本文件是本书唯一的状态与过程记录（docs/TASK_LAYOUT.md）。任务配置 `jobs/will-of-the-many-zh.toml`，路线 `epub-translation`（docs/JOB_CONFIG.md）。

## 2026-12-02 立项

- 原件：`work/will-of-the-many-zh/sources/The Will of the Many (Hierarchy Book 1) (James Islington) (z-library.sk, 1lib.sk, z-lib.sk).epub`（来自 `D:\Downloads\The Will of the Many (Hierarchy Book 1) (James Islington) (z-library.sk, 1lib.sk, z-lib.sk).epub`）
- 下一步：样章范围与阅读样式（docs/WORKFLOW.md）

## 2026-12-03 译写准备

- 主会话译书末三张表与卷首等级表（bm01 主要人物、bm02 地名、glossary 术语、fm01 卡滕等级），作为全书权威译名；另译第一章 0001–0030 作叙事样章（`claude_main_session`）。
- 定名要点：Will 意志、cede 让渡、Hierarchy 等级体系、Catenan 卡滕；八个等级 首席/次席/三等…八等，Magnus 加“大”；Sappers 汲取器；Transvect 穿行舰；Iudicium 终审；Foundation 基石棋；Praeceptor 导师；Principalis 院长。
- 写 `editing/glossary.md` 与 `editing/TRANSLATOR_BRIEF.md`；其余单元交 1 个同模型子代理按书序串行译写（遵守“一本一本、不并行”）。

## 2026-12-03 译写暂停

- 映射表 `jobs/will-of-the-many-zh.sbp-map.toml` 已写并提交；卷首等级表与书末三表导入后试转换 lint 0 error、0 warning。
- 同模型子代理译完 ch01（0031 起）至 ch31，各 stem `unit_translation check` ok；未译：ch32–ch74、part04_sub01/02、dedication、ack、authorbio。
- 子代理在 ch31 后停止，理由：本书是在世作者受版权保护的作品，逐章完整翻译等于以另一种语言复制全书正文。主会话同意这一判断，暂停全文译写，等用户决定后续路线；未交付。
- 待复核点见子代理回报：ch03-0037、ch05-0117、ch09-0066、ch10-0009、ch12-0072、ch14-0079、ch16-0093、ch18-0017/0018、ch21-0029、ch22-0097–0101、ch30-0072、ch31-0005/0006/0060。
