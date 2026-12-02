# 电影与游戏制作管线基础（个人学习中译稿）

原书：*Production Pipeline Fundamentals for Film and Games*，Renee Dunlop 主编，Focal Press（Taylor & Francis）2014 年第 1 版。来源为出版社语义化 XHTML EPUB（EPUB ISBN 9781317936220），无需 OCR。

## 当前状态

当前状态与交付见 `review/production-record.md`（HTML 阅读版与 EPUB 由同一份 SBP 源交付）。以下为 2026-11-22 首次交付时的说明。

- 输出格式：HTML 阅读版（默认格式；用户选择不做 EPUB）。入口 `exports/html-front/index.html`，26 页、80 张原书插图，约 50 MB。
- 本地交付：`D:\text\Selfmade\电影与游戏制作管线基础（HTML）.lnk` 是指向 `exports/html-front/index.html` 的快捷方式。
- 发布：曾按用户要求上传到 GitHub 私有仓库；2026-12-02 用户已删除该仓库，本书不再发布。旧发布记录移至 `archive/2026-12-02-github-private-removed/`。
- 译写：4,276/4,276 个可译单元全部完成并通过 `unit_translation.py check`。ch2（插章 2A）由主会话直接译写作为样章；其余 24 个文档由同模型（Claude Opus）子代理按 `editing/TRANSLATOR_BRIEF.md` 直接读译并回读。未使用外部机翻服务或本地模型。逐文档记录见 `review/reading-progress.jsonl`。
- 主会话抽查 6 个文档的随机段落英中对照，并处理子代理标记的疑点：ch18-0019、ch19-0008 加译注；ch19 图注编号改为 12A.1；ch9 两行配置命令去掉子代理添加的注释；术语表“#”分组改为“数字”；致谢小标题去掉多余前缀。
- 静态检查：`review/html-front/static-qa.json`，内部链接 0 失效，无残留“Figure/Interlude”图注；残余纯英文块均为路径、命令、人名列表或网址。
- 浏览器检查：1400px 宽屏（首页、ch6 侧栏框、ch7 深色主题）和 375px 窄屏（ch2 正文与图注、目录抽屉、图片放大、术语表、索引）已目视。
- 原件归档已复核（SHA-256 一致）。未云同步，未公开上传。

## 已知限制

- 源 EPUB 的作者行在多章把多位作者与一人职位连写，照原结构译出。
- 原书若干笔误按原意翻译，记录在 `editing/imported/*.json` 的 notes。
- 2026-11-22 通用化提取脚本时修正了单元开头 `<`/`&` 未转义的问题，22 个单元源哈希更新并全部重新导入；旧批次存于 `archive/2026-11-22-pre-generic-extract/`。
- 图中文字未翻译。

## 文件

| 路径 | 用途 |
| --- | --- |
| sources/ | 原 EPUB 与 manifest |
| extraction/epub, extraction/units.json | 解包原件与翻译单元（含 XPath 与分页锚点） |
| editing/glossary.md, TRANSLATOR_BRIEF.md | 术语表与译者规范 |
| editing/front.html | HTML 首页文字（书名、说明） |
| editing/translated/ | 译文分片（ch2.json 为主会话样章，parts/ 为子代理分片） |
| editing/imported/ | 校验后的译文，构建的唯一输入 |
| exports/html-front/ | HTML 阅读版 |
| review/ | 阅读记录、构建报告、静态检查、发布记录 |

重建（在工程根目录）：修改 `editing/imported` 后 `unit_translation.py --job jobs/production-pipeline-fundamentals-zh.toml import <stem>` → `sbp_from_job.py --job jobs/production-pipeline-fundamentals-zh.toml` → `sbp_deliver.py --job jobs/production-pipeline-fundamentals-zh.toml --apply`（路线 `epub-translation`，docs/JOB_CONFIG.md）。
