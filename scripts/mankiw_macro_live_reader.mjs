// Verify the delivered book's stable local-library deep-link event.
import fs from 'node:fs';
import path from 'node:path';
import {launch,closeQuietly} from 'file:///D:/text/_tools/koodo_sync_automation/src/koodo.js';
import {config} from 'file:///D:/text/_tools/koodo_sync_automation/src/config.js';
import {findBookByKey} from 'file:///D:/text/_tools/koodo_sync_automation/src/library.js';
const work='D:/text/_tools/ebook-workbench/work/mankiw-macro-10-zh',key='1791135292087';
const book=findBookByKey(key);if(!book||book.md5!=='2994c1471c119e62be5b650f10fa2d3f')throw Error('Delivered identity mismatch');
let session;
try{
  session=await launch([],{...config,profile:path.join(work,'live-reader-profile')});
  await session.page.evaluate(()=>{localStorage.removeItem('defaultSyncOption');localStorage.setItem('readerConfig',JSON.stringify({lang:'zhCN',isDisableAutoSync:'yes',scheduledSyncInterval:'0',isUseBuiltInStyle:'yes'}));});
  const wait=session.app.waitForEvent('window',{timeout:30000});
  await session.app.evaluate(({BrowserWindow},key)=>BrowserWindow.getAllWindows()[0].webContents.send('open-book-from-link',{bookKey:key}),key);
  const reader=await wait;await reader.waitForLoadState('domcontentloaded');await reader.waitForTimeout(4000);
  const route=await reader.evaluate(()=>location.hash);const body=await reader.locator('body').innerText();
  if(!route.includes('/epub/'+key)||!body.includes(book.name)||!body.includes(book.author))throw Error('Local deep link title/author mismatch');
  const data=await session.app.evaluate(async({BrowserWindow},key)=>{const win=BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('/epub/'+key));return(await win.webContents.capturePage()).toPNG().toString('base64');},key);
  fs.writeFileSync(path.join(work,'review/live-library-reader.png'),Buffer.from(data,'base64'));
  const result={passed:true,key,route,title:book.name,author:book.author,normal_deep_link_event:true,actual_local_library:true,cloud_sync:false};
  fs.writeFileSync(path.join(work,'review/live-library-reader.json'),JSON.stringify(result,null,2));console.log(JSON.stringify(result));
}finally{
  await session?.app.evaluate(({BrowserWindow,app})=>{BrowserWindow.getAllWindows().forEach(w=>w.destroy());app.quit();}).catch(()=>{});
  await closeQuietly(session?.app);
}
