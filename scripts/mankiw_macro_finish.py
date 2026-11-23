"""Complete book notes, verify delivered identities, and save the user report."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import zipfile

sys.path.insert(0,'D:/text/_tools/obsidian_koodo_library')
from sync_library import set_properties,read_property,existing_note_cover,load_books
from mankiw_macro_build import ROOT,WORK,read


def digest(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def main():
    output=Path(sys.argv[1]);delivery=read(WORK/'review/delivery.json');audit=read(WORK/'review/structural-audit.json');qa=read(WORK/'review/reader-qa.json')
    assert digest(delivery['epub'])==digest(delivery['outputs_epub'])==audit['candidate_sha256']==qa['candidate_sha256']
    assert Path(delivery['selfmade']).is_symlink() and Path(delivery['selfmade']).resolve()==Path(delivery['epub'])
    source=read(WORK/'source-inventory.json');assert digest(source['pdf'])==source['sha256']
    notes={kind:Path(value['note']) for kind,value in delivery['ingestion'].items()}
    backups=WORK/'note-backups';backups.mkdir(exist_ok=True)
    for kind,note in notes.items():
        before=note.read_text(encoding='utf-8-sig')
        backup=backups/note.name
        if not backup.exists():backup.write_text(before,encoding='utf-8')
        props={'类型':'自制' if kind=='epub' else '单本','来源链接':'"https://book.douban.com/subject/37527744/"'}
        if read_property(before,'主题') in ('[]','',None):props['主题']='[非虚构, 经济学]'
        if kind=='source':props['ISBN, ASIN, ISSN']='"9787301361221"'
        after=set_properties(before,props)
        if kind=='epub':
            cover_link=read_property(after,'封面')
            assert cover_link and cover_link.startswith('[[') and cover_link.endswith(']]')
            shutil.copy2(WORK/'assets/cover.jpg',note.parent/cover_link[2:-2])
            if '# 制作与版本' not in after:
                after+='\n# 制作与版本\n\n原版：[['+notes['source'].stem+']]。N.格里高利·曼昆著，梁小民、梁砾译，北京大学出版社，2025年9月第1版。原版标识：ISBN 9787301361221。\n\n本文件为中文正式译本扫描PDF的自制重排校对稿，保留第24至38章、术语表、索引及409页原页对照。正文可调整字号，图表与公式保留原图；源PDF保持不变。\n\n已经完成全书解析、结构和链接检查，以及Koodo窄屏、双页与章节导航实测。尚未完成全文逐字校勘；识别文字中的数字、人名、专栏续接和索引项仍可能有错识。此处的制作记录不属于AI内容总结。\n'
        elif '# 版本信息' not in after:
            after+='\n# 版本信息\n\nN.格里高利·曼昆著，梁小民、梁砾译。北京大学出版社，2025年9月第1版；ISBN 9787301361221。原始文件含409个PDF页面，保留原文件。\n\n另有[['+notes['epub'].stem+']]，可用于调整字号和重排阅读。\n'
        note.write_text(after,encoding='utf-8')
        assert existing_note_cover(after)
    books={b['key']:b for b in load_books()}
    for kind,entry in delivery['ingestion'].items():
        book=books[entry['key']];note=notes[kind];body=note.read_text(encoding='utf-8')
        assert book['name']==note.stem and book['author']=='N.格里高利·曼昆'
        assert read_property(body,'Koodo书号')==entry['key']
        assert f'koodo-reader://open-book?bookKey={entry["key"]}' in body
        local=Path('D:/text/KoodoLib/book')/(entry['key']+('.epub' if kind=='epub' else '.pdf'))
        assert digest(local)==entry['source_sha256']
    epub_cover=Path('D:/text/KoodoLib/cover/1791135292087.jpeg')
    assert digest(epub_cover)==digest(WORK/'assets/cover.jpg'), 'Koodo cover differs from validated EPUB cover'
    # Evidence of unchanged chapter documents across the source-color revision.
    previous=read(WORK/'reader-qa-iBzb5s/evidence.json')
    baseline=Path(previous['root'])/'library/book'/f'{previous["import"]["book"]["key"]}.epub'
    equality={}
    with zipfile.ZipFile(baseline) as old,zipfile.ZipFile(delivery['epub']) as new:
        for n in range(24,39):
            name=f'EPUB/text/chapter-{n}.xhtml';equality[str(n)]=old.read(name)==new.read(name)
    verification={'delivered_sha256':audit['candidate_sha256'],'source_unchanged':True,'selfmade_is_real_symlink':True,'library_keys':{k:v['key'] for k,v in delivery['ingestion'].items()},'notes_cover_and_reading_links_verified':True,'koodo_cover_matches_epub':True,'chapter_documents_unchanged_after_color_revision':equality,'full_word_by_word_source_proofread':False,'quality_grade':'本地校对稿','cloud_synced':False}
    (WORK/'review/completion-verification.json').write_text(json.dumps(verification,ensure_ascii=False,indent=2),encoding='utf-8')
    report=f'''经济学原理（第10版）：宏观经济学分册 — 制作与验收报告
交付日期：2026-10-04
质量等级：本地校对稿，尚未完成全文逐字校勘。

交付内容
完整制作第24至38章（15章），书前资料、术语表、索引与封底资料。
中文正式译文不重新翻译；源PDF保持不变。
正文使用可重排EPUB 3，章节、节、分节与章末学习栏目有导航。
公式、统计表和经济学图保留清晰原图；正文边码、中文印刷页与PDF页分别记录。
附409页原页对照，作为非连续主阅读内容；各章末“本章原页对照”可打开，并可返回重排正文。
恢复彩色封面、封底和检测到颜色的源页；扫描纸书自身的低清、污点或模糊不凭空修补。

实际验收
源PDF页面：409；逐页OCR与结构结果：409页。
来源块：{audit['source_blocks']}，全部有处理记录；这不等于证明OCR逐字无误。
章、节与分节：印刷目录提取到230个编号项，均有正文目标；正文共234个编号标题。
原页锚点与page-list：409项；原页图像：409页。
内部引用：{audit['internal_references_checked']}个，全部目标有效。
页注：{audit['footnotes']}条，设置往返链接并通过结构检查。
EPUBCheck：0 fatal、0 error、0 warning。
Koodo实测：15章导航、术语表与索引；420像素窄屏与1100像素双页；本章原页对照实际打开且图片无坏链。
最终彩色资源修订后，重新验证文件结构、原页对照和阅读模式；各章正文与上一轮通过的文件逐项比较。
元数据、源版ISBN、译者及封面由版权页和同版书目核对。

本地入库
BookInbox：{delivery['epub']}
Selfmade：{delivery['selfmade']}（真实文件符号链接）。
原始PDF Koodo书号：{delivery['ingestion']['source']['key']}
自制EPUB Koodo书号：{delivery['ingestion']['epub']['key']}（修订沿用该键，不重复入库）。
对应Obsidian笔记已补齐制作身份、源版信息、封面和阅读入口；保留用户阅读状态与评价字段。
未触发云同步或公开上传。

局限与待校范围
全文逐字校勘未完成，正文OCR仍可能包含未发现的错字、数值、人名或索引错误。
专栏跨页续接和图注关系已整理，但不能把结构检查或代表页实测称为全文内容无误。
遇到学习中需要精确引用的数字、公式或统计表，请使用内置原页对照核实。
去掉“校对稿”标识需要后续完成全文原页复核；本次交付保持该标识。

文件大小：{Path(delivery['epub']).stat().st_size/1e6:.1f} MB（含全书高分辨率原页对照）。
EPUB SHA-256：{audit['candidate_sha256']}
源PDF SHA-256：{source['sha256']}
书目核验来源：https://book.douban.com/subject/37527744/ （查询日期2026-10-04）
'''
    (output/'制作与验收报告.txt').write_text(report,encoding='utf-8')
    shutil.copy2(WORK/'review/structural-audit.json',output/'结构验收结果.json')
    shutil.copy2(WORK/'review/completion-verification.json',output/'交付核验结果.json')
    shutil.copy2(WORK/'review/cover-color-preview.png',output/'封面预览.png')
    shutil.copy2(Path(qa['root'])/'reader-double-1100-1.png',output/'双页阅读预览.png')
    progress=read(WORK/'progress.json');progress.update({'stage':'delivered_proofreading_edition','book_notes_complete':True,'reader_verified':True,'report':str(output/'制作与验收报告.txt'),'next_action':'本地校对稿制作与交付已完成；后续如需去掉校对稿标识，须全文逐字核对原页'})
    (WORK/'progress.json').write_text(json.dumps(progress,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(verification,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
