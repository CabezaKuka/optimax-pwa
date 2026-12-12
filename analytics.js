// Estadísticas de producto: cinco eventos, sin medidas ni datos de licencia.
import { SERVIDOR } from "./licencia-config.js";
// El identificador existe únicamente en memoria durante esta apertura de la app.
let state=null, session=null, module="", interacted=false, seen=new Set(), sending=false, enabled=false;
const safe=v=>typeof v==="string"&&/^[a-zA-Z0-9_.-]{1,80}$/.test(v)?v:"";
export function startAnalytics(){
  try {
    if(enabled||navigator.globalPrivacyControl===true||navigator.doNotTrack==="1")return;
    session=crypto.randomUUID();
    state={visitor:session,queue:[],source:"",campaign:"",content:""};
    const p=new URLSearchParams(location.search);
    state.source=safe(p.get("utm_source"))||(p.has("fbclid")?"facebook":"");
    state.campaign=safe(p.get("utm_campaign"));state.content=safe(p.get("utm_content"));
    enabled=true;track("app_open","");
    if(module)track("module_open",module);
  }catch{enabled=false;}
}
export function analyticsModule(id){module=id||"";interacted=false;if(module)track("module_open",module);}
export function analyticsInteraction(id){if(module===id)interacted=true;}
export function analyticsDesign(id){if(interacted&&module===id)track("design_generated",id);}
export function track(event,mod=module){
  try{
    if(!enabled||!state||!session)return;
    const key=event+":"+mod;if(seen.has(key))return;
    seen.add(key);
    state.queue.push({id:crypto.randomUUID(),visitor:state.visitor,session,event,module:mod,at:new Date().toISOString(),source:state.source,campaign:state.campaign,content:state.content,device:/Android|iPhone|iPad|Mobile/i.test(navigator.userAgent)?"mobile":"desktop"});
    state.queue=state.queue.slice(-100);void flush();
  }catch{}
}
async function flush(){
  if(!enabled||sending||!state?.queue?.length)return;
  sending=true;
  const current=state, items=current.queue.slice(0,20);
  let delivered=false;
  try{
    const r=await fetch(SERVIDOR.replace(/\/$/,"")+"/api/analytics/events",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({events:items}),keepalive:true,credentials:"omit",signal:AbortSignal.timeout(10000)});
    if((r.ok||r.status===400)&&state===current){delivered=true;const ids=new Set(items.map(e=>e.id));state.queue=state.queue.filter(e=>!ids.has(e.id));}
  }catch{}finally{sending=false;if(delivered&&enabled&&state?.queue?.length)void flush();}
}
export function setupAnalytics(){
  try{
    const link=document.createElement("a");
    link.href="#";link.textContent="Privacidad";link.style.cssText="display:block;text-align:center;font-size:12px;padding:4px;color:inherit";
    link.addEventListener("click",e=>{
      e.preventDefault();
      const d=document.createElement("dialog");
      const p=document.createElement("p");p.textContent="Registramos estadísticas de uso de esta sesión: apertura, módulo, diseño generado, interés PRO e inicio de pago. No enviamos medidas, diseños, datos de licencia ni identificadores persistentes. Retención en el servidor: 90 días. Se respeta la señal de privacidad del navegador.";
      const stop=document.createElement("button");stop.type="button";stop.textContent="Desactivar estadísticas de esta sesión";
      stop.onclick=()=>{enabled=false;if(state)state.queue=[];d.close();};
      const close=document.createElement("button");close.type="button";close.textContent="Cerrar";close.onclick=()=>d.close();
      d.append(p,stop,close);d.addEventListener("close",()=>d.remove(),{once:true});document.body.append(d);d.showModal();
    });
    document.body.append(link);
    startAnalytics();
    window.addEventListener("online",flush);
    const finalSend=()=>{
      if(!enabled||!state?.queue?.length)return;
      // Duplicate in-flight events are safe: SQLite deduplicates by event id.
      try{navigator.sendBeacon(SERVIDOR.replace(/\/$/,"")+"/api/analytics/events",new Blob([JSON.stringify({events:state.queue.slice(0,20)})],{type:"text/plain"}));}catch{}
    };
    window.addEventListener("pagehide",finalSend);
    document.addEventListener("visibilitychange",()=>{if(document.hidden)finalSend();});
    setInterval(flush,15000);
  }catch{}
}
