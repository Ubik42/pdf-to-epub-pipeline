// Exercise real Koodo's renderer in an isolated local test library.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {config} from 'file:///D:/text/_tools/koodo_sync_automation/src/config.js';
import {launch,closeQuietly,importBookInSession,withImportCloudUploadPaused} from 'file:///D:/text/_tools/koodo_sync_automation/src/koodo.js';
const work='D:/text/_tools/ebook-workbench/work/mankiw-macro-10-zh';
const build=JSON.parse(fs.readFileSync(path.join(work,'review/build.json'),'utf8'));
const audit=JSON.parse(fs.readFileSync(path.join(work,'review/structural-audit.json'),'utf8'));
if(!audit.structural_pass)throw Error('Full structural audit required');
const root=fs.mkdtempSync(path.join(work,'reader-qa-'));
const cfg={...config,profile:path.join(root,'profile'),libraryRoot:path.join(root,'library'),importTimeoutMs:300000};
fs.mkdirSync(path.join(cfg.profile,'uploads'),{recursive:true});fs.mkdirSync(cfg.libraryRoot,{recursive:true});
const evidence={kind:'actual_isolated_koodo_renderer',root,source_epub:build.candidate,candidate_sha256:crypto.createHash('sha256').update(fs.readFileSync(build.candidate)).digest('hex'),cloud_sync:false,chapters:[],modes:[]};
let session;
try{
  session=await launch([],cfg);const {page}=session;
  await page.evaluate(()=>{localStorage.removeItem('defaultSyncOption');localStorage.setItem('readerConfig',JSON.stringify({lang:'zhCN',isDisableAutoSync:'yes',scheduledSyncInterval:'0',readerMode:'single',isNavLocked:'yes',isUseBuiltInStyle:'yes'}));});
  await page.reload();await page.waitForTimeout(1500);
  console.log('START isolated Koodo import',flush());
  evidence.import=await withImportCloudUploadPaused(page,()=>importBookInSession(build.candidate,session,cfg));
  console.log('IMPORTED',evidence.import.status);
  const key=evidence.import.book.key;const window=session.app.waitForEvent('window',{timeout:30000});
  await page.evaluate(({key,title})=>window.require('electron').ipcRenderer.invoke('open-book',{url:location.href.split('#')[0]+'#/epub/'+key+'?title='+encodeURIComponent(title)+'&file='+key}),{key,title:evidence.import.book.name});
  const reader=await window;await reader.waitForLoadState('domcontentloaded');await reader.waitForTimeout(5000);
  evidence.route=await reader.evaluate(()=>location.hash);
  evidence.reader_overview=(await reader.locator('body').innerText()).slice(0,10000);
  const manifest=JSON.parse(fs.readFileSync(path.join(work,'chapter-manifest.json'),'utf8'));
  const focus=process.argv.includes('--changed-chapters');
  const assetsOnly=process.argv.includes('--assets-only');
  const selected=assetsOnly?[]:(focus?manifest.chapters.filter(c=>[24,26,30,32,34,37].includes(c.number)):manifest.chapters);
  evidence.scope=assetsOnly?'Source images and cover revised; prior chapter-navigation evidence retained':(focus?'Changed part-opening chapters; prior full navigation evidence retained':'All 15 chapters');
  const titles=assetsOnly?['第24章 一国收入的衡量 · 原页对照','第38章 经济学家如何使用数据 · 原页对照']:selected.map(c=>`第${c.number}章 ${c.title}`).concat(['术语表','索引']);
  for(const title of titles){
    if(assetsOnly){
      const base=title.replace(' · 原页对照','');
      await reader.getByText(base,{exact:true}).first().evaluate(e=>e.click());await reader.waitForTimeout(1000);
      const frame=reader.frames().slice(1).find(f=>f.url().includes('chapter-'))||reader.frames()[1];
      await frame.locator('a').filter({hasText:'本章原页对照'}).evaluate(e=>e.click());
    }else await reader.getByText(title,{exact:true}).first().evaluate(e=>e.click());
    await reader.waitForTimeout(1000);
    const frames=await Promise.all(reader.frames().slice(1).map(async f=>({text:(await f.locator('body').innerText().catch(()=>'' )).slice(0,4000),images:await f.locator('img').count(),broken:await f.locator('img').evaluateAll(images=>images.filter(i=>!i.complete||i.naturalWidth===0).length).catch(()=>-1)})));
    evidence.chapters.push({title,frames});console.log('NAV',title,frames.some(f=>f.text.includes(title)));
  }
  for(const [mode,width,title] of [['single',420,'第24章 一国收入的衡量'],['double',1100,'第34章 总需求与总供给'],['single',420,'第38章 经济学家如何使用数据']]){
    await reader.evaluate(mode=>{const c=JSON.parse(localStorage.getItem('readerConfig')||'{}');localStorage.setItem('readerConfig',JSON.stringify({...c,readerMode:mode,isNavLocked:'no'}));},mode);
    await session.app.evaluate(({BrowserWindow},width)=>{const win=BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('#/epub/'));win.setMinimumSize(300,100);win.setContentSize(width,900);},width);
    await reader.reload();await reader.waitForTimeout(3500);
    await reader.getByText(title,{exact:true}).first().evaluate(e=>e.click());await reader.waitForTimeout(2000);
    const png=await session.app.evaluate(async({BrowserWindow})=>{const win=BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('#/epub/'));return(await win.webContents.capturePage()).toPNG().toString('base64');});
    const file=`reader-${mode}-${width}-${evidence.modes.length}.png`;fs.writeFileSync(path.join(root,file),Buffer.from(png,'base64'));
    const frames=await Promise.all(reader.frames().slice(1).map(async f=>({text:(await f.locator('body').innerText().catch(()=>'' )).slice(0,2000),geometry:await f.evaluate(()=>({width:innerWidth,height:innerHeight,scrollWidth:document.body.scrollWidth,scrollHeight:document.body.scrollHeight,font:getComputedStyle(document.body).fontSize}))})));
    evidence.modes.push({mode,width,title,screenshot:file,frames});console.log('MODE',mode,width);
  }
  evidence.navigation_pass=evidence.chapters.every(c=>c.frames.some(f=>f.text.includes(c.title)));
  evidence.no_broken_images=evidence.chapters.every(c=>c.frames.every(f=>f.broken===0));
  if(!evidence.navigation_pass||!evidence.no_broken_images)throw Error('Koodo navigation/image verification failed');
  evidence.passed=true;console.log(JSON.stringify({passed:true,root,chapters:evidence.chapters.length,modes:evidence.modes.length,cloud_sync:false}));
}catch(error){evidence.error=String(error.stack);console.log(evidence.error);process.exitCode=1;}
finally{
  fs.writeFileSync(path.join(root,'evidence.json'),JSON.stringify(evidence,null,2));fs.writeFileSync(path.join(work,'review/reader-qa.json'),JSON.stringify(evidence,null,2));
  await session?.app.evaluate(({BrowserWindow,app})=>{BrowserWindow.getAllWindows().forEach(w=>w.destroy());app.quit();}).catch(()=>{});
  await closeQuietly(session?.app);
}
function flush(){return '';}
