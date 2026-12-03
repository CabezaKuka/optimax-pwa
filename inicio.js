// Inicio del taller: herramientas, trabajos guardados y acceso a PRO.
import { MODULOS, OFICIOS, moduloPorId } from "./modulos.js";
import { icono } from "./iconos.js";
import { esPro, licencia } from "./licencia.js";
import { trabajosGuardados, pedirAbrir } from "./trabajos.js";

// clase de color por oficio (app.css: .of-chapa, .of-herreria, .of-carpinteria)
const slug = (t) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const CASA = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m3 11 9-8 9 8M5 9v12h5v-6h4v6h5V9"/></svg>`;
const CARPETA = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h6l2 2h8v11H4Z"/></svg>`;
const LLAVE = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 7a5 5 0 0 1-7 4.6l-7.8 8a2.1 2.1 0 1 1-3-3L11 9a5 5 0 0 1 5-6l-2 3 3 3 4-2Z"/></svg>`;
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
    <nav class="taller-nav" aria-label="Navegación principal">
      <a href="#" aria-current="page">${CASA}<span>Inicio</span></a>
      <button type="button" id="ini-trabajos" aria-haspopup="dialog"${pro ? "" : ' data-abre-pro="trabajos"'}>
        ${CARPETA}<span>Trabajos</span>${guardados.length ? `<small>${guardados.length}</small>` : ""}</button>
      <button type="button" id="ini-pro" aria-haspopup="dialog"${pro ? "" : " data-abre-pro"}>${LLAVE}<span>PRO</span></button>
    </nav>
  </div>
  <dialog class="hoja-pro hoja-ini-trabajos" id="hoja-ini-trabajos" aria-labelledby="it-tit">
    <form method="dialog" class="hoja">
      <button class="cerrar" value="cerrar" aria-label="Cerrar">×</button>
      <h2 id="it-tit">Mis trabajos</h2>
      <ul class="it-lista" id="it-lista"></ul>
    </form>
  </dialog>
  ${pro ? `<dialog class="hoja-pro" id="hoja-inicio-pro" aria-labelledby="estado-pro-tit">
    <form method="dialog" class="hoja">
      <button class="cerrar" value="cerrar" aria-label="Cerrar">×</button>
      <h2 id="estado-pro-tit">optiMAX Taller PRO</h2>
      <p>${esc(licencia()?.nombre || "PRO activa en este equipo.")}</p>
    </form>
  </dialog>` : ""}`;
  if (pro) {
    armarHojaTrabajos(cont, ids);
    cont.querySelector("#ini-pro").addEventListener("click", () => cont.querySelector("#hoja-inicio-pro").showModal());
  }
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
    `<span class="mod-desc">${m.descripcion}</span>` +
    (estado ? `<span class="pronto">${estado}</span>` : "") + `</span>`;
}

// PRO: la lista de todos los trabajos guardados (más nuevo primero); tocar uno abre su módulo con ese trabajo
function armarHojaTrabajos(cont, ids) {
  const hoja = cont.querySelector("#hoja-ini-trabajos");
  cont.querySelector("#ini-trabajos").addEventListener("click", () => {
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

export function desmontar() {}
