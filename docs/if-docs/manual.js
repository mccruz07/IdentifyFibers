const $=id=>document.getElementById(id),all=(q,el=document)=>[...el.querySelectorAll(q)];
const {ui,slugs,articles}=manual;
const {root,language,topic}=document.body.dataset;
const suffix=location.protocol==='file:'?'index.html':'';
const url=(l,s)=>root+l+'/'+(s==='home'?'':s+'/')+suffix;
const legacy=location.hash.match(/^#\/(pt|en|es)\/([a-z0-9]+)(?:\/(topic\d+))?$/);
if(legacy&&slugs.includes(legacy[2]))location.replace(url(legacy[1],legacy[2])+(legacy[3]?'#'+legacy[3]:''));
const labels={pt:['Documentação','Nesta página','Repositório'],en:['Documentation','On this page','Repository'],es:['Documentación','En esta página','Repositorio']}[language];
const paths={
home:'M3 10 12 3 21 10V21H15V14H9V21H3Z',
start:'M4 4Q9 2 12 5Q15 2 21 4V20Q16 18 12 21Q8 18 3 20V4Z M12 5V21',
'2d':'M4 6H10M14 6H21M4 12H15M19 12H21M4 18H6M10 18H21M10 4H14V8H10ZM15 10H19V14H15ZM6 16H10V20H6Z',
compare:'M12 2V22 M9 5H4Q2 5 2 7V17Q2 19 4 19H9 M15 5H20Q22 5 22 7V17Q22 19 20 19H15M5 15L9 11M15 10L21 16',
'3d':'M2 7 12 2 22 7 12 12ZM2 12 12 17 22 12 M2 17 12 22 22 17',
masks:'M8 3H3V8M16 3H21V8M21 16V21H16M8 21H3V16M8 8H16V16H8Z',
troubleshoot:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M9 9a3 3 0 1 1 4 2.8Q12 12 12 14M12 17v.1',
metrics:'M3 4H21V20H3ZM3 9H21M3 14H21M10 9V20',
orientation:'M2 12H6L9 4 14 20 17 12H22',
methods:'M4 3H10V9H4ZM14 15H20V21H14ZM7 9V15Q7 18 10 18H14M13 6H16Q18 6 18 9V12',
cite:'M4 6H10V14L6 18H4L7 13H4ZM14 6H20V14L16 18H14L17 13H14Z',
moon:'M21 14a9 9 0 0 1-11-11 9.3 9.3 0 1 0 11 11Z',sun:'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 2V4M12 20V22M2 12H4M20 12H22M5 5L6 6M18 18L19 19M5 19L6 18M18 6L19 5',
search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15 21 21',
close:'M6 6 18 18M6 18 18 6',menu:'M3 5H21M3 12H21M3 19H21',
count:'M2 6C6 6 6 13 11 13S16 18 19 21M3 14C6 14 9 21 13 21M10 3Q14 6 14 9T22 15M16 2Q18 6 22 7',
length:'M3 15L15 3L21 9L9 21ZM7 11L10 14M10 8L12 10M13 5L16 8',
coverage:'M12 3a9 9 0 1 0 9 9M12 7a5 5 0 1 0 5 5M12 12L21 3M21 3H17M21 3V7',
slide:'M9 8L5 12 9 16M15 8L19 12 15 16',
expand:'M3 9V3H9M15 3H21V9M21 15V21H15M9 21H3V15',
print:'M6 8V3H18V8M6 17H3V8H21V17H18M6 14H18V21H6ZM17 11H18',
link:'M9 15L15 9M10 6L12 4A5 5 0 1 1 20 12L18 14M6 10L4 12A5 5 0 1 0 12 20L14 18'
};
const ic=name=>`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`;
const esc=s=>s.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
let lang,t,page,method=0,split=43,clock,calib=['0.25','0.25','0.80'];
const href=(p,l=lang)=>url(l,slugs[p]), native=['Português','Español','English'];
function icon(id,k,lab){const b=$(id);b.innerHTML=ic(k);b.title=lab;b.setAttribute('aria-label',lab)}
function dark(on){document.documentElement.classList.toggle('dark',on);icon('theme',on?'sun':'moon',on?t.day:t.night)}
function menu(on){$('side').classList.toggle('show',on);$('veil').hidden=!on;$('burger').setAttribute('aria-expanded',on);$('side').inert=innerWidth<=980&&!on}
$('theme').onclick=()=>{dark(!document.documentElement.classList.contains('dark'));try{localStorage.setItem('if-theme',document.documentElement.className)}catch{}};
try{if(localStorage.getItem('if-theme')==='dark')document.documentElement.className='dark'}catch{}
$('burger').onclick=()=>menu($('veil').hidden);$('veil').onclick=()=>menu(false);
$('side').onclick=e=>{if(e.target.closest('a'))menu(false)};
function chrome(){
 document.title=t.pages[page]+' · IdentifyFibers 1.0';document.documentElement.lang=lang==='pt'?'pt-BR':lang;
 document.querySelector('.skip').textContent=t.jump;$('brand').href=href(0);
 icon('burger','menu',t.menu);icon('quit','close',t.close);icon('close','close',t.close);dark(document.documentElement.classList.contains('dark'));
 $('lang').innerHTML=Object.keys(ui).map((l,i)=>`<a lang="${l}" title="${native[i]}" aria-label="${native[i]}" ${l===lang?'aria-current="true"':''} href="${href(page,l)}">${l.toUpperCase()}</a>`).join('');
 $('search').innerHTML=ic('search')+`<span>${t.search}</span><kbd>${/Mac/.test(navigator.platform)?'⌘':'Ctrl'} K</kbd>`;
 $('search').setAttribute('aria-label',t.search);
 $('ask').placeholder=t.search;$('ask').setAttribute('aria-label',t.search);$('glass').innerHTML=ic('search');
 const groups=t.sections.split(','),starts=[0,2,7,9];
 document.querySelector('nav').innerHTML=slugs.map((s,i)=>(starts.includes(i)?`<h2>${groups[starts.indexOf(i)]}</h2>`:'')+`<a href="${href(i)}" ${i===page?'aria-current="page"':''}>${ic(s)}${t.pages[i]}</a>`).join('')+'<footer>CellProfiler 4.2.8</footer>';
 menu(false)
}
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
function viewer(){
 return `<div class="viewer"><div class="cap"><h2>${t.compare}</h2><div class="tabs">${names.map((n,i)=>`<button data-mode="${i}" title="${n}">${n}</button>`).join('')}</div></div><div class="frame">${scope()}<div class="meta" aria-live="polite"></div></div><div class="foot"><span>${t.tip}</span>${page?'':`<a href="${href(3)}">${t.explain}</a>`}</div></div>`
}
function slide(){
 for(const el of all('.scope')){
 el.style.setProperty('--pct',split+'%');el.querySelector('input').value=split;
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
function home(){
 const grid=['try','dim','stack','error','csv','report'].map((key,k)=>{let i=[1,2,4,6,7,10][k];return `<a class="card" href="${href(i)}"><span>${ic(slugs[i])}</span><span><b>${t[key]}</b><small>${t[key+'d']}</small></span></a>`}).join('');
 return `<div class="inner"><div class="key">IdentifyFibers / ${labels[0]}</div><div class="row"><h1>${t.lead}</h1><a class="btn" href="${href(1)}">${ic('start')}${t.open}</a></div><p class="sub">${t.subtitle}</p>${viewer()}<h2>${t.tasks}</h2><div class="grid">${grid}</div></div>`
}
function calculator(){
 const el=document.createElement('div');el.className='calc';
 el.innerHTML=`<h2>${t.calc}</h2><p>${t.calcDesc}</p><div>${['X','Y','Z'].map(a=>`<label>${a} (µm)<input maxlength="16" inputmode="decimal"></label>`).join('')}</div><output aria-live="polite"></output><button>${t.reset}</button>`;
 const inputs=all('input',el);
 function update(){
 calib=inputs.map(input=>input.value);
 const val=calib.map(x=>/^([0-9]+([.,][0-9]*)?|[.,][0-9]+)$/.test(x.trim())?Number(x.replace(',','.')):NaN),[x,y,z]=val;
 const format=n=>String(+n.toPrecision(8));
 el.querySelector('output').textContent=val.every(x=>x>0&&isFinite(x))?`NamesAndTypes · Relative pixel spacing\nX = ${format(x/y)}     Y = 1     Z = ${format(z/y)}\nIdentifyFibers · Y pixel size (µm) = ${y}`:t.warn
 }
 function set(arr){inputs.forEach((n,i)=>{n.value=arr[i];n.oninput=update});update()}
 set(calib);el.querySelector('button').onclick=()=>set(['0.25','0.25','0.80']);
 document.querySelector('.table').after(el)
}
const norm=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[_-]/g,' ');
async function copy(value){
 let ok=false;
 try{await navigator.clipboard.writeText(value);ok=true}catch{let temp=document.createElement('textarea');temp.value=value;temp.style.position='fixed';document.body.append(temp);temp.select();ok=document.execCommand('copy');temp.remove()}
 if(!ok){prompt(t.copy,value);return}
 $('toast').textContent=t.done;clearTimeout(clock);clock=setTimeout(()=>$('toast').textContent='',1900)
}
function setup(){
 $('print').onclick=()=>window.print();$('copyurl').onclick=()=>copy(location.href);
 icon('print','print',t.print);$('copyurl').insertAdjacentHTML('afterbegin',ic('link'));
 const section=document.querySelector('section'),headings=all('h3',section);
 for(const a of all('[data-file]',section)){a.download=a.dataset.file;a.title=a.dataset.file}
 for(const img of all('[data-image]',section)){
 let btn=document.createElement('button');btn.className='pic';btn.title=t.more;img.replaceWith(btn);btn.append(img);btn.insertAdjacentHTML('beforeend',ic('expand'))
 }
 for(const table of all('table',section)){
 let box=document.createElement('div');box.className='table';box.tabIndex=0;table.replaceWith(box);box.append(table)
 }
 if(headings.length){
 const index=document.createElement('div');index.className='index';
 headings.forEach((h,i)=>{h.id='topic'+i;let a=document.createElement('a');a.textContent=h.textContent;a.href='#topic'+i;index.append(a)});index.dataset.title=labels[1];section.before(index);
 const spy=()=>{let active=0;headings.forEach((h,k)=>{if(h.getBoundingClientRect().top<125)active=k});
 if(window.scrollY+innerHeight>=document.body.scrollHeight-2)active=headings.length-1;
 all('a',index).forEach((a,k)=>a.classList.toggle('here',k===active))};
 addEventListener('scroll',spy,{passive:true});spy()
 }
 if(page===3)document.querySelector('.viewer').insertAdjacentHTML('afterend',`<p class="foot" style="margin-bottom:1.1rem">2B_D9_ROI2 · ${t.info}</p>`);
 if(page===4)calculator();
 if(page===7){
 let table=section.querySelector('.table'),input=document.createElement('input'),msg=document.createElement('p');input.type='search';input.placeholder=t.filter;input.setAttribute('aria-label',t.filter);input.className='filter';table.before(input);table.after(msg);msg.hidden=true;msg.textContent=t.nomatch;
 input.oninput=()=>{let visible=0;for(const row of all('tbody tr',table)){row.hidden=!norm(row.textContent).includes(norm(input.value.trim()));if(!row.hidden)visible++}msg.hidden=!!visible};
 for(let code of all('code',section)){if(!/^(Fiber|Count_|ImageNumber|ObjectNumber|Children_|Parent_)/.test(code.textContent))continue;code.dataset.col='';code.title=t.copyname;code.tabIndex=0;code.setAttribute('role','button');code.onclick=()=>copy(code.textContent);code.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();code.click()}}}
 }
}
function go(){
 lang=language;t=ui[lang];page=slugs.indexOf(topic);
 chrome();
 if(location.protocol==='file:')for(const a of all('a[href$="/"]')) if(!a.href.startsWith('https:'))a.href+='index.html';
 if(!page)$('main').innerHTML=home();
 else{
 if(page===3)document.querySelector('section').insertAdjacentHTML('beforebegin',viewer());
 setup();
 }
 draw();
 if(location.hash.match(/^#topic[0-9]+$/))requestAnimationFrame(()=>$(location.hash.slice(1))?.scrollIntoView());
 const current=document.querySelector('nav [aria-current]');if(current.getBoundingClientRect().bottom>innerHeight||current.getBoundingClientRect().top<65)$('side').scrollTop=current.offsetTop-120;
 const owner=location.hostname.match(/^([a-z0-9-]+)\.github\.io$/i);
 if(owner){
 const project=new URL(root,location.href).pathname.split('/').filter(Boolean)[0]||location.hostname;
 if(/^[\w.-]+$/.test(project)){
 const link=document.createElement('a');link.href='https://github.com/'+owner[1]+'/'+project;
 link.className='github';link.textContent=labels[2];document.querySelector('nav footer').prepend(link)
 }}
}
const searchData={};
function results(){
 const input=norm($('ask').value.trim()), terms=input.split(/\s+/).filter(Boolean);
 if(!searchData[lang])searchData[lang]=articles[lang].map((body,i)=>{let el=document.createElement('div');el.innerHTML=body;return [t.pages[i],...all('p,li,tr,h3',el).map(row=>row.textContent.replace(/\s+/g,' ').trim())]});
 let hits=[];
 searchData[lang].forEach((lines,i)=>{
 let best=-1,snip='';
 for(const [j,line] of lines.entries()){
 let v=norm(line),score=(v.includes(input)?8:0)+terms.filter(q=>v.includes(q)).length*2;
 if(!score)continue;
 if(j===0)score+=6;
 if(score>best){best=score;const mark=v.indexOf(input);let n=Math.max(0,mark-54);snip=j===0?(lines[1]||''):line;snip=(n?'…':'')+snip.slice(n,n+153)+(snip.length>n+153?'…':'')}
 }
 if(best>0)hits.push({best,i,snip})
 });
 hits.sort((a,b)=>b.best-a.best);if(!input)hits=[1,3,4,6,7,10].map(i=>({i,snip:''}));
 $('hits').innerHTML=`<div class="key">${input?t.results:t.suggest}</div>`+(hits.length?hits.map(({i,snip})=>`<a href="${href(i)}">${t.pages[i]}<small>${esc(snip)}</small></a>`).join(''):`<p style="padding:1rem">${t.nothing}</p>`)
}
$('search').onclick=()=>{$('ask').value='';results();$('finder').showModal();$('ask').focus()};
$('ask').oninput=results;
$('finder').onkeydown=e=>{let links=all('#hits a'),idx=links.indexOf(document.activeElement);
 if(e.key==='Enter'&&e.target===$('ask')){e.preventDefault();links[0]?.click()}
 if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();(links[idx+(e.key==='ArrowDown'?1:-1)]||$('ask')).focus()}
};
$('light').onclose=()=>{$('stage').replaceChildren();$('stage').className='';draw()};
$('close').onclick=()=>$('light').close();$('resize').onclick=()=>{$('resize').textContent=$('stage').classList.toggle('full')?t.fit:t.zoom};
document.addEventListener('click',e=>{
 let b=e.target.closest('button'),a=e.target.closest('a');
 if(a&&$('finder').open)$('finder').close();
 if(e.target.closest('.skip')){e.preventDefault();$('main').focus()}
 if(e.target.closest('#stage img'))$('resize').click();
 if(e.target.tagName==='DIALOG'){let r=e.target.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)e.target.close()}
 if(!b)return;
 if(b.dataset.mode!=null){method=+b.dataset.mode;draw()}
 if(b.matches('.pic,.screen')){
 const full=b.matches('.screen');$('resize').hidden=full;$('resize').textContent=t.zoom;
 if(full)$('stage').innerHTML=scope().replace(/<button.*<\/button>/,'');
 else $('stage').replaceChildren(b.querySelector('img').cloneNode());
 $('light').showModal();draw()
 }
});
document.addEventListener('keydown',e=>{
 if(e.key==='Escape')menu(false);
 if(e.key.toLowerCase()==='k'&&(e.ctrlKey||e.metaKey)&&!$('light').open){e.preventDefault();$('search').click()}
});
window.addEventListener('resize',()=>{draw();menu(innerWidth<=980&&!$('veil').hidden)});
go();
