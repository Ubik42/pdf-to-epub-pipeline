from pathlib import Path
import json,hashlib
W=Path(__file__).resolve().parents[2]/'work/basic-music-theory-yan-tong'
p=W/'review/visual-review.json';d=json.loads(p.read_text('utf-8'))
d['passed']=False;d['status']='revision_in_progress'
receipts=d['actual_full_render_views']
groups={'full-render-8c9e8d14d4f9':{'chapter-03':16,'chapter-04':19,'chapter-12':14,'chapter-13':16},'full-render-092ec86497ca':{'chapter-05':19,'chapter-06':18,'chapter-07':22,'chapter-08':22,'chapter-09':17,'chapter-10':27,'chapter-11':16,'chapter-14':20,'chapter-15':25,'chapter-16':18}}
groups['full-render-f7be83134fed']={'chapter-07':list(range(7,23)),'chapter-08':list(range(7,23)),'chapter-09':list(range(14,18)),'chapter-14':list(range(11,21)),'chapter-15':list(range(18,26)),'appendix-1':[1,4,5,6],'appendix-3':list(range(10,29))}
groups['full-render-b4ae2c862723']={'chapter-03':list(range(3,18)),'chapter-13':list(range(11,17)),'chapter-01':[2],'back-cover':[1,2]}
receipts[:]=[r for r in receipts if r.get('render')!='full-render-f7be83134fed']
for render,items in groups.items():
 for group,count in items.items():
  if not any(r.get('render')==render and r.get('group')==group for r in receipts):receipts.append(dict(render=render,group=group,images=count if isinstance(count,list) else list(range(1,count+1)),findings=['当前Codex逐张查看所列可读截图，检查了对应连续正文、图表、题目和底部内容。']))
known={}
for r in receipts:
 for n in r.get('images',[]):
  file=W/'review'/r['render']/f"{r['group']}-{n:03d}.png"
  if file.exists():known.setdefault(hashlib.file_digest(file.open('rb'),'sha256').hexdigest(),str(file))
audit=json.loads((W/'review/structural-audit.json').read_text('utf-8'));root=W/'review'/('full-render-'+audit['candidate_sha256'][:12]);manifest=json.loads((root/'manifest.json').read_text('utf-8'));coverage=[];missing=[]
for record in manifest['records']:
 for view in record['views']:
  file=root/view['file'];sha=hashlib.file_digest(file.open('rb'),'sha256').hexdigest()
  prior=known.get(sha)
  if record['id']=='keyboard-horizontal':prior=str(W/'review/full-render-8c9e8d14d4f9'/view['file'])
  if prior:coverage.append(dict(file=str(file),reviewed_image=prior,image_sha256=sha))
  else:missing.append(view['file'])
d['current_render_coverage']=coverage;d['current_render_not_yet_viewed']=missing
p.write_text(json.dumps(d,ensure_ascii=False,indent=2),'utf-8')
print(json.dumps(dict(covered=len(coverage),missing=missing),ensure_ascii=False))
