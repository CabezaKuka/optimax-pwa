// Estadísticas de producto: cinco eventos, sin medidas ni datos de licencia.
import { SERVIDOR } from "./licencia-config.js";
const KEY="optimax-analytics-v1", DAY=86400000;
let state=null, session=null, module="", interacted=false, seen=new Set(), sending=false, enabled=false;
const safe=v=>typeof v==="string"&&/^[a-zA-Z0-9_.-]{1,80}$/.test(v)?v:"";
function save(){try{localStorage.setItem(KEY,JSON.stringify(state));}catch{}}
function read(){try{return JSON.parse(localStorage.getItem(KEY)||"null");}catch{return null;}}
export function analyticsConsent(value){
  try {
    localStorage.setItem(KEY+"-consent",value?"yes":"no");
    if(!value){localStorage.removeItem(KEY);state=null;session=null;seen.clear();enabled=false;}
    else startAnalytics();
  }catch{}
}
export function startAnalytics(){
  try {
    if(enabled||localStorage.getItem(KEY+"-consent")!=="yes"||navigator.globalPrivacyControl===true||navigator.doNotTrack==="1")return;
    state=read()||{visitor:crypto.randomUUID(),queue:[],source:"",campaign:"",content:""};
    state.queue=(Array.isArray(state.queue)?state.queue:[]).filter(e=>Date.parse(e.at)>Date.now()-7*DAY).slice(-100);
    const p=new URLSearchParams(location.search);
    if(p.has("utm_source")||p.has("utm_campaign")||p.has("utm_content")){
      state.source=safe(p.get("utm_source"));state.campaign=safe(p.get("utm_campaign"));state.content=safe(p.get("utm_content"));
    }else if(!state.source&&p.has("fbclid"))state.source="facebook";
    session=crypto.randomUUID();enabled=true;save();track("app_open","");
    if(module)track("module_open",module);
  }catch{enabled=false;}
}
export function analyticsModule(id){module=id||"";interacted=false;if(module)track("module_open",module);}
export function analyticsInteraction(){if(module)interacted=true;}
export function analyticsDesign(id){if(interacted&&module===id)track("design_generated",id);}
export function track(event,mod=module){
  try{
    if(!enabled||!state||!session)return;
    const key=event+":"+mod;if(seen.has(key))return;
    seen.add(key);
    state.queue.push({id:crypto.randomUUID(),visitor:state.visitor,session,event,module:mod,at:new Date().toISOString(),source:state.source,campaign:state.campaign,content:state.content,device:/Android|iPhone|iPad|Mobile/i.test(navigator.userAgent)?"mobile":"desktop"});
    state.queue=state.queue.slice(-100);save();void flush();
  }catch{}
}
async function flush(){
  if(!enabled||sending||!state?.queue?.length)return;
  sending=true;
  const current=state, items=current.queue.slice(0,20);
  try{
    const r=await fetch(SERVIDOR.replace(/\/$/,"")+"/api/analytics/events",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({events:items}),keepalive:true,credentials:"omit",signal:AbortSignal.timeout(10000)});
    if((r.ok||r.status===400)&&state===current){const ids=new Set(items.map(e=>e.id));state.queue=state.queue.filter(e=>!ids.has(e.id));save();}
  }catch{}finally{sending=false;}
}
export function setupAnalytics(){
  try{
    const wrap=document.createElement("div");wrap.style.cssText="padding:8px;text-align:center;font-size:12px;color:inherit";
    const note=document.createElement("span");note.textContent="Estadísticas opcionales de uso (sin medidas, diseños ni datos de licencia). ";
    const yes=document.createElement("button");yes.type="button";yes.textContent="Aceptar";
    const no=document.createElement("button");no.type="button";no.textContent="No aceptar";
    const pref=document.createElement("button");pref.type="button";pref.textContent="Privacidad de estadísticas";
    const controls=document.createElement("span");controls.append(note,yes," ",no);wrap.append(pref," ",controls);
    controls.hidden=!!localStorage.getItem(KEY+"-consent");
    pref.onclick=()=>{controls.hidden=!controls.hidden;};
    yes.onclick=()=>{analyticsConsent(true);controls.hidden=true;};
    no.onclick=()=>{analyticsConsent(false);controls.hidden=true;};
    document.body.append(wrap);
    startAnalytics();
    window.addEventListener("online",flush);
    window.addEventListener("pagehide",flush);
    setInterval(flush,15000);
  }catch{}
}
