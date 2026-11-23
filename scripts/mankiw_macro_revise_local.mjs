// Keep the established selfmade key; use Koodo's native edit handler, never SQL writes.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {spawnSync} from 'node:child_process';
import {withKoodoSession,withImportCloudUploadPaused} from 'file:///D:/text/_tools/koodo_sync_automation/src/koodo.js';
import {findBookByKey} from 'file:///D:/text/_tools/koodo_sync_automation/src/library.js';
import {config} from 'file:///D:/text/_tools/koodo_sync_automation/src/config.js';
const work='D:/text/_tools/ebook-workbench/work/mankiw-macro-10-zh';
const ingestion=JSON.parse(fs.readFileSync(path.join(work,'review/ingest-epub.json'),'utf8'));
const key=ingestion.key;
if(key!=='1791135292087')throw Error('Unexpected selfmade key');
const audit=JSON.parse(fs.readFileSync(path.join(work,'review/structural-audit.json'),'utf8'));
const qa=JSON.parse(fs.readFileSync(path.join(work,'review/reader-qa.json'),'utf8'));
const build=JSON.parse(fs.readFileSync(path.join(work,'review/build.json'),'utf8'));
const bytes=fs.readFileSync(build.candidate),sha=crypto.createHash('sha256').update(bytes).digest('hex');
if(!audit.structural_pass||!qa.passed||sha!==audit.candidate_sha256||sha!==qa.candidate_sha256)throw Error('Current candidate not validated');
const before=findBookByKey(key);
if(!before||before.format!=='EPUB'||!before.name.includes('宏观经济学分册')||!before.name.includes('校对稿'))throw Error('Book identity mismatch');
const target=before.path;const md5=crypto.createHash('md5').update(bytes).digest('hex');
const backup=path.join(work,'revision-backup-'+Date.now());fs.mkdirSync(backup);
fs.writeFileSync(path.join(backup,'before.json'),JSON.stringify(before,null,2));
const db=spawnSync('D:/text/_tools/ebook-workbench/.venv/Scripts/python.exe',['-c','import sqlite3,sys; a=sqlite3.connect(sys.argv[1]); b=sqlite3.connect(sys.argv[2]); a.backup(b); b.close(); a.close();','D:/text/KoodoLib/config/books.db',path.join(backup,'books.db')],{encoding:'utf8'});
if(db.status)throw Error(db.stderr);
for(const file of [target,path.join('D:/text/KoodoLib/book',key+'.epub')])if(fs.existsSync(file))fs.copyFileSync(file,path.join(backup,path.basename(file)));
fs.writeFileSync(target,bytes);fs.writeFileSync(path.join('D:/text/KoodoLib/book',key+'.epub'),bytes);
await withKoodoSession(async({page})=>{
  await page.evaluate(()=>{const c=JSON.parse(localStorage.getItem('readerConfig')||'{}');localStorage.setItem('readerConfig',JSON.stringify({...c,isDisableAutoSync:'yes',scheduledSyncInterval:'0'}));localStorage.removeItem('defaultSyncOption');});
  await withImportCloudUploadPaused(page,async()=>{
    await page.getByText('全部图书',{exact:true}).first().click({force:true});
    const search=page.locator('.header-search-box');await search.fill(before.name);await search.press('Enter');
    const card=page.locator('.book-list-item').filter({has:page.locator('.book-item-title').filter({hasText:before.name})});await card.waitFor({state:'visible'});
    if(await card.count()!==1)throw Error('Ambiguous target card');
    await card.click({button:'right'});await page.locator('.action-dialog-edit').filter({has:page.locator('.icon-edit-line')}).click();
    const dialog=page.locator('.edit-dialog-container');await dialog.waitFor({state:'visible'});
    const fields=dialog.locator('.edit-dialog-input');await fields.nth(0).fill(before.name);await fields.nth(1).fill('N.格里高利·曼昆');await fields.nth(2).fill('北京大学出版社（原版）');
    await dialog.locator('.edit-dialog-textarea').fill('2025年9月第1版中文正式译本的自制重排校对稿。梁小民、梁砾译；原版ISBN 9787301361221。全书15章，附409页原页对照。尚未完成逐字校勘。');
    const cover='data:image/jpeg;base64,'+fs.readFileSync(path.join(work,'assets/cover.jpg')).toString('base64');
    await dialog.evaluate(async(element,data)=>{
      const fiberKey=Object.keys(element).find(k=>k.startsWith('__reactFiber$'));let fiber=element[fiberKey],component;
      while(fiber){if(fiber.stateNode?.props?.currentBook&&typeof fiber.stateNode.handleComfirm==='function'){component=fiber.stateNode;break;}fiber=fiber.return;}
      if(!component||String(component.props.currentBook.key)!==data.key)throw Error('Native handler mismatch');
      Object.assign(component.props.currentBook,{path:data.target,md5:data.md5,size:data.size,page:0});
      await new Promise(resolve=>component.setState({bookPath:data.target,coverPreview:data.cover},resolve));
    },{key,target,md5,size:bytes.length,cover});
    await dialog.locator('.add-dialog-confirm').click();await dialog.waitFor({state:'detached'});
  });
},{...config,profile:path.join(work,'local-revision-profile')});
const after=findBookByKey(key);
if(after.md5!==md5||after.path!==target||after.author!=='N.格里高利·曼昆')throw Error('Native readback mismatch');
const cache=path.join('D:/text/KoodoLib/book','cache-'+key+'.zip');if(fs.existsSync(cache))fs.renameSync(cache,path.join(backup,'retired-cache.zip'));
ingestion.source_sha256=sha;ingestion.revised_with_same_key=true;fs.writeFileSync(path.join(work,'review/ingest-epub.json'),JSON.stringify(ingestion,null,2));
fs.writeFileSync(path.join(work,'review/native-revision.json'),JSON.stringify({key,before,after,backup,sha256:sha,cloud_synced:false},null,2));
console.log(JSON.stringify({key,backup,md5,sha256:sha,cloud_synced:false}));
