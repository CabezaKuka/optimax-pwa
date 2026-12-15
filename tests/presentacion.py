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
    p.click("[data-cotizar]")
    for k,v in dict(taller="Metalúrgica del Sur",telefono="59170000000",cliente="Cliente de prueba",plazo="7 días",
                    garantia="12 meses",validez="15 días",venta="3500",instalacion="350",transporte="150",porcentaje="50").items():
        p.fill(".comercial [name="+k+"]",v)
    p.click(".comercial details:last-of-type summary")
    p.locator('[data-color][value=Blanco]').check()
    p.locator('[data-color][value=Corten]').check()
    p.click(".comercial .btn-prim")
    p.wait_for_selector("[data-pdf]")
    p.wait_for_timeout(300)
    print("Aviso:",p.locator(".comercial [role=alert]").text_content(),errores)
    url=p.locator(".comercial a").first.get_attribute("href")
    print("Longitud",len(url or ""))
    (tmp/"porton72.url.txt").write_text(url,encoding="ascii")
    p.check("[data-incluir] input")
    p.click("[data-pdf]")
    p.click("#s-armar")
    p.wait_for_timeout(650)
    print("PDF",p.locator("#s-error").text_content(),errores)
    with p.expect_download() as descarga:
        p.click("#s-descargar")
    descarga.value.save_as(tmp/"porton72.pdf")
    assert url
    q=b.new_page()
    q.set_default_timeout(5000)
    q.on("pageerror",lambda e:errores.append(str(e)))
    q.goto(url)
    q.wait_for_selector("#cliente button")
    assert "4000.00" in q.inner_text("main") and "2000.00" in q.inner_text("main")
    q.click("#cliente button")
    q.wait_for_selector(".presenta")
    assert "Madera clara" in q.inner_text(".presenta small")
    q.select_option('[aria-label="Color o material"]',"Corten")
    assert "Corten" in q.inner_text(".presenta small")
    q.select_option('[aria-label="Color o material"]',"Blanco")
    q.click(".p-c-cerrar")
    assert "Blanco" in q.locator("main a").last.get_attribute("href")
    q.goto(base+"ver.html#roto")
    q.reload()
    q.wait_for_selector("text=No se pudo abrir")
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
    p.click("[data-cotizar]")
    p.click("[data-historial]")
    p.wait_for_selector("[data-lista] button")
    assert p.locator("[data-lista] button").count()==2
    # Equipo sin WebGL, con reja estática.
    c.set_offline(False)
    z=c.new_page()
    z.set_default_timeout(5000)
    z.add_init_script("""const get=HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext=function(k,...a){return k.startsWith("webgl")?null:get.call(this,k,...a)};""")
    z.goto(base+"#portones")
    z.wait_for_selector("#p-dibujo svg")
    z.click("#p-presentar")
    z.click("text=Presupuestar con elevación 2D")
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
