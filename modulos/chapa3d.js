// Vista 3D de la pieza armada. Cada pieza lleva un tono de acero distinto; la pieza de referencia es más oscura.
import { abrirVisor, cerrarVisor } from "./visor3d.js";
import { malla, tamano } from "../geo/arma3d.js";

const TONOS = ["#a0a6aa", "#8d959a", "#b1b8bc", "#969da2", "#bfc4c7"];
const BORDE = "#4e565a";
const REF = "#727b82", BORDE_REF = "#454b50";

/** Abre la vista 3D de la figura con sus medidas (v ya leídas) y el espesor t. */
export async function abrir3DChapa(fig, v, t, visor = {}) {
  const piezas = fig.armado3D(v, t);
  const tam = tamano(piezas) || 100;
  await abrirVisor({ ...visor, zArriba: true, margen: tam * 0.04, armar: (T, grupo, basura) => {
    const lineas = new T.LineBasicMaterial({ color: BORDE }), lineasRef = new T.LineBasicMaterial({ color: BORDE_REF });
    basura.push(lineas, lineasRef);
    let n = 0, tri = 0;
    for (const p of piezas) {
      const { pos, idx, bordes } = malla(p);
      if (!idx.length) continue;
      const ref = p.tono === "ref";
      const geo = new T.BufferGeometry();
      geo.setAttribute("position", new T.Float32BufferAttribute(pos, 3));
      geo.setIndex(idx);
      geo.computeVertexNormals();
      const mat = new T.MeshStandardMaterial({ color: ref ? REF : TONOS[n % TONOS.length], metalness: 0.3, roughness: 0.4,
        side: T.DoubleSide, polygonOffset: true, polygonOffsetFactor: ref ? 2 : 1, polygonOffsetUnits: 1 });
      const lg = new T.BufferGeometry();
      lg.setAttribute("position", new T.Float32BufferAttribute(bordes.flat(2), 3));
      basura.push(geo, mat, lg);
      grupo.add(new T.Mesh(geo, mat), new T.LineSegments(lg, ref ? lineasRef : lineas));
      if (!ref) n++;
      tri += idx.length / 3;
    }
    const refs = piezas.filter((p) => p.tono === "ref").length;
    return { datos: { piezas: String(n), refs: String(refs), triangulos: String(tri) } };
  } });
}

export const cerrar3DChapa = cerrarVisor;
