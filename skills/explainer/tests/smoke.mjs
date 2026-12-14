// No browser, network, packages, or layout engine required.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createRequire} from 'node:module';
import {fileURLToPath, pathToFileURL} from 'node:url';
const require = createRequire(import.meta.url);
const {JSDOM, VirtualConsole, ResourceLoader} = require('jsdom'); // repo devDependency: run `npm ci` at the repo root
const root = new URL('../assets/', import.meta.url);
const html = await readFile(new URL('gallery.html', root), 'utf8');
const source = await readFile(new URL('kit.js', root), 'utf8');
const css = await readFile(new URL('kit.css', root), 'utf8');
const starter = await readFile(new URL('starter.html', root), 'utf8');
const expected = ['kpis','flow','bars','line','timeline','options','table','waterfall','ledger','matrix','status','beforeAfter','steps','review','feedback','reply','turns','glossary','live','ready'];
let checks = 0;
const check = (condition, label) => {assert.ok(condition,label); checks++;};
class OfflineResources extends ResourceLoader {
  fetch(url) {
    if (url === new URL('kit.js',root).href) return Promise.resolve(Buffer.from(source));
    if (url === new URL('kit.css',root).href) return Promise.resolve(Buffer.from(css));
    // Kit.turns frames archived pages, and pages load turns/turns.js when a reopen has archived one: stub both.
    if (url.startsWith(root.href) && /(\.html|\/turns\/turns\.js)$/.test(url)) {const p=Promise.resolve(Buffer.from(''));p.abort=()=>{};return p;}
    throw new Error('Unexpected resource: ' + url);
  }
}
async function load(bridge) {
  const errors=[], warnings=[], messages=[];
  const vc=new VirtualConsole();
  vc.on('jsdomError',e=>{
    // jsdom's legacy CSS parser does not understand some modern CSS rules.
    if(e.type==='css parsing' || e.type==='css-parsing' || /Could not parse CSS stylesheet/.test(e.message))return;
    errors.push(e);
  });
  vc.on('warn',s=>warnings.push(s)); vc.on('error',s=>errors.push(s));
  const dom=new JSDOM(html,{
    url:new URL('gallery.html',root).href,runScripts:'dangerously',resources:new OfflineResources(),virtualConsole:vc,
    beforeParse(w){
      w.ResizeObserver=class {observe(){} disconnect(){}};
      if(bridge)w.webkit={messageHandlers:Object.fromEntries(['ready','complete','openExternal','event'].map(name=>[name,{postMessage:body=>messages.push({name,body})}]))};
      w.addEventListener('error',e=>errors.push(e.error || e.message));
    }
  });
  await new Promise(resolve=>dom.window.addEventListener('load',resolve,{once:true}));
  return {dom,w:dom.window,d:dom.window.document,errors,warnings,messages};
}
const fixture=d=>{const el=d.createElement('div');d.body.appendChild(el);return el;};
const click=(w,d,href)=>{
  const a=d.createElement('a');a.setAttribute('href',href);a.innerHTML='<span>link</span>';d.body.appendChild(a);
  const e=new w.MouseEvent('click',{bubbles:true,cancelable:true});a.firstChild.dispatchEvent(e);a.remove();return e;
};
const submit=(w,el)=>el.querySelector('form').dispatchEvent(new w.Event('submit',{bubbles:true,cancelable:true}));
const payload=el=>JSON.parse(el.querySelector('output').textContent);
const plain=v=>JSON.parse(JSON.stringify(v));
for(const bridge of [false,true]){
  const {dom,w,d,errors,warnings,messages}=await load(bridge), K=w.Kit;
  check(errors.length===0,`gallery has no errors (${bridge?'webview':'browser'}): ${errors}`);
  assert.deepEqual(Object.keys(K).sort(),expected.slice().sort()); checks++;
  for(const name of expected.filter(n=>!['ready','live'].includes(n)))check(d.querySelector(`[data-component="${name}"]`).innerHTML.trim().length>0,`${name} renders`);
  check(warnings.length===0,'gallery has no undefined glossary terms');
  check(K.ready()===bridge,'ready returns bridge availability');
  if(bridge)check(messages.some(m=>m.name==='ready'),'ready bridge message');

  const completedBefore=messages.filter(m=>m.name==='complete').length;
  const received=[];
  const unsubscribe=K.live.on(data=>received.push(plain(data)));
  for(const detail of [{x:1},null,['日本語'],true,17,'text']) {
    w.dispatchEvent(new w.CustomEvent('webview-cli:update',{detail}));
    assert.deepEqual(received.at(-1),detail);checks++;
    K.live.send(detail);
    if(bridge)assert.deepEqual(plain(messages.at(-1)),{name:'event',body:detail});
  }
  unsubscribe();
  w.dispatchEvent(new w.CustomEvent('webview-cli:update',{detail:'ignored'}));
  check(received.length===6,'live unsubscribe');
  check(messages.filter(m=>m.name==='complete').length===completedBefore,'live never completes');
  d.getElementById('live-send').click();
  if(bridge)assert.deepEqual(plain(messages.at(-1)),{name:'event',body:{ping:1}});
  check(d.getElementById('live-output').textContent==='"ignored"','gallery displays live update');

  // Text and attribute injection across all renderers; html is the explicit opt-in.
  const evil='<script>window.pwned=1</script><img src=x onerror="window.pwned=1">';
  const fixtures=[
    ['kpis',[{v:evil,l:evil,d:evil,c:evil}]],
    ['flow',{nodes:[evil,'Safe'],edges:[evil]}],
    ['bars',[{l:evil,v:1,unit:evil}]],
    ['line',{x:[evil,'Dec'],unit:evil,band:{lo:0,hi:2,label:evil},events:[{i:0,label:evil}],note:{i:1,t:evil},series:[{n:evil,v:[1,2],hi:true}]}],
    ['timeline',[{t:evil,h:evil,s:evil,k:evil}]],
    ['options',[{n:evil,tag:evil,rows:[[evil,evil]]}]],
    ['table',{head:[evil,'Number'],rows:[[evil,3]],num:[1],total:true}],
    ['waterfall',{unit:' GB',start:{label:evil,value:10},steps:[{label:evil,value:-2,note:evil}],end:{label:evil,value:8}}],
    ['ledger',{rows:[{date:evil,item:evil,ref:evil,refUrl:'https://example.com/" onclick="oops',amount:3}],expectTotal:3}],
    ['matrix',{options:[{name:evil}],rows:[{label:evil,cells:[evil]}]}],
    ['status',{stages:[evil],items:[{name:evil,cells:['active'],waitingOn:'you',note:evil}]}],
    ['beforeAfter',{title:evil,before:{label:evil,text:evil},after:{label:evil,text:evil},unchanged:[evil]}],
    ['steps',[{title:evil,state:'blocked',note:evil,detail:evil}]],
    ['review',{items:[{id:'quote"[]__proto__',title:evil,subtitle:evil,evidence:[{ok:false,text:evil}],choices:[{value:evil,label:evil,hint:evil}],default:evil}]}],
    ['glossary',{Security:evil}]
  ];
  for(const [name,data] of fixtures){const el=fixture(d);K[name](el,data);check(el.textContent.includes('<script>'),name+' escapes strings');check(!el.querySelector('script,img[onerror],[onclick]'),name+' prevents injected elements and attributes');}
  check(!w.pwned,'no injected code executed');
  const rich=fixture(d);K.beforeAfter(rich,{before:{label:'Old',html:'<b>trusted</b>'},after:{label:'New',text:'safe'}});check(!!rich.querySelector('b'),'explicit html renders markup');

  const wf=fixture(d);
  const water={unit:' GB',start:{label:'Start',value:10},steps:[{label:'Increase',value:3},{label:'Decrease',value:-1}],end:{label:'End',value:99}};
  K.waterfall(wf,water);check(wf.textContent.includes('Does not tie out: start + steps = 12 GB, end = 99 GB'),'waterfall flags mismatch');check(!!wf.querySelector('svg rect'),'mismatch still draws chart');
  water.end.value=12.004;K.waterfall(wf,water);check(!wf.querySelector('[role=alert]'),'waterfall tolerance');
  const ledger=fixture(d);K.ledger(ledger,{rows:[{date:'Today',item:'Refund',amount:-4},{date:'Today',item:'Payment',amount:10}],expectTotal:7});
  check(!!ledger.querySelector('[role=alert]'),'ledger flags mismatch');check(ledger.querySelector('tfoot').textContent.includes('6'),'ledger recomputes total');
  const table=fixture(d);K.table(table,{head:['Source','Cost'],rows:[['A','1,200'],['B',-200]],num:[1],total:true});check(table.querySelector('tfoot .n').textContent==='1,000','table sums numeric columns');

  const matrix=d.getElementById('matrix'), toggle=matrix.querySelector('input'); toggle.checked=true;toggle.dispatchEvent(new w.Event('change'));
  check(matrix.querySelector('tr[data-same=true]').hidden,'matrix hides identical rows');check(!matrix.querySelector('tr[data-same=false]').hidden,'matrix keeps differences');toggle.checked=false;toggle.dispatchEvent(new w.Event('change'));check(!matrix.querySelector('tr[data-same=true]').hidden,'matrix restores rows');
  assert.throws(()=>K.matrix(fixture(d),{options:Array.from({length:6},()=>({name:'x'})),rows:[]}),/at most 5/);checks++;
  const status=d.getElementById('status');check(status.querySelector('.waiting.you').textContent.includes('Roadside'),'you exception');check(status.querySelector('.waiting.other').textContent.includes('Alex'),'other exception includes owner');check(status.querySelector('details summary').textContent==='Done (1)' && !status.querySelector('details').open,'done items collapsed');check(status.querySelectorAll('.sr-only').length===12,'all status cells have text');
  check(d.querySelector('#steps [aria-current=step]').textContent.includes('Review each item'),'first active step marker');

  const review=d.getElementById('review'), cards=review.querySelectorAll('.review-card');
  check(cards[1].hidden,'one-at-a-time starts at first card');review.querySelector('[data-next]').click();check(cards[0].hidden && !cards[1].hidden,'next card');check(review.querySelector('.review-nav span').textContent==='Item 2 of 2','counter updates');review.querySelector('[data-prev]').click();
  check(cards[0].querySelector('input[value=remove]').checked && cards[0].querySelector('.rec').textContent==='Recommended','default remains checked and recommended');
  check(!review.querySelector('button[type=submit]').disabled,'defaults allow Apply immediately');
  const keep=cards[0].querySelector('input[value="keep-one"]');keep.checked=true;keep.dispatchEvent(new w.Event('change',{bubbles:true}));cards[0].querySelector('textarea').value='  Keep offline for travel  ';review.querySelector('textarea[data-comment]').value='  Do the SSD check first  ';
  check(review.querySelector('.review-total').textContent==='Will free 37.0 GB','weighted running total updates');check(cards[1].querySelector('input[value=remove]').disabled,'disabled action');
  submit(w,review);
  const applied=bridge?plain(messages.filter(m=>m.name==='complete').at(-1).body):payload(review);
  assert.deepEqual(applied,{action:'apply',decisions:{roadside:'keep-one',bouldering:'keep'},notes:{roadside:'Keep offline for travel',bouldering:''},comment:'Do the SSD check first',labels:{roadside:'Keep one local copy',bouldering:'Leave as is'},titles:{roadside:'DSCF1564.MOV',bouldering:'DSCF1576.MOV'}});checks++;
  review.querySelector('[data-cancel]').click();assert.deepEqual(bridge?plain(messages.filter(m=>m.name==='complete').at(-1).body):payload(review),{action:'cancel',decisions:{},notes:{},comment:'Do the SSD check first',labels:{},titles:{}});checks++;
  review.querySelector('textarea[data-comment]').value='   ';review.querySelector('[data-cancel]').click();check((bridge?plain(messages.filter(m=>m.name==='complete').at(-1).body):payload(review)).comment==='','blank review comment sends empty string');
  const unweighted=fixture(d);K.review(unweighted,{items:[{id:'__proto__',title:'Unweighted',default:'keep',choices:[{value:'keep',label:'Keep'}]}]});check(unweighted.querySelector('.review-total').hidden,'no weights hides total');submit(w,unweighted);
  const special=bridge?plain(messages.filter(m=>m.name==='complete').at(-1).body):payload(unweighted);check(Object.hasOwn(special.decisions,'__proto__'),'arbitrary item IDs retained');
  assert.throws(()=>K.review(fixture(d),{items:[{id:'x',choices:[{value:'no'}],default:'yes'}]}),/default/);checks++;
  // Kit.turns: answered turns open in place, newest first; unanswered versions collapse into one row.
  const turns=d.getElementById('turns'), rows=turns.querySelectorAll('details.turn:not(.muted)');
  check(rows.length===2 && turns.querySelectorAll('details.turn.muted').length===1,'answered turns are rows, unanswered collapse');
  check(rows[0].id==='turn-3' && rows[1].id==='turn-1','newest first');
  check(rows[1].querySelector('summary').textContent.includes('you picked Keep one local copy · with a note'),'summary shows the pick and the note flag');
  check(rows[1].querySelector('.turn-note').textContent==='Only until the trip edit is done','note verbatim');
  check(rows[1].querySelector('iframe.turn-frame').getAttribute('src')==='starter.html','archived page in a view-only frame');
  check(rows[1].querySelector('.turn-next').textContent.includes('kept one copy as asked'),'what happened next comes from the next turn');
  const evilTurns=fixture(d);K.turns(evilTurns,[{n:1,openedAt:'x',title:'<img src=x onerror=1>',status:'completed',decisions:{a:'b'},labels:{a:'<b>B</b>'},titles:{a:'A'},notes:{a:'<b>x</b> "q"'},comment:'',since:'',page:'p.html'}]);
  check(!evilTurns.querySelector('img,b') && evilTurns.querySelector('.turn-note').textContent==='<b>x</b> "q"','turns escape titles, labels and notes');
  const none=fixture(d);K.turns(none,[]);check(none.hidden && !none.innerHTML,'no turns hides the section');
  for(const explicitNull of [true,false]){
    const gated=fixture(d), item={id:'deploy',title:'Deploy to production?',choices:[{value:'yes',label:'Deploy',weight:1},{value:'no',label:'Wait',weight:0}]};
    if(explicitNull)item.default=null;
    K.review(gated,{items:[item]});
    const apply=gated.querySelector('button[type=submit]');
    check(!gated.querySelector('input:checked'),'no default leaves nothing checked');
    check(!gated.querySelector('.rec'),'no default has no recommendation');
    check(apply.disabled && gated.querySelector('.review-total').textContent.includes('Picks needed: 1'),'pending pick disables Apply and is counted');
    const count=messages.length;submit(w,gated);
    check(messages.length===count && gated.querySelector('output').hidden,'programmatic submit cannot bypass pending pick');
    const pick=gated.querySelector('input[value=no]');pick.checked=true;pick.dispatchEvent(new w.Event('change',{bubbles:true}));
    check(!apply.disabled && !gated.querySelector('.review-total').textContent.includes('still need'),'explicit pick enables Apply');
    submit(w,gated);
    assert.deepEqual(bridge?plain(messages.filter(m=>m.name==='complete').at(-1).body):payload(gated),{action:'apply',decisions:{deploy:'no'},notes:{deploy:''},comment:'',labels:{deploy:'Wait'},titles:{deploy:'Deploy to production?'}});checks++;
  }
  const mixed=fixture(d);K.review(mixed,{oneAtATime:true,items:[
    {id:'preset',default:'keep',choices:[{value:'keep',label:'Keep'}]},
    {id:'first',default:null,choices:[{value:'yes',label:'Yes'}]},
    {id:'second',choices:[{value:'no',label:'No'}]}
  ]});
  check(mixed.querySelector('.review-total').textContent==='Picks needed: 2','unweighted footer counts all unanswered cards');
  const missingCards=mixed.querySelectorAll('.review-card');
  for(const index of [1,2]){
    const pick=missingCards[index].querySelector('input');pick.checked=true;pick.dispatchEvent(new w.Event('change',{bubbles:true}));
    check(mixed.querySelector('button[type=submit]').disabled===(index===1),'all pending picks required even on hidden cards');
  }
  check(mixed.querySelector('.review-total').hidden,'unweighted footer hides after all picks');
  assert.throws(()=>K.review(fixture(d),{items:[{id:'x',default:'no',disabled:['no'],choices:[{value:'no'}]}]}),/default/);checks++;


  const term=d.querySelector('abbr');check(term.tabIndex!==0 && term.querySelector('[role=tooltip]').textContent.includes('checksum'),'glossary tooltip, term not tabbable (avoids scroll on window focus)');
  const unknown=d.createElement('dfn');unknown.dataset.term='undefined';d.body.appendChild(unknown);K.glossary(fixture(d),{});check(warnings.some(s=>s.includes('undefined')),'undefined terms warn');
  for(const href of ['file:///tmp/other.html','relative.html','/absolute','javascript:window.pwned=1','data:text/html,test','mailto:a@example.com','//example.com','  JaVaScRiPt:1'])check(click(w,d,href).defaultPrevented,'blocked scheme '+href);
  check(!click(w,d,'#kpis').defaultPrevented,'anchor allowed');
  for(const href of ['https://example.com/a','http://example.com/b','HTTPS://example.com/c']){
    // Cancel after Kit's listener to suppress jsdom's unimplemented navigation.
    let prevented;
    const probe=e=>{prevented=e.defaultPrevented;e.preventDefault();};w.addEventListener('click',probe,{once:true});click(w,d,href);
    check(prevented===bridge,'HTTP bridge/browser behavior');if(bridge)check(messages.at(-1).name==='openExternal' && messages.at(-1).body.url.toLowerCase()===href.toLowerCase(),'openExternal payload');
  }
  w.location.hash='dark';w.dispatchEvent(new w.HashChangeEvent('hashchange'));check(d.documentElement.dataset.theme==='dark','dark hash');w.location.hash='light';w.dispatchEvent(new w.HashChangeEvent('hashchange'));check(d.documentElement.dataset.theme==='light','light hash');
  check(errors.length===0,'no runtime errors after interactions');dom.window.close();
  console.log('PASS '+(bridge?'webview bridge':'plain browser')+': components, escaping, totals, interactions, payloads, links, themes');
}
// Guards/fallbacks and adaptive chart branches without a layout engine.
const dom=new JSDOM('<div id="chart"></div>',{runScripts:'outside-only',url:pathToFileURL(fileURLToPath(root)).href});
dom.window.eval(source);
const chart=dom.window.document.getElementById('chart');
for(const width of [560,720,1100,1180]){
  Object.defineProperty(chart,'clientWidth',{configurable:true,value:width});Object.defineProperty(chart,'clientHeight',{configurable:true,value:300});
  for(const [name,data] of [
    ['flow',{nodes:['CLI starts','Load local page','Validate choice'],edges:['read inline data','show review']}],
    ['line',{x:['Jul','Aug','Sep'],series:[{n:'Available space',v:[1,1,1],hi:true},{n:'Reserve space',v:[1,1,1]}],band:{lo:0,hi:2,label:'Range'},events:[{i:1,label:'Checkpoint'}]}],
    ['waterfall',{start:{label:'Opening balance',value:-20},steps:[{label:'Refund from supplier',value:30,note:'Verified'}],end:{label:'Closing balance',value:10}}]
  ]){dom.window.Kit[name](chart,data);check(!/NaN|Infinity/.test(chart.innerHTML),name+' finite at '+width);}
}
dom.window.close();
check(starter.trimEnd().split('\n').length<=80,'starter line limit');
check(source.trimEnd().split('\n').length<=900,'JS line budget');
check(css.trimEnd().split('\n').length<=450,'CSS line budget');
console.log('PASS responsive coordinate scenarios: 560, 720, 1100, 1180px; ResizeObserver fallback');
console.log(`PASS ${checks} assertions; no runtime errors; all ${expected.length-1} render components populated.`);

// Formatted numbers and {html} cells must not break totals (review finding, 2026-12-09).
{
  const d2 = new JSDOM('<div id="t"></div><div id="w"></div>', {runScripts:'outside-only'});
  d2.window.ResizeObserver = class { observe(){} disconnect(){} };
  d2.window.eval(source);
  d2.window.Kit.table('t', {head:['a','n'], num:[1], total:true, rows:[['x','1,000.5'],['y',{html:'<b>2</b>'}]]});
  check(d2.window.document.querySelector('#t tfoot').textContent.includes('1,002.5') || d2.window.document.querySelector('#t tfoot').textContent.includes('1002.5'), 'table total parses "1,000.5" and {html} cells');
  d2.window.Kit.waterfall('w', {start:{label:'s',value:'1,000'}, steps:[{label:'+',value:'500'}], end:{label:'e',value:'1,500'}});
  check(!/does not tie out/i.test(d2.window.document.getElementById('w').textContent), 'waterfall accepts formatted strings');
  console.log('PASS formatted-number totals');
}

// Kit.feedback: changes needs a comment; approve posts one complete with section comments.
{
  const d3 = new JSDOM('<main><h2>Plan</h2><p>x</p><h2>Risks</h2><div id="f"></div></main>', {runScripts:'outside-only'});
  const sent = [];
  d3.window.webkit = {messageHandlers:{complete:{postMessage:b=>sent.push(JSON.parse(JSON.stringify(b)))}}};
  d3.window.ResizeObserver = class { observe(){} disconnect(){} };
  d3.window.eval(source);
  const doc = d3.window.document;
  d3.window.Kit.feedback('f', {sections:true});
  check(doc.querySelectorAll('.section-comment').length===2, 'feedback adds a comment box under each h2');
  doc.querySelector('[data-changes]').click();
  check(sent.length===0 && /comment/i.test(doc.querySelector('#f output').textContent), 'request changes without a comment is refused');
  const box = doc.querySelectorAll('.section-comment textarea')[1]; box.value = 'too optimistic';
  doc.querySelector('#f input').value = 'ship it';
  doc.querySelector('#f form').dispatchEvent(new d3.window.Event('submit', {cancelable:true}));
  check(sent.length===1 && sent[0].action==='approve' && sent[0].comment==='ship it' && sent[0].comments.Risks==='too optimistic' && !('Plan' in sent[0].comments), 'approve posts comment and section comments once');
  check(doc.querySelector('#f button.primary').disabled, 'controls lock after sending');
  console.log('PASS feedback bar');
}

// A second Kit.feedback call must not duplicate the section comment boxes (review finding F9).
{
  const d4 = new JSDOM('<main><h2>A</h2><h2>B</h2><div id="f"></div></main>', {runScripts:'outside-only'});
  d4.window.ResizeObserver = class { observe(){} disconnect(){} };
  d4.window.eval(source);
  d4.window.Kit.feedback('f', {sections:true}); d4.window.Kit.feedback('f', {sections:true});
  check(d4.window.document.querySelectorAll('.section-comment').length===2, 'second feedback call keeps one box per h2');
  console.log('PASS feedback re-render');
}

// Kit.reply: empty send is refused; a reply completes once with {action:'reply', comment}.
{
  const d5 = new JSDOM('<main><div id="r"></div></main>', {runScripts:'outside-only'});
  const sent = [];
  d5.window.webkit = {messageHandlers:{complete:{postMessage:b=>sent.push(JSON.parse(JSON.stringify(b)))}}};
  d5.window.ResizeObserver = class { observe(){} disconnect(){} };
  d5.window.eval(source);
  const doc = d5.window.document, submitReply = () => doc.querySelector('#r form').dispatchEvent(new d5.window.Event('submit', {cancelable:true}));
  d5.window.Kit.reply('r', {placeholder:'Ask <b>me</b>', label:'Reply'});
  check(doc.querySelector('#r textarea').placeholder==='Ask <b>me</b>' && doc.querySelector('#r button.primary').textContent==='Reply', 'reply placeholder and label are overridable and escaped');
  doc.querySelector('#r textarea').value = '   ';
  submitReply();
  check(sent.length===0 && !doc.querySelector('#r output').hidden && /reply/i.test(doc.querySelector('#r output').textContent), 'empty reply is refused inline');
  doc.querySelector('#r textarea').value = '  Also check the SSD  ';
  submitReply(); submitReply();
  assert.deepEqual(sent, [{action:'reply', comment:'Also check the SSD'}]); checks++;
  check(doc.querySelector('#r button.primary').disabled && doc.querySelector('#r textarea').disabled, 'reply locks after sending');
  const d6 = new JSDOM('<div id="r"></div>', {runScripts:'outside-only'});
  d6.window.ResizeObserver = class { observe(){} disconnect(){} }; d6.window.eval(source); d6.window.Kit.reply('r');
  check(d6.window.document.querySelector('#r textarea').placeholder==='Reply to this session' && d6.window.document.querySelector('#r button.primary').textContent==='Send', 'reply defaults');
  console.log('PASS reply bar');
  // Inside a frame (an archived page shown by Kit.turns) the kit must never post to the live tab.
  const d7 = new JSDOM('<iframe></iframe>', {runScripts:'dangerously'});
  const fw = d7.window.document.querySelector('iframe').contentWindow, framedMsgs=[];
  fw.ResizeObserver = class { observe(){} disconnect(){} };
  fw.webkit = {messageHandlers:Object.fromEntries(['ready','complete'].map(n=>[n,{postMessage:b=>framedMsgs.push(n)}]))};
  fw.eval(source); fw.document.body.innerHTML='<div id="r"></div>'; fw.Kit.reply('r'); fw.Kit.ready();
  fw.document.querySelector('#r textarea').value='hi'; fw.document.querySelector('#r form').dispatchEvent(new fw.Event('submit',{cancelable:true}));
  check(framedMsgs.length===0, 'a framed page posts nothing');
  console.log('PASS framed page is inert');
}

{
  // SKILL.md's Kit cheat sheet must stay true to kit.js: every name exists, and the block runs as written.
  const skill = await readFile(new URL('../SKILL.md', import.meta.url), 'utf8');
  const section = skill.split(/^## Kit cheat sheet/m)[1]?.split(/^## /m)[0] || '';
  const block = (section.match(/```js\n([\s\S]*?)```/) || [])[1] || '';
  check(block.length > 0, 'SKILL.md has a Kit cheat sheet js block');
  const names = [...new Set([...section.matchAll(/Kit\.(\w+)/g)].map(m=>m[1]))];
  const errors = [], warnings = [], vc = new VirtualConsole();
  vc.on('jsdomError', e=>errors.push(e)); vc.on('warn', s=>warnings.push(s)); vc.on('error', s=>errors.push(s));
  const ids = [...new Set([...block.matchAll(/Kit\.\w+\('([\w-]+)'/g)].map(m=>m[1]))];
  const dom = new JSDOM(`<main><h2>Heading</h2>${ids.map(id=>`<div id="${id}"></div>`).join('')}<dfn data-term="p95">p95</dfn></main>`, {runScripts:'outside-only', virtualConsole:vc});
  dom.window.ResizeObserver = class { observe(){} disconnect(){} };
  dom.window.eval(source);
  const K = dom.window.Kit;
  for (const name of names) check(typeof K[name] === 'function', `cheat sheet Kit.${name} exists in kit.js`);
  dom.window.eval(block);
  check(errors.length === 0 && warnings.length === 0, `cheat sheet runs cleanly: ${errors} ${warnings}`);
  for (const id of ids) check(dom.window.document.getElementById(id).innerHTML.trim().length > 0, `cheat sheet renders #${id}`);
  console.log(`PASS cheat sheet (${names.length} names, ${ids.length} components)`);
}
