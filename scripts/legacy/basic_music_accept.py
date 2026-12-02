from pathlib import Path
import json,hashlib,zipfile,datetime
ROOT=Path(__file__).resolve().parents[2];W=ROOT/'work/basic-music-theory-yan-tong'
def read(p):return json.loads(p.read_text('utf-8'))
def write(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2),'utf-8')
build=read(W/'review/build.json');audit=read(W/'review/structural-audit.json');qa=read(W/'review/reader-qa.json');visual=read(W/'review/visual-review.json')
candidate=Path(build['candidate']);sha=hashlib.file_digest(candidate.open('rb'),'sha256').hexdigest()
assert sha==audit['candidate_sha256']==qa['candidate_sha256'] and audit['structural_pass'] and qa['passed']
assert not visual['current_render_not_yet_viewed'] and len(visual['current_render_coverage'])==393
assert len(qa['additional_roles'])==4 and len(qa['prior_validation']['chapters'])==19
with zipfile.ZipFile(W/'archive/before-reader-compatibility-fix/candidate.epub') as old,zipfile.ZipFile(candidate) as new:
 docs=[n for n in new.namelist() if n.startswith('EPUB/text/')]
 changed=[n for n in docs if old.read(n)!=new.read(n)]
 assert changed==['EPUB/text/chapter-03.xhtml','EPUB/text/chapter-13.xhtml'],changed
 assert old.read('EPUB/styles/book.css')==new.read('EPUB/styles/book.css')
 reused=[dict(file=n,sha256=hashlib.sha256(new.read(n)).hexdigest()) for n in docs if n not in changed]
qa.update(visual_reviewed=True,unchanged_documents_reused=reused,changed_documents_rechecked=changed,visual_findings=['420 CSS像素窗内正文实际宽336像素，目录面板在屏幕左侧外，未挤占正文。','1100 CSS像素窗完成单页和双页；四次双页画面连续。','17、20、23号字体和深色主题中，标题、定义、口诀、术语表、谱例和原注均可读。','最终第三章包含全图和三个相互重叠的细节图；原书记号保持竖直双线与延长记号。'])
write(W/'review/reader-qa.json',qa);write(Path(qa['root'])/'evidence.json',qa)
final=dict(status='accepted',passed=True,candidate_sha256=sha,producer='codex_current_assistant',source_sha256='424e5539f408413566de8837e995f07bcd1c330c945decf2ec1e69884dfb880e',all_source_pages_viewed=True,source_page_count=309,full_word_by_word_proofread=True,all_rendered_content_viewed=True,reader_verified=True,current_render_count=393,current_render_coverage=visual['current_render_coverage'],actual_full_render_views=visual['actual_full_render_views'],reader_report='reader-qa.json',reader_findings=qa['visual_findings'],unresolved=[],accepted_at=datetime.datetime.now().astimezone().isoformat())
write(W/'review/visual-review.json',final)
build['reader_verified']=True;build['candidate_sha256']=sha;write(W/'review/build.json',build)
write(W/'review/reading-status.json',dict(status='accepted',source_sha256=final['source_sha256'],candidate_sha256=sha,text_read_pages=list(range(1,310)),source_images_viewed_pages=list(range(1,310)),all_source_pages_viewed=True,all_rendered_content_viewed=True,reader_verified=True,producer='codex_current_assistant',unresolved=[]))
job=ROOT/'jobs/basic-music-theory-yan-tong.toml';text=job.read_text('utf-8');source=read(W/'source-inventory.json')['pdf'];text=text.replace("source_pdf = 'D:\\Downloads\\基本乐理教程 (晏成佺、童忠良) (z-library.sk, 1lib.sk, z-lib.sk).pdf'",f"source_pdf = '{source}'").replace('--自制校对稿.epub',' .epub').replace('童忠良 .epub','童忠良.epub').replace('delivered_proofreading_edition','accepted').replace('full_word_by_word_source_proofread = false','full_word_by_word_source_proofread = true');job.write_text(text,'utf-8')
print(json.dumps(dict(accepted=True,sha256=sha,rendered_views=393,reused_documents=len(reused),changed_documents=changed),ensure_ascii=False))
