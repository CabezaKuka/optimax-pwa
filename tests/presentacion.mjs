import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { calcular, perfilesDe } from "../portones/motor.js";
import { piezas3D } from "../modulos/portones3d.js";
import { posicion, normalizar } from "../modulos/presentacion.js";
import { publica, totales, enlace, decodificar } from "../modulos/propuesta.js";
const ref=JSON.parse(readFileSync(new URL("casos_portones.json",import.meta.url)));
const perfiles=perfilesDe(ref.materiales);
const tipos=new Set(), casos=[];
globalThis.location=new URL("https://app.optimax.lat/");
for(const tipo of ["batiente_1","batiente_2","corredizo"]){
  for(const relleno of ["verticales","horizontales","rombos","chapa"]){
    ref.casos.push({items:[{...ref.casos[0].items[0],tipo,relleno,ancho:3100,alto:2000}],corte:3});
  }
}
for(const c of ref.casos){
  const calc=calcular(c.items,perfiles,c.corte);
  for(const [i,R] of calc.resultados.entries()){
    if(!R){ assert(calc.errores.length); continue; }
    const {tipo,relleno}=c.items[i];
    if(tipo==="panel_cerco") continue;
    const antes=JSON.stringify(R);
    const {piezas}=piezas3D(R,perfiles,{relleno});
    assert.equal(R.formas.length,R.hojaPorForma.length);
    for(const [n,h] of R.hojas.entries()){
      assert(piezas.some(p=>p.hoja===n));
      const [x,,w]=h;
      for(const fuera of [true,false]) for(const derecha of [true,false]){
        const a={derecha,fuera};
        for(const t of [0,.5,1,.5,0]){
          const [eje,dx,ang]=posicion(tipo,h,n,a,t,R.vano[0]);
          if(tipo==="corredizo"){
            assert.equal(dx,(derecha?R.vano[0]-x:-x-w)*t);
            assert.equal(ang,0);
          } else if(tipo==="reja_ventana") assert.deepEqual([eje,dx,ang],[0,0,0]);
          else {
            const der=tipo==="batiente_2"?n===1:derecha;
            assert.equal(eje,der?x+w:x);
            assert.equal(ang,(der?-1:1)*(fuera?-1:1)*t*Math.PI/2);
            assert.equal(dx,0);
          }
        }
      }
    }
    assert.equal(JSON.stringify(R),antes);
    tipos.add(tipo);
    casos.push({tipo,vano:R.vano,hojas:R.hojas.map(h=>h.slice(0,4)),piezas,venta:3500,cantidad:1,
      descripcion:"Prueba",a:normalizar(),costos:"SECRETO",perfiles:"SECRETO"});
  }
}
assert.equal(tipos.size,4);
const p={v:1,opciones:["Azul"],taller:"Taller",responsable:"",telefono:"59170000000",direccion:"",
  moneda:"Bs",numero:"123",revision:"1",fecha:"2026-12-15",plazo:"7 días",garantia:"",validez:"",condiciones:"",
  cliente:"SECRETO",licencia:"SECRETO",margen:"SECRETO",instalacion:350,transporte:150,descuento:0,porcentaje:50};
casos.sort((a,b)=>a.piezas.length-b.piezas.length);
p.items=[casos[0]];
assert.deepEqual(totales(p),{total:4000,anticipo:2000,saldo:2000});
assert.throws(()=>totales({...p,porcentaje:101}));
assert.throws(()=>publica({...p,v:2}));
assert.throws(()=>publica({...p,items:[{...p.items[0],vano:[Infinity,10]}]}));
assert.throws(()=>publica({...p,items:[{...p.items[0],piezas:Array(1501).fill({})}]}));
assert.throws(()=>publica({...p,items:[{...p.items[0],piezas:[{...p.items[0].piezas[0],hoja:10}]}]}));
for(const hash of ["*", "A".repeat(8000),"xxxx"]) await assert.rejects(()=>decodificar(hash));
const url=await enlace(p);
const obj=await decodificar(url.split("#")[1]);
assert(!JSON.stringify(obj).includes("SECRETO"));
assert.deepEqual(obj,publica(p));
p.items.push(casos.at(-1));
assert.equal(totales(p).total,7500);
console.log(casos.length,"diseños ·",tipos.size,"tipos · enlace simple",url.length);
try { console.log("Enlace múltiple",(await enlace(p)).length); }
catch(e){assert.match(e.message,/PDF/); console.log(e.message);}
console.log("OK");
