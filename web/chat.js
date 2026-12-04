/* chat.js - the Ask Spectre screen: threads of questions about one result, and the evidence panel.
   Only the serialised Result (askPayload, from app.js) is ever sent to /ask: never t, y or phase.
   Every figure shown in an answer is read from that same Result, not from the answer text. */
"use strict"; // keeps the functions below inside this block, so they cannot replace app.js globals
{
const THREAD_KEY="spectre.threads.v1";
const threads=[];          // {id, title, diaryLabel, messages:[...]}, newest first
let activeThread=null,busy=false,evTab="fold";
/* message id -> the full Result the answer was about. Memory only: it holds the diary, which is
   needed to redraw the fold and is never written to the thread store. */
const liveResults=new Map();
const uid=()=>Date.now().toString(36)+Math.floor(Math.random()*1e6).toString(36);

try{const s=JSON.parse(localStorage.getItem(THREAD_KEY)||"null");
  if(s&&Array.isArray(s.threads))s.threads.forEach(t=>{if(t&&t.id&&Array.isArray(t.messages))threads.push(t)})}catch(e){}
function saveThreads(){try{localStorage.setItem(THREAD_KEY,JSON.stringify({threads}))}catch(e){}}

const STATUS_NAME={certified:"Certified",provisional:"Provisional",building:"Building",not_significant:"Not significant",rejected:"Rejected"};
const VERDICT={pass:"passed",note:"noted",fail:"failed"};
const thread=()=>threads.find(t=>t.id===activeThread)||null;
const lastBot=t=>{if(!t)return null;for(let i=t.messages.length-1;i>=0;i--){const m=t.messages[i];if(m.role==="bot"&&m.payload)return m}return null};
const mk=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e};
const unreachable=m=>/could not be reached|answered (404|405|501)/.test(m);

/* the referee check an answer rests on: the failed one for a rejected result, else the one the question is about */
function checkLine(q,p){
  if(HIDE_REFEREE.has(p.status))return p.status==="building"?"referee not run yet: too little diary":"referee: nothing to test, no cycle found";
  let name=null;
  if(p.status==="rejected"){const f=p.referee.find(c=>c.verdict==="fail");if(f)name=f.name}
  if(!name){const s=q.toLowerCase();
    name=/gap|window function|alias/.test(s)?"window_function":/harmonic|second cycle|half/.test(s)?"harmonics"
      :/week|sunday|weekday|habit/.test(s)?"weekday":/confirm|rule out|kill|hold|stab|robust/.test(s)?"stability":"permutation"}
  const c=p.referee.find(x=>x.name===name)||p.referee[0];
  if(!c)return "no referee checks in this result";
  return `referee check ${p.referee.indexOf(c)+1} of ${p.referee.length}, ${REF_TITLE[c.name]||c.name}: ${VERDICT[c.verdict]||c.verdict}`;
}
/* key figures, all fields of the Result. A provisional candidate is never one of them. */
function figures(p){
  const n=[String(p.n_entries),"entries"],span=[Math.round(p.span_days)+" d","covered"];
  if(p.status==="certified"&&p.period_days!=null)return[[p.period_days.toFixed(1)+" d","recovered period"],[fmtFap(p.fap),"false-alarm probability"],n];
  if(p.status==="building")return[n,span];
  return[[fmtFap(p.fap),"false-alarm probability"],n,span];
}
function splitAnswer(text){
  const m=text.match(/^[\s\S]*?[.!?](?=\s|$)/),lede=(m?m[0]:text).trim();
  return[lede,text.slice(m?m[0].length:text.length).trim()];
}

function botNode(m){
  if(m.error){const d=mk("div","m bot err");d.appendChild(mk("p",null,m.error));return d}
  const d=mk("div","m bot"),[lede,rest]=splitAnswer(m.answer),p=m.payload;
  d.appendChild(mk("p","lede",lede));
  const figs=mk("div","figs");
  figures(p).forEach(([v,l])=>{const f=mk("div");f.append(mk("b","n",v),mk("span",null,l));figs.appendChild(f)});
  d.appendChild(figs);
  if(rest)d.appendChild(mk("p",null,rest));
  d.appendChild(mk("p","msrc",[`${STATUS_NAME[p.status]||p.status} result`,m.label,
    `${p.n_entries} entries over ${Math.round(p.span_days)} days`,checkLine(m.q||"",p),
    m.source==="model"?"model answer":"offline summary, not written by a model"].join(" · ")));
  return d;
}
function renderMessages(){
  const box=$("chatMsgs"),t=thread();box.replaceChildren();
  if(!t||!t.messages.length){
    const r=state.result;
    box.appendChild(mk("p","empty",r?`Ask about ${r.label||"the diary that is open"}. Answers are built from its result object only.`
      :"Open a diary or a patient first, then ask about its result."));}
  else t.messages.forEach(m=>box.appendChild(m.role==="user"?mk("div","m user",m.text):botNode(m)));
  if(busy){const d=mk("div","m bot pending");d.appendChild(mk("p",null,"Thinking…"));box.appendChild(d)}
  box.scrollTop=box.scrollHeight;
}
function renderOffline(){
  const lb=lastBot(thread()),n=$("chatOffline");
  if(lb&&lb.source==="model"){n.hidden=true;return}
  n.hidden=false;
  if(lb&&lb.payload.status!=="certified")
    n.textContent="Offline mode: this result is not certified, so the answer is a fixed statement built from the result object. No language model is used for it.";
  else n.textContent="Offline mode: answers are built from the result object, not from a language model. The figures come from the engine. Add an API key for free-form questions."
    +(lb&&lb.notice&&!/no model key/i.test(lb.notice)?" "+lb.notice:"");
}
function renderThreads(){
  const box=$("threadList");box.replaceChildren();
  threads.forEach(t=>{const b=mk("button");b.type="button";b.append(t.title);
    b.appendChild(mk("em",null,`${t.diaryLabel} · ${t.messages.length} ${t.messages.length===1?"message":"messages"}`));
    if(t.id===activeThread)b.setAttribute("aria-current","true");
    b.addEventListener("click",()=>{activeThread=t.id;renderAll()});box.appendChild(b)});
}

/* ---------- evidence panel: follows the last answer, or the open diary before any answer ---------- */
function evFold(svg,r){
  const W=340,H=190,p={l:30,r:10,t:18,b:26},g=geom(r.window),ym=yMax(r);
  svg.setAttribute("viewBox",`0 0 ${W} ${H}`);
  const X=v=>p.l+v*(W-p.l-p.r),Y=v=>H-p.b-v*(H-p.t-p.b);
  (g.wraps?[[g.start,1],[0,g.end]]:[[g.start,g.end]]).forEach(([a,b])=>
    svg.appendChild(el("rect",{x:X(a),y:p.t,width:X(b)-X(a),height:H-p.t-p.b,fill:"#FFF4E3",rx:6})));
  svg.appendChild(el("line",{class:"ax",x1:p.l,y1:Y(0),x2:W-p.r,y2:Y(0)}));
  const lb=el("text",{class:"tk",x:X(g.center),y:p.t-4,"text-anchor":"middle",fill:"#B86800"});lb.textContent="attack window";svg.appendChild(lb);
  for(let i=0;i<r.t.length;i++){const h=inWin(g,r.phase[i]);
    svg.appendChild(el("circle",{cx:X(r.phase[i]),cy:Y(r.y[i]/ym),r:h?4:3.4,fill:h?"#F58B00":"#2563EB",stroke:"#fff","stroke-width":1.5,opacity:h?1:.8}))}
  svg.setAttribute("aria-label",`Entries folded on the ${r.period_days.toFixed(1)}-day cycle; ${r.in_window} of ${r.n_entries} inside one window.`);
}
function evDiary(svg,r){
  const W=340,H=120,p={l:8,r:8,t:8,b:22},span=r.span_days||1,ym=yMax(r);
  svg.setAttribute("viewBox",`0 0 ${W} ${H}`);
  const X=d=>p.l+(d/span)*(W-p.l-p.r),Y=v=>H-p.b-v*(H-p.t-p.b);
  svg.appendChild(el("line",{class:"ax",x1:p.l,y1:Y(0),x2:W-p.r,y2:Y(0)}));
  [[0,"day 0"],[span,Math.round(span)+" d"]].forEach(([d,l],i)=>{const t=el("text",{class:"tk",x:X(d),y:H-4,"text-anchor":i?"end":"start"});t.textContent=l;svg.appendChild(t)});
  for(let i=0;i<r.t.length;i++){const v=r.y[i]/ym;
    svg.appendChild(el("rect",{x:X(r.t[i])-1.5,y:Y(v),width:3,height:Math.max(1,Y(0)-Y(v)),rx:1.5,fill:"#2563EB",opacity:".6"}))}
  svg.setAttribute("aria-label",`${r.n_entries} entries over ${Math.round(span)} days, as recorded.`);
}
const evRow=(box,label,value)=>{const d=mk("div","ev");d.append(mk("span",null,label),mk("b","n",value));box.appendChild(d)};
function renderEvidence(){
  const body=$("evBody");body.replaceChildren();
  document.querySelectorAll(".evtabs [role=tab]").forEach(b=>{const on=b.dataset.ev===evTab;
    b.setAttribute("aria-selected",String(on));b.tabIndex=on?0:-1});
  body.setAttribute("aria-labelledby","evTab-"+evTab);
  const lb=lastBot(thread());
  const src=lb?{p:lb.payload,r:liveResults.get(lb.id)||null,label:lb.label}
    :state.result?{p:askPayload(state.result),r:state.result,label:state.result.label||"Uploaded diary"}:null;
  if(!src){body.appendChild(mk("p","note","Open a diary to see its evidence here."));return}
  const{p,r,label}=src,cert=p.status==="certified"&&p.period_days!=null;
  if(evTab==="fold"){
    if(cert){
      body.appendChild(mk("h3",null,`Folded on ${p.period_days.toFixed(1)} days`));
      if(r&&isCertified(r)){const s=el("svg",{role:"img"});evFold(s,r);body.appendChild(s)}
      else body.appendChild(mk("p","note","Open this diary again to redraw the fold. The figures below come from the result the answer used."));
      evRow(body,"False-alarm probability",fmtFap(p.fap));
      evRow(body,"Signal-to-noise",p.snr!=null?p.snr.toFixed(1):"—");
      evRow(body,"Entries in window",p.in_window!=null?`${p.in_window} / ${p.n_entries}`:"—");
      evRow(body,"Cycles observed",p.n_cycles!=null?p.n_cycles.toFixed(1):"—");
    }else{
      body.appendChild(mk("h3",null,"No cycle to fold"));
      body.appendChild(mk("p","note",`This result is ${(STATUS_NAME[p.status]||p.status).toLowerCase()}. A fold is only drawn for a certified cycle.`));
      if(p.status!=="building")evRow(body,"False-alarm probability",fmtFap(p.fap));
      evRow(body,"Entries",String(p.n_entries));
    }
  }else if(evTab==="referee"){
    body.appendChild(mk("h3",null,"Referee"));
    const ul=mk("ul","checks");fillReferee(ul,p,false);body.appendChild(ul);
  }else{
    body.appendChild(mk("h3",null,label));
    if(r&&r.t&&r.t.length){const s=el("svg",{role:"img"});evDiary(s,r);body.appendChild(s)}
    evRow(body,"Entries",String(p.n_entries));
    evRow(body,"Span",Math.round(p.span_days)+" days");
    evRow(body,"Coverage",Math.round((p.coverage||0)*100)+"%");
    if(r&&r.t){const g=bigGap(Array.from(r.t));evRow(body,"Longest gap",g?Math.round(g.g)+" days":"under two weeks")}
    evRow(body,"Diary type",p.diary_type==="event_times"?"dated events only":"intensity per entry");
  }
  body.appendChild(mk("p","note","The panel follows the last answer. Ask sends only the result object, never the diary entries."));
}
function renderAll(){renderThreads();renderMessages();renderOffline();renderEvidence();$("chatForm").querySelector(".send").disabled=busy}

/* ---------- asking ---------- */
async function chatAsk(q){
  q=(q||"").trim().slice(0,500);
  if(!q||busy)return;
  let t=thread();
  const r=state.result;
  if(!t){t={id:uid(),title:q.length>48?q.slice(0,47)+"…":q,diaryLabel:r?(r.label||"Uploaded diary"):"No diary",messages:[]};
    threads.unshift(t);activeThread=t.id}
  t.messages.push({role:"user",text:q});
  if(!r){t.messages.push({role:"bot",id:uid(),error:"Open a diary or a patient first, then ask."});saveThreads();renderAll();return}
  const payload=askPayload(r),label=r.label||"Uploaded diary",id=uid();
  busy=true;renderAll();
  let m;
  try{
    const a=await getJSON("ask",{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify({question:q,result:payload})});
    m={role:"bot",id,answer:a.answer,source:a.source,notice:a.notice||null,payload,label,q};
    liveResults.set(id,r);
  }catch(e){
    m={role:"bot",id,error:unreachable(e.message)?"Ask needs the local API. Start it with python -m api.app (see TESTING.md).":e.message};
  }
  t.messages.push(m);busy=false;saveThreads();renderAll();
}
window.chatAsk=chatAsk;

$("chatForm").addEventListener("submit",e=>{e.preventDefault();const i=$("chatIn"),q=i.value;i.value="";chatAsk(q)});
$("chatChips").querySelectorAll("button").forEach(b=>b.addEventListener("click",()=>chatAsk(b.textContent)));
$("newThread").addEventListener("click",()=>{activeThread=null;renderAll();$("chatIn").focus()});
const tabs=[...document.querySelectorAll(".evtabs [role=tab]")];
tabs.forEach((b,i)=>{
  b.addEventListener("click",()=>{evTab=b.dataset.ev;renderEvidence()});
  b.addEventListener("keydown",e=>{
    const k={ArrowRight:1,ArrowLeft:-1}[e.key];if(!k)return;e.preventDefault();
    const n=tabs[(i+k+tabs.length)%tabs.length];evTab=n.dataset.ev;renderEvidence();n.focus()})});
document.addEventListener("spectre:tab",e=>{if(e.detail==="chat")renderAll()});
document.addEventListener("spectre:diary",()=>{if(currentTab==="chat")renderAll()});
if(threads.length)activeThread=threads[0].id;
renderAll();
}
