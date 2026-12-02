# 制作记录：绑定的艺术：第一卷（个人学习中译稿）

本文件是本书唯一的状态与过程记录（docs/TASK_LAYOUT.md）。任务配置 `jobs/art-of-rigging-vol1-zh.toml`，路线 `sbp-reconvert`（docs/JOB_CONFIG.md）。

## 当前交付

- 日期：2026-11-29
- SBP 源：`work/sbp-art-of-rigging-vol1-zh/source`
- lint：合计：0 error，6 warning
- epubcheck：{'fatal': 0, 'error': 0, 'warning': 0}
- EPUB：`D:\text\BookInbox\绑定的艺术：第一卷--Kiaran Ritchie 等--中译校对稿.epub`
- HTML：`D:/Text/_tools/ebook-workbench/work/art-of-rigging-vol1-zh/exports/html-front`

## 历史状态记录（原 jobs/art-of-rigging-vol1-zh.status.md，2026-12-02 迁入）

## 《The Art of Rigging》第一卷中译制作

### 当前进度（2026-10-02）

最终交付完成：用户确认退出后再次验证无普通Koodo进程，以正常ingest_book.py导入正式书库，书号1790994661362；标题/三位作者/出版社已按源版整理。Obsidian书目 `D:\Obsidian\Text\书库\绑定的艺术：第一卷（个人学习中译稿）.md`、本地原版封面、理工科分类、local布尔true与阅读链接齐全，状态/评分/评价保持空。正文注明AI个人学习译稿、源ISBN及出版年记录分歧；不把源ISBN填作中文出版ISBN。仅同步此新书，重复预览created/updated/covers_copied均0。

正式Koodo副本、BookInbox与candidate的SHA256均为bfbfca5d809ff731504ea2cf8f919a0628173a540ed838176dc2bbe565b09ee1。通过原生open-book-from-link事件成功打开此正式书号，195目录项、书名和三位作者均确认；Windows协议注册指向安装版Koodo。证据live-library-reader.json/png；原封面截图已目视，隔离全章及窄屏/双页截图证据仍保留。自动同步禁用yes、周期0；未云同步或公开上传。下载原PDF指纹仍匹配，Selfmade软链接不变；2806/2806覆盖与结构检查再次通过。任务完整完成，以下阻塞和阶段记录为历史，不再待入库。

阻塞审计：第3个连续目标轮仍确认用户Koodo主窗口PID39384运行，交付文件完整MD5查重existing=null。上一轮未改变可执行的下一步，仅复核同一阻塞。制作、规范检查、隔离阅读验收和BookInbox/Selfmade交付均已完成，正式Koodo/Obsidian入库无法在不关闭用户窗口或绕过正常流程的前提下继续。目标标blocked（未标complete），等待用户退出Koodo并回复后恢复正常入库，不自动云同步。

续跑只读复核：交付SHA256与local-delivery.json一致，Selfmade仍为正确SymbolicLink。完整文件MD5为4cc0a8ad7c283eb8040ce229d0c085d9，正式Koodo数据库查重返回existing=null；Vault没有Kiaran/本中文书条目。用户Koodo主窗口PID39384仍运行。上轮属于实质进展（成品交付与真实阅读验收），本轮仅重验同一入库阻塞；同一阻塞出现第2个连续目标轮，未达到3轮blocked阈值，长期目标保持active。无新文件导入、数据库/Vault改写或云同步；继续需要用户退出普通Koodo窗口，不能用强关/直接写库绕过规范。

交付更新：完整个人学习中译校对稿已交付 `D:\text\BookInbox\绑定的艺术：第一卷--Kiaran Ritchie 等--中译校对稿.epub`（44,719,195字节，SHA256 bfbfca5d809ff731504ea2cf8f919a0628173a540ed838176dc2bbe565b09ee1）。`D:\text\Selfmade\绑定的艺术：第一卷（The Art of Rigging）.epub`为已验证真实软链接。当前候选EPUBCheck零fatal/error/warning，193正文标题/195导航链接、409源嵌入图对应与源文字/代码锚点检查通过。图像资源411（补两个独立章首资源），不要混同409源嵌入图数。

真实Koodo v2.4.3隔离书库正常导入并打开，六章与索引均跳转；逐章开篇截图、420px单页第3章、1100px双页第6章、420px索引已目视。快速1秒截图曾捕获未绘制完成的空白画面，延长至5秒后显示正常，原失败记录未删除。最终证据 `work/art-of-rigging-vol1-zh/reader-qa-zc2OV0/evidence.json`；交付记录 `local-delivery.json`。索引取消项目符号并收紧间隔。不是Maya运行验证，也不是出版级人工审定稿。

唯一待办为正式Koodo/Obsidian新书入库：当前用户Koodo窗口仍运行，已请求用户退出，未强关应用、未并发写库。用户退出后用正常 `ingest_book.py --file <BookInbox文件> --title "绑定的艺术：第一卷（个人学习中译稿）" --author "Kiaran Ritchie; Jake Callery; Karim Biri" --publisher "CG Toolkit"`，仅同步返回新key，核对local布尔true、标题/封面/阅读链接/作者。不要混同库中George Biddlecombe的同名航海书，不做整库sync，不执行云publish。完成入库核验后再完成长期目标。以下段落均为历史进度，不表示当前未交付。

最新成书收尾：2,806/2,806当前助手直接读译，PDF1至129均已目视（本轮补完PDF3原目录）。正式候选candidate.epub已构建：193个正文分层标题，加封面/版本说明共195个目录链接，深度1至4；补第1、3章开篇插画，索引独立为第8个连续阅读文档，原页锚点覆盖129页。源409处嵌入图片均有实际图像/封面/开篇对应，非图像源单元锚点无缺项、内部片段链接无失效。候选EPUBCheck零fatal/error/warning。420px第1章、AU表/索引/过程说明，1100px第3章开篇等已目视；这些浏览器渲染不替代Koodo验收。

元信息明确个人学习中译稿、三位作者、CG Toolkit与原书ISBN，不给中译稿虚构ISBN；原封面及版权保留。原书出版年份公开记录有2005/2006差异，版本说明披露，不把PDF创建时间当出版年。代码未在Maya执行。Koodo当前有用户窗口，未关闭/改写用户书库；正在独立临时profile/library做真实Koodo验收。尚未交付BookInbox/Selfmade或正式Koodo/Obsidian，未云同步。后文历史数字只作记录，勿按旧source-070指针重译。

最新续跑：source-070至077已由当前助手直接完整读译、回查并导入，新增281个候选文字单元。check --require-complete：2,806/2,806覆盖，remaining=0。正文至PDF128结尾及PDF129完整索引已覆盖，索引中文并保留英文术语/原页码。候选文字覆盖完成，不代表全部真实图像、原生代码混块、正式导航和阅读器验收完成。

PDF116至129已目视，116、120至128纯代码另外完整读取。新增跨栏/跨页续句、矩阵独立代码框、刚度参数表、索引线性条目及原始三栏顺序修正。原书方程解[-3,2,2]代回得[28,14,-27]，实际解[8/3,-5,8/3]；原书两倍向量Y分量错误、单位矩阵与坐标变换混淆、回调/数组描述与代码不一致等另列译校注。读到Position返回顺序后修正先前数组校注：targetPosArray存世界位移，relPosArray存原局部分量，恢复代码并非此前猜测的数组错写；保留节点状态强制归零及奇异矩阵试探位移不恢复的风险说明。所有代码未在Maya运行。

内部预览已扩至PDF1至129：7连续文档、409图像资源、191临时平铺导航标题，仍标未完成排版样章。全范围EPUBCheck零fatal/error/warning；420px矩阵与译校注、1100px抖动烘焙及参数表模拟双页已目视。409是构建资源数，不等于409个源嵌入图均无遗漏。未交付BookInbox/Selfmade，未入Koodo/Obsidian。

下一轮不再从source-070翻译：转入PDF3原目录视觉匹配、正式目录层级、全部真实插图及混块审计、后附索引结构、元信息/版权与全书样式审校，之后本地阅读器与交付。下文为此前进度记录，数字与续跑指针以本节最新记录为准。

长期任务进行中，未交全书成品。当前助手直接读译、回查2,525/2,806个候选文字单元，余281（约90.0%覆盖）。书前及第1至5章候选文字范围已覆盖；第6章读译至PDF115中段，source-069末p0115-b012。本轮从2,286新增239个单元，导入source-063至069：完成第5章批处理执行/递归及章末，第6章PSD入门、Shape Builder膝部完整练习、复杂姿势定义和多轴驱动表达式。第6章尚未完成；文字覆盖不等于全图、导航及阅读器验收。

原生文本提取，未跑OCR/MinerU、翻译API或本地翻译模型。原文、字体、颜色、坐标与逐行证据独立保存。历史恢复的等宽菜单、反馈、说明性伪代码和混合块保留独立提交；本轮分母仍为2,806。自动混块队列不能证明没有漏译，后续仍逐页核对；旧原文批次不重写。

源书129个PDF页面，多为双页四栏，无原生书签。候选结构4,661单元、197个初判标题、120条宽块提示、409处嵌入图片；均不是最终结构或图例完整性证明。原目录页码与实际印刷页码不一致，待逐项匹配。

已目视PDF1、2、4至115；PDF3目录尚未逐项视觉/导航映射。PDF13至20、22至30、37至45及64、67至72、76至107、114/115的纯代码另行完整读取，结合页图核对。未在Maya运行，也未进行Koodo实机验收。

### 内部样章

work/art-of-rigging-vol1-zh/layout-preview.epub包含PDF1至114已覆盖文字，7个连续阅读文档、377个图像资源、164个临时导航标题。PDF115后段未覆盖，不纳入预览；跨页续句的已译尾部会随前段显示。明确标注未完成，不用未译英文补全；未导入Koodo、BookInbox或Selfmade。

第4章开篇已独立裁剪。PDF52至55动作单元表为42个线性图文条目、40幅对应原图，AU14/17无图不补造；PDF56至60形状表为28个完整图文条目。PDF66共用图组保留双图号和源锚点，图4.138回到Zuckafa绑定图。PDF49脚注往返保留。第5章机械臂开篇与三张矢量界面图按原页裁剪。第1、3章开篇及其他未配对真实插图仍需全图审计，当前图数不代表没有遗漏。

PDF1至114样章EPUBCheck 5.4.0：0 fatal/error/warning。本轮420px膝部加载网格/节点及操作步骤、1100pxPSD介绍和图6.5/6.6模拟双页已目视。第6章开篇直接使用完整原嵌入插画，避免PDF章标题覆盖；图6.5/6.7共用图注源块拆开并分别配图。代码与解释分开，长说明自然分段，图注在图下，不给Part或源页强制分页。历史证据保留；浏览器模拟不是Koodo实测，正式目录层级、全图覆盖、内容完整性和阅读器验收仍未完成。

### 译校与版式

完整源文和直接译稿分别保存，校注不替换作者示例。前章的镜像轴、权重、变形器次序、步骤跳号、关节名称、数组索引、解析器变量拼写等差异见BOOK_AND_LAYOUT及具体译稿。

本轮继续核对原书正文/代码：控件名和命令名不一致、Absolute Frames条件与代码相反、$minusOffset/$minusOffSet、$precent/$percent、文件打开时机及ANIMATION分支未显式关闭、break/continue作用范围、自动映射0/1注释反写、数组末边界、frameNumber缺少$、getBasLoc/getAbsLoc、尺寸适配取源对象而非目标对象等，逐项明确校注。根关节到原点的距离比例不直接等于骨架尺寸，向量三分量也不是三角形三边；不默改公式，不声称示例在Maya实测通过。

PDF89的循环示例、PDF91的切线数据尾部与说明拆开呈现；新增跨栏续句在显示层组合，保留所有原文ID。PDF78和102混合标题/正文拆为语义h2及正文，导航与展示共享编号。清洗不改原代码字符，代码框仅去掉提取专用空行。

### 续跑

先读本状态、BOOK_AND_LAYOUT及工程规范，从agent_batches/source-070.json继续（p0115-b019）。source-001至069对应范围已覆盖，另有recovery及join-fix提交，以agent_translation.py check为准。PDF115已目视和代码核对，但后段正文未读译；PDF116及以后未目视。不要重新prepare覆盖旧批次。

第5章文字至PDF107已覆盖，第6章后半与索引、全部插图/源锚点审计、正式导航、最终排版与阅读器验收仍待完成。最终完整候选通过验收后才交付BookInbox、维护Selfmade真实软链接，并走正常新书Koodo/Obsidian入库流程。

新增译校：appendToArray返回值未接收、listMyFiles子目录结果与最终返回数组不一致；原批处理会强制打开并覆盖保存场景，未执行，试用需备份。第6章保留历史版本/能力判断；Pre Infinity与末关键点之后的说明不一致；多轴表达式的acos解释、if($dotProduct)将非零都当零角、扭转零范围除法及输出范围假设分别校注。代码原样，不宣称未测试示例可直接运行。

仅个人学习，未自动云同步、公开上传或Git推送。

## 任务配置中的历史检查结果（原 [quality]，2026-12-02 迁入）

```toml
[quality]
status = "personal_study_epub_delivered_and_library_verified"
require_all_logical_units_edited = true
require_epubcheck = true
require_reader_smoke_test = true
publication_grade_human_review = false
```

## 2026-12-02 交付（sbp_deliver.py）

连续编号段落转为有序列表（映射表 options.numbered_to_list）。

- SBP 源：`work/sbp-art-of-rigging-vol1-zh/source`
- lint：合计：0 error，0 warning
- epubcheck：0 fatal、0 error、0 warning
- HTML：`work/art-of-rigging-vol1-zh/exports/html-front`
- EPUB：`D:\text\BookInbox\绑定的艺术：第一卷--Kiaran Ritchie 等--中译校对稿.epub`
- Selfmade：unchanged、unchanged
- Koodo：书号 1790994661362 已修订为本次 EPUB
- 旧成品备份：`work/art-of-rigging-vol1-zh/archive/pre-sbp-2026-12-02`

## 2026-12-02 交付（sbp_deliver.py）

通用表格样式（sbp.css）：表格单元格加细线与间距，HTML 版此前没有表格样式。

- SBP 源：`work/sbp-art-of-rigging-vol1-zh/source`
- lint：合计：0 error，0 warning
- epubcheck：0 fatal、0 error、0 warning
- HTML：`work/art-of-rigging-vol1-zh/exports/html-front`
- EPUB：`D:\text\BookInbox\绑定的艺术：第一卷--Kiaran Ritchie 等--中译校对稿.epub`
- Selfmade：unchanged、unchanged
- Koodo：书号 1790994661362 已修订为本次 EPUB
- 旧成品备份：`work/art-of-rigging-vol1-zh/archive/pre-sbp-2026-12-02`
