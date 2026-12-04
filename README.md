# 电子书整理工程（ebook-workbench）

把本地 PDF、EPUB 等文档制作成可读、可追溯的阅读版：**默认同时输出静态 HTML 阅读版和 EPUB 3**，两者从同一份 SBP 语义源构建，用 `scripts/sbp_deliver.py --job jobs/<id>.toml --apply` 一次交付。英文书由 AI 直接完整读译为中文。源文件不修改；中间结果可追溯到原始页码或原 XHTML 单元。

入口：[工程架构](docs/ARCHITECTURE.md)（制作链、按任务读哪份规则、脚本索引）。

## 制作链

```
原件归档 → 提取 → 阅读与原页核对 → （英文书）直接译写 → SBP 语义源（lint 0 error）
        → HTML 阅读版 + EPUB → 阅读验收 → 本地交付 → （用户指定时）GitHub 私有仓库 / 知乎草稿
```

| 规则 | 内容 |
| --- | --- |
| [SOURCE_ARCHIVE](docs/SOURCE_ARCHIVE.md) | 原件归档与指纹核对 |
| [TASK_LAYOUT](docs/TASK_LAYOUT.md) | 每本书的任务目录与收尾 |
| [WORKFLOW](docs/WORKFLOW.md) | 来源类型（文本层 PDF、扫描 PDF、出版社 EPUB）、提取与书目核对 |
| [CONTENT_READING](docs/CONTENT_READING.md) | 全文阅读与原页理解 |
| [SBP_SPEC](docs/SBP_SPEC.md) / [SBP_PIPELINE](docs/SBP_PIPELINE.md) | 语义源格式与构建链 |
| [TRANSLATION_WORKFLOW](docs/TRANSLATION_WORKFLOW.md) | 英文直接译写 |
| [HTML_READING](docs/HTML_READING.md) | HTML 阅读版：模板、界面、验收 |
| [EPUB_STYLE_STANDARD](docs/EPUB_STYLE_STANDARD.md) | EPUB 排版标准 |
| [VISUAL_QA](docs/VISUAL_QA.md) | 成品视觉检查 |
| [DELIVERY](docs/DELIVERY.md) | 本地交付（Selfmade）与用户指定时的发布 |
| [CASE_STUDIES](docs/CASE_STUDIES.md) | 历史案例与经验 |

## 书目与公开范围

各书状态以 `work/<book_id>/review/production-record.md` 为准，成品入口在 `D:	ext\Selfmade`。本仓库公开转换程序、排版规则和处理记录；源文件、整书正文、书中图片和成品不纳入 Git，项目代码公开不代表原书获得开放许可。

## 工作区边界

| 路径 | 内容 |
| --- | --- |
| `D:\text\BookInbox` | 统一收件箱：待制作的源 PDF/EPUB 与 EPUB 成品（原 `PDFBookInbox` 已并入）；制作前把源文件复制归档进任务 `sources/` |
| `D:\Downloads` | 也可作为源文件接收位置 |
| `work/<book_id>/` | 原件、提取、修订、成品与检查记录；不提交 Git |
| `work/<book_id>/exports/html-front/` | HTML 阅读版 |
| `D:\text\Selfmade` | 自制阅读版入口：HTML 为指向 `index.html` 的 `.lnk` 快捷方式，EPUB 为文件符号链接；不另存副本 |
| `templates/html-book/` | 默认 HTML 模板；`templates/html-reader/` 为谱例书单页变体 |

本机 Text 链路：用户把 PDF 或 EPUB 放进 BookInbox 或 Downloads；本工程制作 HTML 与 EPUB；成品经 Selfmade 链接阅读；EPUB 再由 obsidian-book-library 流程入 Koodo 与 Obsidian。GitHub 私有仓库和知乎草稿只在用户指定时使用。

## 核心决策

- 可靠文本层优先原生提取；扫描页用 MinerU（`--ocr-mode ocr`）识别后整理校订；出版社 EPUB 直接按 XHTML 结构切单元，无需 OCR。原页是最终依据。
- 英文由当前助手或同模型子代理直接读译并回读，一次只用一个子代理，一本一本做；不用外部机翻或本地模型。
- 每书独立续跑；候选构建不自动发布；发布只在用户明确指定时进行，受版权保护的书只发私有仓库或知乎草稿。

## 本地环境

使用 Python 3.12 与 `requirements.txt`。MinerU 模型权重存于用户的 `.mineru/models`，不进入仓库：

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
.venv\Scripts\mineru-kit.exe models download --tier standard --small-backend onnx --vlm-engine llama-cpp --source modelscope
```

每本书的元数据、源文件指纹和输出路径写入 `jobs/<id>.toml`。发布到 GitHub 私有仓库需要已登录的 `gh`。
