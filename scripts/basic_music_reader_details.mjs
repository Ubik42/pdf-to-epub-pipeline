import fs from 'node:fs';
import path from 'node:path';
import {config} from 'file:///D:/text/_tools/koodo_sync_automation/src/config.js';
import {launch,closeQuietly} from 'file:///D:/text/_tools/koodo_sync_automation/src/koodo.js';
const work='D:/text/_tools/ebook-workbench/work/basic-music-theory-yan-tong';
const qa=JSON.parse(fs.readFileSync(work+'/review/reader-qa.json','utf8'));
const cfg={...config,profile:path.join(qa.root,'profile'),libraryRoot:path.join(qa.root,'library')};
const manifest=JSON.parse(fs.readFileSync(work+'/chapter-manifest.json','utf8'));
let session;const results=[];
try{
 session=await launch([],cfg);const {page}=session;
 const event=session.app.waitForEvent('window',{timeout:30000});
 await page.evaluate(book=>window.require('electron').ipcRenderer.invoke('open-book',{url:location.href.split('#')[0]+'#/epub/'+book.key+'?title='+encodeURIComponent(book.name)+'&file='+book.key}),qa.import.book);
 const reader=await event;await reader.waitForLoadState('domcontentloaded');await reader.waitForTimeout(2500);
 const targets=[['chapter-03','p0047-b000','keyboard-overview',17,'light'],['chapter-03','p0047-b000-detail-0','keyboard-left',17,'light'],['chapter-03','p0047-b000-detail-1','keyboard-middle',17,'light'],['chapter-03','p0047-b000-detail-2','keyboard-right',17,'light']];
 for(const [group,anchor,role,fontSize,theme] of targets){
  if(process.argv.includes('--probe')&&role!=='keyboard')continue;
  await reader.evaluate(({fontSize,theme})=>{const c=JSON.parse(localStorage.getItem('readerConfig')||'{}');localStorage.setItem('readerConfig',JSON.stringify({...c,readerMode:'single',isUseBuiltInStyle:'yes',isNavLocked:'no',scale:'1.3',fontSize:String(fontSize),backgroundColor:theme==='dark'?'rgba(44,47,49,1)':'rgba(255,255,255,1)',textColor:theme==='dark'?'rgba(255,255,255,1)':'rgba(0,0,0,1)'}));},{fontSize,theme});
  await session.app.evaluate(({BrowserWindow})=>{const w=BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('#/epub/'));w.setMinimumSize(300,100);w.setContentSize(420,900);});
  await reader.reload();await reader.waitForTimeout(2500);
  const title=manifest.groups.find(g=>g.id===group).title;
  await reader.getByText(title,{exact:true}).first().evaluate(e=>e.click());
  for(let n=0;n<40;n++){if(await Promise.any(reader.frames().slice(1).map(async f=>{if(await f.locator('#'+anchor).count())return true;throw Error('wait');})).catch(()=>false))break;await reader.waitForTimeout(300);}
  await reader.locator('.book-content-container').first().evaluate(async(e,{group,anchor,title})=>{let f=e[Object.keys(e).find(k=>k.startsWith('__reactFiber$'))],book;while(f){if(f.stateNode?.props?.htmlBook){book=f.stateNode.props.htmlBook;break;}f=f.return;}if(!book)throw Error('Native controller missing');const item=book.flattenChapters.find(c=>c.href.includes(group+'.xhtml'));await book.rendition.goToChapter(item.index,item.href.split('#')[0]+'#'+anchor,title);},{group,anchor,title});
  await reader.waitForTimeout(2700);
  const frame=reader.frames().slice(1).find(f=>f.url().includes(group+'.xhtml'))||await(async()=>{for(const f of reader.frames().slice(1))if(await f.locator('#'+anchor).count())return f;})();
  if(!frame||!await frame.locator('#'+anchor).count())throw Error('Requested anchor unavailable: '+anchor);
  if(process.argv.includes('--probe')){console.log('BEFORE',await frame.locator('#'+anchor+' img').evaluate(e=>({style:e.getAttribute('style'),width:getComputedStyle(e).width,maxWidth:getComputedStyle(e).maxWidth,height:getComputedStyle(e).height})));await frame.addStyleTag({content:'.wide-score img{width:1200px!important;max-width:none!important;max-height:none!important;height:auto!important}'});await reader.waitForTimeout(1000);}
  await frame.evaluate(async()=>{await Promise.race([Promise.all([document.fonts.ready,...[...document.images].map(i=>i.decode().catch(()=>{}))]),new Promise(r=>setTimeout(r,5000))]);});
  const item={group,anchor,role,fontSize,theme,screenshots:[],geometry:await frame.locator('#'+anchor).evaluate(e=>({x:e.getBoundingClientRect().x,y:e.getBoundingClientRect().y,width:e.getBoundingClientRect().width,height:e.getBoundingClientRect().height,scrollWidth:e.scrollWidth,clientWidth:e.clientWidth})),space:await reader.evaluate(()=>({windowWidth:innerWidth,panels:[...document.querySelectorAll('.navigation-panel')].map(e=>({left:e.getBoundingClientRect().left,right:e.getBoundingClientRect().right,opacity:getComputedStyle(e).opacity})),iframeWidths:[...document.querySelectorAll('iframe')].map(e=>e.getBoundingClientRect().width)}))};
  for(const x of role==='keyboard'?[0,300,600,900]:[0]){
   if(role==='keyboard'){await frame.locator('#'+anchor).evaluate((e,x)=>e.scrollLeft=x,x);await reader.waitForTimeout(450);}
   const png=await session.app.evaluate(async({BrowserWindow})=>(await BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('#/epub/')).webContents.capturePage()).toPNG().toString('base64'));
   const file='detail-'+role+'-'+x+'.png';fs.writeFileSync(path.join(qa.root,file),Buffer.from(png,'base64'));item.screenshots.push(file);
  }
  results.push(item);console.log('DETAIL',role,JSON.stringify(item.geometry));
 }
}finally{
 qa.additional_roles=results;fs.writeFileSync(work+'/review/reader-qa.json',JSON.stringify(qa,null,2));fs.writeFileSync(path.join(qa.root,'evidence.json'),JSON.stringify(qa,null,2));
 await session?.app.evaluate(({BrowserWindow,app})=>{BrowserWindow.getAllWindows().forEach(w=>w.destroy());app.quit();}).catch(()=>{});await closeQuietly(session?.app);
}
