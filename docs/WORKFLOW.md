# 提取、来源与书目

工程分工见 [ARCHITECTURE](ARCHITECTURE.md)，默认 HTML 展示见 [HTML_READING](HTML_READING.md)，语义结构见 [SBP_SPEC](SBP_SPEC.md)，展示见 [PRESENTATION](PRESENTATION.md)，EPUB 打包见 [EPUB_STYLE_STANDARD](EPUB_STYLE_STANDARD.md)，全文阅读见 [CONTENT_READING](CONTENT_READING.md)，全书视觉验收见 [VISUAL_QA](VISUAL_QA.md)，英文译写见 [TRANSLATION_WORKFLOW](TRANSLATION_WORKFLOW.md)，交付见 [DELIVERY](DELIVERY.md)。本页只描述提取、版本和书目核对；任务入口与格式路线见 ARCHITECTURE。

## 原文从哪里来

助手先执行 [原始文件归档](SOURCE_ARCHIVE.md)，将主文件和全部补充文件保存到本书 `sources/`。助手完成复制一致性核对后，从归档路径提取和阅读内容。原件归档是每本书的固定步骤。

| 源页特征 | 主路径 | OCR 的位置 |
| --- | --- | --- |
| PDF，原生文本可靠 | `parse_book.py --job`：MinerU 取文字层与版面块；`layout_pages.py` 出页包，按原页核对阅读顺序与视觉结构（LAYOUT_BOOKS） | 不运行（`[source] text_layer = true`） |
| PDF，文本层乱码或乱序 | 同上，但在任务配置里写 `text_layer = false`，按扫描件处理；文字层只作参考 | 主识别链，须回到原页确认 |
| PDF，扫描页 | 同上，MinerU 识别原页图像中的文字与版面块，保留图表、公式证据 | 主识别链，不是只有辅助验证 |
| 出版社 EPUB（语义化 XHTML） | `epub_extract.py` 按叶级块（p、标题、列表项、图注、术语、索引项）切单元，保留内联标签、链接和分页锚点 | 不需要；原 EPUB 渲染即“原页”依据 |
| 扫描乐谱书 | `score_pages.py` 谱线与编号检测，`score_book.py` 切谱例（SCORE_BOOKS） | 只用于文字页和编号 |

**当前实况：** Faber 成人钢琴教程走 MinerU 版面块（OCR）加逐页阅读；早期的 Rig It Right 使用 PDF 原生文本，运筹学、混音指南用 MinerU 输出 markdown 再进旧链。用 OCR 的书不能称为“纯当前助手逐页视觉直出”或“OCR 仅作旁证”；版面链里的漏识与误识由逐页阅读原图补正（`data-en`），并在翻译来源记录中留下痕迹。

原页是最终依据。当前助手应对照页图判断标题、阅读顺序、颜色、间距、脚注和图文关系；不能只凭识别文本做语义润色来修复原文。人名、数字、公式和分歧项回查原页，不清楚就标记待核对或保留原图，不凭上下文补造。英文由助手直接译写，不代表上游原文提取没有 OCR。

## 本阶段输出

助手记录版本、完整来源、目录和提取路线。助手保存未经修订的解析证据，并从已完成的页段继续。后续阅读、译写、排版、验收与交付按 ARCHITECTURE 中的对应标准执行。

## 书目元信息与封面

- 从书名页/版权页核对 ISBN；有 ISBN 必须按 ISBN 查询豆瓣或国外公开书目。豆瓣无条目/受限时改查出版社、Open Library、Google Books、WorldCat 等，不因本地已有封面跳过版本核验。无 ISBN 用书名+作者+版次核对，不能凭同名搜索首条合并。
- 整理书名/副标题、作者、译者、出版社、出版年、版次、语言、ISBN、简介与封面，核对同版同语言；冲突回查版权页，缺失项留待核对，不编造。来源链接和查询日期保存到任务记录。
- 封面选同版本清晰图并下载验证，嵌入 EPUB、声明为封面资源；Obsidian 保存有效本地附件。没有可靠公开封面可取原书封面，不能拿别版或远程链接充数。
- 核验信息写入成品 OPF 支持的元数据及必要书目信息页，不只改文件名；核对阅读器标题/作者/封面和 Obsidian 一致，沿用既有书目键。原 PDF/版权信息不改。自译版注明 AI 自译和源版本，源 ISBN 作为来源信息，不冒充新中文出版版 ISBN；成品使用独立标识。

## 能力与路线变更

`scripts/parse_book.py` 负责 PDF 分段解析（版面块）；`scripts/epub_extract.py` 负责 EPUB/XHTML 来源；覆盖检查分别是 `layout_assemble.py --check`（版面块）、`unit_translation.py check`（EPUB 单元）、`sbp_coverage.py`（EPUB 输入到 SBP 的文字覆盖）。每本书的原文提取、翻译来源、内容复核和阅读器验证分别写进制作记录，不能以“AI 制作”统称后掩盖差异。

更换识别后端先用正文、目录、脚注、图表/公式及低清页对比字符错误、顺序和漏识别，不只看单张漂亮页面。如需扫描书全程由当前助手视觉读录，须实际逐页处理并记录覆盖；仅修改规范不算已切换解析器。
