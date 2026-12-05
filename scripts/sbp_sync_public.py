"""Sync the SBP spec, tools, theme and public-domain maps from this workbench to the public repository.

Usage: python scripts/sbp_sync_public.py [--public D:/Text/_tools/semantic-book-profile]

Copies tools (paths rewritten), theme CSS, public-domain maps, spec/SBP_SPEC.md and spec/PIPELINE.md (links
rewritten, workbench-only lines removed). The public repo's html_shell.py, reader.js, README, RATIONALE and
examples are maintained there. Afterwards rebuild examples in the public repo and review `git diff` there.
Fails if a copied file still mentions workbench paths or private book folders.
"""
import argparse
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ['sbp_lint.py', 'sbp_convert.py', 'sbp_from_epub.py', 'sbp_build.py', 'sbp_coverage.py', 'sbp_cover.py']
THEME = ['sbp.css', 'epub-base.css']
PUBLIC_MAPS = ['nahan-lu-xun.sbp-map.toml', 'frankenstein-shelley.sbp-map.toml', 'shared/gutenberg.sbp-map.toml']
PRIVATE = re.compile(r'zlib|ebook-workbench|BookInbox|Selfmade|Anna.s Archive|sbp_from_job|[A-Z]:[\\/]Users', re.I)


def tool_text(s):
    s = s.replace('docs/SBP_SPEC.md', 'spec/SBP_SPEC.md').replace('scripts/sbp_', 'tools/sbp_')
    s = s.replace('jobs/<id>.sbp-map.toml', 'maps/<id>.sbp-map.toml')
    s = s.replace("'ebook-workbench:' + job['id']", "'sbp:' + job['id']")
    s = s.replace("parents[1] / 'docs' / 'zlib-categories.tsv'", "parents[1] / 'spec' / 'categories.tsv'")
    s = s.replace('docs/zlib-categories.tsv', 'spec/categories.tsv')
    s = s.replace("Front ends: sbp_from_epub.py (any EPUB) and sbp_from_job.py (this project's translated publisher EPUBs).",
                  'Front end: sbp_from_epub.py (any EPUB). Other inputs can call prepare()/assemble()/write_source() directly.')
    return s


def spec_text(s):
    s = s.replace('设计理由见 [SEMANTIC_BOOK_PROFILE_OUTLINE](drafts/SEMANTIC_BOOK_PROFILE_OUTLINE.md)；转换、检查与构建工具见 [SBP_PIPELINE](SBP_PIPELINE.md)。检查工具 `scripts/sbp_lint.py`',
                  '设计理由见 [RATIONALE](RATIONALE.md)；转换、检查与构建工具见 [PIPELINE](PIPELINE.md)。检查工具 `tools/sbp_lint.py`')
    s = s.replace('> 状态：工作草案，本工程内容层的现行规则。转换、检查与构建工具见 [SBP_PIPELINE](SBP_PIPELINE.md)。检查工具 `scripts/sbp_lint.py`',
                  '> 状态：工作草案。设计理由见 [RATIONALE](RATIONALE.md)；转换、检查与构建工具见 [PIPELINE](PIPELINE.md)。检查工具 `tools/sbp_lint.py`')
    s = s.replace('> 状态：工作草案，本工程内容层的现行规则。', '> 状态：工作草案。')
    s = s.replace('其他来源用 scripts/sbp_cover.py', '其他来源用 tools/sbp_cover.py')
    s = s.replace('docs/zlib-categories.tsv', 'categories.tsv')
    s = s.replace('根据 Selfmade 14 本书的转换结果修订', '根据 14 本书的转换结果修订')
    s = s.replace('视觉表现由主题负责（本工程见 [PRESENTATION](PRESENTATION.md)）',
                  '视觉表现由主题负责（参考主题见 [templates/sbp-theme](../templates/sbp-theme/README.md)）')
    return s


def pipeline_text(s):
    pairs = [
        ('内容规则见 [SBP_SPEC](SBP_SPEC.md)；视觉规则见 [PRESENTATION](PRESENTATION.md)。',
         '内容规则见 [SBP_SPEC](SBP_SPEC.md)；参考主题见 [templates/sbp-theme](../templates/sbp-theme/README.md)。'),
        ('原件（EPUB / 本工程译稿 / PDF 经现有提取器产出的 XHTML）', '原件（任意 EPUB 2/3；PDF 先用 OCR 或提取工具转成 XHTML/EPUB）'),
        ('  → 转换：sbp_from_epub.py 或 sbp_from_job.py      work/<id>/source/', '  → 转换：sbp_from_epub.py                       work/<id>/source/'),
        ('| 书的映射表 `jobs/<id>.sbp-map.toml` | 助手阅读源文件与渲染后判断 |', '| 书的映射表 `maps/<id>.sbp-map.toml` | AI（或人）阅读源文件与渲染后判断 |'),
        ('| 通用转换 `scripts/sbp_convert.py` | 确定性程序 |', '| 通用转换 `tools/sbp_convert.py` | 确定性程序 |'),
        ('映射表里的每条规则写 `note`，说明判断依据。助手不在映射表里改写正文措辞；', '映射表里的每条规则写 `note`，说明判断依据。映射表不改写正文措辞；'),
        ('转换后助手检查三件事，并写入任务记录：', '转换后检查三件事：'),
        ('3. 渲染：用 `sbp_build.py` 构建后，按 [VISUAL_QA](VISUAL_QA.md) 查看章首、专栏、图注、注释、诗与表格。',
         '3. 渲染：用 `sbp_build.py` 构建后，查看章首、专栏、图注、注释、诗与表格的实际显示，宽屏与窄屏各看一遍。'),
    ]
    pairs += [
        ('原件（EPUB / EPUB 译稿 / 版面链与乐谱链的中间 XHTML）', '原件（任意 EPUB 2/3；PDF 先用 OCR 或提取工具转成 XHTML/EPUB）'),
        ('  → 转换：sbp_from_epub.py、sbp_from_job.py 或 sbp_from_xhtml.py   work/<id>/source/',
         '  → 转换：sbp_from_epub.py                                    work/<id>/source/'),
        ('  → 检查：sbp_lint.py（error 必须为 0）                           work/<id>/review/sbp/lint.json\n',
         '  → 检查：sbp_lint.py（error 必须为 0）                           work/<id>/review/sbp/lint.json\n'
         '  → 构建：sbp_build.py --check                                 work/<id>/exports/sbp-html/、<id>.epub\n'),
        ('| `set_alt` | 图片说明：助手看图后写的 `alt`', '| `set_alt` | 图片说明：看图后写的 `alt`'),
        ('已有任务目录的书用新 id（例如 `sbp-<原 id>`），不覆盖原任务的 `sources/manifest.json`。', ''),
        ('`--check` 调用 epubcheck 5.4（位置见 `config/local.toml`）；EPUB 必须 0 fatal、0 error、0 warning，`sbp_deliver.py` 按同一门槛决定是否替换成品。',
         '`--check` 调用 epubcheck（环境变量 `SBP_EPUBCHECK` 指向 `epubcheck.jar`，`SBP_JAVA` 指向 java，默认用 PATH 中的 java）；EPUB 必须 0 fatal、0 error、0 warning。'),
    ]
    for a, b in pairs:
        s = s.replace(a, b)
    # 只在工作台使用的工具与交付流程不进入公开版
    drop = re.compile(r'sbp_from_job|sbp_from_xhtml|sbp_render_review|sbp_deliver|sync_selfmade|ARCHITECTURE|LAYOUT_BOOKS|SCORE_BOOKS')
    s = ''.join(l for l in s.splitlines(keepends=True) if not drop.search(l))
    s = re.sub(r'\| 任意 EPUB → SBP \| `python scripts/sbp_from_epub.py <book.epub> --id <id>`（映射表默认 `jobs/<id>.sbp-map.toml`） \|\n'
               r'\| 本工程译稿 → SBP \| `python scripts/sbp_from_job.py --job jobs/<id>.toml` \|',
               '| 任意 EPUB → SBP | `python tools/sbp_from_epub.py <book.epub> --id <id>`（映射表默认 `maps/<id>.sbp-map.toml`） |', s)
    s = re.sub(r'`sbp_from_epub.py` 先把原件复制到 `work/<id>/sources/` 并写 sha256。已有任务目录的书.*?0 warning。',
               '`sbp_from_epub.py` 先把原件复制到 `work/<id>/sources/` 并写 sha256。`--check` 调用 epubcheck（环境变量 '
               '`SBP_EPUBCHECK` 指向 `epubcheck.jar`，`SBP_JAVA` 指向 java，默认用 PATH 中的 java）；EPUB 必须 0 fatal、0 error、0 warning。',
               s, flags=re.S)
    s = s.replace('python scripts/', 'python tools/')
    s = s.replace('（映射表默认 `jobs/<id>.sbp-map.toml`）', '（映射表默认 `maps/<id>.sbp-map.toml`）')
    s = s.replace('include = ["shared/gutenberg.sbp-map.toml"]   # 共用规则，先于本书规则执行',
                  'include = ["shared/gutenberg.sbp-map.toml"]   # 共用规则（相对映射表所在目录），先于本书规则执行')
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--public', type=Path, default=ROOT.parent / 'semantic-book-profile')
    pub = ap.parse_args().public
    written = []
    for f in TOOLS:
        dst = pub / 'tools' / f
        dst.write_text(tool_text((ROOT / 'scripts' / f).read_text(encoding='utf-8')), encoding='utf-8')
        written.append(dst)
    for f in THEME:
        shutil.copy2(ROOT / 'templates' / 'sbp-theme' / f, pub / 'templates' / 'sbp-theme' / f)
        written.append(pub / 'templates' / 'sbp-theme' / f)
    for f in PUBLIC_MAPS:
        dst = pub / 'maps' / f
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / 'jobs' / f, dst)
        written.append(dst)
    shutil.copy2(ROOT / 'docs' / 'zlib-categories.tsv', pub / 'spec' / 'categories.tsv')
    written.append(pub / 'spec' / 'categories.tsv')
    (pub / 'spec' / 'SBP_SPEC.md').write_text(spec_text((ROOT / 'docs' / 'SBP_SPEC.md').read_text(encoding='utf-8')),
                                              encoding='utf-8')
    (pub / 'spec' / 'PIPELINE.md').write_text(
        pipeline_text((ROOT / 'docs' / 'SBP_PIPELINE.md').read_text(encoding='utf-8')), encoding='utf-8')
    written += [pub / 'spec' / 'SBP_SPEC.md', pub / 'spec' / 'PIPELINE.md']
    bad = []
    for w in written:
        t = w.read_text(encoding='utf-8')
        for line in t.splitlines():
            if PRIVATE.search(line) or re.search(r'scripts/|jobs/|助手|本工程', line) and w.suffix == '.md':
                bad.append(f'{w.name}: {line.strip()[:100]}')
    for b in bad:
        print('CHECK', b)
    print(f'{len(written)} files synced to {pub}' + ('' if not bad else f'; {len(bad)} lines need review'))
    return 1 if bad else 0


if __name__ == '__main__':
    raise SystemExit(main())
