"""Prueba local de la presentación, sin enviar mensajes."""
import argparse
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

def probar(b):
    base="http://localhost:8794/"
    c=b.new_context(viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
    c.route("**/api/analytics/events",lambda ruta:ruta.fulfill(status=204))
    p=c.new_page()
    p.set_default_timeout(6000)
    errores=[]
    p.on("pageerror",lambda e:errores.append(str(e)))
    p.goto(base+"#portones")
    p.click("[data-modelo=libre]")
    p.wait_for_selector("#p-galeria",state="hidden")
    p.wait_for_selector("#p-dibujo svg")
    p.evaluate("navigator.serviceWorker.ready.then(()=>true)")
    p.reload()
    p.wait_for_selector("#p-galeria:not([hidden]), #p-modelo-barra:not([hidden])")
    if p.is_visible("#p-galeria"):
        p.click("[data-modelo=libre]")
    p.wait_for_selector("#p-galeria",state="hidden")
    p.wait_for_selector("#p-dibujo svg")
    c.set_offline(True)
    p.click("#p-presentar")
    p.wait_for_selector(".presenta")
    for nombre in ["Galvanizado","Corten","Madera oscura","Madera clara"]:
        p.select_option('[aria-label="Color o material"]',nombre)
        p.wait_for_timeout(180)
        assert nombre in p.inner_text(".presenta small")
    p.select_option('[aria-label=Componente]',"MARCO")
    p.select_option('[aria-label="Color o material"]',"Bronce")
    p.wait_for_timeout(300)
    tmp=Path(tempfile.gettempdir())
    p.screenshot(path=tmp/"porton72.png")
    if p.locator("[data-dir]").count():
        p.click('[data-dir="1"]')
        p.wait_for_timeout(400)
        p.click('[data-dir="0"]')
        assert 0<int(p.input_value('.presenta input[type=range]'))<100
    assert not p.locator(".presenta [data-video], .presenta [data-cotizar]").count()
    p.click(".p-c-cerrar")
    assert p.locator(".p-vista-titulo .vista-modos button").all_text_contents()==["Plano","3D","PDF","Video"]
    p.screenshot(path=tmp/"botones74.png")
    p.evaluate("""()=>{
        Object.defineProperty(navigator,'canShare',{value:({files})=>files[0].type==='video/mp4',configurable:true});
        Object.defineProperty(navigator,'share',{value:async ({files})=>window.archivo=files[0],configurable:true});
    }""")
    p.click("[data-video]")
    p.click(".pelicula [data-salir]")
    p.wait_for_selector(".pelicula",state="detached")
    p.click("#p-3d")
    p.wait_for_selector("#p-visor canvas")
    p.click("[data-video]")
    p.wait_for_selector(".pelicula")
    for _ in range(60):
        if p.locator(".pelicula progress").is_hidden():
            break
        print(p.inner_text(".pelicula p"),flush=True)
        p.wait_for_timeout(5000)
    print("Video",p.inner_text(".pelicula p"),errores)
    p.wait_for_function("""()=>document.querySelector('.pelicula video').readyState>=2""")
    p.click(".pelicula [data-enviar]")
    assert p.evaluate("archivo.type==='video/mp4' && archivo.size>0 && archivo.name.endsWith('.mp4')")
    p.evaluate("delete navigator.share; delete navigator.canShare")
    with p.expect_download() as desc:
        p.click(".pelicula a")
    desc.value.save_as(tmp/"porton73.mp4")
    p.click(".pelicula [data-salir]")
    p.click("[data-cotizar]")
    p.wait_for_selector(".comercial [name=venta]")
    assert p.locator(".comercial input[required]").count()==1
    p.fill(".comercial [name=venta]","450")
    p.screenshot(path=tmp/"rapido73.png")
    p.click(".comercial .btn-prim")
    p.wait_for_selector("[data-pdf]")
    assert not p.locator(".comercial a[href]").count()
    p.click("[data-volver]")
    p.click("[data-taller] summary")
    p.fill(".comercial [name=taller]","Metalúrgica del Sur")
    p.click(".comercial [data-salir]")
    p.click("[data-cotizar]")
    assert p.input_value(".comercial [name=taller]")=="Metalúrgica del Sur"
    p.click("[data-taller] summary")
    p.click("[data-ajustes] summary")
    for k,v in dict(taller="Metalúrgica del Sur",telefono="59170000000",cliente="Cliente de prueba",plazo="7 días",
                    garantia="12 meses",validez="15 días",venta="3500",instalacion="350",transporte="150",porcentaje="50").items():
        p.fill(".comercial [name="+k+"]",v)
    p.click(".comercial .btn-prim")
    p.wait_for_selector("[data-pdf]")
    p.wait_for_timeout(300)
    print("Aviso:",p.locator(".comercial [role=alert]").text_content(),errores)
    p.click("[data-pdf]")
    p.click("#s-armar")
    p.wait_for_timeout(650)
    print("PDF",p.locator("#s-error").text_content(),errores)
    with p.expect_download() as descarga:
        p.click("#s-descargar")
    descarga.value.save_as(tmp/"porton72.pdf")
    p.keyboard.press("Escape")
    p.click("[data-volver]")
    p.click("[data-agregar]")
    p.click("[data-cotizar]")
    p.fill(".comercial [name=cliente]","Prueba con dos diseños")
    p.fill(".comercial [name=venta]","100")
    p.set_input_files(".comercial [type=file]",tmp/"porton72.png")
    p.click(".comercial .btn-prim")
    p.click("[data-pdf]")
    p.click("#s-armar")
    p.wait_for_selector('#hoja-salida[data-paginas="2"] #s-descargar')
    with p.expect_download() as descarga:
        p.click("#s-descargar")
    descarga.value.save_as(tmp/"doble72.pdf")
    p.reload()
    p.wait_for_selector("#p-dibujo svg")
    p.click("#p-presentar")
    p.wait_for_selector(".presenta")
    assert "Marco Bronce" in p.inner_text(".presenta small")
    p.click(".p-c-cerrar")
    p.click("[data-cotizar]")
    assert p.input_value(".comercial [name=taller]")=="Metalúrgica del Sur"
    p.click("[data-historial]")
    p.wait_for_selector("[data-lista] button")
    assert p.locator("[data-lista] button").count()==3
    p.click(".comercial [data-salir]")
    p.wait_for_selector(".comercial",state="detached")
    p.click("#p-2d")
    # Perfil de prueba. El logo se dibuja localmente para evitar datos reales.
    p.evaluate("""()=>{
        const c=document.createElement("canvas");c.width=280;c.height=100;
        const g=c.getContext("2d");g.fillStyle="#075c58";g.fillRect(0,0,280,100);
        g.fillStyle="white";g.font="bold 42px sans-serif";g.fillText("TALLER",55,64);
        const perfil=JSON.parse(localStorage.getItem("optimax.taller"));
        perfil.logo=c.toDataURL("image/jpeg");
        localStorage.setItem("optimax.taller",JSON.stringify(perfil));
    }""")
    for opcion in ["ambos","logo","telefono","ninguno"]:
        prueba= p.evaluate("""async opcion=>{
          const {marcaTaller}=await import("./modulos/comercial.js");
          const {rotulo}=await import("./modulos/video.js");
          const datos=marcaTaller();
          if(!datos.logo || datos.telefono!=="+59170000000") throw Error("Perfil incompleto");
          if(["telefono","ninguno"].includes(opcion)) delete datos.logo;
          if(["logo","ninguno"].includes(opcion)) delete datos.telefono;
          const c=document.createElement("canvas");c.width=1280;c.height=720;
          const g=c.getContext("2d"), textos=[], escribir=g.fillText.bind(g);
          g.fillText=(s,x,y)=>{textos.push(s);escribir(s,x,y)};
          (await rotulo(datos))(g,"Medidas","");
          return [g.getImageData(30,30,1,1).data[3]>0,textos.some(s=>s.includes("WhatsApp"))];
        }""",opcion)
        assert prueba==[opcion in ("ambos","logo"),opcion in ("ambos","telefono")]
    p.click("[data-video]")
    p.wait_for_selector(".pelicula a",timeout=90000)
    with p.expect_download() as desc:
        p.click(".pelicula a")
    desc.value.save_as(tmp/"porton74.mp4")
    p.click(".pelicula [data-salir]")
    assert p.get_attribute("#p-2d","aria-pressed")=="true"
    # Equipo sin WebGL, con reja estática.
    c.set_offline(False)
    z=c.new_page()
    z.set_default_timeout(5000)
    z.add_init_script("""const get=HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext=function(k,...a){return k.startsWith("webgl")?null:get.call(this,k,...a)};""")
    z.goto(base+"#portones")
    z.wait_for_selector("#p-dibujo svg")
    z.click("[data-cotizar]")
    z.wait_for_selector(".comercial img")
    assert not errores,errores
    print("Presentación OK")

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--chrome")
    args=ap.parse_args()
    srv=subprocess.Popen([sys.executable,"-m","http.server","8794","--bind","127.0.0.1","-d",str(Path(__file__).resolve().parents[1])],stderr=subprocess.DEVNULL)
    try:
        time.sleep(.6)
        with sync_playwright() as pw:
            probar(pw.chromium.launch(executable_path=args.chrome))
    finally:
        srv.terminate()
