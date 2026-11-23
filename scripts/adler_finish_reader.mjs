// Reuse the tested isolated library; require the requested chapter to be rendered.
import fs from 'node:fs';import path from 'node:path';
import {config} from 'file:///D:/text/_tools/koodo_sync_automation/src/config.js';
import {launch,closeQuietly} from 'file:///D:/text/_tools/koodo_sync_automation/src/koodo.js';
const work='D:/text/_tools/ebook-workbench/work/adler-orchestration-zh';
const qa=JSON.parse(fs.readFileSync(path.join(work,'review/reader-qa.json'),'utf8'));
const cfg={...config,profile:path.join(qa.root,'profile'),libraryRoot:path.join(qa.root,'library')};
const key=qa.import.book.key;let session;const modes=[];
try{
 session=await launch([],cfg);const pending=session.app.waitForEvent('window',{timeout:30000});
 await session.page.evaluate(({key,title})=>window.require('electron').ipcRenderer.invoke('open-book',{url:location.href.split('#')[0]+'#/epub/'+key+'?title='+encodeURIComponent(title)+'&file='+key}),{key,title:qa.import.book.name});
 const reader=await pending;await reader.waitForLoadState('domcontentloaded');await reader.waitForTimeout(3000);
 async function go(title){
  for(let attempt=0;attempt<3;attempt++){
   await reader.getByText(title,{exact:true}).first().evaluate(e=>e.click());
   try{await reader.waitForFunction(title=>[...document.querySelectorAll('iframe')].some(f=>f.contentDocument?.querySelector('h1')?.textContent?.trim()===title),title,{timeout:7000});return;}catch{await reader.waitForTimeout(500);}
  }
  throw Error('Actual rendered heading did not match '+title);
 }
 for(const [mode,width,title] of [['single',420,'第二章 弓弦乐器'],['double',1100,'第十五章 为管弦乐队配器'],['single',900,'第十九章 为管乐队或管乐合奏配器']]){
  await reader.evaluate(mode=>{const c=JSON.parse(localStorage.getItem('readerConfig')||'{}');localStorage.setItem('readerConfig',JSON.stringify({...c,readerMode:mode,isNavLocked:'no',isDisableAutoSync:'yes',scheduledSyncInterval:'0'}));},mode);
  await session.app.evaluate(({BrowserWindow},width)=>{const w=BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('#/epub/'));w.setMinimumSize(300,100);w.setContentSize(width,900);},width);
  await reader.reload();await reader.waitForTimeout(3500);await go(title);await reader.waitForTimeout(700);
  const frames=await Promise.all(reader.frames().slice(1).map(async f=>({heading:await f.locator('h1').first().innerText(),text:(await f.locator('body').innerText()).slice(0,1000),broken:await f.locator('img').evaluateAll(im=>im.filter(i=>!i.complete||!i.naturalWidth).length)})));
  if(!frames.some(f=>f.heading===title)||frames.some(f=>f.broken))throw Error('Mode frame verification failed');
  const data=await session.app.evaluate(async({BrowserWindow})=>{const w=BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('#/epub/'));return(await w.webContents.capturePage()).toPNG().toString('base64');});
  const screenshot=`verified-${mode}-${width}.png`;fs.writeFileSync(path.join(qa.root,screenshot),Buffer.from(data,'base64'));
  modes.push({mode,width,title,frames,screenshot,actual_heading_verified:true});console.log('VERIFIED MODE',mode,width,title);
 }
 await go('第十五章 为管弦乐队配器');
 const frame=reader.frames().slice(1).find(f=>true);
 const repaired596=await frame.locator('#p0813-b004').innerText();const repaired597=await frame.locator('#p0814-b013').innerText();
 if(!repaired596.includes('ff')||!repaired596.includes('用 p 演奏')||!repaired597.includes('既引人入胜又富于效果'))throw Error('Repaired source paragraphs missing');
 qa.repair_reader_verification={passed:true,printed_pages:[596,597],paragraphs:[repaired596,repaired597]};qa.modes=modes;qa.modes_actual_headings_verified=true;
 fs.writeFileSync(path.join(work,'review/reader-qa.json'),JSON.stringify(qa,null,2));console.log('REPAIRED PAGES VERIFIED');
}finally{await session?.app.evaluate(({BrowserWindow,app})=>{BrowserWindow.getAllWindows().forEach(w=>w.destroy());app.quit();}).catch(()=>{});await closeQuietly(session?.app);}
