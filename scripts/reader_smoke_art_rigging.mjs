// Isolated real Koodo renderer; never shares the user's profile/library.
import fs from 'node:fs';
import path from 'node:path';
import {config} from 'file:///D:/text/_tools/koodo_sync_automation/src/config.js';
import {launch, closeQuietly, importBookInSession, withImportCloudUploadPaused} from 'file:///D:/text/_tools/koodo_sync_automation/src/koodo.js';
const work=path.resolve('work/art-of-rigging-vol1-zh');
const root=fs.mkdtempSync(path.join(work,'reader-qa-'));
const cfg={...config,profile:path.join(root,'profile'),libraryRoot:path.join(root,'library'),importTimeoutMs:90000};
fs.mkdirSync(path.join(cfg.profile,'uploads'),{recursive:true});
fs.mkdirSync(cfg.libraryRoot,{recursive:true});
let session;
const evidence={kind:'isolated_koodo_reader_smoke',root,cloud_sync:false,source_epub:path.join(work,'candidate.epub'),snapshots:[]};
try {
  session=await launch([],cfg);
  const {page}=session;
  await page.evaluate(()=>{
    localStorage.removeItem('defaultSyncOption');
    localStorage.setItem('readerConfig',JSON.stringify({lang:'zhCN',isDisableAutoSync:'yes',scheduledSyncInterval:'0',readerMode:'single',isNavLocked:'yes',isUseBuiltInStyle:'yes'}));
  });
  await page.reload();
  await page.waitForTimeout(2500);
  evidence.import=await withImportCloudUploadPaused(page,()=>importBookInSession(evidence.source_epub,session,cfg));
  const key=evidence.import.book.key;
  await page.waitForTimeout(2500);
  const readerPromise=session.app.waitForEvent('window',{timeout:30000});
  await page.evaluate(({key,title})=>window.require('electron').ipcRenderer.invoke('open-book',{
    url:location.href.split('#')[0]+'#/epub/'+key+'?title='+encodeURIComponent(title)+'&file='+key,
  }),{key,title:evidence.import.book.name});
  const reader=await readerPromise;
  await reader.waitForLoadState('domcontentloaded');
  await reader.waitForTimeout(8000);
  evidence.route=await reader.evaluate(()=>location.hash);
  evidence.body=(await reader.locator('body').innerText()).slice(0,15000);
  evidence.frames=reader.frames().map(f=>f.url());
  evidence.frame_text=await Promise.all(reader.frames().slice(1).map(async f=>(await f.locator('body').innerText().catch(()=>'' )).slice(0,3000)));
  const png=await session.app.evaluate(async({BrowserWindow})=>{
    const win=BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('#/epub/'));
    return (await win.webContents.capturePage()).toPNG().toString('base64');
  });
  fs.writeFileSync(path.join(root,'reader-initial.png'),Buffer.from(png,'base64'));
  evidence.snapshots.push('reader-initial.png');
  evidence.chapters=[];
  const titles=['第1章　双足角色绑定','第 2 章　挤压与拉伸','第 3 章　自动重叠动作','第 4 章 面部','第 5 章　优化动画制作流程','第6章 肌肉与脂肪','索引'];
  for(let i=0;i<titles.length;i++) {
    await reader.getByText(titles[i],{exact:true}).first().evaluate(e=>e.click());
    await reader.waitForTimeout(5000);
    const frames=await Promise.all(reader.frames().slice(1).map(async f=>({url:f.url(),text:(await f.locator('body').innerText().catch(()=>'' )).slice(0,2000),images:await f.locator('img').count(),geometry:await f.evaluate(()=>{
      const box=e=>{const b=e.getBoundingClientRect();return {x:b.x,y:b.y,w:b.width,h:b.height};};
      return {viewport:[innerWidth,innerHeight],scroll:[scrollX,scrollY],body:box(document.body),heading:document.querySelector('h1')&&box(document.querySelector('h1')),firstImage:document.querySelector('img')&&box(document.querySelector('img')),style:document.body.getAttribute('style')};
    })})));
    const image=await session.app.evaluate(async({BrowserWindow})=>{
      const win=BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('#/epub/'));
      return (await win.webContents.capturePage()).toPNG().toString('base64');
    });
    const filename='reader-chapter-'+(i+1)+'.png';
    fs.writeFileSync(path.join(root,filename),Buffer.from(image,'base64'));
    evidence.snapshots.push(filename);evidence.chapters.push({title:titles[i],frames});
  }
  evidence.passed_navigation=evidence.chapters.every(c=>c.frames.some(f=>f.text.trim().length>0));
  evidence.modes=[];
  for(const [mode,width,title] of [['single',420,titles[2]],['double',1100,titles[5]],['single',420,titles[6]]]) {
    await reader.evaluate(mode=>{
      const settings=JSON.parse(localStorage.getItem('readerConfig')||'{}');
      localStorage.setItem('readerConfig',JSON.stringify({...settings,readerMode:mode,isNavLocked:'no'}));
    },mode);
    await session.app.evaluate(({BrowserWindow},width)=>{
      const win=BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('#/epub/'));
      win.setMinimumSize(300,100);win.setContentSize(width,900);
    },width);
    await reader.reload();await reader.waitForTimeout(5000);
    await reader.getByText(title,{exact:true}).first().evaluate(e=>e.click());
    await reader.waitForTimeout(5000);
    const image=await session.app.evaluate(async({BrowserWindow})=>{
      const win=BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('#/epub/'));
      return (await win.webContents.capturePage()).toPNG().toString('base64');
    });
    const filename=`reader-${mode}-${width}-${evidence.modes.length}.png`;
    fs.writeFileSync(path.join(root,filename),Buffer.from(image,'base64'));
    evidence.snapshots.push(filename);evidence.modes.push({mode,width,title,screenshot:filename});
  }
  console.log(JSON.stringify({root,import_status:evidence.import.status,chapters:evidence.chapters.length,passed_navigation:evidence.passed_navigation,modes:evidence.modes,cloud_sync:false},null,2));
} catch(error) {
  evidence.error=error.message;
  console.log(JSON.stringify(evidence,null,2));
  process.exitCode=1;
} finally {
  fs.writeFileSync(path.join(root,'evidence.json'),JSON.stringify(evidence,null,2));
  // Only this fresh test profile: discard reader-close prompts after evidence
  // is flushed. Never apply this teardown to the user's application.
  await session?.app.evaluate(({BrowserWindow,app})=>{
    BrowserWindow.getAllWindows().forEach(win=>win.destroy());app.quit();
  }).catch(()=>{});
  await closeQuietly(session?.app);
}
