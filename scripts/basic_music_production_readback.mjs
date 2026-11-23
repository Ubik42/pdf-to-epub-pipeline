import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {config} from 'file:///D:/text/_tools/koodo_sync_automation/src/config.js';
import {launch,closeQuietly} from 'file:///D:/text/_tools/koodo_sync_automation/src/koodo.js';
import {findBookByKey} from 'file:///D:/text/_tools/koodo_sync_automation/src/library.js';
const work='D:/text/_tools/ebook-workbench/work/basic-music-theory-yan-tong';
const book=findBookByKey('1791928868543');const audit=JSON.parse(fs.readFileSync(work+'/review/structural-audit.json','utf8'));
const local=path.join(config.libraryRoot,'book',book.key+'.epub');
if(crypto.createHash('sha256').update(fs.readFileSync(local)).digest('hex')!==audit.candidate_sha256)throw Error('Production book bytes do not match accepted EPUB');
const cfg={...config,profile:path.join(work,'temp','production-reading-profile')};
const evidence={book_key:book.key,title:book.name,author:book.author,format:book.format,path:book.path,candidate_sha256:audit.candidate_sha256,cloud_sync:false,chapters:[]};let session;
try{
 session=await launch([],cfg);const {page}=session;
 await page.evaluate(()=>{localStorage.removeItem('defaultSyncOption');localStorage.setItem('readerConfig',JSON.stringify({lang:'zhCN',isDisableAutoSync:'yes',readerMode:'single',isUseBuiltInStyle:'yes',isNavLocked:'no',scale:'1.3',fontSize:'17'}));});await page.reload();
 const event=session.app.waitForEvent('window',{timeout:30000});
 await page.evaluate(book=>window.require('electron').ipcRenderer.invoke('open-book',{url:location.href.split('#')[0]+'#/epub/'+book.key+'?title='+encodeURIComponent(book.name)+'&file='+book.key}),book);
 const reader=await event;await reader.waitForLoadState('domcontentloaded');await reader.waitForTimeout(2000);
 await session.app.evaluate(({BrowserWindow})=>{const w=BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('#/epub/'));w.setMinimumSize(300,100);w.setContentSize(420,900);});
 for(const title of ['第一章 音的长短','第三章 音的高低','附录三：习题与试卷选答']){
  await reader.getByText(title,{exact:true}).first().evaluate(e=>e.click());
  let frame;for(let n=0;n<40;n++){for(const f of reader.frames().slice(1))if((await f.locator('body').innerText().catch(()=>'' )).trim().startsWith(title))frame=f;if(frame)break;await reader.waitForTimeout(300);}
  if(!frame)throw Error('Production chapter did not open: '+title);
  await frame.evaluate(async()=>{await Promise.race([Promise.all([document.fonts.ready,...[...document.images].map(i=>i.decode().catch(()=>{}))]),new Promise(r=>setTimeout(r,5000))]);});await reader.waitForTimeout(2000);
  const broken=await frame.locator('img').evaluateAll(images=>images.filter(i=>!i.complete||!i.naturalWidth).length);if(broken)throw Error('Broken production images');
  const file='production-'+evidence.chapters.length+'.png';const data=await session.app.evaluate(async({BrowserWindow})=>(await BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('#/epub/')).webContents.capturePage()).toPNG().toString('base64'));
  fs.writeFileSync(path.join(work,'review',file),Buffer.from(data,'base64'));evidence.chapters.push({title,broken,screenshot:file});
 }
 evidence.passed=true;console.log(JSON.stringify(evidence));
}finally{fs.writeFileSync(work+'/review/live-reader-qa.json',JSON.stringify(evidence,null,2));await session?.app.evaluate(({BrowserWindow,app})=>{BrowserWindow.getAllWindows().forEach(w=>w.destroy());app.quit();}).catch(()=>{});await closeQuietly(session?.app);}
