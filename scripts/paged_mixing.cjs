// Check CSS fragmentation as a paginated reader does, including long gray boxes.
const fs=require('fs'),path=require('path'),{pathToFileURL}=require('url');
const {chromium}=require(require.resolve('playwright',{paths:['C:/Users/Ubik/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules']}));
(async()=>{
 const work=path.resolve(process.argv[2]);
 const browser=await chromium.launch({channel:'chrome',headless:true});
 const page=await browser.newPage({viewport:{width:414,height:1000},deviceScaleFactor:1});
 await page.goto(pathToFileURL(path.join(work,'visual-render/EPUB/text/section_010.xhtml')).href);
 await page.evaluate(()=>{const book=document.createElement('div');book.id='reader-columns';while(document.body.firstChild)book.appendChild(document.body.firstChild);document.body.appendChild(book);});
 await page.addStyleTag({content:'html,body{margin:0;padding:0;overflow:hidden;width:414px;height:1000px}body{font-family:"Microsoft YaHei",serif;font-size:18px;background:#faf9f5}#reader-columns{margin:20px;width:374px;height:940px;column-width:374px;column-gap:40px;column-fill:auto}'});
 const first=await page.locator('#source-page-83').evaluate(el=>Math.floor((el.getBoundingClientRect().x-20)/414));
 for(let offset=0;offset<3;offset++){
  await page.locator('#reader-columns').evaluate((el,n)=>el.style.transform=`translateX(-${n*414}px)`,first+offset);
  await page.screenshot({path:path.join(work,`paged-audio-${offset+1}.png`)});
 }
 console.log(JSON.stringify({sourcePage:83,firstColumn:first,screens:3}));await browser.close();
})().catch(e=>{console.error(e);process.exit(1)});
