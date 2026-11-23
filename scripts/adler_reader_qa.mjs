// Check the real hidden Koodo renderer in a separate temporary local library.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {config} from 'file:///D:/text/_tools/koodo_sync_automation/src/config.js';
import {launch,closeQuietly,importBookInSession,withImportCloudUploadPaused} from 'file:///D:/text/_tools/koodo_sync_automation/src/koodo.js';
const work='D:/text/_tools/ebook-workbench/work/adler-orchestration-zh';
const partial=process.argv.includes('--preview');
const load=name=>JSON.parse(fs.readFileSync(path.join(work,'review',name+'.json'),'utf8'));
const build=load(partial?'preview-build':'build');
const audit=load(partial?'preview-audit':'structural-audit');
const sha=crypto.createHash('sha256').update(fs.readFileSync(build.candidate)).digest('hex');
if(!(audit.package_and_navigation_pass??audit.structural_pass)||sha!==audit.candidate_sha256)throw Error('The current candidate must pass file, navigation and resource checks');
const scratch=path.join(work,'temp','reader-runs');fs.mkdirSync(scratch,{recursive:true});
const root=fs.mkdtempSync(path.join(scratch,partial?'preview-':'full-'));
const cfg={...config,profile:path.join(root,'profile'),libraryRoot:path.join(root,'library'),importTimeoutMs:300000};
fs.mkdirSync(path.join(cfg.profile,'uploads'),{recursive:true});fs.mkdirSync(cfg.libraryRoot,{recursive:true});
const evidence={kind:'actual_isolated_Koodo_renderer',partial,root,candidate_sha256:sha,source_epub:build.candidate,cloud_sync:false,chapters:[],modes:[],source_roundtrip:null};
let session;
try{
  session=await launch([],cfg);const {page}=session;
  await page.evaluate(()=>{localStorage.removeItem('defaultSyncOption');localStorage.setItem('readerConfig',JSON.stringify({lang:'zhCN',isDisableAutoSync:'yes',scheduledSyncInterval:'0',readerMode:'single',isNavLocked:'yes',isUseBuiltInStyle:'yes'}));});
  await page.reload();await page.waitForTimeout(1000);
  console.log('START isolated local import');
  evidence.import=await withImportCloudUploadPaused(page,()=>importBookInSession(build.candidate,session,cfg));
  const key=evidence.import.book.key;
  const window=session.app.waitForEvent('window',{timeout:30000});
  await page.evaluate(({key,title})=>window.require('electron').ipcRenderer.invoke('open-book',{url:location.href.split('#')[0]+'#/epub/'+key+'?title='+encodeURIComponent(title)+'&file='+key}),{key,title:evidence.import.book.name});
  let reader=await window;await reader.waitForLoadState('domcontentloaded');await reader.waitForTimeout(4000);
  evidence.route=await reader.evaluate(()=>location.hash);
  const manifest=JSON.parse(fs.readFileSync(path.join(work,'chapter-manifest.json'),'utf8'));
  const selected=manifest.groups.filter(g=>build.groups.includes(g.id)&&(/^chapter-/.test(g.id)||/^appendix-/.test(g.id)));
  async function readFrames(){return Promise.all(reader.frames().slice(1).map(async f=>({url:f.url(),text:(await f.locator('body').innerText().catch(()=>'' )).slice(0,4000),images:await f.locator('img').count(),broken:await f.locator('img').evaluateAll(images=>images.filter(i=>!i.complete||i.naturalWidth===0).length).catch(()=>-1)})));}
  async function go(title){
    for(let attempt=0;attempt<3;attempt++){
      await reader.getByText(title,{exact:true}).first().evaluate(e=>e.click());
      try{await reader.waitForFunction(title=>[...document.querySelectorAll('iframe')].some(f=>f.contentDocument?.querySelector('h1')?.textContent?.trim()===title),title,{timeout:10000});await reader.waitForTimeout(1500);return;}catch{}
    }
    throw Error('Requested chapter did not render: '+title);
  }
  for(const group of selected){
    await go(group.title);
    const frames=await readFrames();evidence.chapters.push({title:group.title,frames});console.log('NAV',group.title,frames.some(f=>f.text.includes(group.title)));
  }
  const modes=[
    ['single',420,'第二章 弓弦乐器',{}],
    ['double',1100,'第十五章 为管弦乐队配器',{}],
    ['single',900,'第十九章 为管乐队或管乐合奏配器',{}],
    ['single',420,'附录1 快速参考指南',{fontSize:'26'}],
    ['single',900,'第二章 弓弦乐器',{fontSize:'26'}],
    ['single',900,'第二章 弓弦乐器',{fontFamily:'Noto Sans SC'}],
    ['single',900,'第二章 弓弦乐器',{backgroundColor:'rgba(44,47,49,1)',textColor:'rgba(255,255,255,1)'}]
  ];
  for(const [mode,width,title,settings] of modes){
    await reader.close();
    await page.evaluate(({mode,settings})=>{const c=JSON.parse(localStorage.getItem('readerConfig')||'{}');localStorage.setItem('readerConfig',JSON.stringify({...c,fontSize:'18',fontFamily:'',backgroundColor:'rgba(255,255,255,1)',textColor:'rgba(0,0,0,1)',readerMode:mode,isNavLocked:'no',...settings}));},{mode,settings});
    const waiting=session.app.waitForEvent('window',{timeout:30000});
    await page.evaluate(({key,title})=>window.require('electron').ipcRenderer.invoke('open-book',{url:location.href.split('#')[0]+'#/epub/'+key+'?title='+encodeURIComponent(title)+'&file='+key}),{key,title:evidence.import.book.name});
    reader=await waiting;await reader.waitForLoadState('domcontentloaded');await reader.waitForTimeout(3500);
    await session.app.evaluate(({BrowserWindow},width)=>{const win=BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('#/epub/'));win.setMinimumSize(300,100);win.setContentSize(width,900);},width);
    await go(title);
    if(await reader.locator('.icon-lock.nav-lock-icon').count())await reader.locator('.icon-lock.nav-lock-icon').evaluate(e=>e.click());
    if(await reader.locator('.nav-close-icon').count())await reader.locator('.nav-close-icon').evaluate(e=>e.click());
    await reader.waitForTimeout(1800);
    const png=await session.app.evaluate(async({BrowserWindow})=>{const win=BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('#/epub/'));return(await win.webContents.capturePage()).toPNG().toString('base64');});
    const file=`reader-${mode}-${width}-${evidence.modes.length}.png`;fs.writeFileSync(path.join(root,file),Buffer.from(png,'base64'));
    const frames=await readFrames();evidence.modes.push({mode,width,title,settings,screenshot:file,frames});console.log('MODE',mode,width);
  }
  evidence.added_reading_controls_absent=evidence.chapters.every(c=>c.frames.every(f=>!/[本]页注|返回正文|返回注号/.test(f.text)));
  evidence.navigation_pass=evidence.chapters.every(c=>c.frames.some(f=>f.text.includes(c.title)));
  evidence.no_broken_images=evidence.chapters.every(c=>c.frames.every(f=>f.broken===0));
  evidence.passed=evidence.navigation_pass&&evidence.no_broken_images&&evidence.added_reading_controls_absent;
  if(!evidence.passed)throw Error('Reader navigation, images, or reading controls failed');
  console.log(JSON.stringify({passed:true,partial,root,chapters:selected.length,modes:evidence.modes.length}));
}catch(error){evidence.error=String(error.stack);console.log(evidence.error);process.exitCode=1;}
finally{
  fs.writeFileSync(path.join(root,'evidence.json'),JSON.stringify(evidence,null,2));
  fs.writeFileSync(path.join(work,'review',partial?'preview-reader-qa.json':'reader-qa.json'),JSON.stringify(evidence,null,2));
  await session?.app.evaluate(({BrowserWindow,app})=>{BrowserWindow.getAllWindows().forEach(w=>w.destroy());app.quit();}).catch(()=>{});
  await closeQuietly(session?.app);
}
