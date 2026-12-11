// optiMAX PWA: arranque, rutas (#inicio, #chapa, …), hoja de compra, instalación y service worker.
// Cada módulo (modulos/*.js) exporta montar(contenedor) y desmontar().
import { setupAnalytics, analyticsModule, analyticsInteraction } from "./analytics.js";
import { moduloPorId } from "./modulos.js";
import * as inicio from "./inicio.js";
import { armarHojaPro, ponerContexto, abrirActivar, seguirCompra } from "./hoja-pro.js";
import { esPro, DESARROLLO, iniciar, licencia, avisoLicencia, revalidar } from "./licencia.js";
import { armarInstalar } from "./instalar.js";
import { abrirPedido } from "./trabajos.js";
import { armarHojas } from "./hoja-gesto.js";

const $ = (s) => document.querySelector(s);
const pantalla = $("#pantalla");
let actual = null;              // { id, mod }
let turno = 0;                  // descarta montajes viejos si se cambia de ruta mientras carga

// color del oficio del módulo abierto (app.css: .of-chapa, .of-herreria, .of-carpinteria), también en sus hojas
const slug = (t) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
function ponerOficio(m) {
  document.body.classList.remove(...[...document.body.classList].filter((c) => c.startsWith("of-")));
  if (m) document.body.classList.add(`of-${slug(m.oficio)}`);
}

let vinoDelInicio = false;
let navMarca = 0;               // la transición más nueva es la que limpia la dirección       // el módulo abierto se abrió desde el inicio (hay una entrada anterior de la app para volver)

async function ir() {
  const id = decodeURIComponent(location.hash.slice(1));
  const m = moduloPorId(id);
  const destino = m?.disponible ? id : "inicio";
  if (destino === "inicio" && id && id !== "inicio") {
    history.replaceState(null, "", location.pathname + location.search);   // módulo que no hay (o todavía no)
  }
  if (actual?.id === destino) return;                     // ya está (p. ej. vuelta de la pantalla completa)
  vinoDelInicio = destino !== "inicio" && actual?.id === "inicio";
  // pantalla nueva con deslizamiento (View Transitions); sin soporte o con «menos movimiento», se cambia directo
  if (actual && document.startViewTransition && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
    const el = document.documentElement;
    const marca = ++navMarca;
    el.dataset.nav = destino === "inicio" ? "atras" : "adelante";
    const t = document.startViewTransition(() => cambiar(destino, m));
    t.ready.catch(() => {});                              // «saltada» por una navegación más nueva: no es un error
    try { await t.finished; } catch { /* se cortó por otra navegación: nada */ }
    if (marca === navMarca) delete el.dataset.nav;
    return;
  }
  await cambiar(destino, m);
}

async function cambiar(destino, m) {
  const mio = ++turno;
  actual?.mod.desmontar?.();
  actual = null;
  analyticsModule("");
  ponerContexto();
  pantalla.innerHTML = "";
  window.scrollTo(0, 0);
  document.body.classList.toggle("en-inicio", destino === "inicio");   // el pie, solo en los módulos
  for (const b of document.querySelectorAll("#migas .trabajo-barra")) b.remove();   // la del módulo anterior
  if (destino === "inicio") {
    actual = { id: "inicio", mod: inicio };
    document.title = "optiMAX · Herramientas para el taller";
    $("#migas").hidden = true;
    ponerOficio(null);
    inicio.montar(pantalla);
    return;
  }
  $("#migas").hidden = false;
  ponerOficio(m);
  $("#migas-mod").textContent = m.nombre;
  document.title = `optiMAX · ${m.nombre}`;
  const mod = await m.cargar();
  if (mio !== turno) return;
  actual = { id: destino, mod };
  await mod.montar(pantalla);
  if (mio === turno) analyticsModule(destino);
  if (mio === turno) abrirPedido(destino);        // «Mis trabajos» del inicio pidió abrir uno de este módulo
}

// ------------------------------------------------------------------ service worker (instalar: instalar.js)
function armarServiceWorker() {
  if ("serviceWorker" in navigator && location.protocol !== "file:") {
    navigator.serviceWorker.register("sw.js").catch(() => { /* sin caché: igual anda con internet */ });
  }
}

// ------------------------------------------------------------------ arranque
setupAnalytics();
for (const event of ["input","change","click"]) pantalla.addEventListener(event, e => {
  if (!e.isTrusted) return;
  if (e.target.closest("input,select,textarea,button:not([data-abre-pro])")) analyticsInteraction();
}, true);
try {
  await iniciar();                                // clave guardada → verificar → abrir el código PRO
} catch { /* sigue como DEMO */ }
if (esPro()) {
  $(".btn-pro").hidden = true;                    // con PRO no se ofrece comprar
  if (DESARROLLO) document.body.dataset.pro = "desarrollo";
  const lic = licencia();
  if (lic) {
    $("#pie-lic").textContent = `PRO · ${lic.nombre}`;
    $("#pie-lic").hidden = false;
  }
  // con internet, en segundo plano: si este equipo fue reemplazado por otro de la cuenta, vuelve a la DEMO
  revalidar().then((r) => { if (r === "reemplazado") location.reload(); });
} else if (avisoLicencia()) {
  $("#aviso-lic").innerHTML = "";
  $("#aviso-lic").append(avisoLicencia(), " ");
  const b = document.createElement("button");
  b.type = "button";
  b.className = "enlace";
  b.textContent = "Entrar con WhatsApp";
  b.addEventListener("click", abrirActivar);
  $("#aviso-lic").append(b);
  $("#aviso-lic").hidden = false;
}
armarHojaPro();
if (!esPro()) seguirCompra();                   // compra en curso: la hoja sigue esperando la confirmación del pago
armarInstalar();
armarHojas();
armarServiceWorker();
// «← Inicio» y el logo: si el módulo se abrió desde el inicio, es el «atrás» del sistema (no suma entradas, así el
// «atrás» del celular no vuelve al módulo); si se entró directo (anuncio, atajo), reemplaza la entrada por el inicio
document.addEventListener("click", (e) => {
  const a = e.target.closest("a.volver, a.logo-enlace");
  if (!a || e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey) return;
  e.preventDefault();
  if (actual?.id === "inicio") return;
  if (vinoDelInicio && history.length > 1) history.back();
  else { history.replaceState(null, "", location.pathname + location.search); ir(); }
});
addEventListener("hashchange", ir);
ir();
