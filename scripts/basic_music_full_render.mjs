import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {chromium} from 'file:///C:/Users/Ubik/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright-core/index.mjs';
const work='D:/text/_tools/ebook-workbench/work/basic-music-theory-yan-tong';
const build=JSON.parse(fs.readFileSync(work+'/review/build.json','utf8'));
const sha=crypto.createHash('sha256').update(fs.readFileSync(build.candidate)).digest('hex');
const root=work+'/review/full-render-'+sha.slice(0,12);fs.mkdirSync(root,{recursive:true});
const browser=await chromium.launch({channel:'chrome',headless:true});const page=await browser.newPage({viewport:{width:390,height:844},deviceScaleFactor:1});
const records=[];let count=0;
for(const id of ['edition',...build.groups]){
 await page.goto(pathToFileURL(work+'/temp/epub-preview/text/'+id+'.xhtml').href);await page.evaluate(async()=>{await document.fonts.ready;await Promise.all([...document.images].map(i=>i.decode().catch(()=>{})));});
 const info=await page.evaluate(()=>({height:document.documentElement.scrollHeight,width:document.documentElement.scrollWidth,broken:[...document.images].filter(i=>!i.naturalWidth).length,text:document.body.innerText.slice(0,100)}));
 let i=0;const views=[];for(let y=0;y<info.height;y+=700){await page.evaluate(y=>window.scrollTo(0,y),y);const file=id+'-'+String(++i).padStart(3,'0')+'.png';await page.screenshot({path:root+'/'+file});views.push({file,y});count++;}
 records.push({id,...info,views});console.log(id,views.length,info.width,info.broken);
 if(id==='chapter-03'&&await page.locator('.wide-score').count()){
  const figure=page.locator('.wide-score');await figure.scrollIntoViewIfNeeded();
  for(const x of [0,300,600,900]){await figure.evaluate((e,x)=>e.scrollLeft=x,x);const file='keyboard-horizontal-'+x+'.png';await figure.screenshot({path:root+'/'+file});records.push({id:'keyboard-horizontal',x,views:[{file}]});count++;}
 }
}
fs.writeFileSync(root+'/manifest.json',JSON.stringify({candidate_sha256:sha,viewport:{width:390,height:844},screens:count,records},null,2));await browser.close();console.log('TOTAL',count,root);
