// Inicio del taller: herramientas, trabajos guardados y acceso a PRO.
import { MODULOS, OFICIOS, moduloPorId } from "./modulos.js";
import { icono } from "./iconos.js";
import { esPro, licencia } from "./licencia.js";
import { trabajosGuardados, pedirAbrir } from "./trabajos.js";

// clase de color por oficio (app.css: .of-chapa, .of-herreria, .of-carpinteria)
const slug = (t) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const CARPETA = `<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>`;
const NOMBRES = { chapa: "Desarrollos", guillotina: "Guillotina" };
const ARTE_TALLER = new Set(["chapa", "portones", "barras", "guillotina"]);
const fecha = (iso) => {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? "" : d.toLocaleDateString("es", { day: "numeric", month: "short", year: "numeric" });
};

export function montar(cont) {
  const pro = esPro();
  const mods = OFICIOS.flatMap((of) => MODULOS.filter((m) => m.oficio === of && !m.oculto));
  const ids = mods.filter((m) => m.disponible).map((m) => m.id);
  const guardados = pro ? trabajosGuardados(ids) : [];
  cont.innerHTML = `<div class="inicio">
    <div class="ini-tit"><h1>Herramientas</h1></div>
    <ul class="mods">
      ${mods.map((m) => m.disponible
        ? `<li><a class="mod of-${slug(m.oficio)}" href="#${m.id}" aria-label="${m.nombre}">${tarjeta(m)}</a></li>`
        : `<li><div class="mod mod-off of-${slug(m.oficio)}" aria-disabled="true">${tarjeta(m, "Próximamente")}</div></li>`).join("")}
    </ul>
    ${pro
      ? `<p class="ini-pro-tira ini-pro-activa"><b>PRO activa</b>${licencia()?.nombre ? ` · ${esc(licencia().nombre)}` : " en este equipo"}</p>`
      : `<div class="ini-pro-tira">
      <p><b>Gratis:</b> dibujá y mirá en pantalla, con límites.<br>
      <b>Con la PRO:</b> las 12 figuras, listas de corte completas, PDF a escala, costos y trabajos guardados.</p>
      <button type="button" class="btn-sec btn-chico" data-abre-pro>Ver la PRO</button>
    </div>`}
  </div>
  <dialog class="hoja-pro hoja-ini-trabajos" id="hoja-ini-trabajos" aria-labelledby="it-tit">
    <form method="dialog" class="hoja">
      <button class="cerrar" value="cerrar" aria-label="Cerrar">×</button>
      <h2 id="it-tit">Mis trabajos</h2>
      <ul class="it-lista" id="it-lista"></ul>
    </form>
  </dialog>`;
  // «Trabajos» en la cabecera, igual que dentro de los módulos (misma posición y forma en todas las pantallas)
  document.querySelector("#ini-trabajos")?.remove();
  const btn = document.createElement("button");
  btn.type = "button";
  btn.id = "ini-trabajos";
  btn.className = "trabajo-btn";
  btn.setAttribute("aria-haspopup", "dialog");
  if (!pro) btn.dataset.abrePro = "trabajos";
  btn.innerHTML = `<span class="t-ico">${CARPETA}</span><span class="t-txt"><span class="t-nom">Trabajos</span></span>` +
    (guardados.length ? `<small class="t-cuenta">${guardados.length}</small>` : "") +
    (pro ? "" : `<span class="candado" aria-hidden="true"></span>`);
  document.querySelector(".cab-acc")?.insertBefore(btn, document.querySelector(".btn-pro"));
  if (pro) armarHojaTrabajos(cont, ids, btn);
}

// sin foto (un módulo nuevo), el ícono en el recuadro
function tarjeta(m, estado = "") {
  const arte = ARTE_TALLER.has(m.id);
  const imagen = arte ? "img/inicio/taller-materiales.jpg" : m.imagen;
  const foto = imagen
    ? `<img src="${imagen}" alt="" decoding="async">`
    : `<span class="mod-ico">${icono(m.icono)}</span>`;
  return `<span class="mod-img${arte ? ` arte-taller arte-${m.id}` : ""}">${foto}</span>
    <span class="mod-txt"><span class="mod-nom">${NOMBRES[m.id] || m.nombre}</span>` +
    `<span class="mod-desc mod-largo">${m.descripcion}</span>` +
    `<span class="mod-desc mod-corta">${m.corta || m.descripcion}</span>` +
    (estado ? `<span class="pronto">${estado}</span>` : "") + `</span>`;
}

// PRO: la lista de todos los trabajos guardados (más nuevo primero); tocar uno abre su módulo con ese trabajo
function armarHojaTrabajos(cont, ids, boton) {
  const hoja = cont.querySelector("#hoja-ini-trabajos");
  boton.addEventListener("click", () => {
    const ts = trabajosGuardados(ids);
    hoja.querySelector("#it-lista").innerHTML = ts.length ? ts.map((t, i) => {
      const m = moduloPorId(t.modulo);
      return `<li><button type="button" class="it-abrir of-${slug(m.oficio)}" data-i="${i}">
        <span class="it-txt"><b>${esc(t.nombre)}</b><small>${esc(fecha(t.fecha))}</small></span>
        <span class="it-mod">${esc(m.nombre)}</span></button></li>`;
    }).join("")
      : `<li class="nota">Todavía no guardaste trabajos en este equipo. Se guardan desde cada módulo, en «Trabajo» → «Guardar en este equipo».</li>`;
    hoja.querySelector("#it-lista").onclick = (e) => {
      const b = e.target.closest(".it-abrir");
      if (!b) return;
      const t = ts[Number(b.dataset.i)];
      hoja.close();
      pedirAbrir(t.modulo, t.nombre);
      location.hash = `#${t.modulo}`;
    };
    if (typeof hoja.showModal === "function") hoja.showModal(); else hoja.setAttribute("open", "");
  });
  hoja.addEventListener("click", (e) => { if (e.target === hoja) hoja.close(); });
}

export function desmontar() { document.querySelector("#ini-trabajos")?.remove(); }
