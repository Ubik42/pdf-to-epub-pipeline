// Real narrow-screen layout for every source page, not EPUB validity alone.
const fs=require('fs'),path=require('path'),{pathToFileURL}=require('url');
const {chromium}=require(require.resolve('playwright',{paths:['C:/Users/Ubik/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules']}));
(async()=>{
 const work=path.resolve(process.argv[2]),report=JSON.parse(fs.readFileSync(path.join(work,'visual-build-report.json'),'utf8'));
 const width=Number(process.argv[3]||414);
 const dest=path.join(work,width===414?'visual-shots':`visual-shots-${width}`);fs.mkdirSync(dest,{recursive:true});
 const browser=await chromium.launch({channel:'chrome',headless:true});
 const tab=await browser.newPage({viewport:{width,height:1000},deviceScaleFactor:1});
 const metrics=[];let count=0;
 for(const group of report.groups){
  await tab.goto(pathToFileURL(path.join(work,'visual-render',group.file)).href);
  await tab.addStyleTag({content:'body{font-family:"Microsoft YaHei",serif;font-size:18px;padding:20px;margin:0;max-width:none;background:#faf9f5}'});
  for(const number of group.pages){
   const page=tab.locator('#source-page-'+number).locator('..');
   const info=await page.evaluate(el=>{
    const r=el.getBoundingClientRect();
    const elements=[...el.querySelectorAll('*')];
    return {height:Math.round(r.height),text:el.textContent.length,images:el.querySelectorAll('img').length,
     notes:el.querySelectorAll('.page-footnote').length,emphasis:el.querySelectorAll('.book-emphasis').length,
     audio:el.querySelectorAll('.audio-box').length,tables:el.querySelectorAll('table').length,
     headings:[...el.querySelectorAll('h1,h2,h3')].map(x=>x.textContent),
     scrollableTables:[...el.querySelectorAll('.table-scroll')].filter(x=>x.scrollWidth>x.clientWidth+1).length,
     overflow:elements.filter(x=>{let b=x.getBoundingClientRect();return !x.closest('.table-scroll')&&(b.right>window.innerWidth+2||b.left < -2)}).map(x=>({tag:x.tagName,text:x.textContent.slice(0,80)}))};
   });
   if(info.height<1)await page.evaluate(el=>{el.style.minHeight='40px';const label=document.createElement('span');label.textContent='原书空白页，仅保留页码锚点';el.appendChild(label);});
   await page.screenshot({path:path.join(dest,`page-${String(number).padStart(4,'0')}.png`)});
   metrics.push({pdf_page:number,file:group.file,...info});
   if(++count%50===0)console.log('visual-pages='+count);
  }
 }
 fs.writeFileSync(path.join(work,width===414?'visual-metrics.json':`visual-metrics-${width}.json`),JSON.stringify(metrics,null,2));
 console.log(JSON.stringify({pages:metrics.length,overflow_pages:metrics.filter(x=>x.overflow.length).map(x=>x.pdf_page),destination:dest}));
 await browser.close();
})().catch(e=>{console.error(e);process.exit(1)});
