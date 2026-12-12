// Estadísticas de producto: cinco eventos, sin medidas ni datos de licencia.
import { SERVIDOR } from "./licencia-config.js";
const VERSION = "70", INACTIVIDAD = 30*60*1000;
const endpoint = SERVIDOR.replace(/\/$/,"")+"/api/analytics/events";
const MODULOS = new Set(["chapa","portones","barras","guillotina"]);
const EVENTOS = new Set(["app_open","module_open","design_generated","pro_click","checkout_open"]);
let state=null, session=null, module="", interacted=false, seen=new Set(), sending=false, enabled=false, stopped=false, lastActivity=0;
let stats={generated:0,accepted:0,rejected:0,lastEvent:"",lastAck:"",error:"",status:"Sin iniciar"};
const safe=v=>typeof v==="string"&&/^[a-zA-Z0-9_.-]{1,80}$/.test(v)?v:"";
function uuid(){
  if(typeof crypto.randomUUID==="function")return crypto.randomUUID();
  const bytes=crypto.getRandomValues(new Uint8Array(16));
  bytes[6]=(bytes[6]&15)|64;bytes[8]=(bytes[8]&63)|128;
  const h=Array.from(bytes,b=>b.toString(16).padStart(2,"0")).join("");
  return h.slice(0,8)+"-"+h.slice(8,12)+"-"+h.slice(12,16)+"-"+h.slice(16,20)+"-"+h.slice(20);
}
function newSession(atribucion,entrada="resume"){
  session=uuid();seen=new Set();interacted=false;lastActivity=Date.now();
  Object.assign(state,atribucion);
  queueEvent("app_open","");
  if(module)queueEvent("module_open",module,entrada);
}
function activity(){
  if(!enabled)return;
  try{
    if(Date.now()-lastActivity>=INACTIVIDAD)newSession({source:"",campaign:"",content:""});
    lastActivity=Date.now();
  }catch(e){stats.error="No se pudo renovar la sesión";}
}
export function startAnalytics(){
  if(enabled||stopped)return;
  try{
    // DNT no bloquea estas estadísticas propias de funcionamiento. GPC y la baja voluntaria se respetan.
    if(navigator.globalPrivacyControl===true){stats.status="Desactivado por Global Privacy Control";return;}
    const p=new URLSearchParams(location.search);
    state={queue:[],source:"",campaign:"",content:""};
    enabled=true;
    newSession({source:safe(p.get("utm_source"))||(p.has("fbclid")?"facebook":""),campaign:safe(p.get("utm_campaign")),content:safe(p.get("utm_content"))},"landing");
    stats.status="Activo";
  }catch(e){enabled=false;stats.status="No iniciado";stats.error="No se pudo generar la sesión: "+String(e?.message||e);}
}
export function analyticsModule(id,entry="navigation"){
  module=MODULOS.has(id)?id:"";interacted=false;
  activity();
  if(module)queueEvent("module_open",module,entry);
}
export function analyticsInteraction(id=module){if(module===id&&module){activity();interacted=true;}}
export function analyticsDesign(id){if(interacted&&module===id)queueEvent("design_generated",id);}
export function track(event,mod=module){activity();queueEvent(event,mod);}
function queueEvent(event,mod,entry=""){
  try{
    if(!enabled||!state||!session||!EVENTOS.has(event))return;
    mod=MODULOS.has(mod)?mod:"";
    if((event==="module_open"||event==="design_generated")&&!mod)return;
    entry=event==="module_open"&&["landing","navigation","resume"].includes(entry)?entry:"";
    // Una utilización por módulo/sesión; los tipos de entrada se distinguen sin inflar sesiones.
    const key=event+":"+mod+":"+entry;
    if(seen.has(key))return;
    const row={id:uuid(),visitor:session,session,event,module:mod,at:new Date().toISOString(),source:state.source,campaign:state.campaign,content:state.content,device:/Android|iPhone|iPad|Mobile/i.test(navigator.userAgent)?"mobile":"desktop",entry,client_version:VERSION};
    if(state.queue.length>=100){stats.rejected++;stats.error="Cola de estadísticas llena";return;}
    seen.add(key);state.queue.push(row);stats.generated++;stats.lastEvent=event+(mod?" · "+mod:"");
    void flush();
  }catch(e){stats.error="No se pudo preparar el evento: "+String(e?.message||e);}
}
async function flush(){
  if(!enabled||sending||!state?.queue?.length)return;
  sending=true;
  const current=state,items=current.queue.slice(0,20);
  let progressed=false,timer;
  try{
    const options={method:"POST",headers:{"Content-Type":"text/plain"},body:JSON.stringify({events:items}),keepalive:true,credentials:"omit"};
    // No depender de AbortSignal.timeout (no está en todos los navegadores móviles).
    if(typeof AbortController==="function"){const abort=new AbortController();options.signal=abort.signal;timer=setTimeout(()=>abort.abort(),10000);}
    const r=await fetch(endpoint,options);
    if(state!==current||!enabled)return;
    let accepted=[],rejected=[];
    if(r.status===204)accepted=items.map(e=>e.id);
    else if(r.ok||r.status===400){
      try{const ack=await r.json();accepted=Array.isArray(ack.accepted)?ack.accepted:[];rejected=Array.isArray(ack.rejected)?ack.rejected:[];}catch{}
    }
    const ok=new Set(accepted),bad=new Set(rejected);
    const acked=items.filter(e=>ok.has(e.id)),invalid=items.filter(e=>!ok.has(e.id)&&bad.has(e.id));
    const done=new Set([...acked,...invalid].map(e=>e.id));
    if(done.size){
      current.queue=current.queue.filter(e=>!done.has(e.id));progressed=true;
      stats.accepted+=acked.length;stats.rejected+=invalid.length;
      if(acked.length){const e=acked[acked.length-1];stats.lastAck=e.event+(e.module?" · "+e.module:"");}
    }
    stats.error=invalid.length?"Servidor rechazó "+invalid.length+" evento(s)":done.size===items.length?"":"Sin confirmación completa (HTTP "+r.status+")";
  }catch(e){stats.error="Envío pendiente: "+String(e?.message||e);}
  finally{if(timer!==undefined)clearTimeout(timer);sending=false;if(progressed&&enabled&&state?.queue?.length)void flush();}
}
function finalSend(){
  if(!enabled||!state?.queue?.length)return;
  // El servidor deduplica por id. No se da por confirmado un beacon sin respuesta.
  try{
    if(typeof navigator.sendBeacon==="function"&&navigator.sendBeacon(endpoint,new Blob([JSON.stringify({events:state.queue.slice(0,20)})],{type:"text/plain"})))return;
  }catch{}
  void flush();
}
export function analyticsStatus(){
  return {version:VERSION,status:stats.status,module:module||"inicio",pending:state?.queue?.length||0,generated:stats.generated,accepted:stats.accepted,rejected:stats.rejected,lastEvent:stats.lastEvent,lastAck:stats.lastAck,error:stats.error,used:[...seen].filter(k=>k.startsWith("design_generated:")).map(k=>k.split(":")[1])};
}
function diagnosticText(){
  const s=analyticsStatus();
  return ["Medición v"+s.version+" · "+s.status,"Módulo: "+s.module,"Generados: "+s.generated+" · Confirmados: "+s.accepted+" · Pendientes: "+s.pending+" · Rechazados: "+s.rejected,"Último evento: "+(s.lastEvent||"ninguno"),"Último confirmado: "+(s.lastAck||"ninguno"),"Módulos utilizados en esta sesión: "+(s.used.join(", ")||"ninguno"),s.error||"Sin errores de envío"].join("\n");
}
export function setupAnalytics(){
  startAnalytics();
  try{
    window.addEventListener("online",flush);
    window.addEventListener("pagehide",finalSend);
    document.addEventListener("visibilitychange",()=>{if(document.hidden)finalSend();else{activity();void flush();}});
    setInterval(flush,15000);
    const link=document.createElement("a");
    link.href="#";link.textContent="Privacidad";link.style.cssText="display:block;text-align:center;font-size:12px;padding:4px;color:inherit";
    link.addEventListener("click",e=>{
      e.preventDefault();
      const d=document.createElement("dialog");
      const p=document.createElement("p");p.textContent="Registramos estadísticas de uso de esta sesión: apertura, módulo, utilización, interés PRO e inicio de pago. Una utilización por módulo y sesión. Nueva sesión después de 30 minutos de inactividad. Se recopilan automáticamente eventos de uso, tipo de dispositivo y referencia de campaña, aunque esté activada la opción No realizar seguimiento (DNT). No usamos cookies de seguimiento ni identificadores persistentes, ni enviamos medidas, diseños o datos de licencia. Retención de estadísticas: 90 días. Respetamos Global Privacy Control (GPC). Podés desactivar las estadísticas de esta sesión desde este aviso.";
      const diag=document.createElement("pre");diag.style.cssText="white-space:pre-wrap;font-size:12px;overflow-wrap:anywhere";diag.textContent=diagnosticText();
      const refresh=document.createElement("button");refresh.type="button";refresh.textContent="Actualizar diagnóstico";refresh.onclick=()=>{diag.textContent=diagnosticText();void flush();};
      const stop=document.createElement("button");stop.type="button";stop.textContent="Desactivar estadísticas de esta sesión";
      stop.onclick=()=>{enabled=false;stopped=true;stats.status="Desactivado por el usuario";if(state)state.queue=[];d.close();};
      const close=document.createElement("button");close.type="button";close.textContent="Cerrar";close.onclick=()=>d.close();
      d.append(p,diag,refresh,stop,close);d.addEventListener("close",()=>d.remove(),{once:true});document.body.append(d);d.showModal();
    });
    document.body.append(link);
  }catch(e){stats.error="No se pudo mostrar el diagnóstico";}
}
