(()=>{'use strict';
const chapters=[...document.querySelectorAll('.book-chapter')];
const toc=document.querySelector('#contents'),zoom=document.querySelector('#score-view');
const chapterLinks=[...toc.querySelectorAll('a')];let active=0,zoomReturn=null;
const byId=id=>document.getElementById(id);
function showChapter(index,anchor,scroll=true){
 active=Math.max(0,Math.min(chapters.length-1,index));
 chapters.forEach((chapter,i)=>chapter.hidden=i!==active);
 const current=chapters[active];byId('current-title').textContent=current.dataset.title;
 byId('chapter-count').textContent=`${active+1} / ${chapters.length}`;
 byId('previous').disabled=active===0;byId('next').disabled=active===chapters.length-1;
 chapterLinks.forEach(a=>{a.removeAttribute('aria-current');if(a.dataset.chapter===current.id&&!a.dataset.anchor)a.setAttribute('aria-current','page');});
 const hash=anchor||current.id;history.replaceState(null,'','#'+encodeURIComponent(hash));
 if(scroll){if(anchor){byId(anchor)?.scrollIntoView();}else window.scrollTo(0,0);}
}
byId('open-contents').addEventListener('click',()=>{toc.showModal();byId('toc-search').focus();});
byId('close-contents').addEventListener('click',()=>toc.close());
toc.addEventListener('keydown',e=>{if(e.key==='Escape'){e.preventDefault();toc.close();}});
toc.addEventListener('click',e=>{if(e.target===toc&&e.offsetX>toc.clientWidth)toc.close();});
chapterLinks.forEach(a=>a.addEventListener('click',e=>{e.preventDefault();const index=chapters.findIndex(c=>c.id===a.dataset.chapter);toc.close();showChapter(index,a.dataset.anchor);}));
byId('previous').addEventListener('click',()=>showChapter(active-1));byId('next').addEventListener('click',()=>showChapter(active+1));
byId('toc-search').addEventListener('input',e=>{const q=e.target.value.trim().toLowerCase();let count=0;toc.querySelectorAll('details').forEach(group=>{const links=[...group.querySelectorAll('a')];const whole=group.dataset.title.toLowerCase().includes(q);let matches=0;links.forEach(a=>{a.hidden=!!q&&!whole&&!a.textContent.toLowerCase().includes(q);if(!a.hidden)matches++;});group.hidden=matches===0;if(q&&matches)group.open=true;count+=matches;});byId('no-match').hidden=count!==0;});
let size=21;function font(delta){size=Math.min(28,Math.max(17,size+delta));document.documentElement.style.setProperty('--font-size',size+'px');byId('font-state').textContent=size+'px';byId('smaller').disabled=size===17;byId('larger').disabled=size===28;}
byId('smaller').addEventListener('click',()=>font(-1));byId('larger').addEventListener('click',()=>font(1));
byId('theme').addEventListener('click',()=>{const dark=document.body.classList.toggle('dark');byId('theme').textContent=dark?'浅色':'深色';byId('theme').setAttribute('aria-pressed',String(dark));});
document.querySelectorAll('figure img').forEach(img=>{img.tabIndex=0;img.setAttribute('role','button');img.setAttribute('aria-label','放大查看：'+(img.alt||'谱例或插图'));function open(){zoomReturn=img;byId('score-image').src=img.src;byId('score-image').alt=img.alt;byId('score-title').textContent=img.closest('figure').dataset.caption||'谱例与插图';byId('score-stage').classList.remove('original');byId('scale-mode').textContent='原图尺寸';zoom.showModal();}img.addEventListener('click',open);img.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();open();}});});
byId('close-score').addEventListener('click',()=>zoom.close());zoom.addEventListener('close',()=>zoomReturn?.focus({preventScroll:true}));
byId('scale-mode').addEventListener('click',()=>{const original=byId('score-stage').classList.toggle('original');byId('scale-mode').textContent=original?'适合窗口':'原图尺寸';});
document.addEventListener('click',e=>{const a=e.target.closest('.book-chapter a[href^="#"]');if(!a)return;const target=byId(decodeURIComponent(a.hash.slice(1)));const parent=target?.closest('.book-chapter');if(parent){e.preventDefault();showChapter(chapters.indexOf(parent),target.id);}});
function fromHash(scroll){const initial=decodeURIComponent(location.hash.slice(1));const target=byId(initial);const initialChapter=target?.closest('.book-chapter');showChapter(initialChapter?chapters.indexOf(initialChapter):chapters.findIndex(c=>c.id==='chapter-01'),initialChapter&&target!==initialChapter?initial:undefined,scroll);}
window.addEventListener('hashchange',()=>fromHash(true));fromHash(false);
})();
