// Revise an existing Koodo book to the current delivered EPUB, keeping its key.
// Uses Koodo's native edit handler (no SQL writes). Name, author, publisher and
// description stay as in Koodo; the cover is taken from the delivered EPUB.
// Usage: node scripts/koodo_revise_book.mjs --job <id | jobs/<id>.toml> [--key <Koodo key>] [--apply]
// The key defaults to [paths] koodo_key. sbp_deliver.py calls this after every EPUB delivery.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {spawnSync} from 'node:child_process';
import {withKoodoSession,withImportCloudUploadPaused} from '../../koodo_sync_automation/src/koodo.js';
import {findBookByKey} from '../../koodo_sync_automation/src/library.js';
import {config} from '../../koodo_sync_automation/src/config.js';

const ROOT='D:/text/_tools/ebook-workbench';
const library='D:/text/KoodoLib';
const python=path.join(ROOT,'.venv/Scripts/python.exe');
const arg=name=>{const i=process.argv.indexOf(name);return i>0?process.argv[i+1]:undefined;};
const jobArg=arg('--job');
if(!jobArg)throw new Error('Usage: --job <id | jobs/<id>.toml> [--key <Koodo key>] [--apply]');
const jobFile=jobArg.endsWith('.toml')?path.resolve(ROOT,jobArg):path.join(ROOT,'jobs',jobArg+'.toml');
const toml=fs.readFileSync(jobFile,'utf8');
const field=name=>(new RegExp(`^${name}\\s*=\\s*['"]([^'"]+)['"]`,'m').exec(toml)||[])[1];
const job=field('id'), key=arg('--key')||field('koodo_key');
if(!/^\d+$/.test(key||''))throw new Error('No Koodo key: pass --key or set [paths] koodo_key');
const target=field('publish_epub'), work=path.resolve(ROOT,field('work')||`work/${job}`);
if(!target||!fs.existsSync(target))throw new Error('publish_epub missing: '+target);
const delivery=JSON.parse(fs.readFileSync(path.join(work,'review/sbp/delivery.json'),'utf8'));
if(path.resolve(delivery.epub)!==path.resolve(target))throw new Error('Delivery record points to another EPUB');
if(!/0 error/.test(delivery.lint)||delivery.epubcheck?.fatal||delivery.epubcheck?.error)throw new Error('SBP delivery gate not passed');

const before=findBookByKey(key);
if(!before)throw new Error('Koodo key not found: '+key);
const bytes=fs.readFileSync(target);
const md5=crypto.createHash('md5').update(bytes).digest('hex');
const plan={key,job,name:before.name,author:before.author,from:{path:before.path,md5:before.md5,format:before.format},to:{path:target,md5,size:bytes.length}};
if(!process.argv.includes('--apply')){console.log(JSON.stringify({dryRun:true,...plan}));process.exit(0);}
if(before.md5===md5&&path.resolve(before.path)===path.resolve(target)){console.log(JSON.stringify({key,status:'already_current'}));process.exit(0);}

// Cover from the delivered EPUB (OPF cover meta or cover-image property).
const coverScript=`import sys,zipfile,re,base64,posixpath
z=zipfile.ZipFile(sys.argv[1]);c=z.read('META-INF/container.xml').decode()
opf=re.search(r'full-path="([^"]+)"',c).group(1);o=z.read(opf).decode('utf-8')
m=re.search(r'<meta[^>]*name="cover"[^>]*content="([^"]+)"',o) or re.search(r'<meta[^>]*content="([^"]+)"[^>]*name="cover"',o)
items=re.findall(r'<item\\b[^>]*>',o);href=mt=None
for it in items:
  idm=re.search(r'id="([^"]+)"',it);props=re.search(r'properties="([^"]*)"',it)
  if (m and idm and idm.group(1)==m.group(1)) or (props and 'cover-image' in props.group(1).split()):
    href=re.search(r'href="([^"]+)"',it).group(1);mt=re.search(r'media-type="([^"]+)"',it).group(1);break
p=posixpath.normpath(posixpath.join(posixpath.dirname(opf),href))
sys.stdout.write('data:'+mt+';base64,'+base64.b64encode(z.read(p)).decode())`;
const coverRun=spawnSync(python,['-c',coverScript,target],{encoding:'utf8',maxBuffer:64*1024*1024});
if(coverRun.status!==0||!coverRun.stdout.startsWith('data:image/'))throw new Error('Cover extraction failed: '+coverRun.stderr);
const cover=coverRun.stdout;

const backup=path.join(work,'archive','library-before-'+Date.now());
fs.mkdirSync(backup,{recursive:true});
// 只保留最近一次修订前的书库备份
for(const old of fs.readdirSync(path.dirname(backup)))
  if(old.startsWith('library-before-')&&path.join(path.dirname(backup),old)!==backup)fs.rmSync(path.join(path.dirname(backup),old),{recursive:true,force:true});
fs.writeFileSync(path.join(backup,'original-book.json'),JSON.stringify(before,null,2));
const dbBackup=spawnSync(python,['-c','import sqlite3,sys; a=sqlite3.connect(sys.argv[1]); b=sqlite3.connect(sys.argv[2]); a.backup(b); b.close(); a.close();',
  path.join(library,'config/books.db'),path.join(backup,'books.db')],{encoding:'utf8'});
if(dbBackup.status!==0)throw new Error(dbBackup.stderr||'Database backup failed');
for(const name of [`${key}.pdf`,`${key}.epub`,`cache-${key}.zip`]){
  const file=path.join(library,'book',name);
  if(fs.existsSync(file))fs.copyFileSync(file,path.join(backup,name));
}
fs.copyFileSync(target,path.join(library,'book',`${key}.epub`));
try{
  await withKoodoSession(async({page})=>{
    await page.evaluate(()=>{const c=JSON.parse(localStorage.getItem('readerConfig')||'{}');localStorage.setItem('readerConfig',JSON.stringify({...c,isDisableAutoSync:'yes',scheduledSyncInterval:'0'}));localStorage.removeItem('defaultSyncOption');});
    await withImportCloudUploadPaused(page,async()=>{
      await page.getByText('全部图书',{exact:true}).first().click({force:true});
      const search=page.locator('.header-search-box');
      await search.fill(before.name); await search.press('Enter');
      await page.waitForTimeout(800);
      const cards=page.locator('.book-list-item,.book-list-item-container');
      const indices=await cards.evaluateAll((nodes,k)=>nodes.flatMap((node,i)=>{
        const marker=Object.keys(node).find(x=>x.startsWith('__reactFiber$'));let fiber=marker?node[marker]:null;
        for(let n=0;fiber&&n<30;n++,fiber=fiber.return)if(String(fiber.memoizedProps?.book?.key)===k)return [i];
        return [];
      }),key);
      if(indices.length!==1)throw new Error('Cannot uniquely locate key '+key);
      await cards.nth(indices[0]).click({button:'right'});
      await page.locator('.action-dialog-edit').filter({has:page.locator('.icon-edit-line')}).click();
      const dialog=page.locator('.edit-dialog-container');
      await dialog.waitFor({state:'visible'});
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
    });
  },{...config,profile:path.join(work,'temp','koodo-revision-profile')});
  const after=findBookByKey(key);
  if(after.format!=='EPUB'||path.resolve(after.path)!==path.resolve(target)||after.md5!==md5||after.name!==before.name||after.author!==before.author)throw new Error('Native revision readback mismatch');
  const cache=path.join(library,'book',`cache-${key}.zip`);
  if(fs.existsSync(cache))fs.renameSync(cache,path.join(backup,'retired-cache.zip'));
  fs.writeFileSync(path.join(backup,'revision-result.json'),JSON.stringify({before,after,backup,cloud_synced:false},null,2));
  console.log(JSON.stringify({key,status:'revised',backup,md5,cloud_synced:false}));
}catch(error){
  fs.writeFileSync(path.join(backup,'failure.txt'),String(error.stack));
  throw error;
}
