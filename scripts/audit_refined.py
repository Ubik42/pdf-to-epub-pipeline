"""Bilingual completeness and literal checks; never equates EPUB validity with editing."""
import argparse
import json
import re
from collections import Counter
from pathlib import Path

from native_book import load_translations
from refine_native import load_edited

def audit(work):
    data=json.loads((work/'structured.json').read_text(encoding='utf-8'))
    values=load_edited(work)
    sources={}
    path=work/'edited-translations.jsonl'
    for line in path.read_text(encoding='utf-8').splitlines() if path.exists() else []:
        record=json.loads(line);sources[record['id']]=record['source']
    if (work/'agent-translations.jsonl').exists():
        from agent_translation import load_direct
        sources.update({key:record['source'] for key,record in load_direct(work).items()})
    issues=[];total=0
    for u in data['units']:
        if u['kind'] in ('image','code','chapter-number','contents'):continue
        total+=1;key=u['id'];src=u['source'];text=values.get(key,'')
        if not text:
            issues.append({'id':key,'issue':'missing'});continue
        if sources.get(key)!=src:
            issues.append({'id':key,'issue':'source-changed','source':src,'translation':text});continue
        reasons=[]
        if u['kind']=='heading' and text!=src and (len(text)>120 or (len(src)<120 and len(text)>max(35,len(src)*.9))):
            reasons.append('heading-body-mismatch')
        tokens=set(re.findall(r'\b[A-Za-z][\w.-]*\.(?:ma|mb|py|bmp|gif|jpg)\b|\b[A-Za-z]\w*_[A-Za-z]\w*\b|〔注\d+〕',src))
        missing=sorted(t for t in tokens if t not in text)
        if missing:reasons.append('missing-literals:'+','.join(missing))
        numbers=set(re.findall(r'(?<![A-Za-z0-9])\d+(?:\.\d+)?',src))
        absent=sorted(n for n in numbers if n not in text)
        if absent:reasons.append('missing-numbers:'+','.join(absent))
        if len(src)>150 and len(text)<len(src)*.18:reasons.append('possible-omission')
        if len(src)>80 and len(text)>len(src)*1.1:reasons.append('possible-expansion')
        if re.search(r'作为.*(?:AI|语言模型)|以下是.*翻译|校订理由|\*\*|【目标文字】',text):reasons.append('editorial-leak')
        if text.count('“')!=text.count('”'):reasons.append('unbalanced-quotes')
        if '"id"' in text or '"translation"' in text:reasons.append('editorial-leak')
        code_pattern=r'\bstring\s+\$|\bgridLayout\s+-|\bshowWindow\s+\$|\bglobal\s+proc\s+|(?m:^\s*scriptJob\s+-)'
        if re.search(code_pattern,text) and not re.search(code_pattern,src):reasons.append('extraneous-code')
        if '\ufffd' in text:reasons.append('replacement-character')
        if u['kind']=='figure-caption':
            number=re.search(r'Figure\s+([\w.]+)',src)
            if number and number[1] not in text:reasons.append('figure-number')
        if reasons:issues.append({'id':key,'pages':u['pages'],'issue':reasons,'source':src,'translation':text})
    available=sum(u['id'] in values for u in data['units'] if u['kind'] not in ('image','code','chapter-number','contents'))
    report={'expected_text_units':total,'available':available,'issues':issues,'issue_counts':Counter(j.split(':')[0] for x in issues for j in (x['issue'] if isinstance(x['issue'],list) else [x['issue']]))}
    # JSON serialisation handles Counter as a dictionary.
    (work/'refined-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'expected':total,'translated':available,'issues':len(issues),'counts':report['issue_counts']},ensure_ascii=False))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('work',type=Path);args=parser.parse_args();audit(args.work)
