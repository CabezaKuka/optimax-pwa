// Formas de pago de la PRO (26-nov, Max). Solo datos: la pantalla los arma hoja-pro.js.
// Al cambiar un precio o una forma de pago, cambiarlo también en el bot (agente-whatsapp/licencias_pwa.js →
// METODOS_PAGO, el aviso al dueño), en weboptimax/taller y subir VERSION en sw.js.
// Una forma de pago sin dirección / ID no se muestra (ej. BEP-20 hasta tener la dirección).
// Los archivos originales que bajó Max están en img/pago/originales/; los logo-*.png son esos mismos, recortados y con fondo transparente.
// «marcas»: etiquetas de texto que se ven en la tarjeta del método. «logos»: imágenes oficiales (SVG o PNG con fondo
// transparente) que baja Max de la página de marca de cada empresa y deja en img/pago/ (ej. "img/pago/binance.svg");
// si hay logos se muestran en lugar del texto. No agregar un logo sin tener el archivo: se vería roto.
// «miniatura»: imagen propia chica en la tarjeta (el QR del cobro).
import { PRECIO_BS, PRECIO_USDT } from "./precios.js";   // los precios se editan en precios.js
export { PRECIO_BS, PRECIO_USDT };

export const METODOS = [
  {
    id: "qr", icono: "qr", titulo: "QR bancario", sub: "Todos los bancos de Bolivia", precio: PRECIO_BS,
    qr: "img/pago/qr-bnb.jpg", archivo: "optimax-taller-pro-qr-250bs.jpg", bolivia: true,
    miniatura: "img/pago/qr-bnb.jpg", marcas: ["QR"], logos: [],
  },
  {
    id: "binance", icono: "billetera", titulo: "Binance Pay", sub: "Pago directo desde Binance", precio: PRECIO_USDT,
    payId: "211223373", titular: "GMSoftware", marcas: ["Binance"], logos: ["img/pago/logo-binance.png"],
  },
  {
    id: "bep20", icono: "moneda", titulo: "USDT — BNB Smart Chain", sub: "Red BEP-20", precio: PRECIO_USDT,
    red: "BNB Smart Chain (BEP-20)", direccion: "", marcas: ["USDT", "BNB Chain"], logos: [],
  },
  {
    id: "trc20", icono: "moneda", titulo: "USDT — TRON", sub: "Red TRC-20", precio: PRECIO_USDT,
    red: "TRON (TRC-20)", direccion: "TDgsY9n73Ezv5FBXPe951HSTDZ3v65PRdm",
    qr: "img/pago/usdt-trc20.png", archivo: "optimax-taller-pro-usdt-trc20.png",
    miniatura: "img/pago/usdt-trc20.png", marcas: ["USDT", "TRON"], logos: ["img/pago/logo-tron.png"],
  },
];
