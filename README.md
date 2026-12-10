# PDF 转 EPUB 制作管线（ebook-workbench）

把本地 PDF（文字层或扫描件）和 EPUB 制作成可重排、可追溯的阅读版：**同一份 SBP 语义源同时构建静态 HTML 阅读版和通过 epubcheck 的 EPUB 3**。工程面向个人书库的整书制作：扫描 PDF 用 MinerU 做版面识别，英文书由 AI 直接完整译成中文，每段内容都能回溯到原书页码或原 XHTML 单元。

> **English summary:** A PDF-to-EPUB conversion pipeline for personal ebook production. It turns text-layer PDFs, scanned PDFs (MinerU OCR and layout parsing) and publisher EPUBs into one semantic source in the [Semantic Book Profile (SBP)](https://github.com/Ubik42/semantic-book-profile), then builds both a static HTML reading edition and an EPUB 3 that passes epubcheck with 0 errors and 0 warnings. English books can be fully translated into Chinese by an AI assistant, with every unit traceable to its source page. Source files are never modified.

入口文档：[工程架构](docs/ARCHITECTURE.md)（制作链、按任务读哪份规则、脚本索引）。

## 特性

- **三类输入，同一后段**：文字层 PDF 原生提取；扫描 PDF 用 MinerU 版面块 + 逐页阅读整理；出版社 EPUB 按 XHTML 结构切单元，无需 OCR。扫描乐谱书另有谱线检测与按编号切图的前端。
- **SBP 语义源**：所有书先转成 [SBP](docs/SBP_SPEC.md)（EPUB 3 的严格子集），`sbp_lint.py` 必须 0 error 才能构建。内容问题在映射表、页片段或 SBP 源中修改，再重新构建，不在成品里改。
- **两种成品**：静态 HTML 阅读版（双击 `index.html` 即可阅读，无服务器、无联网依赖）和 EPUB 3；EPUB 只有在 epubcheck 0 fatal、0 error、0 warning 时才替换旧成品。
- **英文直接译写**：英文书由当前助手或同模型子代理逐单元读译并回读，每单元保留原文与译文记录；不用外部机翻。
- **可追溯**：原件只读归档并记录 SHA-256；中间结果保留原书页码或原 XHTML 单元；文字修正写明对照来源。
- **一条命令交付**：`sbp_deliver.py` 依次完成 lint、构建、epubcheck、备份旧成品、更新书库链接和交付记录。

## 制作链

```
原件归档 → 提取 → 阅读与原页核对 → （英文书）直接译写 → SBP 语义源（lint 0 error）
        → HTML 阅读版 + EPUB → 阅读验收 → 本地交付 → （用户指定时）GitHub 私有仓库 / 知乎草稿
```

| 输入 | 前端脚本 | 进入 SBP |
| --- | --- | --- |
| 出版社 EPUB（中文） | — | `sbp_from_epub.py` |
| 出版社 EPUB（英文，需中译） | `epub_extract.py` → 逐单元译写 → `unit_translation.py import` | `sbp_from_job.py` |
| PDF（文字层或扫描；正文书、教材、图文混排） | `parse_book.py`（MinerU）→ `layout_pages.py` → 逐页片段 → `layout_assemble.py` | `sbp_from_xhtml.py` |
| 扫描乐谱书 | `score_pages.py` → `score_book.py` | `sbp_from_xhtml.py` |

## 安装与快速开始（Installation & Quick Start）

需要 Windows、Python 3.12 和 [uv](https://github.com/astral-sh/uv)；构建 EPUB 时检查需要 Java 与 [epubcheck](https://github.com/w3c/epubcheck) 5.4。MinerU 模型权重存于用户的 `.mineru/models`，不进入仓库。

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
.venv\Scripts\mineru-kit.exe models download --tier standard --small-backend onnx --vlm-engine llama-cpp --source modelscope
```

本机路径（书库、epubcheck、Java）写在 `config/local.toml`，模板见 `config.example.toml`。

新建一本书的任务：一步建目录、归档原件、写任务配置与制作记录（不加 `--apply` 时只打印计划）。

```powershell
.venv\Scripts\python.exe scripts\new_job.py "D:\Downloads\book.pdf" --id my-book --title "书名" --apply
```

按任务配置选择的前端得到 SBP 源后，检查并交付：

```powershell
.venv\Scripts\python.exe scripts\sbp_lint.py work\my-book\source
.venv\Scripts\python.exe scripts\sbp_deliver.py --job jobs\my-book.toml --apply
```

样例测试：`python -m unittest discover -s tests`。

## 制作结果（Results）

`jobs/` 中登记了 27 个整书任务，包括小说、经济学与运筹学教材、音乐理论与视唱教程、钢琴教材和三维动画绑定技术书。部分案例（详见 [CASE_STUDIES](docs/CASE_STUDIES.md)）：

| 书 | 源件 | 结果 |
| --- | --- | --- |
| 《运筹学（第5版）》 | 526 页纯扫描，公式与表格密集 | 238 图、10,779 处 MathML、257 个表格；EPUBCheck 零错误、零警告 |
| 《混音指南（第4版）》 | 557 页中文扫描，双栏目录、脚注与灰框 | 709 条目录、71 处脚注；EPUBCheck 零错误、零警告 |
| 《电影与游戏制作管线基础》 | 英文出版社 EPUB，80 图、术语表与索引 | 切分 4,276 个单元完整中译；子代理标出 30 余处原书笔误 |
| 《单声部视唱教程》上下册 | 402 页 1 位扫描，1109 条编号视唱曲 | 编号 1–1109 连续无缺，乐谱页两轮逐页复核 |
| 《成人钢琴启蒙全能教程》第 1、2 册 | 185 + 201 页彩色扫描教材，英文需中译 | 两册 lint 0/0、epubcheck 0/0/0 |

各书状态以 `work/<book_id>/review/production-record.md` 为准。

## 规则文档

| 规则 | 内容 |
| --- | --- |
| [SOURCE_ARCHIVE](docs/SOURCE_ARCHIVE.md) | 原件归档与指纹核对 |
| [TASK_LAYOUT](docs/TASK_LAYOUT.md) | 每本书的任务目录与收尾 |
| [WORKFLOW](docs/WORKFLOW.md) | 来源类型（文本层 PDF、扫描 PDF、出版社 EPUB）、提取与书目核对 |
| [CONTENT_READING](docs/CONTENT_READING.md) | 全文阅读与原页理解 |
| [SBP_SPEC](docs/SBP_SPEC.md) / [SBP_PIPELINE](docs/SBP_PIPELINE.md) | 语义源格式与构建链 |
| [LAYOUT_BOOKS](docs/LAYOUT_BOOKS.md) / [SCORE_BOOKS](docs/SCORE_BOOKS.md) | PDF 版面链与扫描乐谱链 |
| [TRANSLATION_WORKFLOW](docs/TRANSLATION_WORKFLOW.md) | 英文直接译写 |
| [HTML_READING](docs/HTML_READING.md) | HTML 阅读版：模板、界面、验收 |
| [EPUB_STYLE_STANDARD](docs/EPUB_STYLE_STANDARD.md) | EPUB 排版标准 |
| [VISUAL_QA](docs/VISUAL_QA.md) | 成品视觉检查 |
| [DELIVERY](docs/DELIVERY.md) | 本地交付与用户指定时的发布 |
| [CASE_STUDIES](docs/CASE_STUDIES.md) | 历史案例与经验 |

## 工作区边界

| 路径 | 内容 |
| --- | --- |
| `D:\text\BookInbox` | 统一收件箱：待制作的源 PDF/EPUB 与 EPUB 成品；制作前把源文件复制归档进任务 `sources/` |
| `D:\Downloads` | 也可作为源文件接收位置 |
| `work/<book_id>/` | 原件、提取、修订、成品与检查记录；除制作记录外不提交 Git |
| `work/<book_id>/exports/html-front/` | HTML 阅读版 |
| `D:\text\Selfmade` | 自制阅读版入口：HTML 为指向 `index.html` 的 `.lnk` 快捷方式，EPUB 为文件符号链接；不另存副本 |
| `templates/html-book/` | 默认 HTML 模板；`templates/html-reader/` 为谱例书单页变体 |

本机 Text 链路：用户把 PDF 或 EPUB 放进 BookInbox 或 Downloads；本工程制作 HTML 与 EPUB；成品经 Selfmade 链接阅读；EPUB 再由 obsidian-book-library 流程入 Koodo 与 Obsidian。GitHub 私有仓库和知乎草稿只在用户指定时使用。

## 核心决策

- 可靠文本层优先原生提取；扫描页用 MinerU（`--ocr-mode ocr`）识别后整理校订；出版社 EPUB 直接按 XHTML 结构切单元。原页是最终依据。
- 英文由当前助手或同模型子代理直接读译并回读，一次只用一个子代理，一本一本做；不用外部机翻或本地模型。
- 每书独立续跑；候选构建不自动发布；发布只在用户明确指定时进行，受版权保护的书只发私有仓库或知乎草稿。

## 公开范围与许可（License）

本仓库公开转换程序、排版规则和处理记录；源文件、整书正文、书中图片和成品不纳入 Git。项目代码公开不代表原书获得开放许可。SBP 规范与通用工具的公开版本在 [semantic-book-profile](https://github.com/Ubik42/semantic-book-profile)（MIT）。本仓库代码以 [MIT 许可](LICENSE) 发布。
