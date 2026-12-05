# 交付与发布

交付分两层：**本地交付**是每本书的固定收尾；**发布**只在用户明确指定目标时执行。两层都先按 [原始文件归档](SOURCE_ARCHIVE.md) 运行 `archive_sources.py --verify`，确认原件存在、字节数与 SHA-256 一致，并在报告中记录结果。

交付前助手确认：CONTENT_READING 的全文阅读、当前格式标准（HTML_READING 或 EPUB_STYLE_STANDARD）的样式方案、VISUAL_QA 的成品检查均已完成；成品中没有制作跳转和可见返回控件。校对稿名称沿用真实版本身份，不能借该名称省略工作。

## 本地交付

| 格式 | 成品位置 | Selfmade | 书库 |
| --- | --- | --- | --- |
| HTML | `work/<id>/exports/html-front/`（入口 `index.html`） | Windows 快捷方式 `<书名>（HTML）.lnk` → `html-front/index.html` | 不进 Koodo；如有原书书目，在 Obsidian 书目里加阅读链接 |
| EPUB | `D:\text\BookInbox\<文件>.epub`（唯一当前成品） | 文件符号链接 → BookInbox 成品 | 首次按 obsidian-book-library 流程用 `ingest_book.py` 进 Koodo/Obsidian（只做本地导入）；之后每次交付按 `koodo_key` 自动修订，不重新导入 |

- 两种成品默认一起交付：`scripts/sbp_deliver.py --job jobs/<id>.toml --apply`（任务配置写 `[sbp] source`）。脚本要求 lint 0 error，把当前 html-front 和 BookInbox 中的 EPUB 备份到 `work/<id>/archive/pre-sbp-<日期>/`，再构建；EPUB 通过 epubcheck（0 fatal、0 error、0 warning，与 EPUB_STYLE_STANDARD 相同）才替换 BookInbox 成品，随后自动运行 `sync_selfmade.py --job <job> --apply` 建立或核对 Selfmade 链接。交付记录写在 `work/<id>/review/sbp/delivery.json`（含 lint、epubcheck 和链接状态），并在 `review/production-record.md` 末尾追加本次交付一节。
- `D:\text\Selfmade` 是自制阅读版的统一入口，不另存副本：HTML 用 `.lnk` 快捷方式直接打开 `index.html`（符号链接会让浏览器按 Selfmade 解析相对路径，图片和样式失效），EPUB 用文件符号链接。HTML 成品留在工程内，不复制到工程外。
- 在 `jobs/<id>.toml` 的 `[paths]` 登记：HTML 用 `html`（指向 `index.html`）和可选 `selfmade_html_name`；EPUB 用 `publish_epub`、可选 `selfmade_name` 和 `koodo_key`（这本书在 Koodo 中的书号，首次入库后登记）。
- Koodo 修订：交付写完 `delivery.json` 后，`sbp_deliver.py` 按 `koodo_key` 调用 `scripts/koodo_revise_book.mjs`，通过 Koodo 自身的编辑入口把该书号的文件换成本次 EPUB，书名、作者、出版社和简介保持不变，封面取自 EPUB。脚本先把数据库、原书文件和解析缓存备份到 `work/<id>/archive/library-before-<时间>/`（只保留最近一份），读回核对路径与 MD5，再移走旧解析缓存。Koodo Reader 正在运行时跳过这一步，记录补跑命令；没有 `koodo_key` 时只报告指向该 EPUB 的 Koodo 记录，不导入。结果写入 `delivery.json` 的 `koodo` 和制作记录。不得为重新交付再运行 `ingest_book.py`，否则会产生重复书号。
- 链接维护统一用同一个脚本（交付时自动调用；修改链接登记后也可单独运行）；同名冲突、坏链、成品缺失只报告，不覆盖、不静默删除；Windows 不允许建符号链接时报告权限问题，不退化为复制或 `.lnk`。

```powershell
# 只报告登记任务的目标与链接
.venv\Scripts\python.exe scripts\sync_selfmade.py
# 为已存在的成品创建链接
.venv\Scripts\python.exe scripts\sync_selfmade.py --apply
```

一本书在书库只有一条书目、一个 Koodo 阅读入口，入口指向本工程的成品。制作用的原始 PDF 只归档在 `work/<id>/sources/`，不单独导入 Koodo；已经导入的，首次交付时按 obsidian-book-library 合并（原件书号登记到 `catalog_policy.json` 的 `derived_formats` 后移入 Koodo 回收站；原件书号上已有总结时，把 `koodo_key` 设为原件书号，由修订换成成品）。

EPUB 额外顺序：候选通过全部要求（含 WORKFLOW 的书目元信息与封面核验）→ 备份并更新 BookInbox → 维护 Selfmade → 按 `koodo_key` 修订 Koodo → 维护书目与阅读入口的对应（同源成品不另建书目、不重复导入）→ 核对 EPUB/Koodo/Obsidian 的书名、作者、版本与封面 → 保存报告。Koodo 修订保持稳定书目键和注释，先备份数据库、EPUB 及解析缓存；阅读位置可能失效，不承诺无损恢复。

## 发布（只在用户明确指定时）

用户在当前对话里点名目标（“传到 GitHub 私有仓库”“把第 5 章放到知乎草稿”）才执行，一次指定只覆盖这一次。默认不发布，不做云同步。自译稿和受版权保护的书**不得公开发布**：不建公开仓库，不开 GitHub Pages，知乎只存草稿。用户要求公开发布受版权保护的整书时，助手说明版权限制并提供私有方案。

### GitHub 私有仓库

```powershell
.venv\Scripts\python.exe scripts\publish_github_private.py --job jobs\<id>.toml --repo <仓库名> --create
```

- 仓库名默认用 `<book_id>`；脚本在 `gh` 当前账号下创建 **private** 仓库，推送前检查可见性，不是 PRIVATE 就拒绝推送；不启用 Pages。
- 内容为 `exports/html-front/` 全部文件加一份简短 README（书名、原书信息、私有说明）。脚本在 `work/<id>/temp/github-private/` 临时克隆，推送后删除，`exports/` 只保留一份成品；发布记录写入 `review/github-private.json`。
- 在任务 toml 的 `[paths]` 登记 `github_private = '<owner>/<repo>'`。成品更新后，只有用户再次要求时才重新推送。
- 用 `gh api repos/<owner>/<repo>` 核对 `private=true`、`has_pages=false` 和根目录文件，再向用户报告仓库链接。

### 知乎草稿

```powershell
.venv\Scripts\python.exe scripts\export_zhihu_draft.py --job jobs\<id>.toml --pages ch6.html [ch7.html ...]
```

- 用户指定章节；每个 HTML 页面导出为一篇草稿素材：`D:\Obsidian\Work\分享\<书名>-<章名>.md`，配图在同名目录，文首注明出处与“个人学习译稿”。
- 然后按 `social-platform-publisher` Skill 在知乎创作中心写文章：粘贴渲染后的正文，经编辑器上传图片，**只保存草稿**；用户明确要求时才发布。完成后在本地稿末尾记录平台、链接和日期，并把草稿链接告诉用户。
- 一章过长（超过知乎单篇限制）时按 h2 小节拆成多篇，标题加“（上）（下）”或小节号。

## 报告

每次交付或发布后，在 `work/<id>/review/` 保存结果（成品指纹、链接、仓库或草稿地址、日期），并更新任务 README 与 `jobs/<id>.toml` 的状态。历史成品按真实状态登记，链接创建不等于质量验收。
