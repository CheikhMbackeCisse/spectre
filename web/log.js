/* log.js - the Log entry screen: add and edit entries in one of the user's own diaries,
   export them as a CSV that engine/ingest.py load_csv reads, and analyse them through POST /analyse.
   Shares the page's global scope with app.js (diaries, saveDiaries, selectDiary, newDiary, render, go). */
"use strict"; // keeps the functions below inside this block, so they cannot replace app.js globals
{
const form=$("logForm"),dateIn=$("logDate"),intIn=$("logInt"),intOut=$("logIntOut"),noteIn=$("logNote");
const submit=$("logSubmit"),cancel=$("logCancel"),msg=$("logMsg");
let editing=null; // the date of the entry being edited, or null

const pad=n=>String(n).padStart(2,"0");
const todayISO=()=>{const d=new Date();return `${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())}`};
const isoDate=s=>/^\d{4}-\d{2}-\d{2}$/.test(s)&&!isNaN(new Date(s+"T00:00:00"));
const fmtDay=s=>new Date(s+"T00:00:00").toLocaleDateString("en-GB",{day:"numeric",month:"short",year:"numeric"});
const say=(text,err)=>{msg.textContent=text;msg.classList.toggle("err",!!err)};

/* the diary entries go into: the open one of the user's diaries, else the first one, else none yet */
const target=()=>activeUserDiary()||diaries[0]||null;

/* CSV in the shape load_csv reads: a date column (ISO 8601) and a numeric intensity column.
   The note is an extra column; load_csv ignores columns it does not use. */
const csvCell=s=>/[",\r\n]/.test(s)?'"'+s.replace(/"/g,'""')+'"':s;
function toCSV(d){
  const rows=[...d.entries].sort((a,b)=>a.date<b.date?-1:a.date>b.date?1:0);
  return "date,intensity,note\n"+rows.map(e=>`${e.date},${e.intensity},${csvCell(e.note||"")}`).join("\n")+"\n";
}
const fileName=d=>(d.name.replace(/[^\w\- ]+/g,"").trim().replace(/\s+/g,"_")||"diary")+".csv";

function resetForm(){
  editing=null;dateIn.value=todayISO();intIn.value=5;intOut.value="5";noteIn.value="";
  submit.textContent="Add entry";cancel.hidden=true;
}

function renderLog(){
  const d=target(),tb=$("logRows");tb.replaceChildren();
  $("logDiaryTitle").textContent=d?d.name:"Your diary";
  const n=d?d.entries.length:0;
  $("logExport").disabled=!n;$("logAnalyse").disabled=!n;
  if(!d||!n){
    $("logSummary").textContent=d?"No entries yet.":"No diary yet. Your first entry starts one, called My diary.";
    return}
  const dates=d.entries.map(e=>e.date).sort(),span=Math.round((new Date(dates[n-1]+"T00:00:00")-new Date(dates[0]+"T00:00:00"))/864e5);
  $("logSummary").textContent=`${n} ${n===1?"entry":"entries"} over ${span} ${span===1?"day":"days"}. Most recent ${fmtDay(dates[n-1])}.`
    +(d.dirty||!d.result?" Not analysed since the last change.":"");
  [...d.entries].sort((a,b)=>a.date<b.date?1:a.date>b.date?-1:0).slice(0,8).forEach(e=>{
    const tr=document.createElement("tr"),td=t=>{const c=document.createElement("td");if(t!=null)c.textContent=t;tr.appendChild(c);return c};
    td(fmtDay(e.date));
    const v=td(String(e.intensity));v.className="n";v.style.fontWeight="600";
    /* raw entries are uncertified data: blue, never the signal colour */
    const bar=document.createElement("i");bar.className="lbar";bar.style.width=Math.max(2,e.intensity*10)+"%";bar.setAttribute("aria-hidden","true");
    td().appendChild(bar);
    const act=td();act.style.textAlign="right";
    const b=document.createElement("button");b.type="button";b.className="rowact";b.textContent="Edit";
    b.setAttribute("aria-label","Edit the entry of "+fmtDay(e.date));
    b.addEventListener("click",()=>startEdit(e));act.appendChild(b);
    tb.appendChild(tr)});
}

function startEdit(e){
  editing=e.date;dateIn.value=e.date;intIn.value=e.intensity;intOut.value=String(e.intensity);noteIn.value=e.note||"";
  submit.textContent="Save entry";cancel.hidden=false;say("");dateIn.focus();
}

intIn.addEventListener("input",()=>{intOut.value=intIn.value});
cancel.addEventListener("click",()=>{resetForm();say("")});

form.addEventListener("submit",ev=>{
  ev.preventDefault();
  const date=dateIn.value,intensity=Number(intIn.value),note=noteIn.value.trim();
  if(!isoDate(date)){say("Choose a date.",true);dateIn.focus();return}
  if(!(intensity>=0&&intensity<=10)){say("Intensity runs from 0 to 10.",true);return}
  let d=target();
  if(!d)d=newDiary("My diary");
  /* one entry per day: load_csv keeps only the first row of a repeated date, so a second entry
     on the same day replaces the first instead of being silently dropped later */
  const replaced=d.entries.some(e=>e.date===date&&e.date!==editing);
  d.entries=d.entries.filter(e=>e.date!==date&&e.date!==editing);
  d.entries.push({date,intensity,note});
  d.dirty=true;
  const kept=saveDiaries();
  const wasEditing=editing!==null;
  resetForm();renderLog();renderDiaryList();selectDiary(d.id);
  say((wasEditing?"Entry saved.":replaced?`The entry of ${fmtDay(date)} was replaced.`:"Entry added.")
    +(kept?"":" This browser is not keeping your entries; use Export CSV before you close the page."),!kept);
});

$("logExport").addEventListener("click",()=>{
  const d=target();if(!d||!d.entries.length)return;
  const url=URL.createObjectURL(new Blob([toCSV(d)],{type:"text/csv"})),a=document.createElement("a");
  a.href=url;a.download=fileName(d);document.body.appendChild(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
  say(`Exported ${fileName(d)}.`);
});

$("logAnalyse").addEventListener("click",async()=>{
  const d=target();if(!d||!d.entries.length)return;
  const btn=$("logAnalyse");btn.disabled=true;say(`Analysing ${d.name}…`);
  const fd=new FormData();fd.append("file",new File([toCSV(d)],fileName(d),{type:"text/csv"}));
  try{
    const r=await getJSON("analyse",{method:"POST",body:fd});
    r.label=d.name;d.result=r;d.dirty=false;saveDiaries();
    say("");selectDiary(d.id);renderLog();go("overview");
  }catch(e){
    /* a static host (GitHub Pages, file://) has no /analyse: 404 or 405, or no answer at all */
    if(/could not be reached|answered (404|405|501)/.test(e.message))
      say("Logging works offline, but analysing needs the local API. Start it with python -m api.app (see TESTING.md), then choose Analyse again.",true);
    else say(e.message,true);
  }finally{btn.disabled=!(target()&&target().entries.length)}
});

document.addEventListener("spectre:tab",e=>{if(e.detail==="log"){if(!editing)resetForm();renderLog()}});
document.addEventListener("spectre:diary",()=>{if(currentTab==="log")renderLog()});
resetForm();renderLog();
if(!storageOk)say("This browser is not keeping data between visits. Entries last until the page is closed; use Export CSV to keep them.",true);
}
