// Visor 3D común (25-nov): pantalla completa con «Frente / Girar / Cerrar», un dedo gira y dos acercan y mueven.
// Lo usan Rejas y portones (modulos/portones3d.js) y Chapa (modulos/chapa3d.js). three.js (vendor/three.min.js) se
// carga recién al abrir y queda guardado por el service worker.
//
// abrirVisor({ armar, piso, margen, ... }): armar(T, grupo, basura) agrega las mallas al grupo (y lo que hay que
// liberar a basura) y devuelve { aviso, datos } (datos = atributos data-* de la capa, para las pruebas).
// entorno (portones, 25-nov): botones partidos abajo («Nada / Columnas / Paredes») que muestran uno de los grupos que
// arma entorno.armar(T, basura) → {opción: Group | null}; no cambia el encuadre al cambiar (sí el piso, que los cubre).

let abierta = null;
// Un solo WebGLRenderer (un contexto WebGL) para toda la página, reusado en cada apertura (26-nov): crear uno nuevo cada
// vez fallaba en la tablet de Max después de un par de veces («no puede mostrar 3D»): los navegadores dan pocos contextos
// y el que se suelta no siempre se libera enseguida. Si el contexto se perdió (el sistema lo quitó), se crea otro.
let ren = null, contextos = 0;
function renderer(T) {
  if (ren && !ren.getContext().isContextLost()) return ren;
  if (ren) { try { ren.dispose(); } catch { /* ya perdido */ } }
  ren = new T.WebGLRenderer({ antialias: true, alpha: true });
  contextos++;
  ren.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  ren.outputColorSpace = T.SRGBColorSpace;
  ren.domElement.addEventListener("webglcontextlost", (e) => {
    e.preventDefault();
    const a = abierta?.capa.querySelector(".p-3d-aviso");
    if (a) { a.textContent = "⚠ Se cortó la vista 3D: cerrala y volvé a abrirla."; a.hidden = false; }
  });
  return ren;
}

/** true si hay una vista 3D abierta. */
export const visorAbierto = () => !!abierta;

/** Alterna el plano y el visor integrado, y actualiza el modelo cuando cambian sus medidas. */
export function selectorVista({ plano, boton3D, dibujo, destino, abrir }) {
  let en3D = false, modelo;
  function elegir(activo) {
    en3D = activo;
    plano.setAttribute("aria-pressed", String(!activo));
    boton3D.setAttribute("aria-pressed", String(activo));
    dibujo.hidden = activo;
    destino.hidden = !activo;
    cerrarVisor();
    if (activo) abrir({ destino, alCerrar: () => { elegir(false); plano.focus(); } });
  }
  plano.addEventListener("click", () => { if (en3D) elegir(false); });
  boton3D.addEventListener("click", () => { if (!en3D) elegir(true); });
  return {
    actualizar(nuevo) {
      plano.hidden = boton3D.hidden = !nuevo;
      if (en3D && nuevo !== modelo) elegir(!!nuevo);
      modelo = nuevo;
    },
    volverAlPlano() { if (en3D) elegir(false); },
  };
}

/**
 * Abre la vista 3D integrada en destino o a pantalla completa.
 *   armar(T, grupo, basura) → { aviso?: texto, datos?: {clave: texto} }
 *   piso: dibuja el piso debajo (portones; la reja de ventana va en la pared).
 *   margen: mm de aire alrededor de lo dibujado para el encuadre (portones 200; chapa, una parte de la pieza).
 *   zArriba: las piezas vienen con z hacia arriba (chapa); se giran para que three.js (y arriba) las vea paradas.
 *   pisoTextura(T) → { map, tile: [ancho, hondo] mm, nombre, enMm }: dibujo del piso (portones: adoquín, 26-nov).
 *   marca: texto de marca de agua sobre la vista (portones en la DEMO: «DEMO», 27-nov); no tapa los toques.
 */
export async function abrirVisor({ armar, piso = false, margen = 200, zArriba = false, fondo = "#eef1f4", entorno = null,
  clase = "", pisoTextura = null, marca = "", destino = null, alCerrar = null, sinWebGL = null }) {
  if (abierta) return;
  const capa = document.createElement("div");
  capa.className = `p-completa p-3d${destino ? " p-3d-integrado" : ""}${clase ? ` ${clase}` : ""}`;
  capa.innerHTML = `<div class="p-completa-barra">
      <button type="button" class="p-3d-frente"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16v14H4zM3 4h2m14 0h2M3 20h2m14 0h2"/></svg>Frente</button>
      <button type="button" class="p-3d-girar"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 9a8 8 0 0 0-14-3L4 9m0 0V4m0 5h5m-5 6a8 8 0 0 0 14 3l2-3m0 0v5m0-5h-5"/></svg>Girar</button>
      ${destino ? `<button type="button" class="p-3d-ampliar" aria-label="Ampliar la vista 3D" aria-pressed="false">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg></button>` : ""}
      <button type="button" class="p-c-cerrar">Cerrar</button></div>
    <div class="p-3d-lienzo"><p class="nota p-3d-cargando">Cargando la vista 3D…</p></div>
    ${marca ? `<p class="p-3d-marca" aria-hidden="true">${marca}</p>` : ""}
    <p class="p-3d-aviso" hidden></p>
    <p class="p-3d-ayuda">Un dedo gira · dos dedos acercan y mueven</p>`;
  (destino || document.body).append(capa);
  let completa = !destino;
  if (completa) document.body.classList.add("sin-scroll");
  const est = { capa, cerrar: null };
  abierta = est;
  const cerrar = (usuario = false) => {
    est.cerrar?.();
    capa.remove();
    if (completa) document.body.classList.remove("sin-scroll");
    abierta = null;
    if (usuario) alCerrar?.();
  };
  est.quitar = cerrar;
  const ampliar = capa.querySelector(".p-3d-ampliar");
  function ampliarVista() {
    completa = !completa;
    capa.classList.toggle("p-3d-integrado", !completa);
    document.body.classList.toggle("sin-scroll", completa);
    ampliar.setAttribute("aria-label", completa ? "Restaurar la vista 3D" : "Ampliar la vista 3D");
    ampliar.setAttribute("aria-pressed", String(completa));
  }
  ampliar?.addEventListener("click", ampliarVista);
  capa.querySelector(".p-c-cerrar").addEventListener("click", () => cerrar(true));
  capa.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    if (destino && completa) ampliarVista();
    else cerrar(true);
  });
  if (completa) capa.querySelector(".p-c-cerrar").focus();
  const lienzo = capa.querySelector(".p-3d-lienzo");

  function alternativa() {
    if (!sinWebGL || abierta !== est) return;
    const b = document.createElement("button");
    b.className = "btn-sec";
    b.textContent = "Presupuestar con elevación 2D";
    b.onclick = sinWebGL;
    lienzo.append(b);
  }
  let T;
  try { T = await import("../vendor/three.min.js"); } catch {
    if (abierta === est) lienzo.innerHTML = `<p class="error-txt">No se pudo cargar la vista 3D. Abrí la página con internet una vez para que quede guardada.</p>`;
    alternativa();
    return;
  }
  if (abierta !== est) return;                            // la cerraron mientras cargaba
  let ren;
  try { ren = renderer(T); } catch {
    // Brave: los escudos (protección de huellas) bloquean WebGL después de un par de aperturas (26-nov, tablet de Max)
    lienzo.innerHTML = navigator.brave
      ? `<p class="error-txt">Brave está bloqueando la vista 3D: tocá el león, al lado de la dirección, apagá los escudos
        para este sitio y recargá la página.</p>`
      : `<p class="error-txt">Este equipo no puede mostrar 3D (WebGL).</p>`;
    alternativa();
    return;
  }
  lienzo.innerHTML = "";
  capa.dataset.contextos = String(contextos);
  lienzo.append(ren.domElement);

  const escena = new T.Scene();
  if (!destino) escena.background = new T.Color(fondo);
  escena.add(new T.HemisphereLight("#ffffff", "#bec3c7", 2.4));
  const sol = new T.DirectionalLight("#ffffff", 2.2);
  sol.position.set(0.6, 1, 0.9);
  escena.add(sol);
  const sol2 = new T.DirectionalLight("#ffffff", 0.5);
  sol2.position.set(-0.8, 0.3, -0.7);
  escena.add(sol2);

  const grupo = new T.Group(), basura = [];
  let res;
  try { res = armar(T, grupo, basura) || {}; } catch (e) {
    for (const b of basura) b.dispose();
    ren.renderLists.dispose();
    ren.domElement.remove();
    lienzo.innerHTML = `<p class="error-txt">No se pudo armar la vista 3D: ${String(e.message || e)}</p>`;
    return;
  }
  if (res.aviso) { const a = capa.querySelector(".p-3d-aviso"); a.textContent = `⚠ ${res.aviso}`; a.hidden = false; }
  for (const [k, v] of Object.entries(res.datos || {})) capa.dataset[k] = v;
  if (zArriba) grupo.rotation.x = -Math.PI / 2;            // z de la pieza → y de three.js
  escena.add(grupo);
  // columnas / paredes alrededor (portones): un grupo por opción, se ve el elegido
  let grupos = {};
  if (entorno) {
    try { grupos = entorno.armar(T, basura) || {}; } catch (e) { grupos = {}; console.warn("Alrededor del 3D:", e); }
    for (const g of Object.values(grupos)) if (g) escena.add(g);
    capa.dataset.armados = Object.keys(grupos).filter((k) => grupos[k]).join(",");   // para las pruebas
    capa.dataset.texturas = Object.entries(grupos).filter(([, g]) => g?.userData.textura)
      .map(([k, g]) => `${k}:${g.userData.textura}`).join(",");
  }
  const elegido = entorno && entorno.opciones.includes(entorno.inicial) ? entorno.inicial : entorno?.opciones[0];
  let suelo;
  const mostrar = (op) => {
    for (const [k, g] of Object.entries(grupos)) if (g) g.visible = k === op;
    if (suelo) suelo.visible = op !== "Nada";
    capa.dataset.entorno = op;
  };
  grupo.updateMatrixWorld(true);
  const caja = new T.Box3().setFromObject(grupo);
  if (grupos[elegido]) { grupos[elegido].updateMatrixWorld(true); caja.union(new T.Box3().setFromObject(grupos[elegido])); }
  const centro = caja.getCenter(new T.Vector3()), tam = caja.getSize(new T.Vector3());
  if (piso) {
    const todo = caja.clone();                           // el piso cubre también lo que se puede prender después
    for (const g of Object.values(grupos)) if (g) { g.updateMatrixWorld(true); todo.union(new T.Box3().setFromObject(g)); }
    const tx = todo.max.x - todo.min.x, cx = (todo.max.x + todo.min.x) / 2;
    const ancho = tx + 1200, hondo = Math.max(1200, tx * 0.6, 2 * Math.max(Math.abs(todo.min.z), Math.abs(todo.max.z)) + 600);
    const geo = new T.BoxGeometry(ancho, 20, hondo);
    geo.translate(cx, -10, 0);
    let tex = null;
    try { tex = pisoTextura ? pisoTextura(T) : null; } catch (e) { tex = null; console.warn("Piso del 3D:", e); }
    if (tex) { tex.enMm(T, geo, tex.tile); basura.push(tex.map); capa.dataset.piso = tex.nombre; }
    const m = new T.MeshStandardMaterial(tex ? { map: tex.map, color: "#ffffff", roughness: 0.95, metalness: 0 }
      : { color: "#dcd6cb", roughness: 0.95, metalness: 0 });
    basura.push(geo, m);
    suelo = new T.Mesh(geo, m);
    escena.add(suelo);
  }

  // chapa: la esfera que contiene la caja (media diagonal); portones: como antes (el lado mayor)
  const radio = (zArriba ? tam.length() : Math.max(tam.x, tam.y)) * 0.5 + margen;
  const cam = zArriba ? new T.PerspectiveCamera(35, 1, Math.max(0.5, radio / 200), radio * 400)
    : new T.PerspectiveCamera(35, 1, 10, 200000);
  const ctl = new (T.OrbitControls)(cam, ren.domElement);
  ctl.enableDamping = true;
  ctl.dampingFactor = 0.12;
  ctl.target.copy(centro);
  ctl.touches = { ONE: T.TOUCH.ROTATE, TWO: T.TOUCH.DOLLY_PAN };
  if (piso) ctl.maxPolarAngle = Math.PI / 2 - 0.03;       // la cámara no baja del piso
  ctl.minDistance = radio * 0.25;
  ctl.maxDistance = radio * 8;
  function vista(azimut, altura) {
    const dist = radio / Math.tan((cam.fov * Math.PI) / 360) * 1.05 * Math.max(1, (cam.aspect < 1 ? 1 / cam.aspect : 1));
    const a = (azimut * Math.PI) / 180, h = (altura * Math.PI) / 180;
    cam.position.set(centro.x + dist * Math.sin(a) * Math.cos(h), centro.y + dist * Math.sin(h),
      (zArriba ? centro.z : 0) + dist * Math.cos(a) * Math.cos(h));
    ctl.target.copy(centro);
    ctl.update();
  }
  function medir() {
    const w = lienzo.clientWidth || 1, h = lienzo.clientHeight || 1;
    ren.setSize(w, h, false);
    ren.domElement.style.width = "100%";
    ren.domElement.style.height = "100%";
    cam.aspect = w / h;
    cam.updateProjectionMatrix();
  }
  medir();
  const inicial = zArriba ? [-35, 25] : [-30, 15];
  vista(...inicial);
  const obs = new ResizeObserver(medir);
  obs.observe(lienzo);
  let girando = false, vivo = true;
  capa.querySelector(".p-3d-frente").addEventListener("click", () => { girando = false; vista(0, 0); });
  capa.querySelector(".p-3d-girar").addEventListener("click", () => { girando = !girando; });
  lienzo.addEventListener("pointerdown", () => { girando = false; });
  let filmando=false;
  const vida=new AbortController();
  async function filmar(tipo,[w,h],a,aplicar){
    if(filmando) return;
    filmando=true;
    obs.disconnect();
    const cine=new T.PerspectiveCamera(35,16/9,1,400000);
    const tamaño=ren.getPixelRatio();
    const render=({apertura,giro,altura})=>{
      if(ren.getContext().isContextLost()) throw Error("Se perdió el 3D. Cerrá y volvé a abrir la vista.");
      aplicar(apertura);
      const corre=tipo==="corredizo", una=tipo==="batiente_1";
      const x=w/2+(corre ? (a.derecha?1:-1)*w*.49*apertura : 0);
      const lateral=corre ? w*(1+1.18*apertura) : w;
      const avance=una ? w : tipo==="batiente_2" ? w*.52 : 0;
      const distancia=Math.max(h*.78,lateral*.39)/Math.tan(35*Math.PI/360)+avance*apertura*(a.fuera ? 1 : .22);
      const ang=giro*Math.PI/180*(a.derecha?-1:1), el=altura*Math.PI/180;
      cine.position.set(x+distancia*Math.sin(ang)*Math.cos(el),h*.46+distancia*Math.sin(el),distancia*Math.cos(ang)*Math.cos(el));
      cine.lookAt(x,h*.46,0);
      ren.render(escena,cine);
      return ren.domElement;
    };
    try{
      const {video}=await import("./video.js");
      if(!vivo) return;
      ren.setPixelRatio(1);
      ren.setSize(1280,720,false);
      await video({tipo,medidas:w+" × "+h+" mm",marca,render,signal:vida.signal});
    }catch(e){if(vivo) alert("No se pudo preparar el video. Volvé a abrir el visor.");}
    finally{
      filmando=false;
      if(vivo){ ren.setPixelRatio(tamaño); medir(); obs.observe(lienzo); }
    }
  }
  const actualizar = res.montar?.(capa, () => {
    girando = false;
    ctl.autoRotate = false;
    try {
      ren.setSize(1200 / ren.getPixelRatio(), 660 / ren.getPixelRatio(), false);
      cam.aspect = 1200 / 660;
      cam.updateProjectionMatrix();
      vista(-22, 12);
      ren.render(escena, cam);
      return ren.domElement.toDataURL("image/jpeg", .9);
    } finally {
      medir();
      vista(...inicial);
    }
  }, filmar);
  const cuadro = (ms) => {
    if (!vivo) return;
    if(filmando){requestAnimationFrame(cuadro);return;}
    actualizar?.(ms);
    if (girando) { ctl.autoRotate = true; ctl.autoRotateSpeed = 2; } else ctl.autoRotate = false;
    ctl.update();
    ren.render(escena, cam);
    requestAnimationFrame(cuadro);
  };
  requestAnimationFrame(cuadro);
  if (entorno) {
    const fila = document.createElement("div");
    fila.className = "segmentos p-3d-entorno";
    fila.setAttribute("role", "radiogroup");
    fila.setAttribute("aria-label", "Alrededor del portón");
    fila.innerHTML = entorno.opciones.map((op) =>
      `<label><input type="radio" name="p-3d-entorno" value="${op}"${op === elegido ? " checked" : ""}><span>${op}</span></label>`).join("");
    fila.addEventListener("change", (e) => { mostrar(e.target.value); entorno.alCambiar?.(e.target.value); });
    lienzo.append(fila);
    mostrar(elegido);
  }
  est.cerrar = () => {
    vivo = false;
    vida.abort();
    obs.disconnect();
    ctl.dispose();
    for (const b of basura) b.dispose();
    ren.renderLists.dispose();
    ren.domElement.remove();
  };
}

/** Cierra la vista 3D abierta (si hay). */
export function cerrarVisor() {
  abierta?.quitar();
}
