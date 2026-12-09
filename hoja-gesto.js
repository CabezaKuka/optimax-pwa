// Hojas (dialog.hoja-pro) en el celular: una manija arriba y, arrastrándola hacia abajo, se cierran como en una app.
// Solo toca la manija (touch-action: none ahí): el resto de la hoja se desplaza como siempre. Las hojas que sumen
// los módulos después se enteran por el observador. No cambia nada en PC (la manija está oculta desde 600 px).
const UMBRAL = 90;            // px arrastrados para cerrar (o un tirón rápido)
const TIRON = 0.6;            // px / ms

function manija(hoja) {
  if (hoja.querySelector(":scope > .manija")) return;
  const m = document.createElement("div");
  m.className = "manija";
  m.setAttribute("aria-hidden", "true");
  hoja.prepend(m);
  m.addEventListener("pointerdown", (e) => arrastrar(e, m, hoja));
}

function arrastrar(e, m, hoja) {
  const dialogo = hoja.closest("dialog");
  if (!dialogo?.open || (e.pointerType === "mouse" && e.button)) return;
  const sin = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const y0 = e.clientY;
  let dy = 0, t0 = e.timeStamp, ultimo = { y: y0, t: e.timeStamp };
  m.setPointerCapture(e.pointerId);
  hoja.style.transition = "none";
  const mover = (ev) => {
    dy = Math.max(0, ev.clientY - y0);
    hoja.style.transform = `translateY(${dy}px)`;
    ultimo = { y: ev.clientY, t: ev.timeStamp };
  };
  const soltar = (ev) => {
    m.removeEventListener("pointermove", mover);
    m.removeEventListener("pointerup", soltar);
    m.removeEventListener("pointercancel", soltar);
    const v = (ev.clientY - ultimo.y) / Math.max(1, ev.timeStamp - ultimo.t);
    const cierra = ev.type === "pointerup" && (dy > UMBRAL || (dy > 24 && v > TIRON));
    const limpiar = () => { hoja.style.transition = ""; hoja.style.transform = ""; };
    if (cierra) {
      if (sin) { dialogo.close("cerrar"); limpiar(); return; }
      hoja.style.transition = "transform .16s ease-in";
      hoja.style.transform = "translateY(100%)";
      setTimeout(() => { dialogo.close("cerrar"); limpiar(); }, 160);
    } else if (dy > 0 && !sin) {
      hoja.style.transition = "transform .18s ease-out";
      hoja.style.transform = "translateY(0)";
      setTimeout(limpiar, 190);
    } else limpiar();
  };
  m.addEventListener("pointermove", mover);
  m.addEventListener("pointerup", soltar);
  m.addEventListener("pointercancel", soltar);
}

function armarTodas(raiz = document) {
  for (const h of raiz.querySelectorAll?.("dialog.hoja-pro > .hoja, dialog.hoja-pro > form.hoja") ?? []) manija(h);
}

export function armarHojas() {
  armarTodas();
  new MutationObserver((cambios) => {
    for (const c of cambios) for (const n of c.addedNodes) {
      if (n.nodeType !== 1) continue;
      if (n.matches?.("dialog.hoja-pro")) armarTodas(n.parentNode);
      else armarTodas(n);
    }
  }).observe(document.body, { childList: true, subtree: true });
}
