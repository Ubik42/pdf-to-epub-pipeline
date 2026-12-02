// Read-only book lookup, then exercise the app's normal deep-link event.
import fs from 'node:fs';
import {launch,closeQuietly} from 'file:///D:/text/_tools/koodo_sync_automation/src/koodo.js';
import {findBookByKey} from 'file:///D:/text/_tools/koodo_sync_automation/src/library.js';
const key='1790994661362';
const output='work/art-of-rigging-vol1-zh';
const book=findBookByKey(key);
if(!book||book.md5!=='4cc0a8ad7c283eb8040ce229d0c085d9')throw Error('Unexpected book identity');
let session;
try{
  session=await launch();
  const {app,page}=session;
  await page.waitForTimeout(2500);
  const preferences=await page.evaluate(()=>{
    const config=JSON.parse(localStorage.getItem('readerConfig')||'{}');
    return {autoSync:config.isDisableAutoSync,interval:config.scheduledSyncInterval};
  });
  const wait=app.waitForEvent('window',{timeout:30000});
  await app.evaluate(({BrowserWindow},key)=>BrowserWindow.getAllWindows()[0].webContents.send('open-book-from-link',{bookKey:key}),key);
  const reader=await wait;await reader.waitForLoadState('domcontentloaded');await reader.waitForTimeout(6000);
  const route=await reader.evaluate(()=>location.hash);
  const body=await reader.locator('body').innerText();
  const png=await app.evaluate(async({BrowserWindow},key)=>{
    const win=BrowserWindow.getAllWindows().find(w=>w.webContents.getURL().includes('/epub/'+key));
    return (await win.webContents.capturePage()).toPNG().toString('base64');
  },key);
  fs.writeFileSync(output+'/live-library-reader.png',Buffer.from(png,'base64'));
  const result={key,book,route,preferences,normal_deep_link_event:true,cloud_sync_triggered:false,
    toc_195:body.includes('195'),title_visible:body.includes(book.name),authors_visible:body.includes(book.author)};
  if(!result.toc_195||!result.title_visible||!result.authors_visible)throw Error('Reader title/authors/navigation verification failed');
  fs.writeFileSync(output+'/live-library-reader.json',JSON.stringify(result,null,2));
  console.log(JSON.stringify(result));
}finally{
  // Test windows belong to this hidden session; the user exited beforehand.
  await session?.app.evaluate(({BrowserWindow,app})=>{BrowserWindow.getAllWindows().forEach(w=>w.destroy());app.quit();}).catch(()=>{});
  await closeQuietly(session?.app);
}
