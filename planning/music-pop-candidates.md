# 候选书单：流行钢琴、MIDI 键盘练习、弹唱（2026-12-02）

目标：用户自学——用 MIDI 键盘练习演奏，弹流行歌曲、自弹自唱。挑选英文原版、未见中文版、现有版本 AI 读不懂的教材（只有扫描 PDF、图片版或纸书；乐谱与图示多、文字层缺失或错乱），做成中译 HTML + EPUB。出版社已有文字型 EPUB 的书，AI 已能直接读，优先级降低。

依据：英文论坛与出版社信息（Piano World 论坛、Hal Leonard、Sher Music、Berklee 课程页、出版社目录）。中文版检索：中文书名与作者名检索均未找到引进本；Hal Leonard 2008 年与人民音乐出版社有翻译合作，但没有查到下列书目。正式立项前在当当、豆瓣、国家图书馆目录再核一次。

## 推荐顺序

| 序 | 书 | 内容与匹配度 | 规模 | 制作路线 |
| --- | --- | --- | --- | --- |
| 1 | Jeffrey Deutsch, *Piano for Singers: Learn to Accompany Yourself and Others*（Hal Leonard，ISBN 9781423456865） | 直接针对“自弹自唱”：和弦伴奏型、给自己伴奏、配合音频练习 | 64 页 + 音频 | PDF → `layout`；适合当样书，一两天可完成 |
| 2 | Robin Jarman, *You Can Teach Yourself Piano by Ear*（Mel Bay） | 只凭旋律和和弦记号给歌曲伴奏、移调到适合自己嗓音的调；附音频视频 | 中等 | PDF → `layout` |
| 3 | Mark Harrison, *The Pop Piano Book*（Hal Leonard，ISBN 9780793598786） | 流行键盘最系统的一本：音阶和弦、转位与声部进行、四度和弦形状，然后抒情、摇滚、R&B/放克、乡村、福音各风格的伴奏型 | 约 500 页 | PDF → `layout`；大项目，按章节批次 |
| 4 | Mark Harrison, *Modern Pop Keyboard*（Hal Leonard，ISBN 9781495025075） | 现代流行风格的键盘声部，附音频 | 中等 | PDF → `layout` |
| 5 | Mark Harrison, *Contemporary Music Theory* Level 1–3（Hal Leonard） | 流行音乐取向的乐理（和弦记号、进行、调式） | 每册约 100 页 | PDF → `layout` |
| 6 | Andy Villemez, *Keyboard for Commercial Music Production*（Rowman & Littlefield 2024，ISBN 9798881800222） | 面向制作人与词曲作者的键盘技能，结合 DAW 与 MIDI；问题导向 | 243 页 | 出版社 EPUB → `epub-translation`；已有文字型电子版，AI 能直接读，优先级降为最后 |

与已做的 Faber 成人钢琴 1、2 册衔接：Faber 出版 *Adult Piano Adventures Popular Book 1/2*（与 1、2 册配套的流行曲集）。曲集以乐谱为主、文字少，译写价值低于上表，可按 `score` 思路只做目录与说明。

不建议：*First 50 Chords / First 50 Chord Progressions You Should Play on Piano* 一类曲集——内容主要是歌曲编配，几乎没有讲解，中译价值低。

## 取得原件

原件由用户下载后放入 `D:\Downloads`（与以往相同）。拿到文件后先看实际版本：扫描或图片 PDF（无文字层，`new_job.py` 会判断）是本书单的重点；若拿到的是文字型 EPUB 或文字层完好的 PDF，按其内容价值再决定是否制作。之后助手运行：

```
python scripts/new_job.py "D:/Downloads/<文件>.pdf" --id <id> --title "<中文书名>（个人学习中译稿）" \
    --author "<作者>" --original-title "<原书名>" --isbn <ISBN> --publisher "<出版社>" --published <年> --translate --apply
```

随后按 `docs/LAYOUT_BOOKS.md`（PDF）或 `docs/TRANSLATION_WORKFLOW.md`（EPUB）制作。书中音频不进成品；在书目信息页注明音频取得方式。

## 来源

- [Piano World 论坛：成人初学流行钢琴](https://forum.pianoworld.com/ubbthreads.php/topics/3358255/adult-beginner-looking-for-best-path-to-learn-pop-piano.html)
- [Hal Leonard：Piano for Singers](https://www.halleonard.com/product/311771/piano-for-singers)
- [Mel Bay：You Can Teach Yourself Piano by Ear](https://www.melbay.com:443/Products/94270M/you-can-teach-yourself-piano-by-ear.aspx)
- [Open Library：Keyboard for Commercial Music Production](https://openlibrary.org/books/OL42426947W)
- [The Pop Piano Book 书评（2012）](https://ladydpiano.blogspot.com/2012/03/book-review-pop-piano-book.html)
- [Boosey：Pop Piano Book](https://boosey.com/shop/prod/Harrison-Mark-Pop-Piano-Book/2045319)
- [Modern Pop Keyboard](https://www.abebooks.com/9781495025075/Modern-Pop-Keyboard-Complete-Guide-1495025071/plp)
- [Berklee：Piano-Accompanying Techniques for Vocalists](https://college.berklee.edu/node/2343896)
- [Hal Leonard 与人民音乐出版社的合作（2008）](https://musicincmag.com/legacy/News/2008/081023/081023_halleonard.html)
