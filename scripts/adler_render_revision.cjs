// Render the actual candidate XHTML. This script records files, never reading approval.
const fs=require('node:fs');
const path=require('node:path');
const crypto=require('node:crypto');
const {pathToFileURL}=require('node:url');
const {chromium}=require(require.resolve('playwright',{paths:['C:/Users/Ubik/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules']}));
const work='D:/text/_tools/ebook-workbench/work/adler-orchestration-zh';
(async()=>{
 const args=process.argv.slice(2);const partial=args.includes('--preview');
 const width=Number(args.find(x=>x.startsWith('--width='))?.split('=')[1]||420);
 const requested=args.find(x=>x.startsWith('--chapter='))?.split('=')[1];
 const build=JSON.parse(fs.readFileSync(path.join(work,'review',partial?'preview-build.json':'build.json'),'utf8'));
 const hash=crypto.createHash('sha256').update(fs.readFileSync(build.candidate)).digest('hex');
 const root=path.join(work,'review','revision-render',hash.slice(0,12),String(width));fs.mkdirSync(root,{recursive:true});
 const browser=await chromium.launch({channel:'chrome',headless:true});
 const page=await browser.newPage({viewport:{width,height:1100},deviceScaleFactor:2});
 const records=[];
 for(const chapter of build.groups.filter(x=>!requested||x===requested)){
  await page.goto(pathToFileURL(path.join(work,'temp','epub-preview','text',chapter+'.xhtml')).href);
  await page.addStyleTag({content:'body{font-size:18px;background:#fff}'});
  await page.evaluate(async()=>{await document.fonts.ready;await Promise.all([...document.images].map(i=>i.decode().catch(()=>{})));});
  const height=await page.evaluate(()=>Math.max(document.documentElement.scrollHeight,document.body.scrollHeight));
  for(let index=0,y=0;y<height;index++,y+=1050){
   const file=path.join(root,`${chapter}-${String(index+1).padStart(3,'0')}.png`);
   await page.evaluate(y=>window.scrollTo(0,y),y);
   await page.screenshot({path:file});
   records.push({chapter,index:index+1,y,file,height,reading_verified:false});
  }
 }
 await browser.close();
 const record={candidate_sha256:hash,width,rendered_only:true,images:records};
 fs.writeFileSync(path.join(root,requested?requested+'-manifest.json':'manifest.json'),JSON.stringify(record,null,2));
 console.log(JSON.stringify({root,width,images:records.length,candidate_sha256:hash}));
})().catch(e=>{console.error(e);process.exitCode=1});
