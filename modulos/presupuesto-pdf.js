import qrcode from "../vendor/qrcode.js";
import { detalle } from "./propuesta.js";

// Capacidad en bytes ASCII con corrección M y margen hasta la versión 40.
export const MAX_QR=2200;
function codigo(url) {
  const qr=qrcode(0,"M");
  qr.addData(url,"Byte");
  qr.make();
  const n=qr.getModuleCount(), c=document.createElement("canvas");
  c.width=c.height=(n+8)*5;
  const g=c.getContext("2d");
  g.fillStyle="white"; g.fillRect(0,0,c.width,c.height);
  g.fillStyle="black";
  for(let y=0;y<n;y++) for(let x=0;x<n;x++)
    if(qr.isDark(y,x)) g.fillRect((x+4)*5,(y+4)*5,5,5);
  return c.toDataURL("image/png");
}

export async function generar(p,url="") {
  await import("../vendor/pdf-lib.min.js");
  const {PDFDocument,StandardFonts,rgb}=globalThis.PDFLib;
  const doc=await PDFDocument.create();
  const qr=url && url.length<=MAX_QR ? await doc.embedPng(codigo(url)) : null;
  const base=await doc.embedFont(StandardFonts.Helvetica);
  const fuerte=await doc.embedFont(StandardFonts.HelveticaBold);
  const tinta=rgb(.08,.16,.22), acento=rgb(.02,.38,.36), gris=rgb(.32,.39,.44);
  const logo=p.logo && await doc.embedJpg(p.logo);
  const precio=x=>p.moneda+" "+x.toFixed(2);
  let pag,y;
  function linea(s,x,h,size=11,font=base,color=tinta){
    pag.drawText(s,{x,y:h,size,font,color});
  }
  function parrafo(s,size=11,font=base,color=tinta,ancho=506){
    let l="";
    for(const c of s+" "){
      if(font.widthOfTextAtSize(l+c,size)>ancho){
        const pos=l.lastIndexOf(" ")+1 || l.length;
        linea(l.slice(0,pos),44,y,size,font,color);
        y-=size+5; l=l.slice(pos);
      }
      l+=c;
    }
    linea(l,44,y,size,font,color); y-=size+7;
  }
  function pagina(){
    pag=doc.addPage([595.28,841.89]);
    pag.drawRectangle({x:0,y:831,width:596,height:11,color:acento});
    y=794;
    if(logo) pag.drawImage(logo,{x:474,y:741,...logo.scaleToFit(76,70)});
    parrafo(p.taller,17,fuerte,tinta,418);
    parrafo([p.responsable,p.telefono,p.direccion].filter(Boolean).join("   /   "),10,base,gris,418);
    y-=9;
    parrafo("PRESUPUESTO "+p.numero+"    /    v"+p.revision+"    /    "+p.fecha,13,fuerte,acento);
    parrafo("Cliente: "+p.cliente,12);
    linea("Propuesta comercial    /    "+p.numero,44,26,9,base,gris);
    linea(String(doc.getPageCount()),532,26,10,fuerte,gris);
  }
  for(const [i,it] of p.items.entries()){
    pagina();
    const img=await doc.embedJpg(it.imagen);
    const {width,height}=img.scaleToFit(506,qr ? 196 : 235);
    y-=height;
    pag.drawImage(img,{x:(595-width)/2,y,width,height});
    if(it.demo) linea("DEMO",52,y+12,16,fuerte,gris);
    y-=24;
    parrafo("DISEÑO "+(i+1)+" / "+p.items.length,10,fuerte,acento);
    parrafo(detalle(it),12,fuerte);
    if(it.descripcion) parrafo(it.descripcion);
    parrafo("Fabricación · importe por la cantidad indicada     "+precio(it.venta),12,fuerte);
  }
  if(y<342) pagina();
  y-=10;
  for(const [k,v] of [["Fabricación",p.items.reduce((n,i)=>n+i.venta,0)],["Instalación adicional",p.instalacion],
    ["Transporte adicional",p.transporte],["Descuento",-p.descuento]]){
    linea(k,44,y); linea(precio(v),377,y); y-=17;
  }
  pag.drawRectangle({x:44,y:y-25,width:507,height:36,color:acento});
  linea("TOTAL",55,y-13,14,fuerte,rgb(1,1,1)); linea(precio(p.total),366,y-13,14,fuerte,rgb(1,1,1));
  y-=46;
  parrafo("Anticipo ("+p.porcentaje+" %)   "+precio(p.anticipo)+"      /      Saldo   "+precio(p.saldo),12,fuerte);
  parrafo("Entrega: "+p.plazo+"    /    Garantía: "+p.garantia+"    /    Validez: "+p.validez);
  if(p.condiciones) parrafo(p.condiciones,10,base,gris);
  if(url){
    if(y<(qr?246:105)) pagina();
    const bottom=y-(qr?190:50);
    if(qr) pag.drawImage(qr,{x:354,y:bottom,width:190,height:190});
    const top=y-(qr?72:12);
    linea("Abrir el diseño en 3D",44,top,15,fuerte,acento);
    linea(qr?"Tocá el enlace o escaneá el QR.":"Tocá el enlace para abrir la propuesta.",44,top-20,11,base,gris);
    linea("Confirmá el precio con el taller.",44,top-36,10,base,gris);
    const link=doc.context.obj({Type:"Annot",Subtype:"Link",Rect:[44,bottom,548,y],
      Border:[0,0,0],A:{Type:"Action",S:"URI",URI:globalThis.PDFLib.PDFString.of(url)}});
    pag.node.addAnnot(doc.context.register(link));
  }
  return {bytes:await doc.save(),paginas:doc.getPageCount()};
}
