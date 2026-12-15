// Service worker: guarda la app para que ande sin internet. Al cambiar cualquier archivo, subir VERSION
// (si no, los que ya la tienen siguen viendo la vieja hasta que se borre la caché).
const VERSION = "optimax-pwa-73";
const ARCHIVOS = [
  "vendor/mp4-muxer.js", "modulos/video.js", "vendor/pdf-lib.min.js", "modulos/presupuesto-pdf.js", "modulos/presentacion.js", "modulos/propuesta.js", "modulos/comercial.js", "vendor/three.min.js",
  "./", "index.html", "app.css", "app.js", "analytics.js", "vista.js", "manifest.webmanifest",
  "modulos.js", "inicio.js", "hoja-gesto.js", "instalar.js", "iconos.js", "licencia.js", "licencia-config.js", "vendor/ed25519.js", "hoja-pro.js", "pago-config.js", "precios.js", "salida.js", "trabajos.js", "modulos/chapa.js", "modulos/barras.js", "barras/motor.js",
  "modulos/guillotina.js", "guillotina/motor.js", "modulos/portones.js", "modulos/portones3d.js", "modulos/texturas3d.js", "modulos/visor3d.js", "modulos/chapa3d.js", "portones/motor.js", "portones/modelos.js", "barras/trabajador.js",
  "geo/base.js", "geo/index.js", "geo/medidas.js", "geo/arma3d.js",
  "geo/t_cil_cil.js", "geo/codo_sectores.js", "geo/tronco_cono.js", "geo/tronco_piramide.js",
  "fuentes/barlow-latin-400-normal.woff2", "fuentes/barlow-latin-600-normal.woff2",
  "fuentes/barlow-latin-700-normal.woff2", "fuentes/barlow-semi-condensed-latin-500-normal.woff2",
  "fuentes/barlow-semi-condensed-latin-600-normal.woff2",
  "img/logo.png", "img/pago/qr-bnb.jpg", "img/pago/usdt-trc20.png", "img/pago/visa-logo.png", "img/pago/logo-mastercard.png", "img/pago/logo-googlepay.png", "img/pago/logo-binance.png", "img/pago/logo-tron.png", "img/favicon.png", "img/icono-180.png", "img/icono-192.png", "img/icono-512.png",
  "img/icono-maskable-512.png", "img/store-icon-512.png", "img/store-icon-1024.png",
  ...["t_cil_cil", "codo_sectores", "tronco_cono", "tronco_piramide", "t_rect_cil", "t_cil_rect", "codo_rect",
    "curva_directa_90", "curva_directa", "desvio_paralelo", "transicion_rect_red", "helicoide"]
    .map((id) => `img/fig/${id}.webp`),
  "img/inicio/taller-materiales.jpg",
];

self.addEventListener("install", (e) => {
  // pro.bin (código PRO cifrado) aparte: si una versión no lo trae, la app igual se instala
  e.waitUntil(caches.open(VERSION)
    .then((c) => c.addAll(ARCHIVOS.map(path => new Request(path, { cache: "reload" }))).then(() => c.add(new Request("pro.bin", {cache:"reload"})).catch(() => {})))
    .then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys()
    .then((ks) => Promise.all(ks.filter((k) => k !== VERSION).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

// primero la caché (anda sin internet); lo que no está, de la red. El código PRO va cifrado en pro.bin (se guarda
// como cualquier archivo: sin la llave no sirve); la carpeta pro/ es solo de desarrollo y no se guarda.
self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET" || new URL(req.url).origin !== location.origin) return;
  // Las imágenes de los modelos de portón (~700 KB) no van en la instalación: se
  // guardan la primera vez que se usan (abrir el 3D, ver la galería)
  const ruta = new URL(req.url).pathname;
  const alUsar = /\/img\/modelos\/[^/]+\.webp$/.test(ruta);
  e.respondWith(caches.open(VERSION).then(c => c.match(req, { ignoreSearch: true })).then((r) => r ||
    fetch(req).then((resp) => {
      if (alUsar && resp.ok) { const copia = resp.clone(); caches.open(VERSION).then((c) => c.put(req, copia)); }
      return resp;
    }).catch(() => (req.mode === "navigate" ? caches.open(VERSION).then(c=>c.match("index.html")) : Response.error()))));
});
