// PRECIOS DE LA PRO — el único archivo que hay que editar para cambiar lo que se muestra en la app.
// Escribí el texto tal como se ve (ej. "250 Bs"). Al cambiar un precio, avisá a Claude para que cambie también:
//   · el QR bancario (img/pago/qr-bnb.jpg): el QR lleva el monto, hay que generar uno nuevo con el importe nuevo;
//   · el aviso del bot (agente-whatsapp/licencias_pwa.js → METODOS_PAGO) y la página optimax.lat/taller;
//   · la VERSION de sw.js (para que los celulares bajen el cambio).
export const PRECIO_BS = "250 Bs";        // en Bolivia: QR bancario, y el precio que se ve en la app
export const PRECIO_USDT = "20 USDT";     // fuera de Bolivia y pagos en cripto
