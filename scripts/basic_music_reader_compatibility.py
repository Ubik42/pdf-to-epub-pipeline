from pathlib import Path
import json
W=Path(__file__).resolve().parents[1]/'work/basic-music-theory-yan-tong'
p=W/'review/editorial-decisions.json';d=json.loads(p.read_text('utf-8'))
for bid in ['p0206-b001','p0206-b002']:
 d['manual_text'][bid]=d['manual_text'][bid].replace(r'$\overset{\text{𝄐}}{\parallel}$','{{endbar}}')
 d['inline_source_symbols'][bid]=[dict(token='endbar',bbox=[.416,.149,.433,.182],alt='上方有延长记号的双细线',height=1.5)]
p.write_text(json.dumps(d,ensure_ascii=False,indent=2),'utf-8')
