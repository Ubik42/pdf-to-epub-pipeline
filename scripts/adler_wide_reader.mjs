import fs from 'node:fs';import path from 'node:path';
import {config} from 'file:///D:/text/_tools/koodo_sync_automation/src/config.js';
import {launch,closeQuietly} from 'file:///D:/text/_tools/koodo_sync_automation/src/koodo.js';
const work='D:/text/_tools/ebook-workbench/work/adler-orchestration-zh';
const qa=JSON.parse(fs.readFileSync(path.join(work,'review/reader-qa.json'),'utf8'));
const key=qa.import.book.key;let session;
try{
 session=await launch([],{...config,profile:path.join(work,'wide-fresh-profile'),libraryRoot:path.join(qa.root,'library')});
 await session.page.evaluate(()=>localStorage.setItem('readerConfig',JSON.stringify({lang:'zhCN',readerMode:'single',isNavLocked:'yes',isUseBuiltInStyle:'yes',isDisableAutoSync:'yes',scheduledSyncInterval:'0'})));
 const wait=session.app.waitForEvent('window',{timeout:30000});
 await session.page.evaluate(({key,title})=>window.require('electron').ipcRenderer.invoke('open-book',{url:location.href.split('#')[0]+'#/epub/'+key+'?title='+encodeURIComponent(title)+'&file='+key}),{key,title:qa.import.book.name});
 const reader=await wait;await reader.waitForLoadState('domcontentloaded');
 await session.app.evaluate(({BrowserWindow})=>{const w=BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('#/epub/'));w.setContentSize(900,900);});
 await reader.waitForTimeout(3500);const title='第十九章 为管乐队或管乐合奏配器';
 await reader.getByText(title,{exact:true}).first().evaluate(e=>e.click());
 await reader.waitForFunction(title=>[...document.querySelectorAll('iframe')].some(f=>f.contentDocument?.querySelector('h1')?.textContent?.trim()===title),title,{timeout:20000});
 await reader.waitForTimeout(5000);
 const frame=reader.frames().slice(1)[0];const geometry=await frame.locator('h1').evaluate(e=>{const r=e.getBoundingClientRect();return {heading:e.textContent,left:r.left,top:r.top,width:r.width,height:r.height,viewport:innerWidth,scrollX,scrollY};});
 const bytes=await session.app.evaluate(async({BrowserWindow})=>{const w=BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('#/epub/'));return(await w.webContents.capturePage()).toPNG().toString('base64');});
 const screenshot=path.join(work,'review/wide-fresh-reader.png');fs.writeFileSync(screenshot,Buffer.from(bytes,'base64'));
 fs.writeFileSync(path.join(work,'review/wide-fresh-reader.json'),JSON.stringify({candidate_sha256:qa.candidate_sha256,geometry,screenshot,actual_Koodo_renderer:true},null,2));console.log(JSON.stringify(geometry));
}finally{await session?.app.evaluate(({BrowserWindow,app})=>{BrowserWindow.getAllWindows().forEach(w=>w.destroy());app.quit();}).catch(()=>{});await closeQuietly(session?.app);}
