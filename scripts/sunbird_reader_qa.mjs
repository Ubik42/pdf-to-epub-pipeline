// Real Koodo EPUB rendering in a disposable profile/library; user state preserved.
import fs from 'node:fs';
import path from 'node:path';
import {config} from '../../koodo_sync_automation/src/config.js';
import {launch,closeQuietly,importBookInSession,withImportCloudUploadPaused} from '../../koodo_sync_automation/src/koodo.js';
const work='D:/text/_tools/ebook-workbench/work/sunbird-yuxiu-1776446074040';
const root=fs.mkdtempSync(path.join(work,'reader-qa-'));
const cfg={...config,profile:path.join(root,'profile'),libraryRoot:path.join(root,'library'),importTimeoutMs:90000};
fs.mkdirSync(path.join(cfg.profile,'uploads'),{recursive:true});
fs.mkdirSync(cfg.libraryRoot,{recursive:true});
let session;
const evidence={root,cloud_synced:false,chapters:[],passed:false};
try{
  session=await launch([],cfg);
  const {page}=session;
  await page.evaluate(()=>{
    localStorage.removeItem('defaultSyncOption');
    localStorage.setItem('readerConfig',JSON.stringify({lang:'zhCN',isDisableAutoSync:'yes',scheduledSyncInterval:'0',readerMode:'single',isNavLocked:'yes',isUseBuiltInStyle:'yes'}));
  });
  await page.reload();await page.waitForTimeout(2000);
  const imported=await withImportCloudUploadPaused(page,()=>importBookInSession('D:/text/BookInbox/太阳鸟--郁秀--2000年版.epub',session,cfg));
  const key=imported.book.key;
  const promise=session.app.waitForEvent('window',{timeout:30000});
  await page.evaluate(key=>window.require('electron').ipcRenderer.invoke('open-book',{url:location.href.split('#')[0]+'#/epub/'+key+'?title='+encodeURIComponent('太阳鸟')+'&file='+key}),key);
  const reader=await promise;await reader.waitForLoadState('domcontentloaded');await reader.waitForTimeout(6500);
  for(const title of ['第一章','第十章','第二十章','后记']){
    await reader.getByText(title,{exact:true}).first().evaluate(e=>e.click());await reader.waitForTimeout(2000);
    const frames=await Promise.all(reader.frames().slice(1).map(async f=>(await f.locator('body').innerText().catch(()=>'' )).slice(0,1600)));
    evidence.chapters.push({title,frames});
  }
  for(const [mode,width,title] of [['single',420,'第一章'],['double',1100,'第二十章']]){
    await reader.evaluate(mode=>{const settings=JSON.parse(localStorage.getItem('readerConfig')||'{}');localStorage.setItem('readerConfig',JSON.stringify({...settings,readerMode:mode,isNavLocked:'no'}));},mode);
    await session.app.evaluate(({BrowserWindow},width)=>{const win=BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('#/epub/'));win.setMinimumSize(300,100);win.setContentSize(width,900);},width);
    await reader.reload();await reader.waitForTimeout(4000);
    await reader.getByText(title,{exact:true}).first().evaluate(e=>e.click());await reader.waitForTimeout(2000);
    const png=await session.app.evaluate(async({BrowserWindow})=>{const win=BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('#/epub/'));return (await win.webContents.capturePage()).toPNG().toString('base64');});
    fs.writeFileSync(path.join(root,`reader-${mode}-${width}.png`),Buffer.from(png,'base64'));
  }
  evidence.passed=evidence.chapters.every(c=>c.frames.some(t=>t.trim().length>100));
  console.log(JSON.stringify({root,passed:evidence.passed,chapters:evidence.chapters.length,cloud_synced:false}));
}catch(error){evidence.error=error.message;process.exitCode=1;console.error(error);}
finally{
  fs.writeFileSync(path.join(root,'evidence.json'),JSON.stringify(evidence,null,2));
  await session?.app.evaluate(({BrowserWindow,app})=>{BrowserWindow.getAllWindows().forEach(w=>w.destroy());app.quit();}).catch(()=>{});
  await closeQuietly(session?.app);
}
