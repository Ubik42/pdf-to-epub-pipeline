# 文档制作工程约束

助手先读 `docs/ARCHITECTURE.md`，按其中的任务类型加载所需标准。工程规则只在对应标准中定义；本文件负责执行边界。

- **默认同时输出 HTML 阅读版和 EPUB**（`docs/HTML_READING.md`、`docs/EPUB_STYLE_STANDARD.md`），两者都从同一份 SBP 源构建，用 `scripts/sbp_deliver.py --job jobs/<id>.toml --apply` 一次交付。用户明确只要一种时才只出一种。
- 两种输出都从 SBP 语义源构建（`docs/SBP_SPEC.md`、`docs/SBP_PIPELINE.md`）：内容问题改映射表或 SBP 源，不改成品；lint 为 0 error 才构建。
- 助手先归档全部实际使用的原件，再解析和制作。当前制作路径使用本书的归档文件。
- 助手必须读完制作范围的全部文字，并用自身视觉能力检查原页（PDF 页图或原 EPUB 渲染）和成品。整书交付必须覆盖全书；样章交付按用户指定范围记录。脚本统计与截图生成分别记录，不能替代实际阅读和视觉判断。
- 助手恢复原书内容关系，并为标题、正文、图注和特殊区域设计可见区别。助手禁止在正文添加制作页号、注释返回按钮和原页跳转包装。
- 英文译写由当前助手或同模型子代理完整读译并回读（`docs/TRANSLATION_WORKFLOW.md`）；不使用外部翻译服务或本地小模型，除非用户明确改变路线。记录真实来源，保留版权、出版信息和准确的技术标识。
- 助手把制作资料保存在本工程。助手按任务目录规则管理临时文件和备份，禁止为聊天链接复制到工程外。
- 本地交付：HTML 留在 `work/<id>/exports/html-front/`，EPUB 放 `D:\text\BookInbox`；`sbp_deliver.py` 先把旧成品备份到 `work/<id>/archive/pre-sbp-<日期>/`，构建并通过 epubcheck（0 fatal、0 error、0 warning）后自动调用 `sync_selfmade.py` 在 `D:\text\Selfmade` 建链接（`docs/DELIVERY.md`）。
- **发布只在用户明确指定时执行**：GitHub 私有仓库（`publish_github_private.py`）或知乎草稿（`export_zhihu_draft.py` + `social-platform-publisher` Skill）。受版权保护的书和自译稿不得公开发布：不建公开仓库、不开 Pages、知乎只存草稿。云同步和推送本工程仓库同样需要用户要求。
- 助手仅在相关内容或样式改变后执行对应检查。助手先完成有真实内容的阅读样式，再扩展全书。

长期任务按章节或连续内容批次推进。助手把实际进度、修订和未完成范围保存到 `work/<id>/review/production-record.md`（每本书唯一的记录，`docs/TASK_LAYOUT.md`），并从记录续跑。
