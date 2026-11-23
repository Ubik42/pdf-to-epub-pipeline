# 原始文件归档

每本书必须在 `work/<book_id>/sources/` 保存制作实际使用的全部原始文件。助手在解析前完成主文件归档；助手收到补页、另一册或替换版本后，先归档新文件，再使用它。任务的 `source_ready` 状态表示原始文件已经归档并通过一致性核对。

## 保存内容与位置

- `sources/` 保存主 PDF、补充 PDF、补页图片，以及实际作为内容来源的其他文件。助手保留原始文件名和文件字节。
- `sources/manifest.json` 保存每个文件的角色、最初路径、归档相对路径、SHA-256、字节数、归档时间及版本或使用范围说明。补页记录必须说明原书页码和对应 PDF 页码。
- `BookInbox` 和 Downloads 是接收文件的位置（`PDFBookInbox` 已于 2026-11-22 并入 `BookInbox`）。任务的长期制作路径指向 `sources/` 中的文件。
- `source-scans`、OCR 结果、页图和 Koodo 备份分别保存各自的处理结果。助手仍须保存完整的来源 PDF。
- BookInbox 保存唯一当前 EPUB 成品，Selfmade 保存成品符号链接。原始文件归档属于制作证据，与成品链接规则分别执行。

助手复制原文件到 `sources/`，保留用户提供位置上的文件。助手不得移动、删除或修改用户的原文件。助手核对复制前后的 SHA-256 和字节数。归档内容保持原始字节；助手将裁切、旋转、修复和 OCR 结果另存。

助手遇到同名且内容相同的归档文件时复用文件。助手遇到同名且内容不同的文件时使用明确的版本子目录，并分别登记，禁止覆盖旧源件。助手不得将不同版本的页码与内容混用。

## 执行与复查

助手使用工程归档工具，指定任务、角色与原始路径：

```powershell
.venv\Scripts\python.exe scripts\archive_sources.py --work work/<book_id> --role primary --source '<原始PDF路径>' --note '<版本说明>'
.venv\Scripts\python.exe scripts\archive_sources.py --work work/<book_id> --role supplement --source '<补充PDF路径>' --note '<原书页码与PDF页码>'
.venv\Scripts\python.exe scripts\archive_sources.py --work work/<book_id> --verify
```

助手完成归档后更新 `jobs/*.toml`、当前来源清单与补页来源记录，使制作流程使用归档路径。助手在记录中保留最初路径。历史日志、历史报告和旧版备份保留当时的真实路径，禁止批量改写历史。

助手在交付前核对全部登记文件仍然存在，并重新检查 SHA-256 与字节数。验收报告记录归档结果。历史任务在下次继续制作或修订时补做归档；缺少原件的历史任务如实记录缺失情况。原始文件、整书提取内容与成品默认保存在本机私有目录，并遵循工程已有的 Git 和发布规则。
