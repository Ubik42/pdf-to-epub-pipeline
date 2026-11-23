// Map changed XHTML blocks to full-size rendered screens for native visual review.
const fs=require('node:fs'),path=require('node:path');
const {pathToFileURL}=require('node:url');
const {chromium}=require(require.resolve('playwright',{paths:['C:/Users/Ubik/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules']}));
const work='D:/text/_tools/ebook-workbench/work/adler-orchestration-zh';
(async()=>{
 const changes=JSON.parse(fs.readFileSync(path.join(work,'review/changed-blocks-final.json'),'utf8'));
 const manifest=JSON.parse(fs.readFileSync(path.join(work,'review/revision-render/cd705084250c/420/manifest.json'),'utf8'));
 const browser=await chromium.launch({channel:'chrome',headless:true});
 const page=await browser.newPage({viewport:{width:420,height:1100}});const queue=[];
 for(const [chapter,ids] of Object.entries(changes)){
  const screens=manifest.images.filter(x=>x.chapter===chapter);if(!screens.length)continue;
  await page.goto(pathToFileURL(path.join(work,'preview/text',chapter+'.xhtml')).href);
  await page.addStyleTag({content:'body{font-size:18px;background:#fff}'});
  await page.evaluate(async()=>{await document.fonts.ready;await Promise.all([...document.images].map(i=>i.decode().catch(()=>{})));});
  const boxes=await page.evaluate(ids=>ids.map(id=>{const e=document.getElementById(id);if(!e)return null;const r=e.getBoundingClientRect();return{id,top:r.top,bottom:r.bottom};}).filter(Boolean),ids);
  for(const s of screens){
   const top=Math.min(s.y,Math.max(0,s.height-1100));
   const blocks=boxes.filter(b=>b.bottom>=top-100&&b.top<=top+1200).map(b=>b.id);
   if(blocks.length||s.index===1||s.index===screens.length||chapter==='appendix-2'&&s.index>=8&&s.index<=10)queue.push({...s,changed_ids:blocks,natively_reviewed:false});
  }
 }
 await browser.close();fs.writeFileSync(path.join(work,'review/changed-screen-queue-final.json'),JSON.stringify({candidate_sha256:manifest.candidate_sha256,baseline:'616877e84e33',images:queue},null,2));
 console.log(JSON.stringify({screens:queue.length,groups:Object.fromEntries([...new Set(queue.map(s=>s.chapter))].map(ch=>[ch,queue.filter(s=>s.chapter===ch).length]))}));
})().catch(e=>{console.error(e);process.exitCode=1});
