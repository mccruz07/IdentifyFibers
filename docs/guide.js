'use strict';
(() => {
  const q = document.querySelector('#lookup');
  const hits = document.querySelector('#hits');
  const clean = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().trim();
  if (q && hits) {
    const search = () => {
      const terms = clean(q.value).split(/\s+/);
      hits.replaceChildren();
      hits.hidden = !terms[0];
      if (hits.hidden) return;
      const found = window.guideSearch.map(([title, href, prose]) => {
        const text = clean(title + ' ' + prose);
        return [title,href,terms.every(t=>text.includes(t)),terms.filter(t=>clean(title).includes(t)).length];
      }).filter(v=>v[2]).sort((a,b)=>b[3]-a[3]).slice(0,10);
      if (!found.length) hits.textContent = hits.dataset.empty;
      for (const [name,url] of found) {
        const a = document.createElement('a');
        a.href = url;
        a.textContent = name;
        hits.appendChild(a);
      }
    };
    q.addEventListener('input',search);
    q.addEventListener('keydown',e=>{
      if (e.key==='Escape') {q.value=''; search();}
      if (e.key==='Enter' && hits.firstElementChild) hits.firstElementChild.click();
    });
    hits.addEventListener('click',()=>{hits.hidden=true;});
    q.addEventListener('focus',search);
    document.addEventListener('click',e=>{if(!e.target.closest('.lookup'))hits.hidden=true;});
  }
  const form = document.querySelector('#spacing');
  if (!form) return;
  const out = form.querySelector('output');
  const alert=document.createElement('p');
  alert.setAttribute('aria-live','polite');
  alert.style.fontWeight='600';
  alert.style.color='#834316';
  out.after(alert);
  const update = () => {
    alert.hidden=true;
    alert.textContent='';
    const [x,y,z] = Array.from(form.querySelectorAll('input')).map(el=>{
      const t=el.value.trim().replace(',','.');
      return /^(\d+\.?\d*|\.\d+)$/.test(t)?Number(t):NaN;
    });
    if (![x,y,z,x/y,z/y].every(n=>Number.isFinite(n)&&n>0)) {
      out.textContent=out.dataset.error;
      return;
    }
    if (x!==y && out.dataset.unequal) {
      alert.textContent=out.dataset.unequal;
      alert.hidden=false;
    }
    const fmt=n=>Number(n.toPrecision(10)).toString();
    out.textContent='X = '+fmt(x/y)+'   ·   Y = 1   ·   Z = '+fmt(z/y);
  };
  form.addEventListener('input',update);
  form.addEventListener('submit',e=>e.preventDefault());
  update();
})();
