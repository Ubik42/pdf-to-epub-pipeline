# 译写说明（<书名>，逐页片段）

<!-- 模板：复制到 work/<id>/editing/TRANSLATOR_BRIEF.md，替换 <> 中的内容，补“本书约定”一节。规则来源 docs/LAYOUT_BOOKS.md。 -->

你负责一段连续的 PDF 页。对每一页：看原页图像，读 MinerU 分出的文字块，直接写出这一页的中文片段文件。你是同模型子代理，直接读原文、直接写中文、回读核对；不调用任何翻译服务、API 或脚本生成译文。

## 先读

1. 本说明。
2. 术语与约定：`work/<id>/editing/glossary.md`（冲突时以它为准）。
3. 样章片段（格式与风格的范例，至少细读 5 个）：<列出代表各种页型的样章片段>。
4. 片段格式的正式定义：`scripts/layout_assemble.py` 文件头注释。

## 每页的输入

`work/<id>/extraction/pages/pNNN/`（NNN 为三位 PDF 页码）：
- `overlay.jpg`：原页，叠加了编号块框（t = 文字或标题，i = 图，x = 页眉页脚页码）。**每页都必须用 Read 看这张图**。
- `page.jpg`：不带框的原页，看细节时用。
- `blocks.txt`：每块一行：编号、类型、OCR 文字（图块给出切图文件名）。
- `crops/iNN.*`：图块切图；需要确认切图是否完整时看它。

## 每页的输出

`work/<id>/editing/pages/pNNN.xhtml`：

```xml
<page xmlns:epub="http://www.idpf.org/2007/ops" pdf="NNN" printed="印刷页码" producer="claude_same_model_subagent"
      drop="x01 x02 t07" why="t07 在图 i02 内">
  …本页中文内容…
</page>
```

- `printed`：本页印刷页码（本书换算见“本书约定”），以页面上实际印的数字为准。
- **覆盖规则**：本页每个块编号（t、i、x）必须恰好出现一次：在某个元素的 `data-src` 里，或在 `drop` 里（页眉页脚、图内文字、重复内容）。`why` 简述不明显的丢弃原因。
- OCR 漏检或识读错误的文字，按原页写在元素的 `data-en="原文"` 中，再写中文。**逐页对照原图找漏检**，这是最容易出错的地方。
- 页首的段落、列表或表格接上页时，在该元素上加 `data-cont=""`。

## 结构

- 一个新的 `h1` 开始一个新文档：只有章（单元）首页、附录、词典等用 h1；节用 h2，小节用 h3。章号写 `<span class="sbp-num">第 N 章</span>`。
- 原书项目符号：`ul`；编号步骤：`ol`（li 中不写编号）；术语定义对：`dl`。
- 栏目框、提示框：`<aside epub:type="tip">` 或 `<aside epub:type="sidebar">`。
- 作者、出处、版权行按原文：`<p class="sbp-original" lang="en">`。

## 图

- `<figure data-src="iNN"><img src="iNN" alt="…"/><figcaption>…</figcaption></figure>`；不写 width。
- `alt` 说明图的内容，不写“图片”等占位词，不写页码。不在 alt、图注、笔记里抄录受版权保护的歌词或长段引文。
- 图块切错时改用 `src="crop:x0,y0,x1,y1"`（0–1 页面坐标），并把原图块编号写进 figure 的 `data-src` 或 `drop`。
- 图中有需要读懂的文字时，figcaption 写“图中文字：English 中文；…”，英文原样放进 figcaption 的 `data-en`。

## 文字

- 读懂上下文后整段写自然的中文，不逐词硬译；不扩写、不缩写，不加原文没有的解释。
- 强调：粗体 → `<strong>`，斜体强调 → `<em>`，外文术语 → `<i lang="…">`。
- 原书页码引用写“（见第 22 页）”，转换时自动链接。
- 写完一页后回读原图与 blocks.txt，逐块核对事实、数字、否定与条件。

## 本书约定

<页码换算、结构细则、图内文字处理、术语、不译的内容等>

## 校验与交付

- 每写完几页，在工程根目录运行：
  `.venv\Scripts\python.exe scripts\layout_assemble.py --job jobs/<id>.toml --check --pages A-B`
  直到 0 problems。只运行 `--check`，不运行拼装或 sbp_* 脚本。
- 片段必须是合法 XML（`&` 写成 `&amp;`）。只写自己负责的页的片段文件和自己的笔记文件。
- 笔记：`work/<id>/editing/notes/pA-B.md`，记录建议新增的术语（原文、译法、出现页）、原书疑点、拿不准的处理、哪些页看过不止一次。
- 结束时回报：处理的页范围、校验结果、笔记文件路径、需要主会话决定的事项（不超过 10 条）。
