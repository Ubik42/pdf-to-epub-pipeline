#!/usr/bin/env python3
"""Reconstruct logical reading units, translate locally, build continuous EPUB.

The immutable page extraction is retained. This editable layer records every
source block/page, original line structure and decisions instead of flattening
the PDF's physical pages into the reading spine.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import html
import json
import re
import time
import urllib.request
from collections import Counter
from pathlib import Path

import pymupdf
from ebooklib import epub
from native_book import join_lines, load_translations, load_effective_translations

GLOSSARY = ('Maya 角色绑定教材：rig=绑定系统；rigging=角色绑定；joint=关节；'
            'skinning=蒙皮；deformer=变形器；bend deformer=弯曲变形器；'
            'blendshape=融合变形；controller=控制器；pivot point=枢轴点；'
            'hierarchy=层级；constraint=约束；set driven key=驱动关键帧；channel box=通道框；'
            'outliner=大纲视图；transform node=变换节点；shape node=形状节点；'
            'gimbal lock=万向节锁；edgeloop=边循环；dirty propagation=脏标记传播。'
            '本书 parallel world 指并行计算环境，不是平行宇宙；parallel evaluation=并行求值。'
            '菜单路径、节点/属性名、快捷键、文件名、代码命令保持英文；'
            '保留步骤序号、图号、所有数字和否定条件。')

CSS = '''body{font-family:serif;line-height:1.65;margin:0 3%;color:inherit}
p{margin:0 0 .8em;text-align:left;text-indent:0;orphans:2;widows:2;overflow-wrap:break-word}
h1,h2,h3{font-family:sans-serif;line-height:1.35;text-indent:0;break-after:avoid}
h1{font-size:1.65em;margin:1.5em 0 1em}h2{font-size:1.3em;margin:1.5em 0 .7em}
h3{font-size:1.08em;margin:1.2em 0 .6em}strong{font-weight:bold}
h1,h2,h3,h4{color:#af1e23}
h4{font-family:sans-serif;font-size:1em;line-height:1.35;margin:1.1em 0 .5em;break-after:avoid}
.part-banner{color:#af1e23;font-family:sans-serif;font-size:1.05em;font-weight:bold;text-indent:0;margin:.5em 0 .3em;break-after:avoid}
.part-banner+h1,.part-banner+.page-anchor+h1{margin-top:.6em}
.page-anchor{font-size:0;line-height:0}.chapter-number{display:block;font-size:.65em;margin-bottom:.55em}
figure{margin:1.1em 0;padding:0}figure img,img.figure{display:block;max-width:100%;height:auto;max-height:80vh;object-fit:contain;margin:0 auto}
figcaption,.caption{text-align:center;text-indent:0;font-size:.88em;line-height:1.5;margin:.5em 0 .9em;break-before:avoid}
.caption-long{text-align:left}
ol,ul{padding-left:1.45em;margin:.6em 0 1em}li{margin:.4em 0;line-height:1.65;text-align:left;text-indent:0}li p{margin:.3em 0}li ol,li ul{padding-left:1.1em}
.node-sequence{margin:.5em 0 1em;padding-left:1.3em}.node-sequence li{margin:.2em 0}
.constraint-types{margin:.8em 0}.constraint-types dt{font-weight:bold;float:left;clear:left;min-width:5em}.constraint-types dd{margin:0 0 .35em 5.5em;text-indent:0}
.callout{border-left:.2em solid #888;padding:.5em .8em;margin:1em 0;text-indent:0}
.footnote{font-size:.88em;text-indent:0;line-height:1.5}.footnote a{font-size:inherit}
pre{font-family:monospace;font-size:.86em;line-height:1.45;white-space:pre-wrap;overflow-wrap:anywhere;border:1px solid #888;padding:.8em;margin:1em 0;text-align:left}
code{font-family:monospace}a{color:inherit;overflow-wrap:anywhere}.metadata{text-indent:0;font-size:.85em}
.cover{text-align:center}.cover img{max-width:100%;max-height:90vh;object-fit:contain}
.toc-entry{text-indent:0;text-align:left;margin:.4em 0}.toc-depth-2{margin-left:1em}.toc-depth-3{margin-left:2em}
.index{text-indent:0;text-align:left;font-size:.92em;margin:.3em 0}.noteref{font-size:.75em;vertical-align:super}.editor-note{font-size:.85em;text-indent:0;opacity:.8}
.substep{text-indent:0;margin-left:1.5em;text-align:left}
.index-child{margin-left:1.2em}.index-grandchild{margin-left:2.4em}
'''

def norm(s):
    return re.sub(r'[^a-z0-9]', '', s.lower())

def prepare(work: Path):
    source = json.loads((work/'source.json').read_text(encoding='utf-8'))
    doc = pymupdf.open(source['source_pdf'])
    units = []
    for page, oldpage in zip(doc, source['pages']):
        n = oldpage['pdf_page']
        if 8 <= n <= 16:  # Replace printed contents with the complete linked outline.
            if n == 8:
                units.append(dict(id='contents', kind='contents', pages=list(range(8,17)), source='Contents'))
            continue
        old = {b['id']: b for b in oldpage['blocks']}
        for bi, block in enumerate(page.get_text('dict',sort=True)['blocks']):
            bid = f'p{n:04d}-b{bi:03d}'
            if bid not in old:
                continue
            if block['type'] == 1:
                units.append({**old[bid], 'pages':[n], 'source_ids':[bid]})
                continue
            groups=[]
            current=[]
            current_kind=None
            for line in block['lines']:
                spans=line['spans']
                text=''.join(s['text'] for s in spans).strip()
                if not text:
                    continue
                code=any('Courier' in s['font'] for s in spans)
                size=max(s['size'] for s in spans)
                heading=all('Arial' in s['font'] and ('Bold' in s['font'] or 'Black' in s['font']) for s in spans) and size >= 17
                kind='code' if code else 'heading' if heading else 'index' if n>=400 else 'text'
                step=re.match(r'^(\d+)[.)]\s+',text)
                bullet=re.match(r'^[•●▪]\s*',text)
                rule=re.match(r'^Rule\s*#?\d+\s*:',text,re.I)
                if step and not code:
                    kind='footnote' if size < 13 else 'step'
                elif bullet:
                    kind='bullet'
                elif rule:
                    kind='callout'
                elif text.startswith('Figure ') and size < 13:
                    kind='figure-caption'
                # Continuation lines are not a fresh paragraph. A numbered line is.
                if current and (code != (current_kind=='code') or heading != (current_kind=='heading') or
                                step or bullet or rule or (n>=400 and re.search(r'\d$', ''.join(s['text'] for s in current[-1]['spans']).strip())) or
                                (kind=='text' and current_kind=='text' and line['bbox'][0] > 96 and
                                 current[-1]['bbox'][0] <= 90 and len(current)>1)):
                    groups.append((current_kind,current));current=[]
                if not current:
                    current_kind=kind
                current.append(line)
            if current:
                groups.append((current_kind,current))
            for gi,(kind,lines) in enumerate(groups):
                raw=[''.join(('〔注'+s['text']+'〕') if s['flags']&1 and s['text'].isdigit() else s['text'] for s in l['spans']).rstrip() for l in lines]
                text='\n'.join(raw) if kind=='code' else join_lines(raw)
                emphasis=[s['text'].strip() for l in lines for s in l['spans'] if 'Bold' in s['font'] and s['text'].strip()]
                unit=dict(id=f'{bid}-s{gi:02d}',kind=kind,source=text,pages=[n],source_ids=[bid],
                          bold_terms=emphasis,italic_terms=[s['text'].strip() for l in lines for s in l['spans'] if 'Italic' in s['font']],
                          bbox=lines[0]['bbox'],font_size=max(s['size'] for l in lines for s in l['spans']))
                # Exact book outline controls heading semantics; bold filenames don't.
                if text.startswith('Figure ') and unit['font_size']<13:
                    unit['kind']='figure-caption'
                if text.startswith('Credit:') and unit['font_size']<13:
                    unit['kind']='figure-caption'
                if any(norm(text)==norm(label) for level,label,pn in source['toc'] if pn==n):
                    unit['kind']='heading'
                if text.upper()=='RULES COVERED':
                    unit['kind']='heading';unit['font_size']=17
                if re.match(r'^(?:Warning|Note|Gotcha|Important|Tip|Pipeline notes)\s*:',text,re.I):
                    unit['kind']='callout'
                refs=[s['text'] for l in lines for s in l['spans'] if s['flags']&1 and s['text'].isdigit()]
                if refs:unit['footnote_refs']=refs
                # Source PDF wraps sentences at physical page boundaries. Join only
                # adjacent, visibly unindented continuations, never across figures.
                if units and kind=='text' and units[-1]['kind'] in ('text','step','bullet','callout'):
                    previous=units[-1]
                    continuation=(previous['pages'][-1] in (n-1,n) and (text[:1].islower() or previous['source'].endswith('>'))) or (previous['pages'][-1]==n-1 and lines[0]['bbox'][0]<96)
                    if continuation and not re.search(r'[.!?:;”\)]$',previous['source']):
                        previous['source']=join_lines([previous['source'],text])
                        if n not in previous['pages']:previous['pages'].append(n)
                        if bid not in previous['source_ids']:previous['source_ids'].append(bid)
                        previous.setdefault('bold_terms',[]).extend(emphasis)
                        if refs:previous.setdefault('footnote_refs',[]).extend(refs)
                        continue
                units.append(unit)
    # Chapter numerals are typography, not independent translated paragraphs.
    for i,u in enumerate(units[:-1]):
        if u['kind']=='heading' and re.fullmatch(r'\d{1,2}',u['source']) and units[i+1]['kind']=='heading':
            units[i+1]['chapter_number']=int(u['source']);u['kind']='chapter-number'
    # The supplied PDF retains a production instruction for the third note.
    # Turn the quoted note into an actual footnote, not an untranslated TODO.
    for i,u in enumerate(units):
        if '[ADD FOOTNOTE 1.' in u.get('source',''):
            text,note=u['source'].split('[ADD FOOTNOTE 1.',1)
            u['source']=text.strip()+'〔注1〕';u['footnote_refs']=['1'];u['footnote_target']='fn20-1'
            units.insert(i+1,dict(id='fn20-1',kind='footnote',source='1. '+note.rstrip(']').strip(),pages=u['pages'],
                source_ids=u['source_ids'],font_size=11.25,bold_terms=[],bbox=u['bbox']))
            break
    payload={'schema':2,'source_sha256':source['source_sha256'],'page_count':source['page_count'],
             'toc':source['toc'],'units':units}
    (work/'structured.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'units':len(units),'kinds':Counter(u['kind'] for u in units),'cross_page':sum(len(u['pages'])>1 for u in units)},ensure_ascii=False))

def call(endpoint,prompt,max_tokens=4096,system=None,json_mode=False,schema=None,thinking=False):
    messages=([{'role':'system','content':system}] if system else [])+[{'role':'user','content':prompt}]
    body={'messages':messages,'temperature':.2,'top_p':.6,'top_k':20,'repeat_penalty':1.05,'max_tokens':max_tokens}
    body['chat_template_kwargs']={'enable_thinking':thinking}
    if json_mode:body['response_format']={'type':'json_object'}
    if schema:body['response_format']={'type':'json_schema','json_schema':{'name':'book_translations','strict':True,'schema':schema}}
    request=urllib.request.Request(endpoint,data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request,timeout=240) as response:
                result=json.load(response)
            choice=result['choices'][0]
            if choice.get('finish_reason')=='length':
                raise ValueError('truncated translation')
            return choice['message']['content'].strip()
        except Exception:
            if attempt==2:raise
            time.sleep(2)

def translate(work,endpoint,limit=0):
    data=json.loads((work/'structured.json').read_text(encoding='utf-8'))
    path=work/'refined-translations.jsonl'
    done=load_translations(path)
    count=0
    with path.open('a',encoding='utf-8') as handle:
        for u in data['units']:
            if u['id'] in done or u['kind'] in ('image','code','chapter-number','contents'):
                continue
            text=u['source']
            if re.fullmatch(r'(DOI:\s*)?10\.\d+/\S+|\d+',text):
                translation=text
            else:
                prompt='把下面的文本翻译成简体中文，不要额外解释。\n\n'+text
                # Translation-specialised models may translate a glossary/system
                # instruction as if it were part of the book. Use their documented
                # plain prompt; enforce terminology in the bilingual editorial pass.
                translation=call(endpoint,prompt,min(8192,max(256,int(len(text)*1.5))))
                translation=re.sub(r'\*\*([^*]+)\*\*',r'\1',translation).replace('`','')
            record={'id':u['id'],'translation':translation,'source':text,'pages':u['pages'],'model':'Hunyuan-MT-7B-Q5_K_M'}
            handle.write(json.dumps(record,ensure_ascii=False)+'\n');handle.flush()
            count+=1
            if count%25==0:
                print(f"translated={len(done)+count} last={u['id']} page={u['pages'][-1]}",flush=True)
            if limit and count>=limit:break

def review(work,endpoint):
    data=json.loads((work/'structured.json').read_text(encoding='utf-8'))
    expected=[u for u in data['units'] if u['kind'] not in ('image','code','chapter-number','contents')]
    journal=work/'editorial-review.jsonl'
    checked=set()
    if journal.exists():
        for line in journal.read_text(encoding='utf-8').splitlines():
            checked.update(json.loads(line)['checked'])
    system=('你是精通 Maya 绑定技术的英中双语教材校订编辑。逐项对照英文原文与现有中文译文，'
            '修复确实存在的误译、漏译、添写、否定条件颠倒和术语误用，删掉原文没有的解释。'
            '完整保留数字、图号、步骤、快捷键、文件名、节点/属性名、菜单路径。'
            '不可只输出摘要，也不要把前后其他项文字混入本项。'+GLOSSARY+
            '只返回 JSON 对象 {"corrections":[{"id":"原ID","translation":"本项完整修订中文",'
            '"reason":"具体修改理由"}]}。准确无需修改的项不要放入 corrections。'
            '译文使用纯文本，禁止 Markdown 标记或编辑说明。标题保持简短，图注保持图注。')
    with journal.open('a',encoding='utf-8') as log, (work/'refined-corrections.jsonl').open('a',encoding='utf-8') as corrections:
        while len(checked)<len(expected):
            values=load_translations(work/'refined-translations.jsonl')
            pending=[u for u in expected if u['id'] not in checked and u['id'] in values]
            if not pending:time.sleep(3);continue
            batch=[];size=0
            for u in pending[:8]:
                item={'id':u['id'],'kind':u['kind'],'english':u['source'],'chinese':values[u['id']]}
                if batch and size+len(json.dumps(item,ensure_ascii=False))>5500:break
                batch.append(item);size+=len(json.dumps(item,ensure_ascii=False))
            result=call(endpoint,json.dumps(batch,ensure_ascii=False),max_tokens=4096,system=system,json_mode=True)
            parsed=json.loads(result)
            valid={item['id']:item for item in batch}
            accepted=[]
            for correction in parsed.get('corrections',[]):
                key=correction.get('id');text=correction.get('translation','').strip()
                if key not in valid or not text:raise ValueError('Invalid editorial result')
                # Guard against a reviewer answering with a comment/summary.
                if len(valid[key]['english'])>250 and len(text)<len(valid[key]['english'])*.18:
                    raise ValueError('Editorial omission: '+key)
                if text==values[key]:continue
                correction.update({'before':values[key],'source':valid[key]['english'],'review_model':'Qwen3-4B-Instruct-2507'})
                corrections.write(json.dumps(correction,ensure_ascii=False)+'\n');accepted.append(key)
            corrections.flush()
            keys=list(valid);checked.update(keys)
            log.write(json.dumps({'checked':keys,'changed':accepted,'model':'Qwen3-4B-Instruct-2507'},ensure_ascii=False)+'\n');log.flush()
            print(f'reviewed={len(checked)}/{len(expected)} changed={len(accepted)} last={keys[-1]}',flush=True)

def editorial(work,endpoint,limit=0):
    """Full bilingual editorial pass, with strict ID coverage and resumable output."""
    data=json.loads((work/'structured.json').read_text(encoding='utf-8'))
    expected=[u for u in data['units'] if u['kind'] not in ('image','code','chapter-number','contents')]
    old=load_effective_translations(work)
    path=work/'edited-translations.jsonl';done=load_translations(path)
    latest_sources={};direct_records={}
    if path.exists():
        for line in path.read_text(encoding='utf-8').splitlines():
            record=json.loads(line);latest_sources[record['id']]=record.get('source')
    for u in expected:
        if latest_sources.get(u['id'])!=u['source']:done.pop(u['id'],None)
    siblings={}
    for u in expected:
        for key in u['source_ids']:siblings.setdefault(key,[]).append(u)
    def draft(u):
        if all(len(siblings.get(key,[]))==1 for key in u['source_ids']):
            return ''.join(old.get(key,'') for key in u['source_ids'])
        if len(u['source_ids'])==1:
            key=u['source_ids'][0];text=old.get(key,'')
            pieces=[v.strip() for v in re.split(r'(?<!\d)(?=\d{1,2}[.)、]\s+|规则\s*#?\d+\s*[：:])',text) if v.strip()]
            group=siblings[key]
            if len(pieces)==len(group):return pieces[group.index(u)]
        return ''
    system=('你是专业出版级 Maya 角色绑定教材的中译编辑，正在逐段精修整本书。'
        '英文原文是唯一内容依据，draft 是待修的旧译文，可以有漏译、误译或跨页拼接错误。'
        '对照原文逐句修订；如果 draft 为空则完整翻译。禁止概括、添写教学说明或漏掉任何操作。'
        '上下文属于 Maya 软件，不把 rig 当作模型/角色骨骼，不把 AND 强调词当成操作符。'
        '保留原文的语气，习语译出实际意思，中文自然准确，避免机器腔。'+GLOSSARY+
        '编号用原文阿拉伯数字，图注保留图号，不能混入其他项的内容。'
        '特别长的段落可在原文语义转折处分成自然段，用两个换行分隔，不增加小标题或解释。'
        'keep_exact 中的每个英文标识和注释标记必须原样出现在对应译文中，不可以译成中文。'
        'index 类型是索引条目，保留条目式格式及所有页码，不能改写成解释段落。'
        '只输出 JSON 对象 {"translations":{"原ID":"该项完整中文"}}，'
        '每个输入项必须且仅返回一项。译文为纯文本，不带 Markdown、原文、校订理由或括号解释。'
        '英文书名 Rig It Right! 保留，不翻译成泛化口号。')
    remaining=[u for u in expected if u['id'] not in done]
    count=0
    with path.open('a',encoding='utf-8') as handle:
        while remaining:
            batch=[];size=0
            for u in remaining[:8]:
                keep=re.findall(r'\b[A-Za-z][\w.-]*\.(?:ma|mb|py|bmp|gif|jpg)\b|\b[A-Za-z]\w*_[A-Za-z]\w*\b|\b(?:Translate|Rotate|Scale|FK|IK|SDK|MEL|CPU|GPU)\b|〔注\d+〕',u['source'])
                if u['kind'] not in ('heading','figure-caption','index'):
                    keep.extend(t for t in u.get('bold_terms',[]) if '>' in t or
                        (re.fullmatch(r'[A-Z][A-Za-z]+(?: [A-Z][A-Za-z]+)*',t) and len(t)<65 and t not in ('Warning','Note','Important','Rules Covered')))
                item={'id':u['id'],'kind':u['kind'],'english':u['source'],'draft':draft(u),'keep_exact':sorted(set(keep))}
                item_size=len(json.dumps(item,ensure_ascii=False))
                if batch and size+item_size>6500:break
                batch.append(item);size+=item_size
            valid={i['id']:i for i in batch}
            schema={'type':'object','properties':{'translations':{'type':'object','properties':{
                key:{'type':'string'} for key in valid},'required':list(valid),'additionalProperties':False}},
                'required':['translations'],'additionalProperties':False}
            for attempt in range(3):
                result=call(endpoint,json.dumps(batch,ensure_ascii=False),max_tokens=6144,system=system,json_mode=True,schema=schema)
                try:
                    response_entries=json.loads(result)['translations']
                    entries=[{'id':k,'translation':v} for k,v in response_entries.items()] if isinstance(response_entries,dict) else response_entries
                    if len(entries)!=len(valid) or {e['id'] for e in entries}!=set(valid):
                        # Long multi-step batches occasionally return a mistaken
                        # ID or collapse two entries. Never silently map by order.
                        with (work/'rejected-editor-responses.jsonl').open('a',encoding='utf-8') as rejected:
                            rejected.write(json.dumps({'requested':list(valid),'response':result},ensure_ascii=False)+'\n')
                        good={e.get('id'):e for e in entries if isinstance(e,dict) and e.get('id') in valid}
                        for key,item in valid.items():
                            if key in good:continue
                            single=json.loads(call(endpoint,json.dumps([item],ensure_ascii=False),max_tokens=6144,system=system,json_mode=True))['translations']
                            if len(single)!=1 or single[0].get('id')!=key:raise ValueError('single coverage')
                            good[key]=single[0]
                        entries=[good[key] for key in valid]
                    for entry in entries:
                        text=entry['translation'].strip();src=valid[entry['id']]['english']
                        if not text or (len(src)>250 and len(text)<len(src)*.18) or text.count('“')!=text.count('”') or '\"id\"' in text or '\"translation\"' in text:
                            with (work/'rejected-editor-responses.jsonl').open('a',encoding='utf-8') as rejected:
                                rejected.write(json.dumps({'id':entry['id'],'issue':'omission','response':text,'source':src},ensure_ascii=False)+'\n')
                            replacement=call(endpoint,'请完整逐句翻译下面英文，保留全部内容，只输出中文纯文本译文：\n\n'+src,max_tokens=6144,
                                system='你是 Maya 教材的专业中译编辑。不可摘要、删节或添加原文没有的解释。'+GLOSSARY)
                            if not replacement or (len(src)>250 and len(replacement)<len(src)*.18):raise ValueError('single omission: '+entry['id'])
                            entry['translation']=replacement
                    break
                except (ValueError,KeyError):
                    if attempt==2:raise
            for entry in entries:
                key=entry['id'];text=re.sub(r'\*\*([^*]+)\*\*',r'\1',entry['translation']).strip()
                handle.write(json.dumps({'id':key,'translation':text,'source':valid[key]['english'],
                    'before':valid[key]['draft'],'model':'Qwen3.5-9B-Q5_K_M','stage':'bilingual-editorial'},ensure_ascii=False)+'\n')
                done[key]=text
            handle.flush();count+=len(batch);remaining=remaining[len(batch):]
            print(f'edited={len(done)}/{len(expected)} last={entries[-1]["id"]}',flush=True)
            if limit and count>=limit:break

def load_edited(work):
    values=load_translations(work/'edited-translations.jsonl')
    values.update(load_translations(work/'semantic-corrections.jsonl'))
    values.update(load_translations(work/'manual-corrections.jsonl'))
    rules=work/'manual-replacements.json'
    if rules.exists():
        for rule in json.loads(rules.read_text(encoding='utf-8')):
            text=values.get(rule['id'],'')
            if rule['old'] in text:values[rule['id']]=text.replace(rule['old'],rule['new'])
            elif rule['new'] not in text:raise ValueError('Obsolete manual replacement: '+rule['id'])
    for key,text in values.items():
        for old,new in [('边线环','边循环'),('边缘循环','边循环'),('边缘环','边循环'),('通道盒','通道框'),('交互式皮肤绑定技术','交互式蒙皮'),('皮肤绑定','蒙皮'),('平行世界','并行计算环境')]:
            text=text.replace(old,new)
        values[key]=text
    # Direct assistant translations override all historical model/manual drafts.
    # Apply after normalization so preserve_original records remain verbatim.
    if (work/'agent-translations.jsonl').exists():
        from agent_translation import load_direct
        values.update({key:record['translation'] for key,record in load_direct(work).items()})
    return values

def triage(work,endpoint,limit=0):
    """Ground every noisy review suspicion in the actual current English/Chinese."""
    data=json.loads((work/'structured.json').read_text(encoding='utf-8'))
    units={u['id']:u for u in data['units'] if 'source' in u}
    values=load_edited(work);suspects={}
    for line in (work/'semantic-review.jsonl').read_text(encoding='utf-8').splitlines():
        suspects.update(json.loads(line)['issues'])
    journal=work/'semantic-decisions.jsonl';done={}
    if journal.exists():
        for line in journal.read_text(encoding='utf-8').splitlines():
            record=json.loads(line);done[record['id']]=record
    # A manual override can itself have a wrong source ID. It is never proof
    # of correctness: review the actual current source/translation pair too.
    pending=[key for key in suspects if key in units and key in values and
             not (key in done and done[key].get('before')==values[key] and done[key].get('model')!='editor-protected')]
    system=('你是严谨的英中双语校勘编辑。现在复核上一轮 AI 提出的疑点；这些疑点多数可能是误报，'
        '不得相信它的原文引述或中文引述，必须独立读取当前 english 与 chinese。'
        '中文已经含有某含义就判为不需要修改；不要仅因字面、语态、成语、格式空格或语序不同而修改。'
        '英文原文是唯一内容依据，不依据你的软件常识替换原书表述。'
        '仅确实错位、漏掉实质内容、否定颠倒、操作目标或方向颠倒、添加不存在的内容、明确术语误译才修订。'
        '若需要修改，给出完整修订中文而非建议或摘要，保留所有数字、图号、文件名、菜单和注号。'+GLOSSARY+
        '输出 JSON {"decisions":{"ID":{"fix":false,"reason":"一句具体理由","translation":""}}}；'
        '每个 ID 都必须返回。无实质错误 fix=false，translation 为空；fix=true 时 translation 为完整译文。')
    count=0
    with journal.open('a',encoding='utf-8') as log,(work/'semantic-corrections.jsonl').open('a',encoding='utf-8') as corrected:
        while pending:
            keys=pending[:4]
            batch=[{'id':k,'english':units[k]['source'],'chinese':values[k],'untrusted_suspicion':suspects[k]} for k in keys]
            shape={'type':'object','properties':{'fix':{'type':'boolean'},'reason':{'type':'string','maxLength':180},'translation':{'type':'string'}},
                   'required':['fix','reason','translation'],'additionalProperties':False}
            schema={'type':'object','properties':{'decisions':{'type':'object','properties':{k:shape for k in keys},'required':keys,'additionalProperties':False}},
                'required':['decisions'],'additionalProperties':False}
            result=json.loads(call(endpoint,json.dumps(batch,ensure_ascii=False),system=system,max_tokens=8192,json_mode=True,schema=schema,thinking=True))['decisions']
            with (work/'triage-batches.jsonl').open('a',encoding='utf-8') as raw:
                raw.write(json.dumps({'keys':keys,'decisions':result},ensure_ascii=False)+'\n')
            for key in keys:
                decision=result[key];record={'id':key,'before':values[key],'source':units[key]['source'],**decision,'model':'Qwen3.5-9B-Q5_K_M-grounded-triage'}
                if decision['fix']:
                    translation=decision['translation'].strip()
                    if not translation or (len(units[key]['source'])>250 and len(translation)<len(units[key]['source'])*.18):
                        translation=call(endpoint,'只输出完整中文译文，绝不可摘要：\n'+units[key]['source'],max_tokens=6144,
                            system='你是英中双语 Maya 教材译校编辑。'+GLOSSARY)
                        if not translation or (len(units[key]['source'])>250 and len(translation)<len(units[key]['source'])*.18):raise ValueError('Triage omission: '+key)
                        record['translation']=translation
                    corrected.write(json.dumps(record,ensure_ascii=False)+'\n');corrected.flush()
                log.write(json.dumps(record,ensure_ascii=False)+'\n');log.flush()
            count+=len(keys);pending=pending[len(keys):]
            print(f'triaged={count} remaining={len(pending)} fixed={sum(result[k]["fix"] for k in keys)} last={keys[-1]}',flush=True)
            if limit and count>=limit:break

def verify(work,endpoint,limit=0):
    """Independent alignment check: detect valid JSON carrying the wrong paragraph."""
    data=json.loads((work/'structured.json').read_text(encoding='utf-8'))
    values=load_edited(work)
    expected=[u for u in data['units'] if u['kind'] not in ('image','code','chapter-number','contents') and u['id'] in values]
    path=work/'semantic-review.jsonl';checked={}
    if path.exists():
        for line in path.read_text(encoding='utf-8').splitlines():
            checked.update(json.loads(line)['fingerprints'])
    def fingerprint(u):return hashlib.sha256((u['source']+'\n'+values[u['id']]).encode()).hexdigest()
    pending=[u for u in expected if checked.get(u['id'])!=fingerprint(u)]
    system=('你是 Maya 角色绑定教材的双语内容校勘员。独立核对每个 ID 的英文和中文是否真正对应。'
        '特别检测：译文属于其他段落、操作对象或方向弄反、否定条件颠倒、漏掉后半段、'
        '添写不存在的教学内容、关键术语或因果关系错误。不要做风格润色，不要求逐字直译。'
        '中文数词与阿拉伯数字等值、大小写规范化、菜单中合理的空格差异均不算错误。'
        '只报告能从英文明确证明的实质性错误，理由用一句话（不超过80字）指出原文与译文的具体偏差。'
        '没有错误时不列出该ID；禁止写分析过程、反复检查或“未发现明显错误”。'
        '只返回 JSON 对象 {"issues":{"有错误的ID":"具体理由"}}；准确的项不要列出。没有错误返回空对象。')
    count=0
    with path.open('a',encoding='utf-8') as log:
        while pending:
            batch=[];size=0
            for u in pending[:16]:
                item={'id':u['id'],'english':u['source'],'chinese':values[u['id']]}
                length=len(json.dumps(item,ensure_ascii=False))
                if batch and size+length>13000:break
                batch.append(item);size+=length
            keys=[i['id'] for i in batch]
            schema={'type':'object','properties':{'issues':{'type':'object','properties':{k:{'type':'string','maxLength':160} for k in keys},
                'additionalProperties':False}},'required':['issues'],'additionalProperties':False}
            result=json.loads(call(endpoint,json.dumps(batch,ensure_ascii=False),system=system,max_tokens=3072,json_mode=True,schema=schema))
            fingerprints={u['id']:fingerprint(u) for u in pending[:len(batch)]}
            if not isinstance(result['issues'],dict) or any(k not in keys for k in result['issues']):raise ValueError('Invalid semantic review')
            log.write(json.dumps({'checked':keys,'fingerprints':fingerprints,'issues':result['issues'],'model':'Qwen3.5-9B-Q5_K_M'},ensure_ascii=False)+'\n');log.flush()
            count+=len(batch);pending=pending[len(batch):]
            print(f'semantic_checked={count} pending={len(pending)} issues={len(result["issues"])} last={keys[-1]}',flush=True)
            if limit and count>=limit:break

def styled(u,text):
    for old,new in [('边线环','边循环'),('边缘循环','边循环'),('边缘环','边循环'),('通道盒','通道框'),('交互式皮肤绑定技术','交互式蒙皮'),('皮肤绑定','蒙皮')]:
        text=text.replace(old,new)
    # Match ranges in plain text first. Replacing short tokens inside already
    # emitted HTML can corrupt <strong> itself (e.g. bold source word "on").
    ranges=[]
    if u['id'] in {'p0198-b004-s00','p0199-b000-s00','p0199-b002-s00','p0199-b004-s00','p0200-b002-s00','p0204-b003-s00'}:
        label=re.match(r'^([^：:\n]{1,48}[：:])',text)
        if label:ranges.append((0,label.end()))
    for term in set(u.get('bold_terms',[])):
        if len(term)<2:continue
        pattern=re.escape(term)
        if term[:1].isascii() and term[:1].isalnum():pattern=r'(?<![A-Za-z0-9_])'+pattern
        if term[-1:].isascii() and term[-1:].isalnum():pattern+=r'(?![A-Za-z0-9_])'
        ranges.extend(m.span() for m in re.finditer(pattern,text))
    ranges.extend(m.span() for m in re.finditer(r'\b(?:[\w-]+\.(?:ma|mb|py|bmp|gif|jpg)|[A-Za-z]\w*_(?:GEO|GRP|CTRL|JNT))\b',text))
    pieces=[];cursor=0
    for start,end in sorted(set(ranges),key=lambda pair:(pair[0],-pair[1])):
        if start<cursor:continue
        pieces.extend([html.escape(text[cursor:start]),'<strong>'+html.escape(text[start:end])+'</strong>']);cursor=end
    pieces.append(html.escape(text[cursor:]));value=''.join(pieces)
    if u['kind']=='callout':
        value=re.sub(r'^([^：:]+[：:])',r'<strong>\1</strong>',value)
    for ref in u.get('footnote_refs',[]):
        target=u.get('footnote_target') or ('p0077-b004-s00' if u['pages'][0]<100 else 'p0171-b005-s00')
        value=value.replace('〔注'+ref+'〕',f'<a class="noteref" epub:type="noteref" id="ref-{u["id"]}" href="#{target}">{ref}</a>')
    value=re.sub(r'(https?://[^\s<，。；）]+)',r'<a href="\1">\1</a>',value)
    return value

def omit_reading_metadata(unit):
    """Hide standalone chapter DOI lines, never citations or copyright source."""
    return unit['pages'][0]>=21 and bool(re.fullmatch(r'DOI:\s*10\.\d+/\S+',unit.get('source','').strip()))

def semantic_multiline(u,text):
    """Render explicitly edited lists without treating prose newlines as layout."""
    rows=text.strip().splitlines()
    if len(rows)<2:return None
    if u['id']=='p0103-b000-s00' and all(' = ' in row for row in rows):
        entries=[row.split(' = ',1) for row in rows]
        return f'<dl class="constraint-types" id="{u["id"]}">'+''.join(
            '<dt>'+styled(u,term)+'</dt><dd>'+styled(u,meaning)+'</dd>' for term,meaning in entries)+'</dl>'
    if u['id']=='p0114-b003-s00' and all(re.match(r'^[a-z]\. ',row) for row in rows):
        return f'<ol type="a" id="{u["id"]}">'+''.join('<li>'+styled(u,row[3:])+'</li>' for row in rows)+'</ol>'
    return None

# Proven split sentences in this edition; never join arbitrary neighboring text.
READING_CONTINUATIONS={
    'p0145-b004-s00':('p0145-b007-s00',' '),
    'p0157-b004-s00':('p0157-b005-s00',''),
    'p0163-b001-s00':('p0163-b001-s02',''),
    'p0206-b003-s00':('p0206-b003-s01',''),
    'p0239-b004-s00':('p0239-b004-s01',''),
    'p0260-b003-s00':('p0260-b003-s01',''),
    'p0262-b008-s00':('p0262-b008-s01',''),
    'p0263-b007-s01':('p0264-b000-s00',''),
    'p0265-b004-s00':('p0265-b004-s01',''),
    'p0275-b004-s00':('p0275-b004-s01',' '),
    'p0303-b003-s00':('p0303-b003-s01',''),
    'p0332-b002-s00':('p0332-b002-s01',' '),
    'p0350-b005-s03':('p0351-b000-s00',''),
}

def continuation_markup(u,text,following,continuation,separator=''):
    content=styled(u,text)+separator+f'<span class="page-anchor" id="{following["id"]}"></span>'+styled(following,continuation)
    klass='substep' if re.match(r'^[a-z][.)]\s',u['source']) else u['kind']
    return f'<div id="{u["id"]}">'+''.join(f'<p class="{klass}">{p}</p>' for p in re.split(r'\n\s*\n',content))+'</div>'

def heading_presentation(units,values):
    """Recover source font hierarchy without changing immutable translation IDs."""
    labels={};tags={};chapter=section=subsection=deep=0
    for u in units:
        if u['kind']!='heading':continue
        key=u['id'];text=values[key]
        if 'chapter_number' in u:
            chapter=u['chapter_number'];section=subsection=deep=0;tags[key]='h1'
        elif u['pages'][0] in (31,172,311):
            chapter=section=subsection=deep=0;tags[key]='h2'
        elif chapter and u['source'].upper()!='RULES COVERED' and u['source']!='Note' and not u['source'].startswith('Appendix '):
            if u.get('font_size',0)>=24:
                section+=1;subsection=deep=0;number=f'{chapter}.{section}';tags[key]='h2'
            else:
                if not section:section=1
                if re.match(r'^Part [1-4]:',u['source']) and subsection:
                    deep+=1;number=f'{chapter}.{section}.{subsection}.{deep}';tags[key]='h4'
                else:
                    subsection+=1;deep=0;number=f'{chapter}.{section}.{subsection}';tags[key]='h3'
            text=number+' '+text
        else:
            tags[key]='h1' if u.get('font_size',0)>=29 else 'h2' if u.get('font_size',0)>=24 else 'h3'
        labels[key]=text
    return labels,tags

def build(work,output,preview_last_page=0):
    data=json.loads((work/'structured.json').read_text(encoding='utf-8'))
    if preview_last_page:
        data['units']=[u for u in data['units'] if u['pages'][0]<=preview_last_page]
        data['toc']=[t for t in data['toc'] if t[2]<=preview_last_page]
    values=load_edited(work)
    code_overrides=json.loads((work/'code-overrides.json').read_text(encoding='utf-8')) if (work/'code-overrides.json').exists() else {}
    original=load_translations(work/'translations.jsonl')
    units=data['units']
    # Original red 21.25pt subheadings were non-bold, and therefore missed by
    # the old heading detector. Promote only isolated, source-sized headings.
    for u in units:
        if u['kind']=='text' and 20<u.get('font_size',0)<23 and len(u['source'])<160:
            u['kind']='heading'
    labels,heading_tags=heading_presentation(units,values)
    missing=[u['id'] for u in units if u['kind'] not in ('image','code','chapter-number','contents') and u['id'] not in values]
    if missing:raise SystemExit(f'Untranslated units: {len(missing)}')
    latest_sources={}
    source_records=work/'edited-translations.jsonl'
    for line in source_records.read_text(encoding='utf-8').splitlines() if source_records.exists() else []:
        entry=json.loads(line);latest_sources[entry['id']]=entry['source']
    if (work/'agent-translations.jsonl').exists():
        from agent_translation import load_direct
        direct_records=load_direct(work)
        latest_sources.update({key:record['source'] for key,record in direct_records.items()})
    stale=[u['id'] for u in units if u['kind'] not in ('image','code','chapter-number','contents') and latest_sources.get(u['id'])!=u['source']]
    if stale:raise SystemExit(f'Source changed; re-edit {len(stale)} units: {stale[:5]}')
    direct_expected=sum(u['kind'] not in ('image','code','chapter-number','contents') for u in units)
    direct_count=sum(u['id'] in direct_records for u in units)
    # One red subheading shares a PDF text block with the following paragraph.
    # Separate its already translated prefix only for display; source is intact.
    for index,u in enumerate(units):
        if u['id']=='p0250-b004-s00' and values[u['id']].startswith('层级：'):
            heading={**u,'id':u['id']+'-heading','kind':'heading','source':'Hierarchy'}
            units.insert(index,heading);values[heading['id']]='层级'
            values[u['id']]=values[u['id']][3:]
            break
    labels,heading_tags=heading_presentation(units,values)
    book=epub.EpubBook();book.set_identifier('urn:sha256:'+data['source_sha256']+':refined-v4')
    progress_label='（直接重译进行中）' if direct_count and direct_count<direct_expected else ''
    book.set_title('Rig It Right!：Maya 动画绑定概念（第3版·中文精修版）'+progress_label+('（内部样章预览）' if preview_last_page else ''))
    book.set_language('zh-CN');book.add_author("Tina O’Hailey")
    book.add_metadata('DC','publisher','CRC Press（原版）')
    book.add_metadata('DC','date','2024')
    book.add_metadata('DC','source','原版 ISBN 9781003431121')
    book.add_metadata('DC','rights','原书版权归原权利人；本中译本仅供个人学习，不作公开分发。')
    book.add_metadata('DC','description','个人学习用AI自译校对稿，非正式中文出版版；按章节连续重排，保留源 PDF 页码锚点。'+(f' 当前助手已处理{direct_count}/{direct_expected}个文字单元，未覆盖部分沿用历史模型译稿。' if direct_count<direct_expected else ''))
    book.add_item(epub.EpubItem(uid='style',file_name='style/book.css',media_type='text/css',content=CSS))
    assets=sorted({u['asset'] for u in units if u['kind']=='image'})
    for asset in assets:
        book.add_item(epub.EpubItem(uid='img-'+Path(asset).stem,file_name='images/'+asset,
            media_type='image/png' if asset.endswith('.png') else 'image/jpeg',content=(work/'assets'/asset).read_bytes()))
    cover=next(u for u in units if u['kind']=='image')
    book.set_cover('cover'+Path(cover['asset']).suffix,(work/'assets'/cover['asset']).read_bytes(),create_page=False)
    # All front-matter sections, parts and the 20 chapters, but no hard break at
    # PDF page boundaries within those sections.
    starts={pn for level,label,pn in data['toc'] if level==1 or (level==2 and 31<pn<396)}
    starts.add(1)
    # Part headings share the first chapter's spine item. No standalone Part
    # document remains for paginated or two-column readers to force a blank.
    for part,first_chapter in [(31,32),(172,173),(311,312)]:
        if part in starts:starts.discard(first_chapter)
    segments=[];page_file={};unit_file={}
    for start in sorted(starts):
        end=min([p for p in starts if p>start],default=414)
        filename=f'text/s{start:04d}.xhtml'
        subset=[u for u in units if start<=u['pages'][0]<end]
        if not subset:continue
        segments.append((filename,subset))
        for n in range(start,end):page_file[n]=filename
        for u in subset:unit_file[u['id']]=filename
    links=[]
    for i,(level,label,pn) in enumerate(data['toc'],1):
        candidates=[u for u in units if u['kind']=='heading' and pn in u['pages']]
        target=max(candidates,key=lambda u:difflib.SequenceMatcher(None,norm(label),norm(u['source'])).ratio(),default=None)
        score=difflib.SequenceMatcher(None,norm(label),norm(target['source'])).ratio() if target else 0
        anchor=target['id'] if score>.55 else f'page-{pn}'
        title=labels.get(target['id']) if target and score>.55 else original.get(f'toc-{i}',label)
        links.append((level,title,page_file[pn]+'#'+anchor,f'toc-{i}'))
    # Include recovered subheadings in both nav and the visible Contents.
    linked={href.partition('#')[2] for _,_,href,_ in links}
    for u in units:
        if u['kind']=='heading' and u['id'] not in linked and re.match(r'^\d+\.\d+',labels[u['id']]):
            level={'h2':3,'h3':4,'h4':5}[heading_tags[u['id']]]
            links.append((level,labels[u['id']],unit_file[u['id']]+'#'+u['id'],'nav-'+u['id']))
    positions={u['id']:i for i,u in enumerate(units)}
    def link_position(item):
        anchor=item[2].partition('#')[2]
        if anchor.startswith('page-'):
            pn=int(anchor[5:])
            return next((i for i,u in enumerate(units) if pn in u['pages']),0)
        return positions.get(anchor,0)
    links.sort(key=link_position)
    chapters=[];seen_pages=set();images=0;steps=0;code=0
    for filename,subset in segments:
        parts=[];pos=0;list_open=None
        def close_list():
            nonlocal list_open
            if list_open:parts.append('</'+list_open+'>');list_open=None
        def anchors(u):
            for n in u['pages']:
                if n not in seen_pages:
                    parts.append(f'<span class="page-anchor" epub:type="pagebreak" id="page-{n}" title="PDF {n}" aria-label="原 PDF 第 {n} 页"></span>')
                    seen_pages.add(n)
        while pos<len(subset):
            u=subset[pos];kind=u['kind']
            if list_open and any(n not in seen_pages for n in u['pages']):close_list()
            anchors(u)
            if kind not in ('step','bullet'):close_list()
            if omit_reading_metadata(u):
                parts.append(f'<span class="page-anchor" id="{u["id"]}"></span>')
                pos+=1;continue
            if kind=='chapter-number':pos+=1;continue
            if u['pages'][0] in (31,172,311) and u.get('source')=='PART':
                pos+=1;continue
            if kind=='heading' and u['pages'][0] in (31,172,311):
                if u['source'] in ('I','II','III'):
                    pos+=1;continue
                roman={31:'I',172:'II',311:'III'}[u['pages'][0]]
                parts.append(f'<p class="part-banner" id="{u["id"]}">PART {roman} · {styled(u,values[u["id"]])}</p>')
                pos+=1;continue
            if kind=='contents':
                parts.append('<h1>目录</h1>')
                for lev,title,href,_ in links:
                    parts.append(f'<p class="toc-entry toc-depth-{lev}"><a href="../{href}">{html.escape(title)}</a></p>')
            elif kind=='image':
                following=subset[pos+1] if pos+1<len(subset) else None
                caption=''
                if following and following['kind']=='figure-caption':
                    anchors(following);caption=values[following['id']];pos+=1
                alt=caption or f"原书 PDF 第 {u['pages'][0]} 页插图"
                parts.append(f'<figure id="{u["id"]}"><img src="../images/{u["asset"]}" alt="{html.escape(alt,quote=True)}"/>' +
                    (f'<figcaption class="{"caption-long" if len(caption)>45 else "caption-short"}" id="{following["id"]}">{styled(following,caption)}</figcaption>' if caption else '')+'</figure>');images+=1
            elif kind=='code':
                # Preserve immutable source code; explicitly recorded editorial
                # overrides repair only quotes, broken lines and token spacing.
                content=code_overrides.get(u['id'],u['source'])
                parts.append(f'<pre id="{u["id"]}"><code>{html.escape(content)}</code></pre>');code+=1
                if u['id'] in code_overrides:
                    parts.append('<p class="editor-note">排版校订：已恢复原 PDF 中的引号、换行或命令间空格；未在 Maya 中执行验证。</p>')
            else:
                text=values[u['id']]
                pair=READING_CONTINUATIONS.get(u['id'])
                if pair and pos+1<len(subset) and subset[pos+1]['id']==pair[0]:
                    close_list()
                    following=subset[pos+1];anchors(following)
                    parts.append(continuation_markup(u,text,following,values[following['id']],pair[1]))
                    pos+=2;continue
                # Rule 4 straddles two immutable source units. Join it visually,
                # retaining both IDs rather than losing its continuation.
                if u['id']=='p0105-b006-s00' and pos+1<len(subset) and subset[pos+1]['id']=='p0105-b007-s00' and '\n1. ' in text:
                    following=subset[pos+1];continuation=values[following['id']].splitlines()
                    rows=text.splitlines();rows[-1]+=continuation[0]
                    rows+=continuation[1:]
                    numbered=[re.match(r'^(\d+)\. (.+)$',row) for row in rows[1:]]
                    if sum(m is not None for m in numbered)==7:
                        anchors(following)
                        parts.append(f'<div id="{u["id"]}"><p>'+styled(u,rows[0])+'</p><ol class="rule-recap">')
                        for m in numbered:
                            if m:
                                anchor=f' id="{following["id"]}"' if m[1]=='4' else ''
                                parts.append(f'<li value="{m[1]}"'+anchor+'>'+styled(u,m[2])+'</li>')
                        parts.append('</ol><p>'+styled(following,' '.join(row for row in rows[1:] if not re.match(r'^\d+\. ',row)))+'</p></div>')
                        steps+=7;pos+=2;continue
                if kind in ('step','bullet'):
                    tag='ol' if kind=='step' else 'ul'
                    match=re.match(r'^(\d+)[.)、．。]\s*',text) if kind=='step' else None
                    number=int(match[1]) if match else int(re.match(r'\d+',u['source'])[0]) if kind=='step' else None
                    if list_open!=tag:
                        close_list();parts.append(f'<{tag}'+(f' start="{number}"' if number else '')+'>');list_open=tag
                    content=re.sub(r'^\d+[.)、．。]\s*|^[•●▪]\s*','',text)
                    paragraphs=re.split(r'\n\s*\n',content)
                    body=styled(u,paragraphs[0])+''.join(
                        '<p class="'+('editor-note' if p.startswith('译校注：') else 'step-continuation')+'">'+styled(u,p)+'</p>'
                        for p in paragraphs[1:])
                    parts.append(f'<li id="{u["id"]}"'+(f' value="{number}"' if number else '')+'>'+body+'</li>');steps+=1
                elif kind=='heading':
                    tag=heading_tags[u['id']]
                    number=f'<span class="chapter-number">第 {u["chapter_number"]} 章</span>' if 'chapter_number' in u else ''
                    parts.append(f'<{tag} id="{u["id"]}">{number}{styled(u,labels[u["id"]])}</{tag}>')
                elif kind=='footnote':
                    refs=[v for v in units if v.get('footnote_refs') and
                          (v.get('footnote_target') or ('p0077-b004-s00' if v['pages'][0]<100 else 'p0171-b005-s00'))==u['id']]
                    back=f'<a href="#ref-{refs[-1]["id"]}">↩ 返回正文</a>' if refs else ''
                    parts.append(f'<aside epub:type="footnote" class="footnote" id="{u["id"]}"><p class="footnote">{styled(u,text)} {back}</p></aside>')
                else:
                    semantic=semantic_multiline(u,text)
                    if semantic:
                        parts.append(semantic);pos+=1;continue
                    klass='caption' if kind=='figure-caption' else kind
                    if kind=='figure-caption' and len(text)>45:klass+=' caption-long'
                    if text.startswith('DOI:'):klass='metadata'
                    elif re.match(r'^[a-z][.)]\s',u['source']):klass='substep'
                    elif kind=='index' and u.get('bbox',[0])[0]>86:klass+=' index-grandchild' if u['bbox'][0]>98 else ' index-child'
                    if u['id'] in ('p0046-b004-s00','p0046-b006-s00'):
                        rows=re.split(r'\n+',text.strip())
                        if len(rows)==3:
                            parts.append(f'<ul class="node-sequence" id="{u["id"]}">'+''.join('<li>'+styled(u,row)+'</li>' for row in rows)+'</ul>')
                            pos+=1;continue
                    paragraphs=re.split(r'\n\s*\n',text)
                    for pi,paragraph in enumerate(paragraphs):
                        parts.append(f'<p'+(f' id="{u["id"]}"' if pi==0 else '')+f' class="{klass}">{styled(u,paragraph)}</p>')
            pos+=1
        close_list()
        title=next((title for lev,title,href,_ in links if href.startswith(filename)),f'正文 {len(chapters)+1}')
        chapter=epub.EpubHtml(title=title,file_name=filename,lang='zh-CN')
        chapter.add_link(href='../style/book.css',rel='stylesheet',type='text/css')
        chapter.content=('<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><head><title>'+html.escape(title)+'</title></head><body>'+''.join(parts)+'</body></html>').encode()
        book.add_item(chapter);chapters.append(chapter)
    tree=[];stack=[(0,tree)]
    for lev,title,href,key in links:
        while stack[-1][0]>=lev:stack.pop()
        node={'title':title,'href':href,'key':key,'children':[]};stack[-1][1].append(node);stack.append((lev,node['children']))
    def nav(nodes):
        return [(epub.Section(n['title'],n['href']),tuple(nav(n['children']))) if n['children'] else epub.Link(n['href'],n['title'],n['key']) for n in nodes]
    book.toc=nav(tree);book.spine=chapters
    book.add_item(epub.EpubNcx());book.add_item(epub.EpubNav())
    # Explicit page-list generated from source anchors, not reader-dependent pages.
    book.pages=[(page_file[n],f'page-{n}',str(n)) for n in sorted(seen_pages)]
    epub.write_epub(str(output),book,{'epub3_pages':True})
    report={'output':str(output),'sections':len(chapters),'source_pages':len(seen_pages),'toc':len(links),'images':images,'list_items':steps,'code_blocks':code,'untranslated':len(missing),'direct_reviewed_units':direct_count,'direct_expected_units':direct_expected,'direct_translation_complete':direct_count==direct_expected,'omitted_chapter_doi_lines':sum(omit_reading_metadata(u) for u in units)}
    (work/('preview-build-report.json' if preview_last_page else 'refined-build-report.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['prepare','translate','review','edit','verify','triage','build']);parser.add_argument('work',type=Path)
    parser.add_argument('--endpoint',default='http://127.0.0.1:8080/v1/chat/completions');parser.add_argument('--limit',type=int,default=0);parser.add_argument('--output',type=Path);parser.add_argument('--preview-last-page',type=int,default=0)
    parser.add_argument('--legacy-model-route',action='store_true',help='Explicitly opt into historical model commands; not the default translation route.')
    args=parser.parse_args()
    if args.command in ('translate','edit','review','verify','triage') and not args.legacy_model_route:
        raise SystemExit('Legacy model route disabled by default. Current-assistant translation uses agent_translation.py; an explicitly authorized historical run requires --legacy-model-route.')
    if args.command=='prepare':prepare(args.work)
    elif args.command=='translate':translate(args.work,args.endpoint,args.limit)
    elif args.command=='review':review(args.work,args.endpoint)
    elif args.command=='edit':editorial(args.work,args.endpoint,args.limit)
    elif args.command=='verify':verify(args.work,args.endpoint,args.limit)
    elif args.command=='triage':triage(args.work,args.endpoint,args.limit)
    else:build(args.work,args.output,args.preview_last_page)
