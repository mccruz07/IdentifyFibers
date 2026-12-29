'use strict';
// Optional reader for existing measurements. No uploads, requests or persistence.
(() => {
  const host = document.querySelector('#survey');
  if (!host) return;
  const get = sel => host.querySelector(sel);
  const words = JSON.parse(get('#survey-language').content.textContent);
  const load = get('#local'), origin = get('#origin'), area = get('#survey-output');
  const sources = get('#series select');
  const node = (tag, str, cls) => {
    const el = document.createElement(tag);
    if (str !== undefined) el.textContent = str;
    if (cls) el.className = cls;
    return el;
  };
  const fmt = value => Number.isFinite(value) ? value.toLocaleString(
    document.documentElement.lang,{maximumSignificantDigits:5}) : '—';
  // CP may quote metadata containing commas, CR/LF or the pipeline text.
  // Only materialize selected fields outside the header.
  function* csv(text, delimiter, columns) {
    let quoted=false, row=[], cell='', idx=0, keep=true;
    for (let pos=0; pos<=text.length; pos++) {
      const c = pos===text.length ? '\n' : text[pos];
      if (c==='"') {
        if (quoted && text[pos+1]==='"') { pos++; if (keep) cell+='"'; }
        else quoted = !quoted;
      } else if (!quoted && (c===delimiter || c==='\r' || c==='\n')) {
        if (keep) row[idx]=cell;
        cell='';
        idx++;
        if (c!==delimiter) {
          if (c==='\r' && text[pos+1]==='\n') pos++;
          if (idx>1 || row[0]) yield row;
          row=[]; idx=0;
        }
        keep = !columns.size || columns.has(idx);
      } else if (keep) cell+=c;
    }
    if (quoted) throw Error();
  }
  const number = val => {
    if (!val || !val.trim() || /^(nan|none|null)$/i.test(val.trim())) return NaN;
    const n = Number(val.trim().replace(',','.'));
    if (!Number.isFinite(n)) throw Error();
    return n;
  };
  function read(text) {
    text = text.replace(/^\uFEFF/,'');
    const header = text.split(/[\r\n]/,1)[0];
    const sep = [',','\t',';'].sort((a,b)=>header.split(b).length-header.split(a).length)[0];
    const columns = new Set(), stream=csv(text,sep,columns);
    const keys = stream.next().value, sets=[];
    const image=keys.indexOf('ImageNumber');
    if (image<0) throw Error();
    columns.add(image);
    for (const key of keys) {
      const match = key.match(/^(FiberSurvey|FiberSetup)_MedianFWHM_(um|px)(.*)$/);
      if (!match) continue;
      const [,group,unit,tail] = match;
      const survey = group==='FiberSurvey';
      const field=n=>{
        const i=keys.indexOf(group+'_'+n+tail);
        if (i<0) throw Error();
        columns.add(i);
        return i;
      };
      const col = {median:field('MedianFWHM_'+unit), profiles:field('Profiles'),
                   lo:field('MinWidth_'+unit), hi:field('MaxWidth_'+unit),
                   ok:field(survey?'Supported':'Applied')};
      if (!survey) {
        col.source=field('Source');
        col.fallback=field('Fallback');
      }
      if (unit==='um') {
        for (const axis of ['Z','Y','X']) {
          const k=axis+'Binding';
          const prefix=survey?'FiberSurvey':'Fiber3D';
          const index=keys.indexOf(prefix+'_VoxelSize'+axis+'_um'+tail);
          if (index>=0) {col[k]=index;columns.add(index);}
        }
      }
      sets.push({name:group+tail,unit:unit==='um'?'µm':unit,col,rows:[]});
    }
    if (!sets.length) throw Error();
    const seen = new Set();
    for (const row of stream) {
      const id = number(row[image]);
      if (!Number.isSafeInteger(id) || id<1 || seen.has(id)) throw Error();
      seen.add(id);
      for (const set of sets) {
        const r={id,source:1};
        for (const [k,v] of Object.entries(set.col)) r[k]=number(row[v]);
        const bad = !(r.lo>0 && r.hi>=r.lo);
        if (![0,1,2].includes(r.source) || ![0,1].includes(r.ok) ||
            !Number.isInteger(r.profiles) || r.profiles<0 ||
            (r.ok && (bad || !(r.median>0) || r.profiles<3)) ||
            (r.source===0 && (bad || r.ok || r.profiles)) ||
            (r.source===2 && !r.ok) ||
            ('fallback' in r && r.fallback!==Number(r.source===1 && !r.ok))) throw Error();
        r.issue=Boolean(!r.ok && r.source===1);
        set.rows.push(r);
      }
    }
    if (!seen.size) throw Error();
    return sets;
  }
  function plot(rows, unit) {
    const chart=node('div',undefined,'spark');
    const sample=rows.filter(r=>r.source===1 && r.ok).map(r=>r.median);
    const max=sample.reduce((a,b)=>Math.max(a,b),0);
    const canvas=node('canvas');
    canvas.width=1400;canvas.height=268;
    canvas.setAttribute('role','img');
    canvas.setAttribute('aria-label',words.chart);
    const ctx=canvas.getContext('2d');
    ctx.font='25px sans-serif';ctx.fillStyle='#365566';
    ctx.textAlign='right';
    for (const q of [0,.5,1]) {
      const y=211-178*q;
      ctx.fillText(fmt(q*max)+' '+unit,205,y+8,200);
      ctx.fillStyle='#cadae2';ctx.fillRect(225,y,1150,2);
      ctx.fillStyle='#365566';
    }
    rows.forEach((r,i)=>{
      const x=240+1120*(i+.5)/rows.length;
      if (r.source!==1) return;
      if (r.issue) {
        ctx.fillStyle='#ae4e17';ctx.fillRect(x-5,230,10,19);
        return;
      }
      ctx.fillStyle='#087668';
      ctx.beginPath();ctx.arc(x,211-178*r.median/max,6,0,2*Math.PI);ctx.fill();
    });
    chart.append(canvas,node('p',words.chart,'dim'));
    return chart;
  }
  function render(set) {
    area.replaceChildren();
    const rows=set.rows;
    const usable=rows.filter(r=>r.source===1 && r.ok).map(r=>r.median).sort((a,b)=>a-b);
    const n=usable.length;
    const flags=rows.filter(r=>r.issue);
    const pitch=new Set(rows.map(r=>[r.ZBinding,r.YBinding,r.XBinding].join('|')));
    const noPitch=set.unit==='µm' && rows.some(r=>![r.ZBinding,r.YBinding,r.XBinding].every(v=>v>0));
    const comparable=!noPitch && pitch.size===1;
    const midpoint=(usable[(n-1)>>1]+usable[n>>1])/2;
    const summary=node('div',undefined,'survey-summary');
    const stats=[[words.rows,rows.length],[words.used,n],[words.fallback,flags.length]];
    if (n && comparable) stats.push([words.median,fmt(midpoint)+' '+set.unit]);
    for (const [label,value] of stats) {
      const cell=node('div');
      cell.append(node('small',label),node('strong',value));
      summary.append(cell);
    }
    area.append(summary);
    if (!comparable) area.append(node('p',noPitch?words.noPitch:words.mixed,'review-note'));
    else if (n>1) area.append(plot(rows,set.unit),node('p',words.independent,'dim'));
    else if (!n) area.append(node('p',words.empty,'dim'));
    if (rows.some(r=>r.source!==1)) area.append(node('p',words.noSurvey,'dim'));
    if (flags.length) area.append(node('p',words.problem,'review-note'));
    const pages=node('div',undefined,'controls');
    const filter=node('input');filter.type='checkbox';
    const label=node('label');label.append(filter,' ',words.filter);
    const review=node('div',undefined,'choose-field');
    if (n>=3 && comparable && usable[0]!==usable[n-1]) {
      area.append(node('strong',words.pick),review,node('p',words.cue,'dim'));
    }
    if (flags.length) area.append(label);
    const table=node('table');
    const top=node('tr');
    for (const str of [words.number,words.result,words.samples,'FWHM ('+set.unit+')',words.configuration+' ('+set.unit+')']) {
      const th=node('th',str);th.scope='col';top.append(th);
    }
    const body=node('tbody'),scroll=node('div',undefined,'scroll');
    table.createTHead().append(top);table.append(body);scroll.tabIndex=0;scroll.append(table);
    area.append(scroll,pages);
    let start=0, selected=0;
    const size=6;
    const prev=node('button',words.prev,'button'),next=node('button',words.next,'button'),counter=node('span');
    prev.type=next.type='button';
    pages.append(prev,counter,next);
    const page = () => {
      body.replaceChildren();
      const part = filter.checked ? flags : rows;
      for(const r of part.slice(start,start+size)) {
        const tr=node('tr');
        const label=r.issue?words.fallback:[words.fixed,words.perImage,words.reference][r.source];
        const span=r.lo>0 && r.hi>=r.lo?fmt(r.lo)+'–'+fmt(r.hi):'—';
        for (const str of [r.id,label,r.profiles,r.ok?fmt(r.median):'—',span]) tr.append(node('td',str));
        if(r.issue) tr.className='attention';
        if(r.id===selected) tr.setAttribute('aria-current','true');
        body.append(tr);
      }
      counter.textContent=(start+1)+'–'+Math.min(part.length,start+size)+' / '+part.length;
      prev.disabled=start===0;
      next.disabled=start+size>=part.length;
      pages.hidden=part.length<=size;
    };
    if (review.isConnected) {
      const fields=rows.filter(r=>r.source===1 && r.ok).sort((a,b)=>a.median-b.median || a.id-b.id);
      // Select an actual middle observation, never the average of two settings.
      // Resolve equal distances by proximity to the middle rank, then lower rank.
      const choices=[[words.narrow,0],[words.central,(n-1)>>1],[words.broad,n-1]];
      for (const [text,index] of choices) {
        const field=fields[index], jump=node('button'); jump.type='button';
        jump.append(node('span',text),node('b',words.number+' '+field.id),
                    node('small',fmt(field.median)+' '+set.unit));
        jump.onclick=()=>{
          filter.checked=false;
          selected=field.id;
          start=Math.floor(rows.indexOf(field)/size)*size;
          page();
          const tr=body.querySelector('[aria-current]');
          tr.tabIndex=-1;
          tr.focus({preventScroll:true});
          tr.scrollIntoView({block:'nearest',inline:'nearest'});
        };
        review.append(jump);
      }
    }
    filter.onchange=()=>{selected=0;start=0;page();};
    prev.onclick=()=>{start-=size;page();};
    next.onclick=()=>{start+=size;page();};
    page();
  }
  let current=0;
  async function show(file) {
    const token=++current;
    area.replaceChildren();get('#series').hidden=true;sources.replaceChildren();
    origin.textContent=words.loading;
    try {
      const raw=file?await file.text():get('#example-data').content.textContent;
      if(token!==current)return;
      const sets=read(raw);
      origin.textContent=file?words.local+' · '+file.name:words.origin;
      for(const s of sets) sources.append(node('option',s.name+' ('+s.unit+')'));
      get('#series').hidden=sets.length===1;
      get('#series').open=true;
      sources.onchange=()=>render(sets[sources.selectedIndex]);
      render(sets[0]);
    }catch(e){
      if(token!==current)return;
      area.replaceChildren();
      origin.textContent=words.fileError;
    }
  }
  get('#demo').onclick=()=>{load.value='';show();};
  load.onchange=()=>{if(load.files[0])show(load.files[0]);};
  show();
})();
