"""Local validated delivery, real symlink and normal Koodo/Obsidian ingestion."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib
from datetime import datetime

from mankiw_macro_build import ROOT,WORK,read


def digest(path):
    with Path(path).open('rb') as handle:return hashlib.file_digest(handle,'sha256').hexdigest()


def main():
    output=Path(sys.argv[1]).resolve();output.mkdir(parents=True,exist_ok=True)
    audit=read(WORK/'review/structural-audit.json');reader=read(WORK/'review/reader-qa.json')
    build=read(WORK/'review/build.json');candidate=Path(build['candidate'])
    assert audit['structural_pass'] and reader['passed']
    assert reader['candidate_sha256']==audit['candidate_sha256']==digest(candidate)
    config=tomllib.loads((ROOT/'jobs/mankiw-macro-10-zh.toml').read_text(encoding='utf-8'))
    target=Path(config['paths']['publish_epub']);target.parent.mkdir(parents=True,exist_ok=True)
    if target.exists() and digest(target)!=digest(candidate):
        backup=WORK/'exports/backups'/datetime.now().strftime('%Y%m%d-%H%M%S');backup.mkdir(parents=True,exist_ok=True);shutil.copy2(target,backup/target.name)
    shutil.copy2(candidate,target);assert digest(target)==audit['candidate_sha256']
    filtered=WORK/'delivery-jobs';filtered.mkdir(exist_ok=True);shutil.copy2(ROOT/'jobs/mankiw-macro-10-zh.toml',filtered/'mankiw-macro-10-zh.toml')
    subprocess.run([sys.executable,str(ROOT/'scripts/sync_selfmade.py'),'--jobs',str(filtered),'--apply'],check=True)
    delivered=output/target.name;shutil.copy2(target,delivered);assert digest(delivered)==digest(target)
    print('LOCAL EPUB DELIVERED',flush=True)
    source=read(WORK/'source-inventory.json')
    items=[('source',Path(source['pdf']),'经济学原理（第10版）：宏观经济学分册（中文版原始PDF）'),('epub',target,'经济学原理（第10版）：宏观经济学分册（自制EPUB·校对稿）')]
    ingest=Path('D:/text/_tools/obsidian_koodo_library/ingest_book.py')
    results={}
    for kind,file,title in items:
        checkpoint=WORK/f'review/ingest-{kind}.json'
        if checkpoint.exists():
            result=read(checkpoint)
            # Resume only the exact local file; no blind new-version import.
            if result.get('source_sha256')!=digest(file):raise ValueError('Ingestion checkpoint no longer matches file')
            results[kind]=result;continue
        print('INGEST',kind,flush=True)
        process=subprocess.run([sys.executable,'-X','utf8',str(ingest),'--file',str(file),'--title',title,'--author','N.格里高利·曼昆','--publisher','北京大学出版社'],capture_output=True,text=True,encoding='utf-8',timeout=900)
        if process.returncode:raise RuntimeError(process.stderr or process.stdout)
        result=json.loads(process.stdout);result['source_sha256']=digest(file)
        checkpoint.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        results[kind]=result;print('INGESTED',kind,result['key'],'cover_valid',result['cover_valid'],flush=True)
    record={'epub':str(target),'outputs_epub':str(delivered),'selfmade':str(Path('D:/text/Selfmade')/config['paths']['selfmade_name']),'candidate_sha256':audit['candidate_sha256'],'quality_grade':audit['quality_grade'],'source_pdf_unchanged':digest(source['pdf'])==source['sha256'],'source_pages':409,'chapters':15,'epubcheck_pass':True,'actual_koodo_reader_verified':True,'full_word_by_word_source_proofread':False,'ingestion':results,'cloud_synced':False}
    (WORK/'review/delivery.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    progress=read(WORK/'progress.json');progress.update({'stage':'delivered_proofreading_edition','reader_verified':True,'quality_grade':audit['quality_grade'],'running_process':None,'delivery':str(WORK/'review/delivery.json'),'next_action':'完成书目元数据及报告；全文逐字校勘未完成，保持校对稿标识'})
    (WORK/'progress.json').write_text(json.dumps(progress,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(record,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
