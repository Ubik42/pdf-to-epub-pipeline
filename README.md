# 电子书整理工程（ebook-workbench）

把本地 PDF、EPUB 等文档制作成可读、可追溯的阅读版：**默认输出静态 HTML 阅读版**（每章一页、侧栏目录、字号与主题切换、图片放大，双击即可打开）；EPUB 3 作为次要选项，用户明确要求或需要进 Koodo、电子阅读器时制作。英文书由 AI 直接完整读译为中文。源文件不修改；中间结果可追溯到原始页码或原 XHTML 单元。

入口：[工程架构](docs/ARCHITECTURE.md)（制作链、按任务读哪份规则、脚本索引）。

## 制作链

```
原件归档 → 提取 → 阅读与原页核对 → （英文书）直接译写 → 内容修订
        → HTML 阅读版（默认） / EPUB（次要） → 阅读验收 → 本地交付 → （用户指定时）GitHub 私有仓库 / 知乎草稿
```

| 规则 | 内容 |
| --- | --- |
| [SOURCE_ARCHIVE](docs/SOURCE_ARCHIVE.md) | 原件归档与指纹核对 |
| [TASK_LAYOUT](docs/TASK_LAYOUT.md) | 每本书的任务目录与收尾 |
| [WORKFLOW](docs/WORKFLOW.md) | 来源类型（文本层 PDF、扫描 PDF、出版社 EPUB）、提取与书目核对 |
| [CONTENT_READING](docs/CONTENT_READING.md) | 全文阅读与原页理解 |
| [TRANSLATION_WORKFLOW](docs/TRANSLATION_WORKFLOW.md) | 英文直接译写，含同模型子代理并行译写 |
| [HTML_READING](docs/HTML_READING.md) | 默认 HTML 阅读版：模板、界面、验收 |
| [EPUB_STYLE_STANDARD](docs/EPUB_STYLE_STANDARD.md) | 次要 EPUB 排版标准 |
| [VISUAL_QA](docs/VISUAL_QA.md) | 成品视觉检查 |
| [DELIVERY](docs/DELIVERY.md) | 本地交付（Selfmade）与用户指定时的发布 |
| [CASE_STUDIES](docs/CASE_STUDIES.md) | 历史案例与经验 |

## 已制作书目

此表只列由本工程实际处理的书；“结构校验通过”不等于全书文字和显示均已逐页复核。书籍文件默认不公开。下表各书均已有 HTML 阅读版（EPUB 成品于 2026-11-22 用 `epub_to_html.py` 转换），入口在 `D:\text\Selfmade\<书名>（HTML）`。

| 书名 | 作者／出版社 | ISBN | 格式与状态 | 公开 |
| --- | --- | --- | --- | --- |
| 电影与游戏制作管线基础（个人学习中译稿） | Renee Dunlop 主编／Focal Press | 9781317936220（原版 EPUB） | HTML；出版社 EPUB 提取，4,276 单元全书直译；26 页、80 图；内部链接零失效 | 不公开（私有仓库） |
| [运筹学（第5版）](work/operations-research-5/review/production-record.md) | 《运筹学》教材编写组／清华大学出版社 | 9787302590811 | EPUB；526 页扫描版；EPUBCheck 0 错误 0 警告；内容仍待复核 | 不公开 |
| [混音指南（第4版）](work/mixing-audio-4-zh/review/production-record.md) | 罗伊·伊扎吉／人民邮电出版社 | 9787115651051 | EPUB；AI 全书布局排查与原页重点对照；38 文档、709 目录、71 脚注 | 不公开 |
| [Rig It Right!：Maya 动画绑定概念（第3版）](work/rig-it-right-3-zh/review/production-record.md) | Tina O'Hailey／CRC Press | 9781003431121（原版） | EPUB；全书直接读译 2,977 单元；已本地交付 | 不公开 |
| [The Art of Rigging 第一卷](work/art-of-rigging-vol1-zh/review/production-record.md) | Kiaran Ritchie 等／CG Toolkit | 9780976800309（原版） | EPUB；全书直接读译 2,806 单元；已本地交付 | 不公开 |

本仓库公开转换程序、排版规则和处理记录。源文件、整书正文、书中图片和成品不纳入 Git；项目代码公开不代表原书获得开放许可。

## 工作区边界

| 路径 | 内容 |
| --- | --- |
| `D:\text\BookInbox` | 统一收件箱：待制作的源 PDF/EPUB 与 EPUB 成品（原 `PDFBookInbox` 已并入）；制作前把源文件复制归档进任务 `sources/` |
| `D:\Downloads` | 也可作为源文件接收位置 |
| `work/<book_id>/` | 原件、提取、修订、成品与检查记录；不提交 Git |
| `work/<book_id>/exports/html-front/` | HTML 阅读版（默认成品） |
| `D:\text\Selfmade` | 自制阅读版入口：HTML 为指向 `index.html` 的 `.lnk` 快捷方式，EPUB 为文件符号链接；不另存副本 |
| `templates/html-book/` | 默认 HTML 模板；`templates/html-reader/` 为谱例书单页变体 |

本机 Text 链路：用户把 PDF 或 EPUB 放进 BookInbox 或 Downloads；本工程制作 HTML（默认）或 EPUB；成品经 Selfmade 链接阅读；EPUB 可再由 obsidian-book-library 流程入 Koodo 与 Obsidian。GitHub 私有仓库和知乎草稿只在用户指定时使用。

## 核心决策

- 可靠文本层优先原生提取；扫描页用 MinerU（`--ocr-mode ocr`）识别后整理校订；出版社 EPUB 直接按 XHTML 结构切单元，无需 OCR。原页是最终依据。
- 英文由当前助手或同模型子代理直接读译并回读，不用外部机翻；历史模型译稿保持原来源。
- 每书独立续跑；候选构建不自动发布；发布只在用户明确指定时进行，受版权保护的书只发私有仓库或知乎草稿。

## 本地环境

使用 Python 3.12 与 `requirements.txt`。MinerU 模型权重存于用户的 `.mineru/models`，不进入仓库：

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
.venv\Scripts\mineru-kit.exe models download --tier standard --small-backend onnx --vlm-engine llama-cpp --source modelscope
```

每本书的元数据、源文件指纹和输出路径写入 `jobs/<id>.toml`。发布到 GitHub 私有仓库需要已登录的 `gh`。
