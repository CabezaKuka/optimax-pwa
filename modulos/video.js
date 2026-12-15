import { Muxer, ArrayBufferTarget } from "../vendor/mp4-muxer.js";

const ancho=1280, alto=720, fps=24, duracion=15;
function curva(t,inicio,fin){
  const u=Math.max(0,Math.min(1,(t-inicio)/(fin-inicio)));
  return u*u*(3-2*u);
}
export function toma(t, tipo){
  const fija=tipo==="reja_ventana";
  const apertura=fija ? 0 : curva(t,6,9.6)-curva(t,10.5,14.3);
  const giro=fija ? 28*curva(t,0,5)-56*curva(t,5,10)+28*curva(t,10,15)
    : 32*curva(t,1.5,6)-32*curva(t,6,9.6);
  return {apertura,giro,altura:4+9*curva(t,0,6)-9*curva(t,10,15)};
}

async function codificar(canvas,dibujar,estado,signal){
  const config={codec:"avc1.42001f",width:ancho,height:alto,framerate:fps,bitrate:3500000,
    latencyMode:"realtime",avc:{format:"avc"}};
  if(!globalThis.VideoEncoder || !(await VideoEncoder.isConfigSupported(config)).supported)
    return grabar(canvas,dibujar,estado,signal);
  const target=new ArrayBufferTarget();
  const mux=new Muxer({target,video:{codec:"avc",width:ancho,height:alto,frameRate:fps},fastStart:"in-memory"});
  let fallo;
  const encoder=new VideoEncoder({output:(datos,meta)=>mux.addVideoChunk(datos,meta),error:e=>{fallo=e;}});
  const marca=i=>Math.round(i*1000000/fps);
  try{
    encoder.configure(config);
    for(let i=0;i<fps*duracion;i++){
      signal.throwIfAborted();
      if(fallo) throw fallo;
      dibujar(i/fps);
      const frame=new VideoFrame(canvas,{timestamp:marca(i),duration:marca(i+1)-marca(i)});
      try{encoder.encode(frame,{keyFrame:i%(fps*2)===0});}finally{frame.close();}
      if(encoder.encodeQueueSize>=10) await encoder.flush();
      if(i%3===0){
        estado(i/fps);
        await new Promise(r=>setTimeout(r,8));
      }
    }
    await encoder.flush();
    if(fallo) throw fallo;
    mux.finalize();
    return new Blob([target.buffer],{type:"video/mp4"});
  } finally {if(encoder.state!=="closed") encoder.close();}
}

// Alternativa para navegadores que graban AVC en MP4 sin exponer VideoEncoder.
async function grabar(canvas,dibujar,estado,signal){
  const mimeType=["video/mp4;codecs=avc1.42001f","video/mp4;codecs=avc1"]
    .find(m=>globalThis.MediaRecorder?.isTypeSupported(m));
  if(!mimeType || !canvas.captureStream) throw Error("Este navegador no graba MP4 H.264. Probá con Chrome o Safari actualizado.");
  const stream=canvas.captureStream(fps);
  let rec;
  try{
    rec=new MediaRecorder(stream,{mimeType,videoBitsPerSecond:3500000});
    const partes=[];
    return await new Promise((resolve,reject)=>{
      let id;
      const cancelar=()=>{cancelAnimationFrame(id);reject(signal.reason);};
      signal.addEventListener("abort",cancelar,{once:true});
      rec.ondataavailable=e=>{if(e.data.size) partes.push(e.data);};
      rec.onerror=e=>{cancelAnimationFrame(id);reject(e.error);};
      rec.onstop=()=>resolve(new Blob(partes,{type:"video/mp4"}));
      const inicio=performance.now();
      function paso(){
        try{
          signal.throwIfAborted();
          const t=(performance.now()-inicio)/1000;
          dibujar(t); estado(t);
          if(t>=duracion) rec.stop(); else id=requestAnimationFrame(paso);
        }catch(e){reject(e);}
      }
      rec.start(); paso();
    });
  }finally{
    if(rec?.state==="recording") rec.stop();
    stream.getTracks().forEach(track=>track.stop());
  }
}

export async function rotulo({logo,telefono}={}){
  let img;
  if(logo){
    const imagen=new Image();
    imagen.src=logo;
    try{await imagen.decode(); img=imagen;}catch{ /* Un logo dañado no bloquea el video. */ }
  }
  return (g,medidas,marca)=>{
    g.fillStyle="#102631";g.fillRect(0,alto-58,ancho,58);
    g.fillStyle="white";g.font="600 24px system-ui";
    g.fillText(medidas,32,alto-20);
    if(marca) g.fillText(marca,ancho-126,alto-20);
    if(telefono){
      g.save();
      g.textAlign="right";
      g.fillText("WhatsApp  "+telefono,ancho-(marca?168:32),alto-20);
      g.restore();
    }
    if(img){
      const escala=Math.min(164/img.width,76/img.height);
      const w=Math.round(img.width*escala), h=Math.round(img.height*escala);
      g.fillStyle="white";g.fillRect(20,20,w+16,h+16);
      g.drawImage(img,28,28,w,h);
    }
  };
}

export async function video({tipo,medidas,marca,render,signal,taller}){
  const d=document.createElement("dialog");
  d.className="comercial pelicula";
  d.innerHTML=`<h2>Video del diseño</h2><canvas width="1280" height="720"></canvas>
    <video controls playsinline hidden></video><p role="status">Preparando MP4…</p>
    <progress max="15" value="0"></progress>
    <div class="pr-fila"><button data-enviar class="btn-prim" hidden>Compartir video</button>
    <a download="optiMAX-diseno.mp4" hidden>Descargar MP4</a><button data-salir>Cancelar</button></div>`;
  const $=s=>d.querySelector(s), canvas=$("canvas"), g=canvas.getContext("2d",{alpha:false});
  const estado=$("p"), progreso=$("progress"), salir=$("[data-salir]");
  const control=new AbortController();
  let url;
  function cerrar(){
    control.abort();
    if(url) URL.revokeObjectURL(url);
    d.remove();
    signal.removeEventListener("abort",cerrar);
  }
  signal.addEventListener("abort",cerrar,{once:true});
  d.onclose=cerrar; salir.onclick=()=>d.close();
  document.body.append(d); d.showModal();
  let pintar;
  function dibujar(t){
    const origen=render(toma(t,tipo));
    g.drawImage(origen,0,0,ancho,alto);
    pintar(g,medidas,marca);
  }
  try{
    pintar=await rotulo(taller);
    control.signal.throwIfAborted();
    const blob=await codificar(canvas,dibujar,t=>{
      progreso.value=t;
      estado.textContent="Generando MP4 · "+Math.min(99,Math.floor(t*100/duracion))+" % · Mantené esta ventana abierta";
    },control.signal);
    control.signal.throwIfAborted();
    if(!blob.size) throw Error("No se pudo codificar el video.");
    const archivo=new File([blob],"optiMAX-diseno.mp4",{type:"video/mp4"});
    url=URL.createObjectURL(archivo);
    const v=$("video"), link=$("a"), enviar=$("[data-enviar]");
    v.src=link.href=url;
    canvas.hidden=true; v.hidden=link.hidden=false;
    estado.textContent="MP4 · 720p · "+(blob.size/1e6).toFixed(1)+" MB";
    if(navigator.share && navigator.canShare?.({files:[archivo]})){
      enviar.hidden=false;
      enviar.onclick=async()=>{
        try{await navigator.share({files:[archivo]});}
        catch(e){if(e.name!=="AbortError") estado.textContent="Descargá el video y adjuntalo en WhatsApp.";}
      };
    }else estado.textContent+=" · Descargalo y adjuntalo en WhatsApp.";
  }catch(e){
    if(!control.signal.aborted) estado.textContent=e.message || "No se pudo crear el video.";
  }finally{
    progreso.hidden=true;salir.textContent="Cerrar";
    signal.removeEventListener("abort",cerrar);
  }
}
