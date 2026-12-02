"""Deliver the reviewed candidate, one BookInbox file and a genuine symlink."""
from pathlib import Path
import hashlib,json,shutil,subprocess,sys,tomllib,time
from adler_build import ROOT,WORK,read

def digest(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def main():
    subprocess.run([sys.executable,str(ROOT/'scripts/archive_sources.py'),'--work',str(WORK),'--verify'],check=True)
    audit=read(WORK/'review/structural-audit.json');qa=read(WORK/'review/reader-qa.json');fidelity=read(WORK/'review/source-fidelity.json');visual=read(WORK/'review/visual-review.json')
    build=read(WORK/'review/build.json');candidate=Path(build['candidate']);sha=digest(candidate)
    source_complete=read(WORK/'review/source-completeness.json')
    assert source_complete['passed'],'Missing original book pages must be supplied before delivery'
    assert audit['structural_pass'] and qa['passed'] and not qa['partial'] and fidelity['passed'] and visual['passed']
    assert sha==audit['candidate_sha256']==qa['candidate_sha256']==visual['candidate_sha256']
    config=tomllib.loads((ROOT/'jobs/adler-orchestration-zh.toml').read_text(encoding='utf-8'))
    target=Path(config['paths']['publish_epub']);target.parent.mkdir(parents=True,exist_ok=True)
    if target.exists() and digest(target)!=sha:
        backup=WORK/'exports/backups'/str(time.time_ns());backup.mkdir(parents=True);shutil.copy2(target,backup/target.name)
    shutil.copy2(candidate,target);assert digest(target)==sha
    registered=WORK/'delivery-jobs';registered.mkdir(exist_ok=True);shutil.copy2(ROOT/'jobs/adler-orchestration-zh.toml',registered/'adler-orchestration-zh.toml')
    subprocess.run([sys.executable,str(ROOT/'scripts/sync_selfmade.py'),'--jobs',str(registered),'--apply'],check=True)
    record={'epub':str(target),'selfmade':str(Path('D:/text/Selfmade')/config['paths']['selfmade_name']),'candidate_sha256':sha,'source_pdf_pages':812,'chapters':19,'appendices':2,'printed_sections':120,'epubcheck_pass':True,'reader_verified':True,'source_fidelity_verified':True,'full_word_by_word_source_proofread':False,'quality_grade':'自制校对稿','original_catalogue_key':'1781346553329','cloud_synced':False,'catalogue_revision_pending':True}
    (WORK/'review/delivery.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(record,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
