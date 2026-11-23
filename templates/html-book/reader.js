(function(){
  var root=document.documentElement, body=document.body;
  var KEY='ppf-reader', state={};
  try{state=JSON.parse(localStorage.getItem(KEY)||'{}')}catch(e){}
  function save(){try{localStorage.setItem(KEY,JSON.stringify(state))}catch(e){}}
  var wide=matchMedia('(min-width:1200px)');
  var tb=document.getElementById('toc-toggle'), scrim=document.getElementById('scrim'), side=document.getElementById('sidebar');
  function isOpen(){return wide.matches?!body.classList.contains('toc-closed'):body.classList.contains('toc-open')}
  function sync(){var o=isOpen();tb.setAttribute('aria-expanded',String(o));scrim.hidden=wide.matches||!o;side.inert=!o}
  function setOpen(o){
    if(wide.matches){body.classList.toggle('toc-closed',!o);state.tocClosed=!o;save()}
    else{body.classList.toggle('toc-open',o)}
    sync();
    if(o&&!wide.matches){var c=side.querySelector('[aria-current]')||side.querySelector('a');if(c)c.focus()}
    else if(!o)tb.focus();
  }
  if(state.tocClosed)body.classList.add('toc-closed');
  tb.onclick=function(){setOpen(!isOpen())};
  scrim.onclick=function(){setOpen(false)};
  side.addEventListener('click',function(e){if(e.target.closest('a')&&!wide.matches)setOpen(false)});
  if(wide.addEventListener)wide.addEventListener('change',sync);
  document.addEventListener('keydown',function(e){if(e.key==='Escape'&&!wide.matches&&isOpen())setOpen(false)});
  sync();
  var cur=side.querySelector('[aria-current]'); if(cur&&cur.scrollIntoView)cur.scrollIntoView({block:'center'});
  function fs(d){var s=(state.size||18)+d;s=Math.max(14,Math.min(26,s));state.size=s;root.style.setProperty('--fs',s+'px');save()}
  document.getElementById('font-dec').onclick=function(){fs(-1)};
  document.getElementById('font-inc').onclick=function(){fs(1)};
  var themes=['light','sepia','dark'], names={light:'浅色',sepia:'护眼',dark:'深色'};
  var th=document.getElementById('theme');
  if(!root.dataset.theme)root.dataset.theme=matchMedia('(prefers-color-scheme:dark)').matches?'dark':'light';
  function label(){th.textContent='主题：'+names[root.dataset.theme]}
  label();
  th.onclick=function(){var i=themes.indexOf(root.dataset.theme);root.dataset.theme=themes[(i+1)%3];state.theme=root.dataset.theme;save();label()};
  var lb=document.getElementById('lightbox'),img=document.getElementById('lb-img'),cap=document.getElementById('lb-cap'),stage=lb.querySelector('.lb-stage'),mode=document.getElementById('lb-mode'),opener=null;
  function zoomable(im){var w=im.naturalWidth||im.width;return im.closest('figure')||w>=240}
  document.querySelectorAll('main img').forEach(function(im){
    if(im.closest('a')||im.classList.contains('inline-score'))return;
    function arm(){if(!zoomable(im)||im.dataset.zoom)return;im.dataset.zoom='1';
    im.tabIndex=0; im.setAttribute('role','button'); im.setAttribute('aria-label','放大查看图片'); im.style.cursor='zoom-in';
    im.onclick=open; im.onkeydown=function(e){if(e.key==='Enter'||e.key===' '){e.preventDefault();open()}};}
    if(im.complete)arm();else im.addEventListener('load',arm);
    function open(){opener=im;img.src=im.src;var f=im.closest('figure');var fc=f&&f.querySelector('figcaption');cap.textContent=fc?fc.textContent:'';img.alt=cap.textContent;stage.classList.remove('orig');mode.textContent='原始尺寸';lb.showModal()}
  });
  mode.onclick=function(){var o=stage.classList.toggle('orig');mode.textContent=o?'适合窗口':'原始尺寸'};
  document.getElementById('lb-close').onclick=function(){lb.close()};
  lb.addEventListener('close',function(){if(opener)opener.focus()});
  stage.addEventListener('click',function(e){if(e.target===stage)lb.close()});
})();
