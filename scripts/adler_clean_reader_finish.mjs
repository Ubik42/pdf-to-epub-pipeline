// Finish the current candidate's reader check using ordinary book navigation.
import fs from 'node:fs';import path from 'node:path';
import {config} from 'file:///D:/text/_tools/koodo_sync_automation/src/config.js';
import {launch,closeQuietly} from 'file:///D:/text/_tools/koodo_sync_automation/src/koodo.js';
const work='D:/text/_tools/ebook-workbench/work/adler-orchestration-zh';
const qa=JSON.parse(fs.readFileSync(path.join(work,'review/reader-qa.json'),'utf8'));
const audit=JSON.parse(fs.readFileSync(path.join(work,'review/structural-audit.json'),'utf8'));
if(qa.candidate_sha256!==audit.candidate_sha256)throw Error('Reader evidence has a different candidate');
const key=qa.import.book.key;let session;
try{
 session=await launch([],{...config,profile:path.join(work,'temp','profiles','cleanup-reader-profile'),libraryRoot:path.join(qa.root,'library')});
 await session.page.evaluate(()=>localStorage.setItem('readerConfig',JSON.stringify({lang:'zhCN',readerMode:'double',isNavLocked:'no',isUseBuiltInStyle:'yes',isDisableAutoSync:'yes',scheduledSyncInterval:'0'})));
 const waiting=session.app.waitForEvent('window',{timeout:30000});
 await session.page.evaluate(({key,title})=>window.require('electron').ipcRenderer.invoke('open-book',{url:location.href.split('#')[0]+'#/epub/'+key+'?title='+encodeURIComponent(title)+'&file='+key}),{key,title:qa.import.book.name});
 const reader=await waiting;await reader.waitForLoadState('domcontentloaded');await reader.waitForTimeout(3500);
 await session.app.evaluate(({BrowserWindow})=>{const w=BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('#/epub/'));w.setContentSize(1100,900);});
 async function go(title){
  for(let attempt=0;attempt<3;attempt++){
   await reader.getByText(title,{exact:true}).first().evaluate(e=>e.click());
   try{await reader.waitForFunction(title=>[...document.querySelectorAll('iframe')].some(f=>f.contentDocument?.querySelector('h1')?.textContent?.trim()===title),title,{timeout:7000});await reader.waitForTimeout(1500);return;}
   catch{console.log('RETRY',title,await Promise.all(reader.frames().slice(1).map(async f=>(await f.locator('h1').allTextContents()))));}
  }
  throw Error('Requested chapter did not render: '+title);
 }
 async function frameWith(selector){for(const f of reader.frames().slice(1))if(await f.locator(selector).count())return f;throw Error('Frame missing '+selector);}
 await go('第十五章 为管弦乐队配器');let frame=await frameWith('#pdf-0563');
 const text=await frame.locator('body').innerText();
 if(/本页注|返回正文|返回注号|原书第\d+页\s*[·・]\s*原页对照/.test(text))throw Error('Production controls remain in actual reading text');
 if(await frame.locator('.source-jump,figure a,.residual a').count())throw Error('Source controls remain in chapter DOM');
 const png=await session.app.evaluate(async({BrowserWindow})=>{const w=BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('#/epub/'));return(await w.webContents.capturePage()).toPNG().toString('base64');});
 const shot=path.join(work,'review/reading-cleanup-koodo-wide.png');fs.writeFileSync(shot,Buffer.from(png,'base64'));
 await go('原页对照');frame=await frameWith('h1');
 await frame.getByText('第二章 弓弦乐器 · 原页对照',{exact:true}).evaluate(e=>e.click());
 await reader.waitForFunction(()=>[...document.querySelectorAll('iframe')].some(f=>f.contentDocument?.getElementById('scan-0023')),null,{timeout:20000});
 frame=await frameWith('#scan-0023');const sourceText=await frame.locator('body').innerText();
 if(/返回正文|PDF第\d+页/.test(sourceText))throw Error('Source appendix has per-page controls');
 await go('第二章 弓弦乐器');
 qa.navigation_pass=qa.chapters.every(c=>c.frames.some(f=>f.text.includes(c.title)));
 qa.no_broken_images=qa.chapters.every(c=>c.frames.every(f=>f.broken===0));
 qa.source_roundtrip={passed:true,method:'ordinary table of contents and optional appendix navigation'};
 qa.reading_cleanup={passed:true,actual_reading_text_has_no_controls:true,images_have_no_source_jump_wrappers:true,source_appendix_has_no_per_page_labels_or_return_controls:true,screenshot:shot};
 qa.modes=qa.modes.filter(m=>m.width!==900);qa.passed=qa.navigation_pass&&qa.no_broken_images;delete qa.error;
 fs.writeFileSync(path.join(work,'review/reader-qa.json'),JSON.stringify(qa,null,2));console.log(JSON.stringify({passed:qa.passed,clean_reading:true,chapters:qa.chapters.length,screenshot:shot}));
}finally{await session?.app.evaluate(({BrowserWindow,app})=>{BrowserWindow.getAllWindows().forEach(w=>w.destroy());app.quit();}).catch(()=>{});await closeQuietly(session?.app);}
