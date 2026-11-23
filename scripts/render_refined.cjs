// Reader-sized visual checks of the actual unpacked EPUB XHTML and stylesheet.
const {pathToFileURL}=require('url');
const path=require('path');
const {chromium}=require(require.resolve('playwright',{paths:['C:/Users/Ubik/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules']}));
(async()=>{
  const [file,output,anchor,width='800',layout='scroll']=process.argv.slice(2);
  const browser=await chromium.launch({channel:'chrome',headless:true});
  const page=await browser.newPage({viewport:{width:Number(width),height:1000},deviceScaleFactor:1});
  await page.goto(pathToFileURL(path.resolve(file)).href);
  await page.addStyleTag({content:'body{max-width:42em;margin:0 auto;padding:24px;font-size:18px;background:#faf9f5;font-family:"Microsoft YaHei",serif}'});
  if(layout==='spread')await page.addStyleTag({content:'body{max-width:none;box-sizing:border-box;width:100%;height:950px;column-count:2;column-gap:48px;column-fill:auto;overflow:visible}'});
  if(anchor)await page.locator('#'+anchor).evaluate((el,layout)=>{
    const box=el.getBoundingClientRect();
    if(layout==='spread'){
      // CSS columns flow horizontally: vertical scrolling would silently show
      // the chapter opener instead of the requested later spread.
      const spread=Math.floor(Math.max(0,box.left+window.scrollX-24)/window.innerWidth);
      window.scrollTo(spread*window.innerWidth,0);
    }else window.scrollTo(0,Math.max(0,box.top+window.scrollY-24));
  },layout);
  await page.screenshot({path:output});
  console.log(JSON.stringify({file,output,anchor,width}));
  await browser.close();
})().catch(e=>{console.error(e);process.exit(1)});
