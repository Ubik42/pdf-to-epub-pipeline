// Check the real hidden Koodo renderer in a separate temporary local library.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {config} from 'file:///D:/text/_tools/koodo_sync_automation/src/config.js';
import {launch,closeQuietly,importBookInSession,withImportCloudUploadPaused} from 'file:///D:/text/_tools/koodo_sync_automation/src/koodo.js';
const work='D:/text/_tools/ebook-workbench/work/basic-music-theory-yan-tong';
const partial=process.argv.includes('--preview');
const resumeFinal=process.argv.includes('--resume-final');
const load=name=>JSON.parse(fs.readFileSync(path.join(work,'review',name+'.json'),'utf8'));
const build=load(partial?'preview-build':'build');
const audit=load(partial?'preview-audit':'structural-audit');
const sha=crypto.createHash('sha256').update(fs.readFileSync(build.candidate)).digest('hex');
if(!(audit.package_and_navigation_pass??audit.structural_pass)||sha!==audit.candidate_sha256)throw Error('The current candidate must pass file, navigation and resource checks');
const root=path.join(work,'temp',partial?'preview-reader':'reader-qa-'+sha.slice(0,12));fs.mkdirSync(root,{recursive:true});
const cfg={...config,profile:path.join(root,'profile'),libraryRoot:path.join(root,'library'),importTimeoutMs:300000};
fs.mkdirSync(path.join(cfg.profile,'uploads'),{recursive:true});fs.mkdirSync(cfg.libraryRoot,{recursive:true});
const evidence={kind:'actual_isolated_Koodo_renderer',partial,root,candidate_sha256:sha,source_epub:build.candidate,cloud_sync:false,chapters:[],modes:[],flips:[],visual_reviewed:false,reader_version:config.sourceRuntimeVersion};
if(resumeFinal)evidence.prior_validation=JSON.parse(fs.readFileSync(work+'/archive/before-reader-compatibility-fix/reader-qa.json','utf8'));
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
  const reader=await window;await reader.waitForLoadState('domcontentloaded');await reader.waitForTimeout(4000);
  evidence.route=await reader.evaluate(()=>location.hash);
  const manifest=JSON.parse(fs.readFileSync(path.join(work,'chapter-manifest.json'),'utf8'));
  const selected=manifest.groups.filter(g=>build.groups.includes(g.id)&&(/^chapter-/.test(g.id)||/^appendix-/.test(g.id))&&(!resumeFinal||['chapter-03','chapter-13'].includes(g.id)));
  async function readFrames(){return Promise.all(reader.frames().slice(1).map(async f=>({url:f.url(),text:(await f.locator('body').innerText().catch(()=>'' )).slice(0,4000),images:await f.locator('img').count(),broken:await f.locator('img').evaluateAll(images=>images.filter(i=>!i.complete||i.naturalWidth===0).length).catch(()=>-1)})));}
  async function waitForExpected(title){
    for(let i=0;i<50;i++){
      const frames=await readFrames();
      if(frames.some(f=>f.text.trim().startsWith(title))){
        for(const frame of reader.frames().slice(1))await frame.evaluate(async()=>{await Promise.race([Promise.all([document.fonts.ready,...[...document.images].map(i=>i.decode().catch(()=>{}))]),new Promise(r=>setTimeout(r,5000))]);}).catch(()=>{});
        await reader.waitForTimeout(2200);return;
      }
      await reader.waitForTimeout(300);
    }
    throw Error('Requested chapter did not load: '+title);
  }
  for(const group of selected){
    await reader.getByText(group.title,{exact:true}).first().evaluate(e=>e.click());await reader.waitForTimeout(900);
    await waitForExpected(group.title);const frames=await readFrames();evidence.chapters.push({title:group.title,frames});console.log('NAV',group.title,frames.some(f=>f.text.includes(group.title)));
  }
  const modes=[['single',420,'第一章 音的长短','light',17],['single',1100,'第十五章 中国古代乐理知识','light',17],['double',1100,'第八章 和弦','light',17],['single',420,'第十二章 速度、力度与演奏法记号','light',23],['single',420,'附录一：常用音乐术语','dark',23],['single',420,'第十四章 近现代乐理知识','dark',20],['single',420,'第十六章 律学常识','light',17],['single',420,'附录三：习题与试卷选答','light',17]];
  for(const [mode,width,title,theme,fontSize] of modes){
    if(resumeFinal)continue;
    await reader.evaluate(({mode,theme,fontSize,width})=>{const c=JSON.parse(localStorage.getItem('readerConfig')||'{}');localStorage.setItem('readerConfig',JSON.stringify({...c,readerMode:mode,isNavLocked:'no',isUseBuiltInStyle:'yes',scale:width===420?'1.3':'1',fontSize:String(fontSize),backgroundColor:theme==='dark'?'rgba(44,47,49,1)':'rgba(255,255,255,1)',textColor:theme==='dark'?'rgba(255,255,255,1)':'rgba(0,0,0,1)'}));},{mode,theme,fontSize,width});
    await session.app.evaluate(({BrowserWindow},width)=>{const win=BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('#/epub/'));win.setMinimumSize(300,100);win.setContentSize(width,900);},width);
    await reader.reload();await reader.waitForTimeout(3000);
    await reader.getByText(title,{exact:true}).first().evaluate(e=>e.click());await reader.waitForTimeout(1600);await waitForExpected(title);
    const png=await session.app.evaluate(async({BrowserWindow})=>{const win=BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('#/epub/'));return(await win.webContents.capturePage()).toPNG().toString('base64');});
    const file=`reader-${mode}-${width}-${theme}-${fontSize}-${evidence.modes.length}.png`;fs.writeFileSync(path.join(root,file),Buffer.from(png,'base64'));
    const frames=await readFrames();const space=await reader.evaluate(()=>({windowWidth:innerWidth,navVisible:[...document.querySelectorAll('.navigation-panel')].some(e=>e.getBoundingClientRect().width>0&&getComputedStyle(e).visibility!=='hidden'),iframes:[...document.querySelectorAll('iframe')].map(e=>({width:e.getBoundingClientRect().width,left:e.getBoundingClientRect().left}))}));evidence.modes.push({mode,width,title,theme,fontSize,screenshot:file,frames,space});console.log('MODE',mode,width);
  }
  await reader.evaluate(()=>{const c=JSON.parse(localStorage.getItem('readerConfig')||'{}');localStorage.setItem('readerConfig',JSON.stringify({...c,readerMode:'double',fontSize:'17',backgroundColor:'rgba(255,255,255,1)',textColor:'rgba(0,0,0,1)'}));});
  await session.app.evaluate(({BrowserWindow})=>{const win=BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('#/epub/'));win.setContentSize(1100,900);});
  await reader.reload();await reader.waitForTimeout(3000);await reader.getByText('第八章 和弦',{exact:true}).first().evaluate(e=>e.click());await reader.waitForTimeout(1600);await waitForExpected('第八章 和弦');
  for(let step=0;step<(resumeFinal?0:4);step++){
    if(step){await reader.keyboard.press('ArrowRight');await reader.waitForTimeout(1100);}
    const png=await session.app.evaluate(async({BrowserWindow})=>{const win=BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('#/epub/'));return(await win.webContents.capturePage()).toPNG().toString('base64');});
    const file='reader-double-flip-'+step+'.png';const data=Buffer.from(png,'base64');fs.writeFileSync(path.join(root,file),data);evidence.flips.push({step,screenshot:file,sha256:crypto.createHash('sha256').update(data).digest('hex')});
  }
  evidence.flip_pass=resumeFinal?evidence.prior_validation.flip_pass:new Set(evidence.flips.map(f=>f.sha256)).size===4;
  evidence.roles=[];
  const roles=[['chapter-04','p0059-b005','mnemonic',17,'light'],['chapter-03','p0047-b000-expanded','wide-keyboard',17,'light'],['chapter-08','p0121-b008','chord-fraction',23,'light'],['chapter-12','p0187-b001','tempo-table',23,'dark'],['chapter-12','p0193-b003','inline-symbols',23,'dark'],['chapter-13','p0206-b001','repeat-heading',17,'light'],['appendix-3','p0298-b012','matching-answer',20,'dark']];
  for(const [groupId,anchor,role,fontSize,theme] of roles){
    if(resumeFinal&&!['repeat-heading'].includes(role))continue;
    const title=manifest.groups.find(g=>g.id===groupId).title;
    await reader.evaluate(({fontSize,theme})=>{const c=JSON.parse(localStorage.getItem('readerConfig')||'{}');localStorage.setItem('readerConfig',JSON.stringify({...c,readerMode:'single',isNavLocked:'no',scale:'1.3',fontSize:String(fontSize),backgroundColor:theme==='dark'?'rgba(44,47,49,1)':'rgba(255,255,255,1)',textColor:theme==='dark'?'rgba(255,255,255,1)':'rgba(0,0,0,1)'}));},{fontSize,theme});
    await session.app.evaluate(({BrowserWindow})=>{BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('#/epub/')).setContentSize(420,900);});
    await reader.reload();await reader.waitForTimeout(2500);
    await reader.getByText(title,{exact:true}).first().evaluate(e=>e.click());await waitForExpected(title);
    await reader.locator('.book-content-container').first().evaluate(async(e,{groupId,anchor,title})=>{
      let f=e[Object.keys(e).find(k=>k.startsWith('__reactFiber$'))],book;
      while(f){if(f.stateNode?.props?.htmlBook){book=f.stateNode.props.htmlBook;break;}f=f.return;}
      if(!book)throw Error('Native Koodo book controller unavailable');
      const chapter=book.flattenChapters.find(c=>c.href.includes(groupId+'.xhtml'));
      await book.rendition.goToChapter(chapter.index,chapter.href.split('#')[0]+'#'+anchor,title);
    },{groupId,anchor,title});
    await reader.waitForTimeout(2700);
    for(const frame of reader.frames().slice(1))if(await frame.locator('#'+anchor).count()){
      const rect=await frame.locator('#'+anchor).evaluate(e=>({x:e.getBoundingClientRect().x,y:e.getBoundingClientRect().y,width:e.getBoundingClientRect().width,height:e.getBoundingClientRect().height}));
      if(rect.x<0||rect.y<0||rect.x>420||rect.y>900)throw Error('Native anchor did not reach viewport: '+anchor);
      evidence.roles.push({groupId,anchor,role,fontSize,theme,rect});
      if(role==='wide-keyboard'){
        for(const x of [0,300,600,900]){await frame.locator('#'+anchor).evaluate((e,x)=>e.scrollLeft=x,x);await reader.waitForTimeout(350);const data=await session.app.evaluate(async({BrowserWindow})=>(await BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('#/epub/')).webContents.capturePage()).toPNG().toString('base64'));const file='role-'+role+'-'+x+'.png';fs.writeFileSync(path.join(root,file),Buffer.from(data,'base64'));evidence.roles.at(-1).screenshots??=[];evidence.roles.at(-1).screenshots.push(file);}
      }else{const data=await session.app.evaluate(async({BrowserWindow})=>(await BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('#/epub/')).webContents.capturePage()).toPNG().toString('base64'));const file='role-'+role+'.png';fs.writeFileSync(path.join(root,file),Buffer.from(data,'base64'));evidence.roles.at(-1).screenshot=file;}
      break;
    }
  }
  const frames=await readFrames();evidence.no_production_controls=frames.every(f=>!/(本页注|返回正文|返回注号|原页对照)/.test(f.text));
  evidence.navigation_pass=evidence.chapters.every(c=>c.frames.some(f=>f.text.includes(c.title)));
  evidence.no_broken_images=evidence.chapters.every(c=>c.frames.every(f=>f.broken===0));
  evidence.passed=evidence.navigation_pass&&evidence.no_broken_images&&evidence.flip_pass&&evidence.no_production_controls;
  if(!evidence.passed)throw Error('Reader navigation, images, or page turning failed');
  console.log(JSON.stringify({passed:true,partial,root,chapters:selected.length,modes:evidence.modes.length}));
}catch(error){evidence.error=String(error.stack);console.log(evidence.error);process.exitCode=1;}
finally{
  fs.writeFileSync(path.join(root,'evidence.json'),JSON.stringify(evidence,null,2));
  fs.writeFileSync(path.join(work,'review',partial?'preview-reader-qa.json':'reader-qa.json'),JSON.stringify(evidence,null,2));
  await session?.app.evaluate(({BrowserWindow,app})=>{BrowserWindow.getAllWindows().forEach(w=>w.destroy());app.quit();}).catch(()=>{});
  await closeQuietly(session?.app);
}
