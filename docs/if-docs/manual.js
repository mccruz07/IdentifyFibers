// IdentifyFibers contributors, BSD-3-Clause. The guide can run entirely offline.
(() => {
'use strict';
const $=id=>document.getElementById(id), all=(q,el=document)=>[...el.querySelectorAll(q)];
const {root,language:lang,topic}=document.body.dataset;
const {slugs,icons}=manual, t=manual.ui[lang];
const online=/^https?:$/.test(location.protocol);
const href=(key,l=lang)=>root+l+'/'+(key==='home'?'':key+'/')+(online?'':'index.html');
const ic=k=>`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="${icons[k]}"/></svg>`;
const norm=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[_-]/g,' ').replace(/\s+/g,' ').trim();
const legacy=location.hash.match(/^#\/(pt|en|es)\/([a-z0-9]+)(?:\/(topic\d+))?$/);
if(legacy && slugs.includes(legacy[2])) {
  location.replace(href(legacy[2],legacy[1])+(legacy[3]?'#'+legacy[3]:''));
  return;
}
if(online)for(const a of all('a[href]')){
  const s=a.getAttribute('href');
  if(/^(?:\.\.\/)*(?:pt|es|en)\/(?:[a-z0-9]+\/)?index\.html(?:#|$)/.test(s))
    a.setAttribute('href',s.replace('index.html',''));
}
function dark(on){
  document.documentElement.classList.toggle('dark',on);
  const b=$('theme');
  b.innerHTML=ic(on?'sun':'moon');
  b.title=on?t.day:t.night;
  b.setAttribute('aria-label',b.title);
}
let useDark=false;
try { useDark=localStorage.getItem('if-theme')==='dark'; } catch {}
dark(useDark);
$('theme').onclick=()=>{
  dark(!document.documentElement.classList.contains('dark'));
  try { localStorage.setItem('if-theme',document.documentElement.classList.contains('dark')?'dark':'light'); } catch {}
};
function menu(open){
  const small=innerWidth<=980;
  open=open&&small;
  $('side').classList.toggle('show',open);
  $('veil').hidden=!open;
  $('burger').setAttribute('aria-expanded',String(open));
  $('side').inert=small&&!open;
  $('main').inert=open;
  if(open) document.querySelector('nav [aria-current]')?.focus({preventScroll:true});
}
const current=document.querySelector('nav [aria-current]');
if(current.getBoundingClientRect().bottom>innerHeight)$('side').scrollTop=current.offsetTop-120;
menu(false);
$('burger').onclick=()=>menu($('veil').hidden);
$('veil').onclick=()=>menu(false);
$('side').onclick=e=>{if(e.target.closest('a'))menu(false)};
document.querySelector('.skip').onclick=()=>{$('main').focus()};
if(/Mac/.test(navigator.platform))document.querySelector('kbd').textContent='⌘ K';

let clock,method=0,split=43;
function results(){
  const input=norm($('ask').value), terms=input.split(' ').filter(Boolean);
  const list=$('hits');
  list.replaceChildren();
  const heading=document.createElement('div');
  heading.textContent=input?t.results:t.suggest;
  heading.className='key';
  list.append(heading);
  let hits=[];
  const found=new Set();
  for(const [key,id,title,body] of searchRows) {
    const a=norm(title), b=norm(body), full=a+' '+b;
    if(!terms.length){
      if(id||!['start','preanalysis','compare','3d','metrics','cite'].includes(key))continue;
      hits.push({key,id,title,body:'',score:0});
      continue;
    }
    if(!terms.every(term=>full.includes(term)))continue;
    const score=(a.includes(input)?12:0)+(b.includes(input)?5:0)+terms.filter(v=>a.includes(v)).length*2;
    const mark=Math.max(0,b.indexOf(input)>=0?b.indexOf(input):b.indexOf(terms[0]));
    const start=Math.max(0,mark-38);
    hits.push({key,id,title,body:(start?'…':'')+body.slice(start,start+140)+(body.length>start+140?'…':''),score});
  }
  for(const h of hits.sort((a,b)=>b.score-a.score)) {
    const token=h.key+'#'+h.id;
    if(found.has(token))continue;
    found.add(token);
    const a=document.createElement('a'), small=document.createElement('small');
    a.href=href(h.key)+(h.id?'#'+h.id:'');
    a.textContent=h.title;
    if(h.body){small.textContent=h.body;a.append(small)}
    list.append(a);
    if(found.size===12)break;
  }
  if(!hits.length){const p=document.createElement('p');p.textContent=t.nothing;list.append(p)}
  list.scrollTop=0;
}
$('search').onclick=()=>{
  menu(false);$('ask').value=''; results(); $('finder').showModal(); $('ask').focus();
};
$('ask').oninput=results;
$('finder').onkeydown=e=>{
  const links=all('#hits a'), idx=links.indexOf(document.activeElement);
  if(e.key==='Enter'&&e.target===$('ask')){e.preventDefault();links[0]?.click()}
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){
    e.preventDefault();(links[idx+(e.key==='ArrowDown'?1:-1)]||$('ask')).focus()
  }
};
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'&&!$('veil').hidden){menu(false);$('burger').focus()}
  if(e.key.toLowerCase()==='k'&&(e.ctrlKey||e.metaKey)&&!$('light').open){e.preventDefault();$('search').click()}
});

let names,raw;
if(typeof field!=='undefined'){
names=field.runs.map(r=>r.method);
raw=document.createElement('canvas');raw.width=field.w;raw.height=field.h;
const ctx=raw.getContext('2d'),buf=ctx.createImageData(field.w,field.h),source=atob(field.pixels);
for(let i=0;i<source.length;i++){let c=source.charCodeAt(i);buf.data.set([c,c,c,255],4*i)}
ctx.putImageData(buf,0,0);
}
function scope(){
 return `<div class="scope"><canvas></canvas><canvas></canvas><div class="label">${t.original}</div><div class="label r"></div><input type="range" min="0" max="100" value="${split}" aria-label="${t.slide}"><div class="handle"><div class="knob">${ic('slide')}</div></div><button class="screen" title="${t.more}" aria-label="${t.more}">${ic('expand')}</button></div>`
}
function slide(){
 for(const el of all('.scope')){
 el.style.setProperty('--pct',split+'%');el.querySelector('input').value=split;
 el.querySelector('input').setAttribute('aria-valuetext',t.original+' '+split+'% · '+names[method]+' '+(100-split)+'%');
 el.querySelector('.label').hidden=el.clientWidth*split/100<95;
 el.querySelector('.label.r').hidden=el.clientWidth*(100-split)/100<el.querySelector('.label.r').textContent.length*7+68;
 }}
function draw(){
 if(typeof field==='undefined')return;
 const r=field.runs[method],num=(v,d)=>v.toLocaleString(lang==='pt'?'pt-BR':lang,{minimumFractionDigits:d,maximumFractionDigits:d});
 for(const el of all('.scope')){
 let big=el.closest('dialog'),W=el.clientWidth,H=el.clientHeight;if(!W||!H)continue;
 let ratio=Math.min(3,devicePixelRatio||1), scale=big?Math.min(W/field.w,H/field.h):Math.max(W/460,H/233);
 let x=W/2-(big?field.w/2:235)*scale,y=H/2-(big?field.h/2:167)*scale;
 all('canvas',el).forEach((canvas,index)=>{
 canvas.width=Math.round(W*ratio);canvas.height=Math.round(H*ratio);
 let c=canvas.getContext('2d');c.scale(ratio,ratio);c.translate(x,y);c.scale(scale,scale);
 c.drawImage(raw,0,0);if(!index)return;
 c.lineCap=c.lineJoin='round';
 r.paths.forEach((line,i)=>{
 c.beginPath();for(const [row,col] of line)c.lineTo(col+.5,row+.5);
 c.strokeStyle='#0b1024d9';c.lineWidth=(big?3:3.55)/scale;c.stroke();
 c.strokeStyle=['#59f5c3','#ffb969','#75cbff','#ff79ae','#c99cff','#c5f476','#61f0f7'][i%7];c.lineWidth=(big?1.6:2.14)/scale;c.stroke()
 })
 });
 el.querySelector('.label.r').textContent=names[method];el.querySelector('input').oninput=e=>{split=+e.target.value;slide()};
 }
 slide();
 for(const b of all('[data-mode]'))b.setAttribute('aria-pressed',+b.dataset.mode===method);
 for(const v of all('.meta'))v.innerHTML=['count','length','coverage'].map((key,i)=>`<div>${ic(key)}<span><small>${t[key]}</small><b>${[r.paths.length,num(r.length,3)+' px',num(r.coverage,1)+'%'][i]}</b></span></div>`).join('')
}
async function copy(value){
 let ok=false;
 try{await navigator.clipboard.writeText(value);ok=true}catch{let temp=document.createElement('textarea');temp.value=value;temp.style.position='fixed';document.body.append(temp);temp.select();ok=document.execCommand('copy');temp.remove()}
 if(!ok){prompt(t.copyLink,value);return}
 $('toast').textContent=t.done;clearTimeout(clock);clock=setTimeout(()=>$('toast').textContent='',1900)
}

if($('split-view')){
  $('split-view').outerHTML=scope();
  draw();
}
function spacing(){
  const f=$('spacing'), out=f.querySelector('output');
  const fmt=a=>Number(a.toPrecision(10)).toString();
  const warning=document.createElement('p');
  warning.className='review-note'; out.after(warning);
  function update(){
    const [x,y,z]=all('input',f).map(el=>{
      const s=el.value.trim().replace(',','.');
      return /^(?:\d+\.?\d*|\.\d+)$/.test(s)?Number(s):NaN;
    });
    warning.hidden=true;
    if(![x,y,z,x/y,z/y].every(v=>Number.isFinite(v)&&v>0)){
      out.textContent=out.dataset.error;
      return;
    }
    out.textContent='NamesAndTypes · Relative pixel spacing\nX = '+fmt(x/y)+'     Y = 1     Z = '+fmt(z/y);
    if(x!==y){
      out.textContent+='\nIdentifyFibers · X = '+fmt(x)+' µm     Y = '+fmt(y)+' µm     Z = '+fmt(z)+' µm';
      warning.hidden=false; warning.textContent=out.dataset.unequal;
    } else out.textContent+='\nIdentifyFibers · Y pixel size (µm) = '+fmt(y);
  }
  f.addEventListener('input',update);
  f.addEventListener('reset',()=>requestAnimationFrame(update));
  f.onsubmit=e=>e.preventDefault();
  update();
}
if($('spacing'))spacing();

function enhanceArticle(el){
  $('copyurl').onclick=()=>copy(location.href);
  $('print').onclick=()=>window.print();
  for(const img of all('img',el)){
    const b=document.createElement('button');
    b.className='pic'; b.title=t.more; b.setAttribute('aria-label',t.more+' · '+img.alt);
    img.replaceWith(b); b.append(img); b.insertAdjacentHTML('beforeend',ic('expand'));
  }
  const heads=all('.subhead, #survey-title, .calc h3',el);
  if(heads.length) {
    const index=document.createElement('div');
    index.className='index';index.dataset.title=t.inpage;
    for(const h of heads) {
      const link=document.createElement('a');link.textContent=h.textContent;
      link.href='#'+(h.id==='survey-title'?'survey':h.id||'spacing');
      index.append(link);
    }
    el.before(index);
    const spy=()=>{
      let active=0;
      heads.forEach((h,i)=>{if(h.getBoundingClientRect().top<125)active=i});
      if(window.scrollY+innerHeight>=document.body.scrollHeight-2)active=heads.length-1;
      all('a',index).forEach((a,i)=>a.classList.toggle('here',i===active));
    };
    addEventListener('scroll',spy,{passive:true});spy();
  }
  if(!$('column-filter'))return;
  const slot=$('column-filter'), table=slot.nextElementSibling;
  const input=document.createElement('input'), msg=document.createElement('p');
  input.type='search';input.placeholder=t.filter;input.setAttribute('aria-label',t.filter);
  input.className='filter';slot.append(input,msg);msg.hidden=true;
  input.oninput=()=>{
    const words=norm(input.value).split(' ');
    let visible=0;
    for(const row of all('tbody tr',table)){
      const text=norm(row.textContent);
      row.hidden=!words.every(k=>text.includes(k));
      if(!row.hidden)visible++;
    }
    msg.hidden=!!visible;msg.textContent=t.nomatch;
  };
  for(const code of all('code',el)){
    if(!/^(Fiber|Count_|ImageNumber|ObjectNumber|Children_|Parent_)[a-zA-Z0-9_]+$/.test(code.textContent) &&
       !/^(ImageNumber|ObjectNumber)$/.test(code.textContent))continue;
    code.dataset.col='';code.title=t.copyname;code.tabIndex=0;
    code.setAttribute('role','button');
    code.onclick=()=>copy(code.textContent);
    code.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();code.click()}};
  }
}
const article=document.querySelector('.chapter');
if(article)enhanceArticle(article);
$('light').onclose=()=>{$('stage').replaceChildren();$('stage').className='';draw()};
$('close').onclick=()=>$('light').close();
$('resize').onclick=()=>{$('resize').textContent=$('stage').classList.toggle('full')?t.fit:t.zoom};
document.addEventListener('click',e=>{
  const b=e.target.closest('button'), a=e.target.closest('a');
  if(a&&$('finder').open)$('finder').close();
  if(e.target.closest('#stage img'))$('resize').click();
  if(e.target.tagName==='DIALOG'){
    const r=e.target.getBoundingClientRect();
    if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)e.target.close();
  }
  if(!b)return;
  if(b.dataset.mode!=null){method=+b.dataset.mode;draw()}
  if(b.matches('.pic,.screen')){
    const full=b.matches('.screen'); $('resize').hidden=full; $('resize').textContent=t.zoom;
    if(full)$('stage').innerHTML=scope().replace(/<button.*<\/button>/,'');
    else $('stage').replaceChildren(b.querySelector('img').cloneNode());
    $('light').showModal();draw();
  }
});
addEventListener('resize',()=>{draw();menu(innerWidth<=980&&!$('veil').hidden)});
if(location.hash)requestAnimationFrame(()=>{
  try { $(decodeURIComponent(location.hash.slice(1)))?.scrollIntoView(); } catch {}
});
})();
