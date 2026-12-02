// Use Koodo's native edit handler to revise the existing book; no SQL writes.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {spawnSync} from 'node:child_process';
import {withKoodoSession} from '../../koodo_sync_automation/src/koodo.js';
import {findBookByKey} from '../../koodo_sync_automation/src/library.js';
import {config} from '../../koodo_sync_automation/src/config.js';

const key='1776446074040';
const work='D:/text/_tools/ebook-workbench/work/sunbird-yuxiu-1776446074040';
const target='D:/text/BookInbox/太阳鸟--郁秀--2000年版.epub';
const library='D:/text/KoodoLib';
if(!process.argv.includes('--apply'))throw new Error('Revision requires explicit --apply after candidate validation');
const audit=JSON.parse(fs.readFileSync(path.join(work,'review/structural-audit.json'),'utf8'));
if(!audit.structural_pass)throw new Error('Candidate structural audit failed');
const before=findBookByKey(key);
if(!before||before.name!=='太阳鸟'||!['PDF','EPUB'].includes(before.format))throw new Error('Unexpected original book');
const bytes=fs.readFileSync(target);
const md5=crypto.createHash('md5').update(bytes).digest('hex');
const backup=path.join(work,'local-backup-'+Date.now());
fs.mkdirSync(backup,{recursive:false});
fs.writeFileSync(path.join(backup,'original-book.json'),JSON.stringify(before,null,2));
const dbBackup=spawnSync('D:/text/_tools/ebook-workbench/.venv/Scripts/python.exe',['-c',
  'import sqlite3,sys; a=sqlite3.connect(sys.argv[1]); b=sqlite3.connect(sys.argv[2]); a.backup(b); b.close(); a.close();',
  path.join(library,'config/books.db'),path.join(backup,'books.db')],{encoding:'utf8'});
if(dbBackup.status!==0)throw new Error(dbBackup.stderr||'Database backup failed');
for(const name of [`${key}.pdf`,`${key}.epub`,`cache-${key}.zip`]){
  const file=path.join(library,'book',name);
  if(fs.existsSync(file))fs.copyFileSync(file,path.join(backup,name));
}
fs.copyFileSync(target,path.join(library,'book',`${key}.epub`));
try{
  await withKoodoSession(async({page})=>{
    await page.getByText('全部图书',{exact:true}).first().click({force:true});
    const search=page.locator('.header-search-box');
    await search.fill('太阳鸟'); await search.press('Enter');
    const card=page.locator('.book-list-item').filter({has:page.locator('.book-item-title').filter({hasText:/^太阳鸟$/})});
    await card.waitFor({state:'visible'});
    if(await card.count()!==1)throw new Error('Ambiguous book card');
    await card.click({button:'right'});
    await page.locator('.action-dialog-edit').filter({has:page.locator('.icon-edit-line')}).click();
    const dialog=page.locator('.edit-dialog-container');
    await dialog.waitFor({state:'visible'});
    const fields=dialog.locator('.edit-dialog-input');
    await fields.nth(0).fill('太阳鸟'); await fields.nth(1).fill('郁秀'); await fields.nth(2).fill('江苏文艺出版社');
    await dialog.locator('.edit-dialog-textarea').fill('2000年9月第1版。ISBN 9787539915210。根据本地扫描PDF制作的OCR重排EPUB；原PDF已保留。');
    const cover='data:image/jpeg;base64,'+fs.readFileSync(path.join(work,'assets/cover.jpg')).toString('base64');
    await dialog.evaluate(async(element,data)=>{
      const fiberKey=Object.keys(element).find(k=>k.startsWith('__reactFiber$'));
      let fiber=element[fiberKey], component;
      while(fiber){if(fiber.stateNode?.props?.currentBook&&typeof fiber.stateNode.handleComfirm==='function'){component=fiber.stateNode;break;}fiber=fiber.return;}
      if(!component||String(component.props.currentBook.key)!==data.key)throw new Error('Edit handler identity mismatch');
      Object.assign(component.props.currentBook,{format:'EPUB',path:data.target,md5:data.md5,size:data.size,page:0,charset:'UTF-8'});
      await new Promise(resolve=>component.setState({bookPath:data.target,coverPreview:data.cover},resolve));
    },{key,target,md5,size:bytes.length,cover});
    await dialog.locator('.add-dialog-confirm').click();
    await dialog.waitFor({state:'detached'});
  },{...config,profile:path.join(work,'reader-profile')});
  const after=findBookByKey(key);
  if(after.format!=='EPUB'||after.path!==target||after.md5!==md5||after.author!=='郁秀')throw new Error('Native revision readback mismatch');
  const cache=path.join(library,'book',`cache-${key}.zip`);
  if(fs.existsSync(cache))fs.renameSync(cache,path.join(backup,'retired-cache.zip'));
  fs.writeFileSync(path.join(backup,'revision-result.json'),JSON.stringify({before,after,backup,cloud_synced:false},null,2));
  console.log(JSON.stringify({key,backup,format:after.format,cloud_synced:false}));
}catch(error){
  fs.writeFileSync(path.join(backup,'failure.txt'),String(error.stack));
  throw error;
}
