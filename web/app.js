const SV="http://www.w3.org/2000/svg",tip=document.getElementById("tip");
let seed=7;const rnd=()=>(seed=(seed*1103515245+12345)&0x7fffffff)/0x7fffffff;
const gauss=()=>(rnd()+rnd()+rnd()+rnd()-2)/1.2;
const el=(n,a={})=>{const e=document.createElementNS(SV,n);for(const k in a)e.setAttribute(k,a[k]);return e};
const PERIOD=26.4,PHASE=.46,HALF=.075;
const show=(e,h)=>{tip.innerHTML=h;tip.style.opacity=1;tip.style.left=Math.min(e.clientX+14,innerWidth-200)+"px";tip.style.top=(e.clientY-42)+"px"};
const hide=()=>tip.style.opacity=0;
const hover=(n,h)=>{n.addEventListener("pointerenter",e=>show(e,h));n.addEventListener("pointermove",e=>show(e,h));n.addEventListener("pointerleave",hide)};
const inWin=p=>Math.min(Math.abs(p-PHASE),1-Math.abs(p-PHASE))<HALF;

const entries=[];
for(let d=4;d<241;d+=3+Math.floor(rnd()*11)){
  if(d>128&&d<150)continue;
  const ph=((d/PERIOD)%1+1)%1,dist=Math.min(Math.abs(ph-PHASE),1-Math.abs(ph-PHASE));
  const burst=dist<HALF?.72*(1-dist/HALF)+.14:0;
  entries.push({d,ph,v:Math.max(.05,Math.min(.97,.13+.10*rnd()+burst+gauss()*.05))});
}
const frame=(s,W,H,p,xs,ys)=>{
  (ys||[]).forEach(([y,l])=>{s.appendChild(el("line",{class:"gl",x1:p.l,y1:y,x2:W-p.r,y2:y}));
    const t=el("text",{class:"tk",x:p.l-10,y:y+4.5,"text-anchor":"end"});t.textContent=l;s.appendChild(t)});
  s.appendChild(el("line",{class:"ax",x1:p.l,y1:H-p.b,x2:W-p.r,y2:H-p.b}));
  xs.forEach(([x,l])=>{const t=el("text",{class:"tk",x,y:H-p.b+22,"text-anchor":"middle"});t.textContent=l;s.appendChild(t)});
};

(()=>{const s=document.getElementById("fold"),W=700,H=270,p={l:44,r:12,t:20,b:34};
  const X=v=>p.l+v*(W-p.l-p.r),Y=v=>H-p.b-v*(H-p.t-p.b);
  s.appendChild(el("rect",{x:X(PHASE-HALF),y:p.t,width:X(PHASE+HALF)-X(PHASE-HALF),height:H-p.t-p.b,fill:"#FFF4E3",rx:7}));
  frame(s,W,H,p,[[X(0),"start"],[X(.25),"¼"],[X(.5),"half"],[X(.75),"¾"],[X(1),"end"]],[[Y(0),"0"],[Y(.5),"5"],[Y(1),"10"]]);
  const l=el("text",{class:"dl",x:X(PHASE),y:p.t-4,"text-anchor":"middle",fill:"#B86800"});l.textContent="attack window";s.appendChild(l);
  entries.forEach(e=>{const h=inWin(e.ph);
    const c=el("circle",{cx:X(e.ph),cy:Y(e.v),r:h?5.5:4.5,fill:h?"#F58B00":"#2563EB",stroke:"#fff","stroke-width":2,opacity:h?1:.82});
    hover(c,`<b>Day ${e.d}</b> · intensity ${(e.v*10).toFixed(1)} · ${h?"inside":"outside"} window`);s.appendChild(c)})})();

(()=>{const s=document.getElementById("gauge"),cx=160,cy=150,R=104;
  const pt=(a,r)=>[cx+r*Math.cos(Math.PI*(1-a)),cy-r*Math.sin(Math.PI*(1-a))];
  const arc=(a0,a1,c)=>{const[x0,y0]=pt(a0,R),[x1,y1]=pt(a1,R);
    s.appendChild(el("path",{d:`M${x0} ${y0}A${R} ${R} 0 0 1 ${x1} ${y1}`,fill:"none",stroke:c,"stroke-width":20,"stroke-linecap":"round"}))};
  arc(0,PHASE-HALF,"#BFDBFE");arc(PHASE-HALF,PHASE+HALF,"#F58B00");arc(PHASE+HALF,1,"#BFDBFE");
  const[nx,ny]=pt(19/PERIOD,R);
  s.appendChild(el("circle",{cx:nx,cy:ny,r:9,fill:"#1D4ED8",stroke:"#fff","stroke-width":3}));
  const a=el("text",{x:cx,y:cy-24,"text-anchor":"middle",fill:"#0B0B0C",style:"font:700 38px Inter,sans-serif;letter-spacing:-.03em"});a.textContent="19";
  const b=el("text",{x:cx,y:cy-4,"text-anchor":"middle",class:"tk"});b.textContent="of 26.4 days";
  const c=el("text",{x:cx,y:cy+26,"text-anchor":"middle",class:"dl",fill:"#B86800"});c.textContent="approaching the window";
  s.append(a,b,c)})();

(()=>{const s=document.getElementById("pgram"),W=640,H=250,p={l:44,r:16,t:22,b:34};
  const X=v=>p.l+((Math.log(v)-Math.log(3))/(Math.log(80)-Math.log(3)))*(W-p.l-p.r),Y=v=>H-p.b-v*(H-p.t-p.b);
  const d=el("defs"),g=el("linearGradient",{id:"bg",x1:0,y1:0,x2:0,y2:1});
  g.append(el("stop",{offset:"0%","stop-color":"#2563EB","stop-opacity":".26"}),el("stop",{offset:"100%","stop-color":"#2563EB","stop-opacity":"0"}));
  d.appendChild(g);s.appendChild(d);
  frame(s,W,H,p,[[X(3),"3 d"],[X(7),"7"],[X(13.2),"13"],[X(26.4),"26"],[X(50),"50"],[X(80),"80"]],[[Y(0),"0"],[Y(.5),".5"],[Y(1),"1"]]);
  const bump=(v,c,w,a)=>a*Math.exp(-Math.pow(Math.log(v/c)/w,2)),pts=[];
  for(let i=0;i<=320;i++){const v=3*Math.pow(80/3,i/320);
    pts.push([X(v),Y(Math.min(.055+.04*Math.abs(gauss())+bump(v,26.4,.035,.93)+bump(v,13.2,.03,.26),1))])}
  const d2="M"+pts.map(q=>q[0].toFixed(1)+" "+q[1].toFixed(1)).join("L");
  s.appendChild(el("path",{d:d2+`L${X(80)} ${Y(0)}L${X(3)} ${Y(0)}Z`,fill:"url(#bg)"}));
  s.appendChild(el("path",{d:d2,fill:"none",stroke:"#2563EB","stroke-width":2,"stroke-linejoin":"round"}));
  s.appendChild(el("line",{x1:X(26.4),y1:p.t,x2:X(26.4),y2:H-p.b,stroke:"#F58B00","stroke-width":1.5,"stroke-dasharray":"3 4"}));
  s.appendChild(el("circle",{cx:X(26.4),cy:Y(.93),r:6,fill:"#F58B00",stroke:"#fff","stroke-width":2.5}));
  const t=el("text",{class:"dl",x:X(26.4)+11,y:Y(.95),fill:"#B86800"});t.textContent="26.4 d";s.appendChild(t);
  const h=el("text",{class:"tk",x:X(13.2),y:Y(.29),"text-anchor":"middle"});h.textContent="harmonic";s.appendChild(h)})();

(()=>{const s=document.getElementById("raw"),W=1000,H=220,p={l:44,r:14,t:18,b:34};
  const X=d=>p.l+(d/241)*(W-p.l-p.r),Y=v=>H-p.b-v*(H-p.t-p.b);
  const d=el("defs"),pat=el("pattern",{id:"hatch",width:6,height:6,patternTransform:"rotate(45)",patternUnits:"userSpaceOnUse"});
  pat.appendChild(el("line",{x1:0,y1:0,x2:0,y2:6,stroke:"#2563EB","stroke-width":3.2,opacity:".5"}));
  d.appendChild(pat);s.appendChild(d);
  s.appendChild(el("rect",{x:X(128),y:p.t,width:X(150)-X(128),height:H-p.t-p.b,fill:"#F8F9FB",rx:6}));
  frame(s,W,H,p,[[X(0),"day 0"],[X(60),"60"],[X(120),"120"],[X(180),"180"],[X(240),"240"]],[[Y(0),"0"],[Y(.5),"5"],[Y(1),"10"]]);
  const g=el("text",{class:"tk",x:X(139),y:Y(.84),"text-anchor":"middle"});g.textContent="21 days, no entries";s.appendChild(g);
  entries.forEach(e=>{const h=inWin(e.ph);
    const r=el("rect",{x:X(e.d)-3.5,y:Y(e.v),width:7,height:Y(0)-Y(e.v),rx:3.5,fill:h?"#F58B00":"url(#hatch)"});
    hover(r,`<b>Day ${e.d}</b> · intensity ${(e.v*10).toFixed(1)}`);s.appendChild(r)})})();

(()=>{const c=document.getElementById("cal"),steps=["#EFF6FF","#DBEAFE","#BFDBFE","#60A5FA","#2563EB","#1D4ED8"];
  for(let k=0;k<30;k++){
    const ph=(((19+k)/PERIOD)%1+1)%1,dist=Math.min(Math.abs(ph-PHASE),1-Math.abs(ph-PHASE));
    const i=document.createElement("i");
    i.style.background=steps[Math.max(0,Math.min(5,5-Math.round(dist/.5*5)))];
    if(inWin(ph))i.dataset.w="1";
    const dt=new Date(2026,11,2+k);
    hover(i,`<b>${dt.toLocaleDateString("en-GB",{day:"numeric",month:"short"})}</b> · ${inWin(ph)?"inside window":"outside window"}`);
    c.appendChild(i)}})();

/* cohort table */
(()=>{
  const rows=[
    ["MIG-04","Migraine",38,241,9.1,"26.4 d","0.04%","7.1","3/4","15 Dec","strong"],
    ["SZR-11","Focal epilepsy",71,402,15.2,"26.1 d","0.01%","9.4","4/4","9 Dec","strong"],
    ["CLH-02","Cluster headache",54,96,13.7,"7.0 d","0.3%","5.2","4/4","6 Dec","strong"],
    ["END-07","Endometriosis",33,208,7.4,"28.2 d","1.8%","3.9","3/4","21 Dec","weak"],
    ["SZR-19","Focal epilepsy",46,330,11.0,"29.8 d","2.4%","3.4","2/4","27 Dec","weak"],
    ["MIG-22","Migraine",19,121,4.6,"—","—","—","—","needs data","none"],
  ];
  const tb=document.getElementById("cohort");
  rows.forEach((r,idx)=>{
    const tr=document.createElement("tr");
    if(!idx)tr.setAttribute("aria-selected","true");
    const spark=r[10]==="none"?'<span class="tk" style="color:#98A1B0">—</span>':miniFold(r[10]==="strong"?.9:.5);
    tr.innerHTML=`<td class="pid">${r[0]}<em>${r[1]}</em></td><td class="n">${r[2]}</td><td class="n">${r[3]} d</td>
      <td class="n">${r[4]}</td><td class="r n">${r[5]}</td><td class="r n">${r[6]}</td><td class="r n">${r[7]}</td>
      <td><span class="tag ${r[10]}">${r[8]}</span></td><td style="width:92px">${spark}</td><td class="r n">${r[9]}</td>`;
    tr.addEventListener("click",()=>{tb.querySelectorAll("tr").forEach(x=>x.removeAttribute("aria-selected"));tr.setAttribute("aria-selected","true")});
    tb.appendChild(tr)})})();

function miniFold(strength){
  let o='<svg viewBox="0 0 84 26" style="width:84px">';
  o+='<rect x="34" y="1" width="16" height="24" rx="3" fill="#FFF4E3"/>';
  for(let i=0;i<26;i++){
    const x=2+i*3.1,ph=i/26,d=Math.abs(ph-.5),hot=d<.1;
    const v=hot?strength*(1-d/.1)*18+4:4+Math.abs(gauss())*3*(1-strength);
    o+=`<circle cx="${x.toFixed(1)}" cy="${(24-v).toFixed(1)}" r="1.9" fill="${hot?"#F58B00":"#2563EB"}" opacity="${hot?1:.55}"/>`}
  return o+"</svg>"}

/* view switch */
const vP=document.getElementById("vPatient"),vC=document.getElementById("vClinic");
const setView=p=>{
  document.getElementById("patient").hidden=!p;
  document.getElementById("clinic").hidden=p;
  vP.setAttribute("aria-pressed",p);vC.setAttribute("aria-pressed",!p);
  document.querySelectorAll("#mainnav button").forEach((b,i)=>b.toggleAttribute("aria-current",i===0&&true));
  scrollTo(0,0)};
vP.onclick=()=>setView(true);vC.onclick=()=>setView(false);

document.querySelectorAll("#mainnav button,#mobilenav button").forEach(b=>b.addEventListener("click",()=>{
  const g=b.parentElement;g.querySelectorAll("button").forEach(x=>x.removeAttribute("aria-current"));
  b.setAttribute("aria-current","page")}));
