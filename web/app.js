const SV="http://www.w3.org/2000/svg",tip=document.getElementById("tip");
let seed=7;const rnd=()=>(seed=(seed*1103515245+12345)&0x7fffffff)/0x7fffffff;
const gauss=()=>(rnd()+rnd()+rnd()+rnd()-2)/1.2;
const el=(n,a={})=>{const e=document.createElementNS(SV,n);for(const k in a)e.setAttribute(k,a[k]);return e};
const $=id=>document.getElementById(id);
const show=(e,h)=>{tip.innerHTML=h;tip.style.opacity=1;tip.style.left=Math.min(e.clientX+14,innerWidth-200)+"px";tip.style.top=(e.clientY-42)+"px"};
const hide=()=>tip.style.opacity=0;
const hover=(n,h)=>{n.addEventListener("pointerenter",e=>show(e,h));n.addEventListener("pointermove",e=>show(e,h));n.addEventListener("pointerleave",hide)};
const state={view:"patient",result:null,cohort:null,asking:false,selected:null};

/* ---------- helpers shared by every chart ---------- */
const circDist=(a,b)=>{const d=Math.abs(a-b)%1;return Math.min(d,1-d)};
/* a window is [start,end] in phase 0..1 and may wrap past 1 */
const geom=w=>{const width=((w[1]-w[0])%1+1)%1,half=width/2;return{start:w[0],end:w[1],width,half,center:(w[0]+half)%1,wraps:w[0]>w[1]}};
const inWin=(g,p)=>circDist(p,g.center)<=g.half;
const frame=(s,W,H,p,xs,ys)=>{
  (ys||[]).forEach(([y,l])=>{s.appendChild(el("line",{class:"gl",x1:p.l,y1:y,x2:W-p.r,y2:y}));
    const t=el("text",{class:"tk",x:p.l-10,y:y+4.5,"text-anchor":"end"});t.textContent=l;s.appendChild(t)});
  s.appendChild(el("line",{class:"ax",x1:p.l,y1:H-p.b,x2:W-p.r,y2:H-p.b}));
  xs.forEach(([x,l])=>{const t=el("text",{class:"tk",x,y:H-p.b+22,"text-anchor":"middle"});t.textContent=l;s.appendChild(t)});
};
const isEvents=r=>r.diary_type==="event_times";
const yMax=r=>isEvents(r)?1:Math.max(10,...Array.from(r.y));
const fmtN=v=>Number.isInteger(v)?String(v):v.toFixed(1);
const yTicks=(r,Y)=>isEvents(r)?[[Y(0),"0"],[Y(1),"1"]]:[[Y(0),"0"],[Y(.5),fmtN(yMax(r)/2)],[Y(1),fmtN(yMax(r))]];
const fmtFap=f=>{if(f==null)return"—";const p=f*100;return p<.01?"<0.01%":p<1?p.toFixed(2)+"%":p.toFixed(1)+"%"};
const plural=(n,w)=>n+" "+w+(n===1?"":"s");
const isCertified=r=>!!r&&r.status==="certified"&&r.period_days!=null&&!!r.phase&&!!r.window;
/* longest gap between consecutive entries, or null when under two weeks */
const bigGap=t=>{let b=null;for(let i=1;i<t.length;i++){const g=t[i]-t[i-1];if(!b||g>b.g)b={a:t[i-1],b:t[i],g}}return b&&b.g>=14?b:null};
/* days since the first entry at "now": from start_date when the result carries it, else the last entry */
const nowT=r=>{if(r.start_date){const s=new Date(r.start_date+"T00:00:00"),n=new Date();return Math.round((new Date(n.getFullYear(),n.getMonth(),n.getDate())-s)/864e5)}return r.span_days};
const setText=(id,v)=>{$(id).textContent=v};

/* ---------- demo generator (only used with ?demo=1) ---------- */
function demoResult(){
  const PERIOD=26.4,PHASE=.46,HALF=.075;
  const near=p=>Math.min(Math.abs(p-PHASE),1-Math.abs(p-PHASE));
  const t=[],y=[],phase=[];
  for(let d=4;d<241;d+=3+Math.floor(rnd()*11)){
    if(d>128&&d<150)continue;
    const ph=((d/PERIOD)%1+1)%1,dist=near(ph);
    const burst=dist<HALF?.72*(1-dist/HALF)+.14:0;
    t.push(d);phase.push(ph);
    y.push(10*Math.max(.05,Math.min(.97,.13+.10*rnd()+burst+gauss()*.05)));
  }
  const bump=(v,c,w,a)=>a*Math.exp(-Math.pow(Math.log(v/c)/w,2)),periods=[],power=[];
  for(let i=0;i<=320;i++){const v=3*Math.pow(80/3,i/320);
    periods.push(v);power.push(Math.min(.055+.04*Math.abs(gauss())+bump(v,26.4,.035,.93)+bump(v,13.2,.03,.26),1))}
  return{
    status:"certified",period_days:PERIOD,candidate_period_days:null,thresholds:[],eta_days:null,
    fap:.0004,snr:7.1,n_entries:t.length,span_days:241,n_cycles:241/PERIOD,
    phase,window:[PHASE-HALF,PHASE+HALF],in_window:phase.filter(p=>near(p)<HALF).length,
    method:"BLS primary, Lomb-Scargle cross-check",cross_check_period:null,
    referee:[
      {name:"permutation",verdict:"pass",detail:"Peak beats 9,996 of 10,000 shuffled diaries.",exploratory:false},
      {name:"weekday",verdict:"pass",detail:"No 7-day peak.",exploratory:false},
      {name:"window_function",verdict:"pass",detail:"The gap produces no alias near 26.4 days.",exploratory:false},
      {name:"harmonics",verdict:"note",detail:"Secondary peak at 13.2 days. Exactly half of 26.4. A harmonic, not a second cycle.",exploratory:false}],
    reason:null,diary_type:"intensity_series",methods_disagree:false,coverage:.91,coverage_note:"",
    null_model:"",period_range_days:[3,80],t,y,
    power_curve:{periods,power},label:"Migraine MIG-04"};
}

/* ---------- render(result): the only entry point that draws the patient view ---------- */
function render(r,emptyMsg){
  state.result=r||null;
  const has=!!r,cert=isCertified(r);
  const old=$("noResult");if(old)old.remove();
  if(!has){const n=document.createElement("p");n.id="noResult";n.className="note";
    n.textContent=emptyMsg||"No result loaded. Add ?demo=1 to the address to see demonstration data.";
    $("stateBox").before(n)}
  $("patient").dataset.status=r?r.status:"none";
  renderState(r);
  renderHeader(r,cert);renderTiles(r);renderReferee(r);
  setText("nullNote",r&&r.null_model?`Tested against ${r.null_model}, over trial periods from ${r.period_range_days[0]} to ${r.period_range_days[1]} days. The false-alarm probability is the chance of a peak this strong under that null, not the chance that a cycle is real.`:"");
  drawFold(r,cert);drawGauge(r,cert);drawPgram(r,cert);drawCal(r,cert);drawRaw(r);
  /* Log entry and Ask Spectre redraw when the open result changes, including async sample loads */
  document.dispatchEvent(new CustomEvent("spectre:diary"));
}

/* ---------- the four non-certified states ---------- */
const STATE_TITLE={provisional:"No cycle is confirmed yet",building:"Not enough diary yet",
  not_significant:"No cycle was found at this confidence",rejected:"The referee rejected this result"};
const THR_LABEL={entries:"Entries logged",span:"Days covered",cycles:"Complete cycles",significance:"False-alarm probability"};
function thrLine(t){
  const n=v=>v==null?"—":fmtN(Math.round(v*10)/10);
  if(t.name==="significance")return `${t.current==null?"not measured yet":fmtFap(t.current)}, needs ${fmtFap(t.needed)} or lower`;
  if(t.name==="cycles"&&t.current==null)return `needs ${n(t.needed)}`;
  return `${n(t.current)} of ${n(t.needed)}`;
}
function thrFrac(t){
  if(t.met)return 1;
  if(t.name==="significance")return t.current?Math.min(1,t.needed/t.current):0;
  return t.current==null||!t.needed?0:Math.max(0,Math.min(1,t.current/t.needed));
}
function renderState(r){
  const box=$("stateBox");box.replaceChildren();
  if(!r||r.status==="certified"){box.hidden=true;return}
  box.hidden=false;
  const mk=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e};
  const h=mk("h2",null,STATE_TITLE[r.status]||"Result not available");box.appendChild(h);
  let lead=r.reason||"";
  if(r.status==="building"&&lead==="logging_too_sparse")lead="No cycle is confirmed yet. Logging is too sparse to estimate when a verdict could become possible.";
  if(r.status==="rejected"){const f=r.referee.find(c=>c.verdict==="fail");
    lead="A check failed, so no period is shown as a finding."+(f?` Failed check: ${REF_TITLE[f.name]||f.name}. ${f.detail}`:"")}
  box.appendChild(mk("p","lead",lead));
  if(r.status==="provisional"&&r.candidate_period_days!=null){
    const c=mk("div","cand");c.append("Candidate, not confirmed:",mk("b","n",r.candidate_period_days.toFixed(1)+" days"),"false-alarm probability",mk("b","n",fmtFap(r.fap)));box.appendChild(c)}
  /* span and cycles are counted in repetitions of the candidate period, so in a not_significant
     result their numbers would reveal it; only the two candidate-free thresholds are listed there. */
  const thr=r.status==="not_significant"?r.thresholds.filter(t=>t.name==="entries"||t.name==="significance"):r.thresholds;
  if(r.status!=="rejected"&&thr.length){
    const ul=mk("ul","prog");ul.setAttribute("aria-label","Progress toward a verdict");
    thr.forEach(t=>{const li=mk("li"),pill=mk("span","pill "+(t.met?"ok":"todo"),t.met?"✓ met":"not yet");
      const txt=mk("span",null,`${THR_LABEL[t.name]||t.name}: ${thrLine(t)}`),bar=mk("div","bar"),i=document.createElement("i");
      i.style.width=Math.round(thrFrac(t)*100)+"%";bar.appendChild(i);bar.setAttribute("aria-hidden","true");li.append(pill,txt,bar);ul.appendChild(li)});
    box.appendChild(ul);
    if(r.status==="provisional"||r.status==="building"){
      box.appendChild(mk("p","eta",r.eta_days!=null
        ?`At your logging rate over the last 60 days, about ${plural(Math.round(r.eta_days),"more day")} (about ${plural(Math.ceil(r.eta_days/7),"week")}) of logging would meet the entry, span and cycle counts. That would let the test run; it does not mean a cycle will be found.`
        :"Logging is too sparse to give a date."))}
    box.appendChild(mk("p","note","These thresholds are chosen conventions, not validated standards."))}
}

function renderHeader(r,cert){
  const chip=$("chipLabel");
  if(r&&r.label){const dot=document.createElement("span"),b=document.createElement("b");
    dot.className="dot";b.textContent=r.label;chip.replaceChildren(dot,b);chip.hidden=false}
  else chip.hidden=true;
  const sp=$("chipSpan");
  if(r){const b=document.createElement("b");b.textContent=Math.round(r.span_days)+" days";sp.replaceChildren("Last ",b)}
  else{const b=document.createElement("b");b.textContent="—";sp.replaceChildren("Last ",b)}
  const big=$("bigPeriod");
  if(cert){big.replaceChildren(r.period_days.toFixed(1));const u=document.createElement("span");u.textContent="days";big.appendChild(u)}
  else big.textContent="—";
  setText("kvFap",r?fmtFap(r.fap):"—");
  setText("kvSnr",r&&r.snr!=null?r.snr.toFixed(1):"—");
  setText("kvIn",r&&r.in_window!=null?r.in_window+" / "+r.n_entries:"—");
  setText("foldNote",cert?`Every entry replotted by where it falls in the ${r.period_days.toFixed(1)}-day cycle.`:"Every entry replotted by where it falls in the cycle.");
}

function renderTiles(r){
  const g=r?bigGap(Array.from(r.t)):null;
  setText("tEntries",r?r.n_entries:"—");
  setText("tEntriesF",r?"over "+Math.round(r.span_days)+" days":"");
  setText("tCov",r?Math.round(r.coverage*100)+"%":"—");
  setText("tCovF",!r?"":g?`longest gap ${Math.round(g.g)} days`:"no gap over two weeks");
  setText("tCyc",r&&r.n_cycles!=null?r.n_cycles.toFixed(1):"—");setText("tCycF",r&&r.n_cycles!=null?"more cycles, firmer result":"");
  const ref=r&&!HIDE_REFEREE.has(r.status)?r.referee:[],pass=ref.filter(c=>c.verdict==="pass").length,
    notes=ref.filter(c=>c.verdict==="note").length,fails=ref.filter(c=>c.verdict==="fail").length;
  setText("tRef",ref.length?pass+" / "+ref.length:"—");
  setText("tRefF",ref.length?[notes?(notes===1?"one note":notes+" notes"):"no notes",fails?(fails===1?"one failure":fails+" failures"):"no failures"].join(", "):"");
}

const REF_TITLE={permutation:"Permutation test",weekday:"Weekly logging artifact",window_function:"Window function",harmonics:"Harmonics",stability:"Stability (exploratory)"};
/* science.md: no best-guess period outside a certified or provisional result. In these two
   states the referee messages cite the candidate period, so they are not shown. */
const HIDE_REFEREE=new Set(["not_significant","building"]);
/* fills one checks list. compact (the Overview summary) keeps the one-line reason only for a failed check;
   the same hiding rules apply to both lists */
function fillReferee(ul,r,compact){
  ul.replaceChildren();
  if(r&&HIDE_REFEREE.has(r.status)){
    const li=document.createElement("li"),p=document.createElement("p");
    p.textContent=r.status==="building"?"Referee checks run once there is enough diary to search.":"No cycle was found at this confidence, so there is nothing for the referee to test.";
    li.appendChild(p);ul.appendChild(li);return}
  (r?(r.status==="rejected"?r.referee.filter(c=>c.verdict==="fail"):r.referee):[]).forEach(c=>{
    const li=document.createElement("li"),pill=document.createElement("span"),p=document.createElement("p"),em=document.createElement("em");
    const m=c.verdict==="fail"?["fail","✕ failed"]:c.verdict==="note"?["note","! noted"]:["ok",c.name==="permutation"?"✓ passed":"✓ clear"];
    pill.className="pill "+m[0];pill.textContent=m[1];
    p.append(REF_TITLE[c.name]||c.name);
    if(!compact||c.verdict==="fail"){em.textContent=c.detail;p.appendChild(em)}
    li.append(pill,p);ul.appendChild(li)});
}
function renderReferee(r){fillReferee($("refList"),r,false);fillReferee($("refSummary"),r,true)}

function drawFold(r,cert){
  const s=$("fold");s.replaceChildren();
  if(!cert){s.setAttribute("aria-label","No cycle to fold: this result carries no certified period.");return}
  const W=700,H=270,p={l:44,r:12,t:20,b:34},g=geom(r.window),ym=yMax(r);
  const X=v=>p.l+v*(W-p.l-p.r),Y=v=>H-p.b-v*(H-p.t-p.b);
  (g.wraps?[[g.start,1],[0,g.end]]:[[g.start,g.end]]).forEach(([a,b])=>
    s.appendChild(el("rect",{x:X(a),y:p.t,width:X(b)-X(a),height:H-p.t-p.b,fill:"#FFF4E3",rx:7})));
  frame(s,W,H,p,[[X(0),"start"],[X(.25),"¼"],[X(.5),"half"],[X(.75),"¾"],[X(1),"end"]],yTicks(r,Y));
  const l=el("text",{class:"dl",x:X(g.center),y:p.t-4,"text-anchor":"middle",fill:"#B86800"});l.textContent="attack window";s.appendChild(l);
  for(let i=0;i<r.t.length;i++){const h=inWin(g,r.phase[i]),v=r.y[i]/ym;
    const c=el("circle",{cx:X(r.phase[i]),cy:Y(v),r:h?5.5:4.5,fill:h?"#F58B00":"#2563EB",stroke:"#fff","stroke-width":2,opacity:h?1:.82});
    hover(c,`<b>Day ${Math.round(r.t[i])}</b> · intensity ${r.y[i].toFixed(1)} · ${h?"inside":"outside"} window`);s.appendChild(c)}
  s.setAttribute("aria-label",`Attack intensity against position in the ${r.period_days.toFixed(1)}-day cycle; ${r.in_window} of ${r.n_entries} entries fall inside one window.`);
}

/* where "now" sits in the cycle, shared by gauge and calendar */
function cyclePos(r){const P=r.period_days;return(((nowT(r)/P)%1)+1)%1}

function drawGauge(r,cert){
  const s=$("gauge");s.replaceChildren();
  if(!cert){setText("gaugeNote","No certified cycle to place you in.");setText("kvOpens","—");setText("kvLen","—");
    s.setAttribute("aria-label","No position in the cycle: this result carries no certified period.");return}
  const P=r.period_days,g=geom(r.window),pos=cyclePos(r),inside=inWin(g,pos),cx=160,cy=150,R=104;
  const pt=(a,rr)=>[cx+rr*Math.cos(Math.PI*(1-a)),cy-rr*Math.sin(Math.PI*(1-a))];
  const arc=(a0,a1,c)=>{const[x0,y0]=pt(a0,R),[x1,y1]=pt(a1,R);
    s.appendChild(el("path",{d:`M${x0} ${y0}A${R} ${R} 0 0 1 ${x1} ${y1}`,fill:"none",stroke:c,"stroke-width":20,"stroke-linecap":"round"}))};
  if(g.wraps){arc(0,1,"#BFDBFE");arc(0,g.end,"#F58B00");arc(g.start,1,"#F58B00")}
  else{arc(0,g.start,"#BFDBFE");arc(g.start,g.end,"#F58B00");arc(g.end,1,"#BFDBFE")}
  const[nx,ny]=pt(pos,R);
  s.appendChild(el("circle",{cx:nx,cy:ny,r:9,fill:"#1D4ED8",stroke:"#fff","stroke-width":3}));
  const day=Math.floor(pos*P)+1,state_=inside?"inside the window":"outside the window";
  const a=el("text",{x:cx,y:cy-24,"text-anchor":"middle",fill:"#0B0B0C",style:"font:700 38px Inter,sans-serif;letter-spacing:-.03em"});a.textContent=day;
  const b=el("text",{x:cx,y:cy-4,"text-anchor":"middle",class:"tk"});b.textContent=`of ${P.toFixed(1)} days`;
  const c=el("text",{x:cx,y:cy+26,"text-anchor":"middle",class:"dl",fill:"#B86800"});c.textContent=state_;
  s.append(a,b,c);
  const toOpen=Math.ceil((((g.start-pos)%1+1)%1)*P);
  setText("gaugeNote",`Day ${day} of the current cycle.`);
  setText("kvOpens",inside?"now":"in "+plural(toOpen,"day"));
  setText("kvLen",plural(Math.max(1,Math.round(g.width*P)),"day"));
  s.setAttribute("aria-label",`Position in the current cycle: day ${day} of ${P.toFixed(1)}, ${state_}.`);
}

function drawPgram(r,cert){
  const s=$("pgram");s.replaceChildren();
  const W=640,H=250,p={l:44,r:16,t:22,b:34};
  const lo=r?r.period_range_days[0]:3,hi=r?r.period_range_days[1]:80;
  const X=v=>p.l+((Math.log(v)-Math.log(lo))/(Math.log(hi)-Math.log(lo)))*(W-p.l-p.r),Y=v=>H-p.b-v*(H-p.t-p.b);
  if(!r||!r.power_curve||r.status==="building"){
    s.setAttribute("aria-label",r&&r.status==="building"?"Period search not shown: not enough diary to search yet.":"Period search curve not available for this result.");
    if(r&&r.status!=="building"){const t=el("text",{class:"tk",x:W/2,y:H/2,"text-anchor":"middle"});t.textContent="Period search curve not provided";s.appendChild(t)}return}
  const st=r.status,grey=st==="provisional"||st==="not_significant",col=grey?"#98A1B0":"#2563EB";
  const d=el("defs"),gr=el("linearGradient",{id:"bg",x1:0,y1:0,x2:0,y2:1});
  gr.append(el("stop",{offset:"0%","stop-color":col,"stop-opacity":".26"}),el("stop",{offset:"100%","stop-color":col,"stop-opacity":"0"}));
  d.appendChild(gr);s.appendChild(d);
  frame(s,W,H,p,[[X(lo),lo+" d"],[X(7),"7"],[X(14),"14"],[X(28),"28"],[X(50),"50"],[X(hi),String(hi)]],[[Y(0),"0"],[Y(.5),".5"],[Y(1),"1"]]);
  const per=r.power_curve.periods,pw=r.power_curve.power;
  const peakNear=c=>{let m=0;for(let i=0;i<per.length;i++)if(Math.abs(per[i]/c-1)<.05&&pw[i]>m)m=pw[i];return m};
  const pts=per.map((v,i)=>[X(v),Y(Math.min(1,pw[i]))]);
  const d2="M"+pts.map(q=>q[0].toFixed(1)+" "+q[1].toFixed(1)).join("L");
  s.appendChild(el("path",{d:d2+`L${X(per[per.length-1])} ${Y(0)}L${X(per[0])} ${Y(0)}Z`,fill:"url(#bg)"}));
  s.appendChild(el("path",{d:d2,fill:"none",stroke:col,"stroke-width":2,"stroke-linejoin":"round"}));
  const mark=(P,pk,stroke,text,fill)=>{
    s.appendChild(el("line",{x1:X(P),y1:p.t,x2:X(P),y2:H-p.b,stroke,"stroke-width":1.5,"stroke-dasharray":"3 4"}));
    s.appendChild(el("circle",{cx:X(P),cy:Y(Math.min(1,pk)),r:6,fill:fill||stroke,stroke:"#fff","stroke-width":2.5}));
    const right=X(P)<W*.7,t=el("text",{class:"dl",x:X(P)+(right?11:-11),y:Y(Math.min(1,pk))+(pk>.9?14:-2),"text-anchor":right?"start":"end",fill:stroke});
    t.textContent=text;s.appendChild(t)};
  let alt="Power against trial period.";
  if(cert){const P=r.period_days,pk=peakNear(P);
    mark(P,pk,"#F58B00",P.toFixed(1)+" d");
    alt=`Power against trial period, with a sharp peak at ${P.toFixed(1)} days`;
    const hm=r.referee.find(c=>c.name==="harmonics"&&c.verdict==="note");
    if(hm){const cands=[P/2,P/3,2*P].filter(v=>v>=lo&&v<=hi).sort((a,b)=>peakNear(b)-peakNear(a));
      if(cands.length){const h=cands[0],hp=peakNear(h),t2=el("text",{class:"tk",x:X(h),y:Y(hp+.03),"text-anchor":"middle"});
        t2.textContent="harmonic";s.appendChild(t2);alt+=` and a harmonic at ${h.toFixed(1)} days`}}
    alt+="."}
  else if(st==="provisional"&&r.candidate_period_days!=null){const P=r.candidate_period_days;
    mark(P,peakNear(P),"#667085","candidate "+P.toFixed(1)+" d, not confirmed");
    alt=`Power against trial period in grey. The strongest peak, at ${P.toFixed(1)} days, is a candidate and is not confirmed.`}
  else if(st==="rejected"){let m=0;for(let i=1;i<pw.length;i++)if(pw[i]>pw[m])m=i;
    mark(per[m],pw[m],"#B42318","✕ rejected: "+per[m].toFixed(1)+" d","#fff");
    alt=`Power against trial period. The strongest peak, at ${per[m].toFixed(1)} days, was rejected by the referee and is not a finding.`}
  else if(st==="not_significant")alt="Power against trial period in grey. No peak stands clear of what shuffled diaries produce, so no cycle was found at this confidence.";
  s.setAttribute("aria-label",alt);
}
function drawCal(r,cert){
  const c=$("cal");c.replaceChildren();
  if(!cert){["calA","calW","calB"].forEach(i=>setText(i,""));return}
  const P=r.period_days,g=geom(r.window),steps=["#EFF6FF","#DBEAFE","#BFDBFE","#60A5FA","#2563EB","#1D4ED8"];
  const now=new Date(),base=new Date(now.getFullYear(),now.getMonth(),now.getDate()),t0=nowT(r);
  const fmt=dt=>dt.toLocaleDateString("en-GB",{day:"numeric",month:"short"});
  const days=[];
  for(let k=0;k<30;k++){
    const ph=(((t0+k)/P)%1+1)%1,dist=circDist(ph,g.center),inw=inWin(g,ph);
    const i=document.createElement("i");
    i.style.background=steps[Math.max(0,Math.min(5,5-Math.round(dist/.5*5)))];
    if(inw)i.dataset.w="1";
    const dt=new Date(base.getFullYear(),base.getMonth(),base.getDate()+k);days.push({dt,inw});
    hover(i,`<b>${fmt(dt)}</b> · ${inw?"inside window":"outside window"}`);
    c.appendChild(i)}
  setText("calA",fmt(days[0].dt));setText("calB",fmt(days[29].dt));
  const wd=days.filter(d=>d.inw);
  c.setAttribute("aria-label",`Next 30 days from ${fmt(days[0].dt)} to ${fmt(days[29].dt)}, shaded by position in the ${P.toFixed(1)}-day cycle. `+
    (wd.length?`If the cycle holds, the projected window falls on ${fmt(wd[0].dt)}${wd.length>1?" to "+fmt(wd[wd.length-1].dt):""}. This is a hypothesis to test, not a forecast.`:"No projected window falls in these 30 days."));
  const a=days.findIndex(d=>d.inw);
  if(a<0)setText("calW","no window in this period");
  else{let b=a;while(b+1<30&&days[b+1].inw)b++;
    const sameMonth=days[a].dt.getMonth()===days[b].dt.getMonth();
    setText("calW","window "+(a===b?fmt(days[a].dt):sameMonth?`${days[a].dt.getDate()}–${fmt(days[b].dt)}`:`${fmt(days[a].dt)}–${fmt(days[b].dt)}`))}
}

function drawRaw(r){
  const s=$("raw");s.replaceChildren();
  if(!r){s.setAttribute("aria-label","No diary loaded.");$("rawNote").textContent="No diary loaded.";return}
  const W=1000,H=220,p={l:44,r:14,t:18,b:34},span=r.span_days||1,ym=yMax(r);
  const X=d=>p.l+(d/span)*(W-p.l-p.r),Y=v=>H-p.b-v*(H-p.t-p.b);
  const d=el("defs"),pat=el("pattern",{id:"hatch",width:6,height:6,patternTransform:"rotate(45)",patternUnits:"userSpaceOnUse"});
  pat.appendChild(el("line",{x1:0,y1:0,x2:0,y2:6,stroke:"#2563EB","stroke-width":3.2,opacity:".5"}));
  d.appendChild(pat);s.appendChild(d);
  const gap=bigGap(Array.from(r.t));
  if(gap)s.appendChild(el("rect",{x:X(gap.a),y:p.t,width:X(gap.b)-X(gap.a),height:H-p.t-p.b,fill:"#F8F9FB",rx:6}));
  const step=span>=200?60:span>=100?30:span>=40?10:5,xs=[];
  for(let v=0;v<=span;v+=step)xs.push([X(v),v===0?"day 0":String(v)]);
  frame(s,W,H,p,xs,yTicks(r,Y));
  if(gap){const gt=el("text",{class:"tk",x:X((gap.a+gap.b)/2),y:Y(.84),"text-anchor":"middle"});gt.textContent=`${Math.round(gap.g)} days, no entries`;s.appendChild(gt)}
  const g=isCertified(r)?geom(r.window):null;
  for(let i=0;i<r.t.length;i++){const h=g?inWin(g,r.phase[i]):false,v=r.y[i]/ym;
    const rc=el("rect",{x:X(r.t[i])-3.5,y:Y(v),width:7,height:Y(0)-Y(v),rx:3.5,fill:h?"#F58B00":"url(#hatch)"});
    hover(rc,`<b>Day ${Math.round(r.t[i])}</b> · intensity ${r.y[i].toFixed(1)}`);s.appendChild(rc)}
  s.setAttribute("aria-label",`Attack intensity over ${Math.round(span)} days, irregularly spaced${gap?`, with a ${Math.round(gap.g)}-day gap`:""}.`);
  $("rawNote").textContent=`Unevenly spaced${gap?`, with a ${Math.round(gap.g)}-day gap`:""}. Fourier analysis cannot read a series with holes; this method comes from astronomy, where the sky is clouded over half the time.`;
}

/* ---------- the user's own diaries, kept in this browser ---------- */
/* {id, name, entries:[{date:"YYYY-MM-DD", intensity, note}], result, dirty}. localStorage can be
   missing, full or blocked (private mode, file://), so every access sits inside try/catch. */
const STORE_KEY="spectre.diaries.v1";
const diaries=[];
let storageOk=true;
function loadDiaries(){
  try{const s=JSON.parse(localStorage.getItem(STORE_KEY)||"null");
    if(s&&Array.isArray(s.diaries))s.diaries.forEach(d=>{if(d&&d.id&&Array.isArray(d.entries))diaries.push(d)})}
  catch(e){storageOk=false}
}
function saveDiaries(){
  try{localStorage.setItem(STORE_KEY,JSON.stringify({diaries}));storageOk=true;return true}catch(e){}
  /* results carry the power curve and can fill the quota: keep the entries, drop the cached results */
  try{localStorage.setItem(STORE_KEY,JSON.stringify({diaries:diaries.map(d=>({...d,result:null}))}));storageOk=true;return true}
  catch(e){storageOk=false;return false}
}
const diaryById=id=>diaries.find(d=>d.id===id)||null;
const activeUserDiary=()=>activeDiary&&activeDiary.kind==="diary"?diaryById(activeDiary.id):null;
const SIDE_STATUS={provisional:"provisional",building:"building",not_significant:"no cycle found",rejected:"rejected"};
function diaryStatus(d){
  if(!d.result||d.dirty)return d.entries.length?"not analysed":"empty";
  const r=d.result;
  return isCertified(r)?r.period_days.toFixed(1)+" d cycle":(SIDE_STATUS[r.status]||r.status);
}
/* the same list in two places: the sidebar, and the Overview card shown under 760px */
function renderDiaryList(){
  [["myDiaries",""],["myDiariesMobile","chip"]].forEach(([id,cls])=>{
    const box=$(id);box.replaceChildren();
    diaries.forEach(d=>{
      const b=document.createElement("button"),em=document.createElement("em");b.type="button";if(cls)b.className=cls;
      const n=d.entries.length;
      b.append(d.name);em.textContent=`${n} ${n===1?"entry":"entries"} · ${diaryStatus(d)}`;b.appendChild(em);
      if(activeDiary&&activeDiary.kind==="diary"&&activeDiary.id===d.id)b.setAttribute("aria-current","true");
      b.addEventListener("click",()=>selectDiary(d.id));
      box.appendChild(b)})});
}
function selectDiary(id){
  const d=diaryById(id);if(!d)return;
  markActive({kind:"diary",id});
  if(d.result&&!d.dirty){d.result.label=d.name;render(d.result)}
  else render(null,d.entries.length
    ?`${d.name} has entries that are not analysed yet. Open Log entry and choose Analyse.`
    :`${d.name} has no entries yet. Open Log entry to add the first one.`);
  setMsg(`${d.name}: your diary, kept in this browser.`);
  document.dispatchEvent(new CustomEvent("spectre:diary"));
}
function newDiary(name){
  name=(name||"").trim().slice(0,60);if(!name)return null;
  const d={id:"d"+Date.now().toString(36)+Math.floor(Math.random()*1e4).toString(36),name,entries:[],result:null,dirty:false};
  diaries.push(d);saveDiaries();selectDiary(d.id);return d;
}
loadDiaries();
["newDiary","newDiaryMobile"].forEach(id=>$(id).addEventListener("click",()=>{
  const name=prompt("Name of the new diary","My diary");
  if(newDiary(name))go("log")}));

/* ---------- loading a diary: bundled samples and upload ---------- */
const SAMPLE_LABEL={injected_26d:"Strong 26-day cycle",building_early:"Too little data yet",no_cycle:"Noise only",false_weekly:"Weekly logging habit"};
const setMsg=(text,err)=>{const m=$("srcMsg");m.textContent=text;m.classList.toggle("err",!!err)};
/* which diary is open: {kind:"sample"|"diary", id} or null (an upload or a cohort patient) */
let activeDiary=null;
function markActive(a){
  activeDiary=a;
  document.querySelectorAll("[data-sample]").forEach(b=>{const on=!!a&&a.kind==="sample"&&b.dataset.sample===a.id;
    if(b.classList.contains("chip"))b.setAttribute("aria-pressed",String(on));
    else if(on)b.setAttribute("aria-current","true");else b.removeAttribute("aria-current")});
  if(typeof renderDiaryList==="function")renderDiaryList();
}
const markSample=id=>markActive(id?{kind:"sample",id}:null);
async function getJSON(url,opts){
  let res;
  try{res=await fetch(url,opts)}catch(e){throw new Error("The analysis service could not be reached.")}
  if(!res.ok){let d="";try{d=(await res.json()).detail||""}catch(e){}
    throw new Error(d||("The analysis service answered "+res.status+"."))}
  return res.json();
}
/* Static fallback: when no API answers, read the pre-computed Results in data/
   (written by scripts/export_static.py). Uploads and /ask still need the API. */
let staticMode=false;
async function getLive(url,file){
  if(staticMode)return getStatic(file);
  try{return await getJSON(url)}
  catch(e){
    if(!/could not be reached|answered (404|405|501)/.test(e.message))throw e;
    const r=await getStatic(file);staticMode=true;return r}
}
/* Browsers block fetch() on file:// pages, so if the .json read fails the same
   data is read from data/static.js, a script tag that works when the page is double-clicked. */
let bundle=null;
async function getStatic(file){
  try{return await getJSON("data/"+file)}catch(e){}
  if(!bundle)bundle=new Promise((ok,no)=>{const s=document.createElement("script");s.src="data/static.js";
    s.onload=()=>ok(window.SPECTRE_STATIC);s.onerror=()=>no(new Error("No analysis service and no bundled demo data found."));document.head.appendChild(s)});
  const b=await bundle;if(!b||!b[file])throw new Error("No analysis service and no bundled demo data found.");
  return b[file];
}
async function loadSample(id){
  markSample(id);setMsg("Analysing "+(SAMPLE_LABEL[id]||id)+"…");
  try{const r=await getLive("sample/"+id,id+".json");r.label=SAMPLE_LABEL[id]||id;
    render(r);setMsg((SAMPLE_LABEL[id]||id)+": synthetic demonstration diary.")}
  catch(e){setMsg(e.message,true)}
}
async function uploadFile(file){
  if(!file)return;
  markSample(null);setMsg("Analysing "+file.name+"…");
  const fd=new FormData();fd.append("file",file);
  try{render(await getJSON("analyse",{method:"POST",body:fd}));setMsg(file.name+": analysed.")}
  catch(e){setMsg(/could not be reached/.test(e.message)?"Uploading needs the local API (see TESTING.md). The bundled samples work without it.":e.message,true)}
}
document.querySelectorAll("[data-sample]").forEach(b=>b.addEventListener("click",()=>loadSample(b.dataset.sample)));
$("fileIn").addEventListener("change",e=>{uploadFile(e.target.files[0]);e.target.value=""});
{const z=$("source");
  ["dragenter","dragover"].forEach(n=>z.addEventListener(n,e=>{e.preventDefault();z.classList.add("drag")}));
  ["dragleave","drop"].forEach(n=>z.addEventListener(n,e=>{e.preventDefault();z.classList.remove("drag")}));
  z.addEventListener("drop",e=>uploadFile(e.dataTransfer.files[0]))}
$("dropZone").tabIndex=0;
$("dropZone").addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();$("fileIn").click()}});

/* boot: ?demo=1 runs the generator, ?sample=ID loads a bundled diary, default loads the strong sample.
   Kept before the cohort code so the seeded random sequence is unchanged. */
{const q=new URLSearchParams(location.search);
  if(q.get("demo")==="1")render(demoResult());
  else if(q.get("patient")||q.get("view")==="clinic")render(null);
  else{render(null);const s=q.get("sample");loadSample(SAMPLE_LABEL[s]?s:"injected_26d")}}

/* ---------- the Ask bar: question + serialised Result only, never the diary ---------- */
/* t and y are the raw diary and phase is derived from it; none of them is ever sent. */
const askPayload=r=>{const o={};["status","period_days","candidate_period_days","thresholds","eta_days","fap","snr","n_entries","span_days",
  "n_cycles","in_window","method","referee","reason","diary_type","coverage","null_model","period_range_days"].forEach(k=>{if(r[k]!==undefined)o[k]=r[k]});return o};
function setupAsk(section){
  const input=section.querySelector("input"),send=section.querySelector(".send"),box=document.createElement("div");
  box.className="card answer";box.hidden=true;box.setAttribute("role","status");box.setAttribute("aria-live","polite");section.after(box);
  const put=(cls,label,text,about)=>{box.className="card answer "+cls;box.replaceChildren();box.hidden=false;
    if(label){const l=document.createElement("span");l.className="src-label "+cls;l.textContent=label;box.appendChild(l)}
    const p=document.createElement("p");p.textContent=text;box.appendChild(p);
    if(about){const a=document.createElement("p");a.className="about";a.append("About this result: false-alarm probability ");
      const b1=document.createElement("b");b1.textContent=about.fap;const b2=document.createElement("b");b2.textContent=about.n+" entries";
      a.append(b1," · ",b2);box.appendChild(a)}};
  async function ask(q){
    q=(q||input.value).trim();
    if(!q){input.focus();return}
    /* the top bar's Ask opens the question in Ask Spectre when that screen is loaded */
    if(section.id==="topAsk"&&typeof chatAsk==="function"){input.value="";go("chat");chatAsk(q);return}
    if(!state.result){put("err",null,"Load a diary or open a patient first, then ask.");return}
    input.value=q;state.asking=true;send.disabled=true;put("offline",null,"Thinking…");
    try{
      const a=await getJSON("ask",{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify({question:q,result:askPayload(state.result)})});
      put(a.source,a.source==="model"?"Model answer":"Offline summary: built from the result fields, not written by a model",
        a.answer,{fap:fmtFap(a.fap),n:a.n_entries})}
    catch(e){put("err",null,e.message.includes("could not be reached")?"Ask needs the local API. Run it with uvicorn api.app:app (see TESTING.md).":e.message)}
    finally{state.asking=false;send.disabled=false}
  }
  send.addEventListener("click",()=>ask());
  input.addEventListener("keydown",e=>{if(e.key==="Enter")ask()});
  section.querySelectorAll(".sugg button").forEach(b=>b.addEventListener("click",()=>ask(b.textContent)));
}
document.querySelectorAll("section.ask").forEach(setupAsk);
/* ---------- clinic view: data-readiness triage, all rows synthetic ---------- */
const STATUS_WORD={certified:["cert","certified"],provisional:["prov","provisional"],building:["build","needs data"],
  not_significant:["nosig","no cycle found"],rejected:["rej","✕ rejected"]};
const cell=(tr,text,cls)=>{const td=document.createElement("td");if(cls)td.className=cls;td.textContent=text;tr.appendChild(td);return td};
/* the fold column: only a certified result has a phase to fold on */
function miniFold(r){
  const s=document.createElementNS(SV,"svg");s.setAttribute("viewBox","0 0 84 26");s.style.width="84px";
  if(!isCertified(r)){s.setAttribute("aria-label","No fold: no certified period");const t=el("text",{class:"tk",x:2,y:17});t.textContent="—";s.appendChild(t);return s}
  const g=geom(r.window),ym=yMax(r);
  s.setAttribute("role","img");s.setAttribute("aria-label",`Fold on ${r.period_days.toFixed(1)} days: ${r.in_window} of ${r.n_entries} entries inside one window`);
  (g.wraps?[[g.start,1],[0,g.end]]:[[g.start,g.end]]).forEach(([a,b])=>s.appendChild(el("rect",{x:2+a*80,y:1,width:Math.max(1,(b-a)*80),height:24,rx:3,fill:"#FFF4E3"})));
  for(let i=0;i<r.t.length;i++){const h=inWin(g,r.phase[i]);
    s.appendChild(el("circle",{cx:(2+r.phase[i]*80).toFixed(1),cy:(24-(r.y[i]/ym)*20).toFixed(1),r:1.5,fill:h?"#F58B00":"#2563EB",opacity:h?1:.5}))}
  return s;
}
function renderCohort(c){
  state.cohort=c;
  const tb=$("cohort");tb.replaceChildren();
  const rows=c.rows,n=s=>rows.filter(r=>r.status===s).length;
  setText("cCert",n("certified"));setText("cProv",n("provisional"));setText("cBuild",n("building"));setText("cRej",n("rejected"));
  setText("cCertF","significant and referee-clean");setText("cProvF","candidate forming, not confirmed");
  setText("cBuildF","too little diary to search yet");setText("cRejF","failed a referee check");
  const ns=n("not_significant");
  setText("cohortNote",`${rows.length} patients. ${ns} with enough data and no cycle found at this confidence. These counts describe diary readiness, not who should be treated. ${c.marker}`);
  rows.forEach(row=>{
    const tr=document.createElement("tr"),r=row.result,cert=row.status==="certified";
    tr.tabIndex=0;tr.dataset.id=row.id;
    if(state.selected===row.id)tr.setAttribute("aria-current","true");
    const pid=document.createElement("td");pid.className="pid";pid.textContent=row.id;
    const em=document.createElement("em");em.textContent=row.condition;pid.appendChild(em);tr.appendChild(pid);
    cell(tr,row.n_entries,"n");cell(tr,Math.round(row.span_days)+" d","n");
    cell(tr,row.n_cycles!=null?row.n_cycles.toFixed(1):"—","n");
    cell(tr,cert?row.period_days.toFixed(1)+" d":"—","r n");
    cell(tr,row.status==="building"?"—":fmtFap(row.fap),"r n");
    cell(tr,row.snr!=null&&cert?row.snr.toFixed(1):"—","r n");
    cell(tr,row.referee_total?row.referee_pass+"/"+row.referee_total:"—");
    const f=document.createElement("td");f.style.width="92px";f.appendChild(miniFold(r));tr.appendChild(f);
    const st=document.createElement("td"),tag=document.createElement("span"),w=STATUS_WORD[row.status]||["prov",row.status];
    tag.className="tag "+w[0];tag.textContent=w[1];st.appendChild(tag);tr.appendChild(st);
    const open=()=>openPatient(row);
    tr.addEventListener("click",open);
    tr.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();open()}});
    tb.appendChild(tr)});
}
function openPatient(row){
  state.selected=row.id;
  document.querySelectorAll("#cohort tr").forEach(x=>{if(x.dataset.id===row.id)x.setAttribute("aria-current","true");else x.removeAttribute("aria-current")});
  markSample(null);go("overview");render(row.result);
  document.dispatchEvent(new CustomEvent("spectre:diary"));
  setMsg(`${row.id} ${row.condition}: synthetic demonstration patient.`);
}
let cohortLoading=null;
function ensureCohort(){
  if(state.cohort)return Promise.resolve(state.cohort);
  if(cohortLoading)return cohortLoading;
  setText("cohortNote","Analysing the cohort. The first request takes about two minutes while the engine runs on every diary.");
  cohortLoading=getLive("cohort","cohort.json").then(c=>{renderCohort(c);return c})
    .catch(e=>{setText("cohortNote",e.message);cohortLoading=null;throw e});
  return cohortLoading;
}
/* ---------- routing: #overview #log #chat #signal #calendar #clinic ---------- */
const TAB_TITLE={overview:"Overview",log:"Log entry",chat:"Ask Spectre",signal:"Signal",calendar:"Calendar",clinic:"Clinic"};
const PATIENT_TABS=new Set(["overview","signal","calendar"]);
const isTab=t=>Object.prototype.hasOwnProperty.call(TAB_TITLE,t);
let currentTab="overview";
const markNav=t=>document.querySelectorAll("#mainnav button").forEach(b=>{
  if(b.dataset.tab===t)b.setAttribute("aria-current","page");else b.removeAttribute("aria-current")});
function showTab(t){
  currentTab=t;
  $("patient").hidden=!PATIENT_TABS.has(t);
  document.querySelectorAll("#patient > [data-tab]").forEach(s=>{s.hidden=s.dataset.tab!==t});
  document.querySelectorAll("main > [data-tab]").forEach(s=>{s.hidden=s.dataset.tab!==t});
  setText("pageTitle",TAB_TITLE[t]);
  document.title=TAB_TITLE[t]+" · Spectre";
  document.body.dataset.tab=t;
  markNav(t);
  /* the sidebar's contextual block: diaries everywhere, threads on Ask Spectre */
  $("pickDiaries").hidden=t==="chat";
  $("pickThreads").hidden=t!=="chat";
  if(t==="clinic")ensureCohort().catch(()=>{});
  document.dispatchEvent(new CustomEvent("spectre:tab",{detail:t}));
  scrollTo(0,0)}
/* every navigation goes through the hash, so each screen is linkable */
function go(t){if(location.hash==="#"+t)showTab(t);else location.hash=t}
/* an empty hash (Back to the bare address) means overview; other hashes such as #main are ignored */
addEventListener("hashchange",()=>{const t=location.hash.slice(1)||"overview";if(isTab(t))showTab(t)});
document.querySelectorAll("#mainnav button").forEach(b=>b.addEventListener("click",()=>go(b.dataset.tab)));
{const t=location.hash.slice(1);showTab(isTab(t)?t:"overview")}
renderDiaryList();

/* ?view=clinic opens the clinic table; ?patient=ID opens that cohort patient */
{const q=new URLSearchParams(location.search),pid=q.get("patient");
  if(pid||q.get("view")==="clinic"){
    if(!pid)go("clinic");
    ensureCohort().then(c=>{const row=pid&&c.rows.find(r=>r.id===pid);if(row)openPatient(row)}).catch(()=>{})}}
