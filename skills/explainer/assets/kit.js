/* Explainer Kit — dependency-free, classic script, Safari 15+. */
(function () {
  'use strict';
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c =>
    ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const elOf = el => {
    const node = typeof el === 'string' ? document.getElementById(el) : el;
    if (!node) throw new Error('Kit: component container not found: ' + el);
    return node;
  };
  // Accepts numbers, formatted strings ("1,000.5") and {html|text} cells.
  const finite = v => { if (v && typeof v === 'object') v = v.text ?? String(v.html || '').replace(/<[^>]*>/g, ''); if (typeof v === 'string') v = v.replace(/[,\s]/g, ''); const n = Number(v); if (!Number.isFinite(n)) throw new Error('Kit: expected finite number'); return n; };
  const fmt = v => Number(v.toFixed(2)).toLocaleString('en-US', {maximumFractionDigits:2});
  const wrap = (s, max) => {
    const out = []; let line = '';
    for (const word of String(s).split(/\s+/)) {
      for (let i = 0; i < word.length; i += max) {
        const part = word.slice(i, i + max);
        if (line && line.length + part.length + 1 > max) { out.push(line); line = ''; }
        line += (line ? ' ' : '') + part;
      }
    }
    if (line) out.push(line);
    return out.length ? out : [''];
  };
  const text = (x, y, s, width, attrs = '') => `<text x="${x}" y="${y}" ${attrs}>${wrap(s, Math.max(1, Math.floor(width / 7))).map((l,i) => `<tspan x="${x}" dy="${i ? 16 : 0}">${esc(l)}</tspan>`).join('')}</text>`;
  let serial = 0;
  const observers = new WeakMap();
  // SVG coordinates are actual container pixels; never scale a viewBox.
  function fig(el, draw) {
    const old = observers.get(el); if (old) old.disconnect();
    el.classList.add('fig'); el.innerHTML = '';
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('role', 'img'); el.appendChild(svg);
    const go = () => { svg.innerHTML = draw(el.clientWidth, el.clientHeight); };
    if (typeof ResizeObserver !== 'undefined') {
      const ro = new ResizeObserver(go); ro.observe(el); observers.set(el, ro);
    } else window.addEventListener('resize', go);
    go();
  }
  /* WKWebView focuses a field when its window or tab activates and scrolls the page to it. Undo any
     focus that no click or key press inside the page asked for, and restore the scroll position. */
  let lastY = 0, userAt = 0;
  addEventListener('scroll', () => { lastY = scrollY; }, {passive: true});
  ['pointerdown', 'keydown', 'touchstart'].forEach(t => addEventListener(t, () => { userAt = Date.now(); }, true));
  document.addEventListener('focusin', e => {
    if (Date.now() - userAt < 1000 || e.target === document.body) return;
    const y = lastY; e.target.blur(); if (scrollY !== y) scrollTo(0, y);
  }, true);
  const wk = window.webkit && window.webkit.messageHandlers;
  // An archived page shown inside Kit.turns must never answer the live tab: inside a frame, nothing is posted.
  const framed = (() => { try { return window.top !== window; } catch (e) { return true; } })();
  const post = (name, body) => {
    if (framed) return false;
    if (wk && wk[name]) { wk[name].postMessage(body); return true; }
    return false;
  };
  const tableNode = el => {
    el = elOf(el);
    if (el.tagName === 'TABLE') { el.innerHTML = ''; return el; }
    el.classList.add('scroll'); el.innerHTML = '<table></table>'; return el.firstElementChild;
  };
  const cell = v => v && typeof v === 'object' && 'html' in v ? String(v.html) : esc(v);
  const errorBanner = (actual, expected, unit = '') => `<div class="tie-error" role="alert">✗ Does not tie out: start + steps = ${esc(fmt(actual) + unit)}, end = ${esc(fmt(expected) + unit)}</div>`;
  const Kit = {};

  /* Original template components and data shapes. */
  Kit.kpis = (el, data) => {
    el = elOf(el); el.classList.add('kpis');
    el.innerHTML = data.map(k => `<div class="kpi"><b>${esc(k.v)}</b><span>${esc(k.l)}</span> <span class="delta ${['up','down','flat'].includes(k.c) ? k.c : 'flat'}">${esc(k.d)}</span></div>`).join('');
  };
  Kit.flow = (el, data) => {
    el = elOf(el); const id = 'arrow-' + ++serial;
    fig(el, (W,H) => {
      if (!data.nodes.length) return '<title>No stations</title>';
      const n = data.nodes.length, vert = W < Math.max(620, n * 180);
      const bh = 48, horizontalGap = Math.max(104, W * .1);
      const bw = vert ? Math.max(80, Math.min(280, W - 150)) : (W - horizontalGap * (n-1)) / n;
      const edgeWidth = Math.max(80, (W-bw)/2-12);
      const edgeLines = Math.max(1, ...(data.edges || []).map(s => wrap(s, Math.max(1, Math.floor(edgeWidth/7))).length));
      const gap = vert ? Math.max(60, edgeLines*16+24) : horizontalGap;
      const nodeLines = Math.max(...data.nodes.map(s => wrap(s, Math.max(1, Math.floor((bw-12)/7))).length));
      const height = Math.max(bh, nodeLines * 16 + 16);
      const want = vert ? n * height + (n-1) * gap + 4 : height + 44;
      el.style.minHeight = '0'; el.style.height = want + 'px';
      const pos = i => vert ? {x:(W-bw)/2,y:i*(height+gap)+2} : {x:i*(bw+gap),y:want-height-2};
      let out = `<defs><marker id="${id}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 10 5 0 10Z" fill="currentColor"/></marker></defs>`;
      (data.edges || []).slice(0,n-1).forEach((e,i) => {
        const a=pos(i), b=pos(i+1), off=i+1===data.off || i===data.off;
        const [x1,y1,x2,y2] = vert ? [a.x+bw/2,a.y+height,b.x+bw/2,b.y-2] : [a.x+bw,a.y+height/2,b.x-2,b.y+height/2];
        out += `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="currentColor" stroke-width="1.5" ${off?'stroke-dasharray="4 4" opacity=".45"':''} marker-end="url(#${id})"/>`;
        out += vert ? text(x1+12,(y1+y2)/2-(wrap(e,Math.max(1,Math.floor(edgeWidth/7))).length-1)*8,e,edgeWidth,'font-size="12"') : text((x1+x2)/2,y1-10-(wrap(e,Math.floor((gap-12)/7)).length-1)*16,e,gap-12,'text-anchor="middle" font-size="12"');
      });
      data.nodes.forEach((s,i) => {
        const p=pos(i), hi=i===data.hi, off=i===data.off;
        out += `<rect x="${p.x}" y="${p.y}" width="${bw}" height="${height}" rx="8" fill="${hi?'var(--tint-bad)':'var(--bg)'}" stroke="${hi?'var(--bad)':off?'var(--muted)':'currentColor'}" stroke-width="${hi?2:1.25}" ${off?'stroke-dasharray="4 3"':''}/>`;
        out += text(p.x+bw/2,p.y+height/2+5-(wrap(s,Math.max(1,Math.floor((bw-12)/7))).length-1)*8,s,bw-12,`text-anchor="middle" font-weight="600" ${off?'opacity=".5"':''}`);
      }); return out;
    });
  };
  Kit.bars = (el, data) => {
    el = elOf(el); el.classList.add('bars'); const max = Math.max(0,...data.map(b=>finite(b.v))) || 1;
    el.innerHTML = data.map(b=>`<span class="lab">${esc(b.l)}</span><div class="track"><div class="bar ${b.hi?'hi':''}" style="width:${Math.max(0,b.v/max*100).toFixed(1)}%"></div></div><span class="val">${esc(b.v)}${esc(b.unit == null ? ' s' : b.unit)}</span>`).join('');
  };
  Kit.line = (el, data) => {
    el = elOf(el);
    fig(el, (W,H) => {
      const xs=data.x, series=data.series;
      if (!xs.length || !series.length) return '<title>No series</title>';
      const eventLines=(data.events || []).reduce((n,e)=>n+wrap(e.label,18).length,0);
      const m={t:16+eventLines*16+(data.band?20:0),r:Math.min(170,W*.29),b:44,l:48};
      const labelLines=series.reduce((n,s)=>n+wrap(s.n,Math.max(1,Math.floor((m.r-12)/7))).length,0);
      const want=Math.max(280,m.t+labelLines*18+80); el.style.minHeight=want+'px';
      H=Math.max(H,want); const iw=Math.max(1,W-m.l-m.r), ih=H-m.t-m.b;
      const all=series.flatMap(s=>s.v.map(finite)).concat(data.band?[finite(data.band.lo),finite(data.band.hi)]:[]);
      const lo=Math.min(0,...all), hi=Math.max(...all,lo+1), X=i=>m.l+i*iw/Math.max(1,xs.length-1), Y=v=>m.t+ih-(v-lo)/(hi-lo)*ih;
      let o='';
      if(data.band) o+=`<rect x="${m.l}" y="${Y(data.band.hi)}" width="${iw}" height="${Math.max(0,Y(data.band.lo)-Y(data.band.hi))}" fill="var(--plane)"/>`+text(m.l,16,data.band.label || 'Normal range',iw,'fill="var(--ink2)"');
      [lo,(lo+hi)/2,hi].forEach(t=>{o+=`<line x1="${m.l}" x2="${m.l+iw}" y1="${Y(t)}" y2="${Y(t)}" stroke="var(--rule)"/><text x="${m.l-6}" y="${Y(t)+4}" text-anchor="end" fill="var(--ink2)">${esc(fmt(t))}${esc(data.unit)}</text>`;});
      let eventY=data.band?36:16;
      (data.events || []).forEach(e=>{
        const x=X(e.i), anchor=e.i>xs.length/2?'end':'start';
        o+=`<line x1="${x}" x2="${x}" y1="${m.t}" y2="${H-m.b}" stroke="var(--axis)" stroke-dasharray="3 3"/>`+text(x,eventY,e.label,126,`text-anchor="${anchor}" fill="var(--ink2)"`);
        eventY+=wrap(e.label,18).length*16;
      });
      const stride=Math.max(1,Math.ceil(xs.length*70/iw));
      xs.forEach((x,i)=>{if(i%stride && i!==xs.length-1)return; if(i!==xs.length-1 && i+stride>=xs.length-1 && i!==0)return; o+=text(X(i),H-24,x,65,'text-anchor="middle" fill="var(--ink2)"');});
      const labels=series.map(s=>({s,y:Y(s.v[s.v.length-1]),lines:wrap(s.n,Math.max(1,Math.floor((m.r-12)/7))).length})).sort((a,b)=>a.y-b.y);
      let cursor=m.t;
      labels.forEach(l=>{l.ly=Math.max(cursor,l.y);cursor=l.ly+l.lines*16+8;});
      const overflow=cursor-(H-m.b); if(overflow>0) labels.forEach(l=>{l.ly-=overflow;});
      [...series].sort((a,b)=>(a.hi||0)-(b.hi||0)).forEach(s=>{
        const c=s.hi?'var(--lead)':'var(--muted)', L=s.v.length-1;
        o+=`<polyline fill="none" stroke="${c}" stroke-width="2" stroke-linejoin="round" points="${s.v.map((v,i)=>X(i)+','+Y(v)).join(' ')}"/>`;
        s.v.forEach((v,i)=>{o+=`<circle cx="${X(i)}" cy="${Y(v)}" r="9" fill="transparent"><title>${esc(s.n)} · ${esc(xs[i])}: ${esc(v)}</title></circle>`;});
        const l=labels.find(l=>l.s===s);
        o+=`<circle cx="${X(L)}" cy="${Y(s.v[L])}" r="4" fill="${c}"/><line x1="${X(L)+4}" y1="${Y(s.v[L])}" x2="${m.l+iw+8}" y2="${l.ly}" stroke="${c}"/>`+text(m.l+iw+10,l.ly+4,s.n,m.r-12,`font-weight="${s.hi?600:400}"`);
      });
      if(data.note){const s=series.find(s=>s.hi)||series[0], i=data.note.i;
        o+=text(X(i)-12,Math.min(H-m.b-12,Y(s.v[i])+24),data.note.t,Math.max(70,iw/2),'text-anchor="end" fill="var(--ink2)"');}
      return o;
    });
  };
  Kit.timeline = (el, data) => {
    el=elOf(el); el.classList.add('tl');
    el.innerHTML=data.map(e=>`<li class="${e.k==='bad'?'bad':e.k==='key'?'key':''}"><time>${esc(e.t)}</time><i></i><div><strong>${esc(e.h)}</strong><br><span>${esc(e.s)}</span></div></li>`).join('');
  };
  Kit.options = (el, data) => {
    el=elOf(el); el.classList.add('opts');
    el.innerHTML=data.map(o=>`<section class="opt ${o.pick?'pick':''}"><span class="tag">${esc(o.tag)}</span><h3>${esc(o.n)}</h3><dl>${o.rows.map(r=>`<dt>${esc(r[0])}</dt><dd>${esc(r[1])}</dd>`).join('')}</dl></section>`).join('');
  };
  Kit.table = (el, data) => {
    const t=tableNode(el), nums=data.num || [], links=data.links || {};
    const cls=i=>nums.includes(i)?' class="n"':'';
    t.innerHTML=`<thead><tr>${data.head.map((h,i)=>`<th scope="col"${cls(i)}>${esc(h)}</th>`).join('')}</tr></thead><tbody>${data.rows.map(r=>`<tr>${data.head.map((_,i)=>`<td${cls(i)}>${Object.prototype.hasOwnProperty.call(links,i) && r[links[i]] ? `<a href="${esc(r[links[i]])}">${cell(r[i])}</a>`:cell(r[i])}</td>`).join('')}</tr>`).join('')}</tbody>`;
    if(data.total)t.insertAdjacentHTML('beforeend',`<tfoot><tr>${data.head.map((_,i)=>`<td${cls(i)}>${nums.includes(i)?esc(fmt(data.rows.reduce((s,r)=>s+finite(r[i]),0))):i===0?'Total':''}</td>`).join('')}</tr></tfoot>`);
  };

  /* Reconciliation and comparison. */
  Kit.waterfall = (el, data) => {
    el=elOf(el); const start=finite(data.start.value), end=finite(data.end.value);
    const sum=start+data.steps.reduce((s,r)=>s+finite(r.value),0), mismatch=Math.abs(sum-end)>.005;
    el.innerHTML=(mismatch?errorBanner(sum,end,data.unit):'')+'<div class="waterfall-plot"></div>';
    const plot=el.lastElementChild;
    fig(plot,(W,H)=>{
      const n=data.steps.length+2, slot=Math.max(1,(W-48)/n), bw=Math.max(1,slot*.58);
      const items=[{...data.start,from:0,to:start}]; let acc=start;
      data.steps.forEach(s=>{items.push({...s,from:acc,to:acc+finite(s.value),step:true});acc+=finite(s.value);});
      items.push({...data.end,from:0,to:end});
      const chars=Math.max(1,Math.floor((slot-8)/7));
      const lines=Math.max(...items.map(s=>wrap(s.label,chars).length+(s.note?wrap(s.note,chars).length:0)));
      const valueText=s=>(s.step && s.value>=0?'+':'')+fmt(finite(s.value))+(data.unit || '');
      const valueLines=Math.max(...items.map(s=>wrap(valueText(s),chars).length));
      const chartTop=16+valueLines*16, labelTop=chartTop+206;
      const height=labelTop+22+lines*16; plot.style.minHeight=height+'px';
      const lo=Math.min(0,...items.map(s=>Math.min(s.from,s.to))), hi=Math.max(1,...items.map(s=>Math.max(s.from,s.to)));
      const Y=v=>chartTop+180-(v-lo)/(hi-lo)*180;
      let o=`<line x1="24" x2="${W-12}" y1="${Y(0)}" y2="${Y(0)}" stroke="var(--axis)"/>`;
      items.forEach((s,i)=>{
        const x=24+i*slot+(slot-bw)/2, top=Y(Math.max(s.from,s.to)), bottom=Y(Math.min(s.from,s.to));
        const c=s.step?(s.value>=0?'var(--good)':'var(--bad)'):'var(--lead)';
        if(i<n-1)o+=`<line x1="${x+bw}" x2="${x+slot}" y1="${Y(s.to)}" y2="${Y(s.to)}" stroke="var(--axis)" stroke-dasharray="3 3"/>`;
        o+=`<rect x="${x}" y="${top}" width="${bw}" height="${Math.max(1,bottom-top)}" fill="${c}"/>`;
        const value=valueText(s);
        o+=text(x+bw/2,top-8-(wrap(value,chars).length-1)*16,value,slot-8,'text-anchor="middle" font-weight="600"');
        o+=text(x+bw/2,labelTop,s.label,slot-8,'text-anchor="middle"');
        if(s.note)o+=text(x+bw/2,labelTop+wrap(s.label,chars).length*16,s.note,slot-8,'text-anchor="middle" fill="var(--ink2)"');
      }); return o;
    });
  };
  Kit.ledger = (el,data) => {
    el=elOf(el); let running=0;
    const rows=data.rows.map(r=>{running+=finite(r.amount);return `<tr><td>${esc(r.date)}</td><td>${esc(r.item)}</td><td>${r.refUrl?`<a href="${esc(r.refUrl)}">${esc(r.ref)}</a>`:esc(r.ref)}</td><td class="n">${esc(fmt(r.amount)+(data.unit||''))}</td><td class="n">${esc(fmt(running)+(data.unit||''))}</td></tr>`;}).join('');
    el.innerHTML=(data.expectTotal!=null && Math.abs(running-finite(data.expectTotal))>.005?errorBanner(running,data.expectTotal,data.unit):'')+`<div class="scroll"><table><thead><tr><th>Date</th><th>Item</th><th>Reference</th><th class="n">Amount</th><th class="n">Running total</th></tr></thead><tbody>${rows}</tbody><tfoot><tr><th colspan="3">Total</th><td class="n">${esc(fmt(running)+(data.unit||''))}</td><td class="n">${esc(fmt(running)+(data.unit||''))}</td></tr></tfoot></table></div>`;
  };
  Kit.matrix = (el,data) => {
    if(data.options.length>5)throw new Error('Kit.matrix: at most 5 options are supported');
    el=elOf(el); const id='diff-'+ ++serial;
    el.innerHTML=`<label class="matrix-toggle"><input type="checkbox" id="${id}"> Show differences only</label><div class="scroll matrix"><table><thead><tr><th>Criterion</th>${data.options.map(o=>`<th scope="col" class="${o.pick?'recommended':''}">${esc(o.name)}${o.pick?'<span class="small"> ✓ Recommended</span>':''}</th>`).join('')}</tr></thead><tbody>${data.rows.map(r=>`<tr data-same="${r.cells.every(c=>c===r.cells[0])}"><th scope="row">${esc(r.label)}</th>${data.options.map((o,i)=>`<td class="${o.pick?'recommended':''}">${esc(r.cells[i])}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
    el.querySelector('input').addEventListener('change',e=>el.querySelectorAll('tr[data-same="true"]').forEach(r=>{r.hidden=e.target.checked;}));
  };

  /* Work state: exceptions first; completed items folded away. */
  const states={done:['✓','Done'],active:['▶','Active'],blocked:['!','Blocked'],todo:['○','To do'],skip:['—','Skipped']};
  Kit.status = (el,data) => {
    el=elOf(el);
    data.items.forEach(i=>{if(i.cells.length!==data.stages.length || i.cells.some(s=>!states[s]))throw new Error('Kit.status: cells must match stages and contain valid states');});
    const done=data.items.filter(i=>i.cells.length && i.cells.every(s=>s==='done'));
    const itemName=i=>i.url?`<a href="${esc(i.url)}">${esc(i.name)}</a>`:esc(i.name);
    const exceptions=(waiting,title)=>{
      const items=data.items.filter(i=>i.waitingOn===waiting && i.cells.some(s=>s==='active'||s==='blocked'));
      return `<aside class="waiting ${waiting}"><h3>${title}</h3>${items.length?`<ul>${items.map(i=>`<li>${itemName(i)}${waiting==='other'?' · '+esc(i.who || 'Other'):''}${i.note?' — '+esc(i.note):''}</li>`).join('')}</ul>`:'<p class="small">None</p>'}</aside>`;
    };
    const grid=items=>`<div class="scroll"><table class="status-grid"><thead><tr><th>Item</th>${data.stages.map(s=>`<th scope="col">${esc(s)}</th>`).join('')}</tr></thead><tbody>${items.map(i=>`<tr><th scope="row">${itemName(i)}</th>${i.cells.map(s=>`<td class="state-${s}"><span aria-hidden="true">${states[s][0]}</span><span class="sr-only">${states[s][1]}</span></td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
    el.innerHTML=exceptions('you','Waiting on you')+exceptions('other','Waiting on others')+grid(data.items.filter(i=>!done.includes(i)))+`<details><summary>Done (${done.length})</summary>${grid(done)}</details>`;
  };
  Kit.beforeAfter = (el,data) => {
    const side=s=>`<h3>${esc(s.label)}</h3>${s.html!=null?String(s.html):s.img?`<img src="${esc(s.img)}" alt="${esc(s.label)}">`:`<p>${esc(s.text)}</p>`}`;
    el=elOf(el); el.innerHTML=(data.title?`<h3>${esc(data.title)}</h3>`:'')+`<div class="before-after"><section>${side(data.before)}</section><section class="after">${side(data.after)}</section></div>`+(data.unchanged?`<div class="unchanged"><h3>Did not change</h3><ul>${data.unchanged.map(s=>`<li>✓ ${esc(s)}</li>`).join('')}</ul></div>`:'');
  };
  Kit.steps = (el,data) => {
    el=elOf(el); const here=data.findIndex(s=>s.state==='active'||s.state==='blocked');
    el.innerHTML=`<ol class="steps">${data.map((s,i)=>{
      if(!states[s.state])throw new Error('Kit.steps: invalid state');
      return `<li class="state-${s.state}" ${here===i?'aria-current="step"':''}><span class="step-number">${i+1}</span><div><strong>${esc(s.title)}</strong> <span class="step-state">${states[s.state].join(' ')}</span>${here===i?'<span class="here">You are here</span>':''}${s.note?`<p>${esc(s.note)}</p>`:''}${s.detail?`<details><summary>Details</summary><p>${esc(s.detail)}</p></details>`:''}</div></li>`;
    }).join('')}</ol>`;
  };

  /* Per-item decisions: DOM references avoid selectors built from arbitrary IDs. */
  Kit.review = (el,data) => {
    el=elOf(el); const prefix='review-'+ ++serial, ids=new Set();
    data.items.forEach(item=>{
      if(ids.has(String(item.id)))throw new Error('Kit.review: item IDs must be unique'); ids.add(String(item.id));
      if(!item.choices.length || new Set(item.choices.map(c=>String(c.value))).size!==item.choices.length)throw new Error('Kit.review: choices must be nonempty and unique');
      if(item.default!=null && !item.choices.some(c=>c.value===item.default && !(item.disabled||[]).includes(c.value)))throw new Error('Kit.review: default must be an enabled choice');
    });
    el.innerHTML=`<div class="review-cards">${data.items.map((item,i)=>`<section class="review-card ${item.img?'has-image':''}">${item.img?`<img src="${esc(item.img)}" alt="${esc(item.title)} preview">`:''}<div><h3>${esc(item.title)}</h3><p class="small">${esc(item.subtitle)}</p><ul class="evidence">${(item.evidence||[]).map(e=>`<li class="${e.ok?'good':'bad'}">${e.ok?'✓':'✗'} ${esc(e.text)}</li>`).join('')}</ul><details class="review-note"><summary>+ note</summary><label>Note for ${esc(item.title)}<textarea rows="2"></textarea></label></details></div><div class="choices">${item.choices.map(c=>`<label class="${item.default!=null && c.value===item.default?'selected':''}"><input type="radio" name="${prefix}-${i}" value="${esc(c.value)}" ${item.default!=null && c.value===item.default?'checked':''} ${(item.disabled||[]).includes(c.value)?'disabled':''}> ${esc(c.label)}${item.default!=null && c.value===item.default?' <span class="rec">Recommended</span>':''}<small>${esc(c.hint)}</small></label>`).join('')}</div></section>`).join('')}</div>${data.oneAtATime?'<nav class="review-nav" aria-label="Review items"><button type="button" data-prev>Prev</button><span aria-live="polite"></span><button type="button" data-next>Next</button></nav>':''}<footer class="decide review-footer"><form><div class="review-total" aria-live="polite"></div><label class="review-comment">Anything else? (optional)<textarea rows="2" data-comment></textarea></label><button type="button" data-cancel>Cancel (change nothing)</button><button type="submit" class="primary">Apply choices</button><output hidden></output></form></footer>`;
    const cards=Array.from(el.querySelectorAll('.review-card')), total=el.querySelector('.review-total'), apply=el.querySelector('button[type=submit]');
    const weighted=data.items.some(i=>i.choices.some(c=>c.weight!=null));
    const refresh=()=>{
      let sum=0, missing=0;
      cards.forEach((card,i)=>{
        const chosen=card.querySelector('input:checked');
        card.querySelectorAll('.choices label').forEach(l=>l.classList.toggle('selected',l.querySelector('input').checked));
        if(!chosen){missing++;return;}
        const c=data.items[i].choices.find(c=>String(c.value)===chosen.value); if(c.weight!=null)sum+=finite(c.weight);
      });
      total.hidden=!weighted && !missing;
      apply.disabled=missing>0;
      // Named formatters are explicit window functions; never evaluate a string.
      const formatter=typeof data.totalLabel==='string' && Object.prototype.hasOwnProperty.call(window,data.totalLabel) && typeof window[data.totalLabel]==='function' ? window[data.totalLabel] : null;
      total.textContent=(weighted?(formatter?String(formatter(sum)):'Total: '+fmt(sum)+(data.unit||'')):'')+(missing?(weighted?' · ':'')+'Picks needed: '+missing:'');
    };
    el.addEventListener('change',refresh); refresh();
    const send=payload=>{
      if(!post('complete',payload)){const out=el.querySelector('output'); out.hidden=false;out.textContent=JSON.stringify(payload);}
    };
    // General comment, separate from the per-card notes; sent with both apply and cancel.
    const comment=()=>el.querySelector('.review-footer textarea[data-comment]').value.trim();
    el.querySelector('form').addEventListener('submit',e=>{
      e.preventDefault(); if(apply.disabled)return;
      const decisions=Object.create(null),notes=Object.create(null);
      cards.forEach((card,i)=>{decisions[data.items[i].id]=card.querySelector('input:checked').value;notes[data.items[i].id]=card.querySelector('textarea').value.trim();});
      const labels=Object.create(null),titles=Object.create(null);
      data.items.forEach(item=>{titles[item.id]=String(item.title==null?'':item.title);const c=item.choices.find(c=>String(c.value)===decisions[item.id]);labels[item.id]=String(c&&c.label!=null?c.label:decisions[item.id]);});
      send({action:'apply',decisions,notes,comment:comment(),labels,titles});
    });
    el.querySelector('[data-cancel]').addEventListener('click',()=>send({action:'cancel',decisions:{},notes:{},comment:comment(),labels:{},titles:{}}));
    if(data.oneAtATime){let index=0; const nav=el.querySelector('.review-nav');
      const show=()=>{cards.forEach((c,i)=>{c.hidden=i!==index;});nav.querySelector('span').textContent=cards.length?`Item ${index+1} of ${cards.length}`:'Item 0 of 0';nav.querySelector('[data-prev]').disabled=index===0;nav.querySelector('[data-next]').disabled=index>=cards.length-1;};
      nav.querySelector('[data-prev]').addEventListener('click',()=>{index--;show();});
      nav.querySelector('[data-next]').addEventListener('click',()=>{index++;show();});show();
    }
  };

  /* Feedback: approve / request changes with a comment, optional per-section comments. Posts one final `complete`. */
  Kit.feedback = (el,data={}) => {
    el=elOf(el); const labels={approve:data.approve||'Approve',changes:data.changes||'Request changes'};
    const sectionBoxes=[];
    document.querySelectorAll('.section-comment').forEach(n=>n.remove()); // a second call must not duplicate them
    if(data.sections){
      document.querySelectorAll('main h2').forEach((h,i)=>{
        const name=(h.textContent||'').trim()||('Section '+(i+1)), wrap=document.createElement('div'); wrap.className='section-comment';
        wrap.innerHTML=`<button type="button" class="comment-toggle" aria-expanded="false">+ comment</button><textarea rows="2" hidden aria-label="${esc('Comment on '+name)}" placeholder="Comment on this section"></textarea>`;
        const btn=wrap.querySelector('button'), box=wrap.querySelector('textarea');
        btn.addEventListener('click',()=>{box.hidden=!box.hidden;btn.setAttribute('aria-expanded',String(!box.hidden));if(!box.hidden)box.focus();});
        h.insertAdjacentElement('afterend',wrap); sectionBoxes.push([name,box]);
      });
    }
    el.innerHTML=`<div class="decide feedback"><form><input type="text" name="comment" aria-label="Comment" placeholder="${esc(data.placeholder||'Comment (required to request changes)')}"><button type="button" data-changes>${esc(labels.changes)}</button><button type="submit" class="primary">${esc(labels.approve)}</button><output hidden></output></form></div>`;
    const form=el.querySelector('form'), input=form.querySelector('input'), out=form.querySelector('output');
    const send=action=>{
      const comments=Object.create(null); sectionBoxes.forEach(([name,box])=>{const t=box.value.trim(); if(t)comments[name]=t;});
      const comment=input.value.trim();
      if(action==='changes' && !comment && !Object.keys(comments).length){out.hidden=false;out.textContent='Add a comment saying what to change.';input.focus();return;}
      const payload={action,comment,comments};
      form.querySelectorAll('button,input').forEach(n=>{n.disabled=true;}); sectionBoxes.forEach(([,box])=>{box.disabled=true;});
      out.hidden=false; out.textContent=post('complete',payload)?'Sent.':JSON.stringify(payload);
    };
    form.addEventListener('submit',e=>{e.preventDefault();send('approve');});
    form.querySelector('[data-changes]').addEventListener('click',()=>send('changes'));
  };

  /* Reply: a read-only page's way to send free text back to the session that opened it. Posts one `complete` with {action:'reply',comment}. */
  Kit.reply = (el,data={}) => {
    el=elOf(el);
    el.innerHTML=`<div class="decide reply"><form><textarea rows="2" aria-label="Reply" placeholder="${esc(data.placeholder||'Reply to this session')}"></textarea><button type="submit" class="primary">${esc(data.label||'Send')}</button><output hidden></output></form></div>`;
    const form=el.querySelector('form'), box=form.querySelector('textarea'), out=form.querySelector('output');
    let sent=false;
    form.addEventListener('submit',e=>{
      e.preventDefault(); if(sent)return;
      const comment=box.value.trim();
      if(!comment){out.hidden=false;out.textContent='Write a reply before sending.';box.focus();return;}
      sent=true; const payload={action:'reply',comment};
      form.querySelectorAll('button,textarea').forEach(n=>{n.disabled=true;});
      out.hidden=false; out.textContent=post('complete',payload)?'Sent.':JSON.stringify(payload);
    });
  };

  /* Glossary: immediate CSS tooltips on hover. Terms are NOT made tabbable: WKWebView focuses a tabbable element when the window activates and scrolls the page to it. */
  /* Turns: a page's earlier turns (from turns/turns.js, written by open.sh), newest first. An answered turn
     opens in place: the reader's decision and note verbatim, the page as they saw it (view-only: a click inside
     must not answer this tab), and what happened next. Unanswered versions collapse into one row. */
  Kit.turns = (el, turns = window.TURNS || []) => {
    el = elOf(el); const list = (Array.isArray(turns) ? turns : []).slice().sort((a,b)=>b.n-a.n);
    if (!list.length) { el.hidden = true; el.innerHTML = ''; return; }
    el.hidden = false;
    const when = iso => { const d = new Date(iso); if (isNaN(d)) return ''; const now = new Date(), hm = d.toTimeString().slice(0,5);
      return d.toDateString() === now.toDateString() ? hm : d.toLocaleDateString('en-US',{month:'short',day:'numeric'}) + ' ' + hm; };
    const answered = t => t.status === 'completed';
    const hasNote = t => Object.values(t.notes || {}).some(v => String(v).trim()) || String(t.comment || '').trim();
    const picked = t => { const ids = Object.keys(t.decisions || {});
      if (!ids.length) return t.action === 'reply' ? 'you replied' : t.action ? 'you chose ' + t.action : 'you answered';
      return 'you picked ' + ids.map(id => (t.labels || {})[id] || t.decisions[id]).join(' · '); };
    const nowSince = (document.getElementById('since') || {}).textContent || '';
    const newer = new Map(); list.forEach((t,i) => newer.set(t.n, i ? list[i-1] : null));
    const row = t => { const next = newer.get(t.n), nextText = (next ? next.since : nowSince.replace(/\s+/g,' ').trim()) || 'Nothing yet.';
      const ids = Object.keys(t.decisions || {});
      return `<details class="turn" id="turn-${esc(t.n)}"><summary><span class="turn-when">${esc(when(t.openedAt))}</span><span><span class="turn-title">${esc(t.title || 'Untitled page')}</span><span class="turn-pick">${esc(picked(t))}${hasNote(t) ? ' · with a note' : ''}</span></span><span class="turn-chev" aria-hidden="true">▸</span></summary>
<div class="turn-body">${ids.map(id => `<div class="turn-row"><span class="turn-lbl">${esc((t.titles || {})[id] || id)}</span>${esc((t.labels || {})[id] || t.decisions[id])}</div>`).join('')}
${Object.entries(t.notes || {}).filter(([,v]) => String(v).trim()).map(([id,v]) => `<div class="turn-row"><span class="turn-lbl">Your note${ids.length > 1 ? ' (' + esc((t.titles || {})[id] || id) + ')' : ''}</span><span class="turn-note">${esc(v)}</span></div>`).join('')}
${String(t.comment || '').trim() ? `<div class="turn-row"><span class="turn-lbl">Your comment</span><span class="turn-note">${esc(t.comment)}</span></div>` : ''}
${t.page ? `<div class="turn-scroll"><iframe class="turn-frame" src="${esc(t.page)}" tabindex="-1" inert title="${esc(t.title)} as you saw it"></iframe></div>` : '<div class="turn-row"><span class="turn-lbl">The page</span>Not kept: it was shown before page history started.</div>'}
<div class="turn-next"><span class="turn-lbl">What happened next</span>${esc(nextText)}${next && answered(next) ? ` <a href="#turn-${esc(next.n)}" data-open-turn="${esc(next.n)}">open that turn</a>` : ''}</div></div></details>`; };
    const open = list.filter(answered), rest = list.filter(t => !answered(t));
    el.innerHTML = `<h2>Earlier turns</h2>${open.map(row).join('')}${rest.length ? `<details class="turn muted"><summary><span class="turn-when"></span><span><span class="turn-title">${rest.length} version${rest.length > 1 ? 's' : ''} without an answer</span><span class="turn-pick">replaced or closed before you answered</span></span><span class="turn-chev" aria-hidden="true">▸</span></summary><div class="turn-body">${rest.map(t => `<div class="turn-row"><span class="turn-lbl">${esc(when(t.openedAt))}</span>${esc(t.title || 'Untitled page')}</div>`).join('')}</div></details>` : ''}`;
    el.addEventListener('click', e => { const a = e.target.closest('[data-open-turn]'); if (!a) return; e.preventDefault();
      const d = el.querySelector('#turn-' + Number(a.dataset.openTurn)); if (d) { d.open = true; d.scrollIntoView({block:'start'}); } });
  };

  Kit.glossary = (el,data) => {
    el=elOf(el); el.innerHTML=`<dl class="glossary">${Object.entries(data).map(([term,definition])=>`<dt>${esc(term)}</dt><dd>${esc(definition)}</dd>`).join('')}</dl>`;
    document.querySelectorAll('dfn[data-term], abbr').forEach(node=>{
      const term=node.dataset.term || node.dataset.kitTerm || node.textContent.trim();
      if(!Object.prototype.hasOwnProperty.call(data,term)){console.warn('Kit.glossary: undefined term: '+term);return;}
      node.dataset.kitTerm=term; node.removeAttribute('title'); node.classList.add('term');
      let tip=node.querySelector('.term-tip');
      if(!tip){tip=document.createElement('span');tip.className='term-tip';tip.id='term-'+ ++serial;tip.setAttribute('role','tooltip');node.appendChild(tip);}
      tip.textContent=data[term]; node.setAttribute('aria-describedby',tip.id);
    });
  };
  Kit.ready = () => post('ready',{});
  // Live exchanges never complete the page; only a human action should do that.
  Kit.live={
    send(data){post('event',data);},
    on(fn){const listener=e=>fn(e.detail);window.addEventListener('webview-cli:update',listener);return ()=>window.removeEventListener('webview-cli:update',listener);}
  };
  window.Kit=Kit;

  /* Only same-page anchors and HTTP(S) navigation are permitted. */
  document.addEventListener('click',e=>{
    const target=e.target.nodeType===1?e.target:e.target.parentElement;
    const a=target && target.closest('a[href]'); if(!a)return;
    const href=a.getAttribute('href').trim();
    if(href.startsWith('#'))return;
    if(/^https?:\/\//i.test(href)){
      if(post('openExternal',{url:a.href}))e.preventDefault();
    }else e.preventDefault();
  });
  const theme=()=>{
    const h=location.hash.slice(1);
    if(h==='dark'||h==='light')document.documentElement.dataset.theme=h;
    else delete document.documentElement.dataset.theme;
  };
  theme(); window.addEventListener('hashchange',theme);
}());
