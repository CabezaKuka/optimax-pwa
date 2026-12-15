#!/usr/bin/env python3
"""
Recorridos de la PWA en Chrome sin pantalla (Playwright), en celular (390 × 844, táctil) y PC (1366 × 820).

    python tests/navegador.py [--capturas CARPETA] [--chrome RUTA]

Levanta un servidor local en la raíz del repo. Si existe pro/ (el repo privado), prueba también la PRO de
desarrollo (?pro=1). Requiere: pip install playwright (usa el Chrome instalado; --chrome para otro).
"""
import argparse
import json
import os
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUERTO = 8791
ok = mal = 0


def contexto(b, **opciones):
    """Evita enviar eventos de las pruebas a las estadísticas de producción."""
    ctx = b.new_context(**opciones)
    ctx.route("**/api/analytics/events", lambda ruta: ruta.fulfill(
        status=204, headers={"Access-Control-Allow-Origin": "*"}))
    return ctx


def control(cond, que):
    global ok, mal
    if cond:
        ok += 1
    else:
        mal += 1
        print(f"MAL  {que}")


def bajar_pdf(pg, boton, que, opcion=None, cap=None):
    """Toca el botón de PDF (PRO), arma el PDF y lo descarga. Devuelve la cantidad de páginas (o 0 si falló)."""
    pg.click(boton)
    pg.wait_for_selector("#hoja-salida[open]")
    if opcion:
        pg.check(f"#hoja-salida input[value={opcion}]")
    pg.click("#s-armar")
    pg.wait_for_selector("#s-listo", state="visible", timeout=30000)
    with pg.expect_download() as d:
        pg.click("#s-descargar")
    ruta = d.value.path()
    with open(ruta, "rb") as fh:
        datos = fh.read()
    valido = datos.startswith(b"%PDF-1.4") and subprocess.run(["qpdf", "--check", ruta], capture_output=True).returncode == 0
    paginas = int(pg.get_attribute("#hoja-salida", "data-paginas") or 0)
    control(valido and paginas > 0, f"{que}: PDF descargado y válido ({paginas} páginas, {d.value.suggested_filename})")
    if cap:
        import shutil
        shutil.copy(ruta, os.path.join(cap, d.value.suggested_filename.replace(" ", "_")))
    pg.keyboard.press("Escape")
    return paginas


def abrir_hoja(pg):
    """Rejas y portones en el celular: la hoja de opciones empieza cerrada (26-nov); la abre en «Tipo»."""
    if pg.evaluate("!!document.querySelector('#p-hoja.cerrada')"):
        pg.click("#p-hoja-nav [data-sec=tipo]")
        pg.wait_for_timeout(400)


def con_candado(pg, que, si=True):
    """DEMO (27-nov): fuera de la reja de ventana de 1500 × 1000 se dibuja todo, pero la lista de corte, las barras, el
    peso, la luz y las cotas no están en la página (tarjeta con candado y marca de agua «DEMO»); adentro, completa."""
    if si:
        control(pg.is_visible("#p-candado") and pg.is_hidden("#p-fabricar") and pg.locator("#p-lista li").count() == 0 and
                pg.inner_html("#p-barras") == "" and pg.inner_html("#p-datos") == "" and pg.locator("#p-resumen .dato").count() == 1 and
                pg.inner_text("#p-luz") == "" and pg.is_visible("#p-demo") and pg.locator("#p-dibujo .p-marca-demo").count() == 1 and
                pg.locator("#p-dibujo .p-cota").count() == 0 and pg.is_visible("#p-cotas-pro"),
                f"{que}: candado (sin lista, barras, kg, luz ni cotas; marca «DEMO»)")
    else:
        control(pg.is_hidden("#p-candado") and pg.locator("#p-lista li").count() > 0 and pg.inner_html("#p-barras") != "" and
                pg.locator("#p-resumen .dato").count() == 3 and pg.is_hidden("#p-demo") and
                pg.locator("#p-dibujo .p-marca-demo").count() == 0 and pg.is_hidden("#p-cotas-pro"), f"{que}: completa, sin candado")


def galeria_libre(pg):
    """Rejas y portones (27-nov): sin modelo elegido se abre la galería de modelos. «Reja de ventana» + «Diseño libre»
    deja el arranque de siempre (la reja de ventana de muestra); si no hay galería, no hace nada."""
    pg.wait_for_selector("#p-galeria:not([hidden]), #p-modelo-barra:not([hidden])", timeout=15000)
    if pg.is_visible("#p-galeria"):
        pg.click(".p-gal-pest label:has-text('Reja de ventana')")
        pg.click("[data-modelo=libre]")
        pg.wait_for_selector("#p-galeria", state="hidden")


def completa(pg):
    return pg.evaluate("!!document.querySelector('.plancha.completa')")


def arrastrar(cdp, x, y0, y1, n=12):
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y0}]})
    for k in range(1, n + 1):
        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x, "y": y0 + (y1 - y0) * k / n}]})
        time.sleep(0.016)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})


def celular(b, base, cap):
    ctx = contexto(b, viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.goto(base)
    pg.wait_for_selector(".inicio")
    control(pg.locator(".mod").count() == 4, "inicio: 4 módulos (Escaleras oculta)")
    control(pg.locator("a.mod").count() == 4, "inicio: se abren Chapa, Portones, Barras y Guillotina")
    control(pg.locator(".abrir").count() == 0 and pg.locator("a.mod .mod-img img").count() == 4,
            "inicio: sin botón «Abrir», cada tarjeta con su foto")
    control(pg.evaluate("[...document.querySelectorAll('.mod-img img')].every((i) => i.complete && i.naturalWidth > 0)"),
            "inicio: las 4 fotos cargan")
    control([pg.locator(".mod").nth(k).get_attribute("href") for k in range(4)] ==
            ["#chapa", "#portones", "#barras", "#guillotina"], "inicio: orden chapa, portones, barras, guillotina")
    caja = [pg.locator(".mod").nth(k).bounding_box() for k in range(4)]
    control(caja[0]["y"] == caja[1]["y"] and caja[2]["y"] == caja[3]["y"] and caja[2]["y"] > caja[0]["y"],
            "inicio: cuatro herramientas en grilla en el celular")
    control(pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), "inicio: sin desborde a lo ancho")
    control(pg.inner_text(".ini-tit h1") == "Herramientas", "inicio: título «Herramientas»")
    control(pg.evaluate("document.querySelector('.logo').naturalWidth > 0"), "inicio: logo real")
    control(pg.is_visible(".marca-taller") and pg.inner_text(".marca-taller") == "TALLER", "cabecera: etiqueta TALLER")
    control(pg.is_hidden(".pie"), "inicio: sin el pie")
    control(pg.locator(".taller-nav").count() == 0, "inicio: ya no hay barra inferior (la navegación va en la cabecera)")
    control(pg.is_visible(".cab-acc #ini-trabajos") and pg.is_visible(".cab-acc .btn-pro"),
            "inicio: «Trabajos» y PRO en la cabecera, como dentro de los módulos")
    control(pg.is_visible(".mod-corta") and pg.is_hidden(".mod-largo") and
            all(pg.locator(".mod-corta").nth(k).inner_text().strip() for k in range(4)),
            "inicio (celular): cada herramienta dice qué hace")
    control(pg.is_visible(".ini-pro-tira") and "PRO" in pg.inner_text(".ini-pro-tira"), "inicio DEMO: tira «Gratis / Con la PRO»")
    pg.click(".ini-pro-tira [data-abre-pro]")
    pg.wait_for_selector("#hoja-pro[open]")
    pg.keyboard.press("Escape")
    pg.click(".btn-pro")
    pg.wait_for_selector("#hoja-pro[open]")
    control(True, "inicio DEMO: PRO abre la compra")
    pg.keyboard.press("Escape")
    pg.click("#ini-trabajos")
    pg.wait_for_selector("#hoja-pro[open]")
    control("trabajos" in pg.inner_text("#pro-motivo"), "inicio DEMO: Mis trabajos → compra (trabajos)")
    pg.keyboard.press("Escape")
    control("Escaleras" not in pg.inner_text(".inicio"), "inicio: Escaleras no aparece")
    control(pg.is_hidden("#migas"), "inicio: sin «← Inicio»")
    # sensación de app (9-dic): sin resaltado, sin rebote, sin selección de la interfaz; los campos siguen editables
    control(pg.evaluate("getComputedStyle(document.documentElement).webkitTapHighlightColor") == "rgba(0, 0, 0, 0)" and
            pg.evaluate("getComputedStyle(document.body).overscrollBehaviorY") == "none" and
            pg.evaluate("getComputedStyle(document.documentElement).touchAction") == "manipulation",
            "app: sin resaltado al tocar, sin rebote, sin zoom con doble toque")
    control(pg.evaluate("['.btn-pro', 'a.mod'].every((q) => getComputedStyle(document.querySelector(q)).userSelect === 'none')"),
            "app: botones y tarjetas sin selección de texto")
    if pg.evaluate("matchMedia('(pointer: coarse)').matches"):
        caja_m = pg.locator("a.mod").first.bounding_box()
        pg.mouse.move(caja_m["x"] + 20, caja_m["y"] + 20)
        pg.mouse.down()
        control(pg.evaluate("getComputedStyle(document.querySelector('a.mod')).scale") == "0.97", "app: la tarjeta responde al apretar")
        pg.mouse.move(5, 5)
        pg.mouse.up()
    man = pg.evaluate("fetch('manifest.webmanifest').then((r) => r.json())")
    control(any(i.get("purpose") == "maskable" for i in man["icons"]) and
            [x["url"] for x in man["shortcuts"]] == ["./#chapa", "./#portones", "./#barras", "./#guillotina"],
            "manifest: ícono maskable y atajos de las 4 herramientas")
    control(pg.evaluate("fetch('img/icono-maskable-512.png').then((r) => r.status)") == 200 and
            pg.evaluate("fetch('sw.js').then((r) => r.text()).then((t) => t.includes('icono-maskable-512.png'))"),
            "sw: el ícono maskable está en la caché")
    # «←» vuelve de verdad (9-dic): sin sumar entradas al historial; la transición lleva dirección
    pg.evaluate("window.__vt = []; const o = document.startViewTransition.bind(document);"
                "document.startViewTransition = (f) => { window.__vt.push(document.documentElement.dataset.nav); return o(f); }")
    pg.click("a.mod[href='#barras']")
    pg.wait_for_selector("#piezas")
    pg.wait_for_timeout(400)
    largo = pg.evaluate("history.length")
    pg.click("#migas .volver")
    pg.wait_for_selector(".inicio")
    pg.wait_for_timeout(400)
    control(pg.evaluate("history.length") == largo and not pg.url.endswith("#barras"),
            "«←»: vuelve al inicio sin sumar entradas al historial")
    control([x for x in pg.evaluate("window.__vt") if x] == ["adelante", "atras"],
            "transición: adelante al abrir un módulo, atrás al volver")
    # hoja con manija: arrastrar hacia abajo la cierra; un arrastre corto no
    pg.click(".btn-pro")
    pg.wait_for_selector("#hoja-pro[open]")
    pg.wait_for_timeout(400)
    mb = pg.locator("#hoja-pro .manija").bounding_box()
    mx, my = mb["x"] + mb["width"] / 2, mb["y"] + 10
    pg.mouse.move(mx, my); pg.mouse.down(); pg.mouse.move(mx, my + 40); pg.mouse.up()
    pg.wait_for_timeout(400)
    control(pg.evaluate("document.querySelector('#hoja-pro').open") and
            pg.evaluate("document.querySelector('#hoja-pro .hoja').style.transform") == "",
            "hoja: un arrastre corto la deja abierta")
    pg.mouse.move(mx, my); pg.mouse.down(); pg.mouse.move(mx, my + 60); pg.mouse.move(mx, my + 170); pg.mouse.up()
    pg.wait_for_timeout(500)
    control(not pg.evaluate("document.querySelector('#hoja-pro').open"), "hoja: arrastrar la manija hacia abajo la cierra")
    if cap:
        pg.screenshot(path=f"{cap}/c_inicio.png", full_page=True)
    pg.click("a.mod[href='#chapa']")
    pg.wait_for_selector("#chapas li")
    control(pg.url.endswith("#chapa"), "chapa: dirección #chapa")
    control(pg.is_visible(".pie") and pg.is_visible(".cabecera") and not pg.is_visible(".marca-taller"),
            "chapa: pie y cabecera compacta en celular")
    control(pg.is_visible("#migas"), "chapa: «← Inicio» visible")
    control(pg.inner_text("#fig-nom") == "T de caño", "chapa: figura por defecto")
    control(pg.evaluate("getComputedStyle(document.querySelector('#form input')).userSelect") == "text", "app: los campos siguen seleccionables")
    if cap:
        pg.screenshot(path=f"{cap}/c_chapa.png")
    # grilla de figuras
    pg.click("#fig-actual")
    pg.wait_for_selector("#hoja-figuras[open]")
    control(pg.locator(".grilla-figs .fig").count() == 12, "grilla: 12 figuras")
    control(pg.locator(".grilla-figs .fig-bloq").count() == 8, "grilla: 8 PRO bloqueadas")
    if cap:
        pg.screenshot(path=f"{cap}/c_grilla.png")
    pg.click(".grilla-figs .fig[data-id=tronco_cono]")
    pg.wait_for_timeout(500)
    control(pg.inner_text("#fig-nom") == "Cono / reducción", "grilla: elegir cono")
    control("Cono" in pg.inner_text("#chapas"), "grilla: lista del cono")
    # 3D de las piezas armadas (25-nov): las 4 DEMO, una pieza 3D por chapa a cortar
    for fid, extra in (("t_cil_cil", None), ("codo_sectores", None), ("tronco_cono", None), ("tronco_piramide", None),
                       ("t_cil_cil", "ppal")):
        pg.click("#fig-actual")
        pg.wait_for_selector("#hoja-figuras[open]")
        pg.click(f".grilla-figs .fig[data-id={fid}]")
        pg.wait_for_timeout(500)
        if extra == "ppal":
            pg.check("input[name=ppal][value='Sí']")
            pg.wait_for_timeout(500)
        chapas = sum(int(t.strip("×")) for t in pg.locator("#chapas li .ch-cant").all_inner_texts())
        control(pg.is_visible("#z-3d"), f"chapa 3D: botón en {fid}")
        pg.click("#z-3d")
        pg.wait_for_selector(".p-3d[data-triangulos]", timeout=15000)
        pg.wait_for_timeout(700)
        n = int(pg.get_attribute(".p-3d", "data-piezas"))
        refs = int(pg.get_attribute(".p-3d", "data-refs"))
        control(n == chapas and pg.locator(".p-3d canvas").count() == 1 and pg.locator(".p-3d .error-txt").count() == 0,
                f"chapa 3D {fid}{' con principal' if extra else ''}: {n} piezas de {chapas} chapas, {refs} de referencia")
        if fid == "t_cil_cil":
            control(refs == (0 if extra else 1), f"chapa 3D T: principal {'como chapa' if extra else 'de referencia'}")
        if cap:
            pg.screenshot(path=f"{cap}/c_chapa3d_{fid}{'_ppal' if extra else ''}.png")
        pg.click(".p-3d .p-c-cerrar")
        control(pg.locator(".p-3d").count() == 0, f"chapa 3D {fid}: cerrar")
    pg.click("#fig-actual")
    pg.wait_for_selector("#hoja-figuras[open]")
    pg.click(".grilla-figs .fig[data-id=tronco_cono]")
    pg.wait_for_timeout(400)
    pg.click("#fig-actual")
    pg.wait_for_selector("#hoja-figuras[open]")
    pg.click(".grilla-figs .fig[data-id=helicoide]")
    pg.wait_for_selector("#hoja-pro[open]")
    control("figura es de la versión PRO" in pg.inner_text("#pro-motivo"), "figura PRO → hoja de compra")
    control(pg.locator("#pro-extra .pro-figuras li").count() == 8, "hoja PRO: 8 figuras")
    href = pg.get_attribute("#btn-whatsapp", "href")
    control("Tronco%20de%20cono" in href, "WhatsApp con la figura que estaba usando")
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(200)
    # un dedo sobre la plancha baja la página; un toque abre la pantalla completa; atrás la cierra
    cdp = ctx.new_cdp_session(pg)
    pg.evaluate("scrollTo(0,0)")
    caja = pg.locator("#vista").bounding_box()
    arrastrar(cdp, 200, caja["y"] + 150, caja["y"] - 150)
    pg.wait_for_timeout(500)
    control(pg.evaluate("scrollY") > 100 and not completa(pg), "un dedo sobre la plancha baja la página")
    pg.evaluate("scrollTo(0,0)")
    pg.wait_for_timeout(200)
    caja = pg.locator("#vista").bounding_box()
    pg.touchscreen.tap(caja["x"] + 50, caja["y"] + 50)
    pg.wait_for_timeout(400)
    control(completa(pg), "toque → pantalla completa")
    pg.go_back()
    pg.wait_for_timeout(400)
    control(not completa(pg) and pg.url.endswith("#chapa"), "atrás cierra la pantalla completa y sigue en Chapa")
    # atrás otra vez → inicio; adelante → chapa; ← Inicio
    pg.go_back()
    pg.wait_for_selector(".inicio")
    control(True, "atrás → inicio")
    pg.go_forward()
    pg.wait_for_selector("#chapas li")
    control(pg.inner_text("#fig-nom") == "Cono / reducción", "adelante → Chapa recuerda la figura")
    pg.click("#migas .volver")
    pg.wait_for_selector(".inicio")
    control(True, "«← Inicio»")
    # dirección directa y módulo que no hay
    pg.goto(base + "#chapa")
    pg.wait_for_selector("#chapas li")
    control(True, "entrar directo a #chapa")
    pg.click("#btn-imprimir")
    pg.wait_for_selector("#hoja-pro[open]")
    control("PDF de la pieza" in pg.inner_text("#pro-motivo"), "chapa DEMO: PDF → hoja de compra")
    pg.keyboard.press("Escape")
    barras_demo(pg, base, cap)
    guillotina_demo(pg, base, cap)
    portones_demo(pg, base, cap)
    pg.goto(base + "#escaleras")
    pg.wait_for_selector(".inicio")
    control(not pg.url.endswith("#escaleras"), "módulo no disponible → inicio")
    # sin internet
    pg.goto(base)
    pg.wait_for_selector(".inicio")
    pg.wait_for_timeout(1500)                                  # que el service worker termine de guardar
    ctx.set_offline(True)
    pg.goto(base + "#chapa")
    pg.wait_for_selector("#chapas li", timeout=8000)
    control(True, "sin internet: abre Chapa")
    ctx.set_offline(False)
    control(not errs, f"celular: errores de JS {errs}")
    ctx.close()


def resumen_barras(pg):
    return pg.inner_text("#b-resumen .dato-v >> nth=0")


def barras_demo(pg, base, cap):
    pg.evaluate("localStorage.removeItem('optimax-barras')")
    pg.goto(base + "#barras")
    pg.wait_for_selector("#b-resumen .dato")
    control(pg.locator(".pieza").count() == 3, "barras: 3 renglones de ejemplo")
    control(resumen_barras(pg) == "1" and pg.is_hidden("#b-demo"), "barras: el ejemplo entra en 1 barra, sin aviso")
    control(pg.is_visible(".precio-pro") and pg.is_hidden("#b-precio"), "barras DEMO: precio bloqueado")
    if cap:
        pg.screenshot(path=f"{cap}/c_barras.png", full_page=True)
    pg.click(".pieza >> nth=0 >> .mas")
    pg.wait_for_timeout(300)
    control(pg.is_visible("#b-demo") and "1 afuera" in pg.inner_text("#b-demo").replace("quedaron ", ""),
            "barras DEMO: con 6 piezas avisa que calcula 5")
    # pegar lista
    pg.click("#b-pegar")
    pg.wait_for_selector("#hoja-pegar[open]")
    pg.fill("#pegar-txt", "Largo\tCantidad\n2500\t3\n1200\t1\n")
    pg.click("#pegar-ok")
    pg.wait_for_timeout(400)
    control(pg.locator(".pieza").count() == 4, "barras: pegar suma la cantidad al largo repetido y agrega el nuevo")
    control(pg.input_value(".pieza >> nth=3 >> input") == "2500", "barras: el largo pegado queda en la lista")
    # largo inválido
    pg.fill(".pieza >> nth=1 >> input", "8o0")
    pg.wait_for_timeout(400)
    control(pg.is_visible("#b-error") and "Pieza 2" in pg.inner_text("#b-error"), "barras: largo inválido")
    pg.fill(".pieza >> nth=1 >> input", "800")
    pg.fill("#b-largo", "1000")
    pg.wait_for_timeout(400)
    control("no entra" in pg.inner_text("#b-error"), "barras: pieza más larga que la barra")
    pg.fill("#b-largo", "6000")
    pg.wait_for_timeout(400)
    control(pg.is_hidden("#b-error"), "barras: se corrige")
    pg.reload()
    pg.wait_for_selector("#b-resumen .dato")
    control(pg.locator(".pieza").count() == 4, "barras: recuerda la lista")
    pg.click("#migas .volver")
    pg.wait_for_selector(".inicio")


def ver_3d(pg, que, cap=None, nombre=None, entorno=None):
    """Abre la vista 3D del portón, controla que dibuje todas las piezas y la cierra. entorno = opción a elegir
    («Nada / Columnas / Paredes», solo portones) o None (reja de ventana: sin esos botones)."""
    n2d = pg.evaluate("document.querySelectorAll('#p-dibujo svg polygon, #p-dibujo svg path.p-forma').length")
    pg.click("#p-3d")
    pg.wait_for_selector(".p-3d[data-piezas]", timeout=15000)
    pg.wait_for_timeout(700)
    n3d = int(pg.get_attribute(".p-3d", "data-piezas"))
    control(n3d > 0 and pg.locator(".p-3d canvas").count() == 1 and pg.locator(".p-3d .error-txt").count() == 0 and
            "null" not in (pg.get_attribute(".p-3d", "data-planos") or ""), f"{que}: vista 3D con {n3d} piezas")
    if entorno is None:
        control(pg.locator(".p-3d-entorno").count() == 0, f"{que}: sin columnas ni paredes")
    else:
        control(pg.locator(".p-3d-entorno label").count() == (2 if entorno in ("Pared",) else 3) and
                pg.get_attribute(".p-3d", "data-entorno") in ("Nada", "Columnas", "Paredes", "Pared"), f"{que}: botones del alrededor")
        tx = pg.get_attribute(".p-3d", "data-texturas") or ""
        if entorno == "Pared":
            control(tx == "Pared:ladrillo" and pg.get_attribute(".p-3d", "data-piso") is None,
                    f"{que}: pared de ladrillo, sin piso ({tx})")
        else:
            control("Paredes:ladrillo" in tx and "Columnas:cemento" in tx and pg.get_attribute(".p-3d", "data-piso") == "adoquin",
                    f"{que}: paredes de ladrillo, columnas de cemento, piso de adoquín ({tx})")
        pg.click(f".p-3d-entorno label:has-text('{entorno}')")
        control(pg.get_attribute(".p-3d", "data-entorno") == entorno and pg.locator(".p-3d .error-txt").count() == 0 and
                (entorno == "Nada" or entorno in (pg.get_attribute(".p-3d", "data-armados") or "").split(",")),
                f"{que}: alrededor «{entorno}» dibujado")
    pg.click(".p-3d-frente")
    pg.mouse.move(195, 420)
    pg.mouse.down()
    pg.mouse.move(250, 470, steps=6)
    pg.mouse.up()
    pg.wait_for_timeout(400)
    if cap and nombre:
        pg.screenshot(path=f"{cap}/{nombre}.png")
    pg.click(".p-3d .p-c-cerrar")
    control(pg.locator(".p-3d").count() == 0, f"{que}: cerrar la vista 3D")
    return n3d, n2d


def guillotina_demo(pg, base, cap):
    pg.evaluate("localStorage.removeItem('optimax-guillotina')")
    pg.goto(base + "#guillotina")
    pg.wait_for_selector("#g-resumen .dato")
    control(pg.locator(".pieza").count() == 3, "guillotina: 3 renglones de ejemplo")
    control(pg.inner_text("#g-resumen .dato-v >> nth=0") == "1" and pg.is_hidden("#g-demo"), "guillotina: el ejemplo en 1 plancha")
    control(pg.locator("#t-btn .candado").count() == 1, "trabajos DEMO: barra con candado")
    pg.click("#t-btn")
    pg.wait_for_selector("#hoja-pro[open]")
    control("trabajos" in pg.inner_text("#pro-motivo"), "trabajos DEMO: abre la compra")
    pg.keyboard.press("Escape")
    control(pg.locator(".g-plancha").count() == 1 and pg.locator(".g-plancha rect").count() >= 6, "guillotina: plancha dibujada")
    if cap:
        pg.screenshot(path=f"{cap}/c_guillotina.png", full_page=True)
    pg.click(".pieza >> nth=0 >> .mas")
    pg.wait_for_timeout(500)
    control(pg.is_visible("#g-demo"), "guillotina DEMO: con 6 piezas avisa que calcula 5")
    pg.click("#g-pegar")
    pg.wait_for_selector("#hoja-pegar[open]")
    pg.fill("#pegar-txt", "300 x 1200  1\n700;500;2\n")
    pg.click("#pegar-ok")
    pg.wait_for_timeout(500)
    control(pg.locator(".pieza").count() == 4, "guillotina: pegar suma y agrega")
    pg.fill("#g-max", "900")
    pg.wait_for_timeout(600)
    control(pg.is_visible("#g-error") and "cizalla" in pg.inner_text("#g-error"), "guillotina: corte más largo que la cizalla")
    pg.fill("#g-max", "0")
    pg.uncheck("#g-rotar")
    pg.wait_for_timeout(600)
    control(pg.is_hidden("#g-error"), "guillotina: sin girar también entra")
    # planchas: lista de materiales con nombre automático, elegir, otra medida, editar y borrar con confirmación
    control(pg.input_value("#g-plancha") == "Melamina 2440×1220×18 mm" and pg.is_hidden("#g-otra"), "planchas: arranca en melamina 18")
    control(pg.locator("#g-plancha option").count() == 12, "planchas: 11 de ejemplo + otra medida")
    control(pg.is_hidden("#g-pl-res"), "planchas DEMO: sin renglón de precio")
    pg.select_option("#g-plancha", "Plancha negra 2000×1000×2 mm")
    pg.wait_for_timeout(600)
    control("2.000 × 1.000" in pg.inner_text("#g-resumen"), "planchas: elegir otra recalcula con su medida")
    pg.select_option("#g-plancha", "")
    pg.wait_for_timeout(300)
    control(pg.is_visible("#g-largo") and pg.input_value("#g-largo") == "2000", "planchas: otra medida arranca con la de la elegida")
    pg.click("#g-admin")
    pg.wait_for_selector("#hoja-planchas[open]")
    ed = lambda i: f"#planchas .perfil-ed >> nth={i}"
    control(pg.locator("#planchas .perfil-ed").count() == 11 and pg.locator("#planchas .pe-cuerpo:visible").count() == 0, "planchas: 11 tarjetas cerradas")
    pg.click("#plancha-nueva")
    control(pg.evaluate("document.activeElement.dataset.c") == "material", "planchas: la nueva abre con el cursor en material")
    pg.fill(ed(11) + " >> [data-c=material]", "Melamina blanca")
    pg.fill(ed(11) + " >> [data-c=ancho]", "1830")
    pg.fill(ed(11) + " >> [data-c=espesor]", "18")
    pg.wait_for_timeout(300)
    control(pg.inner_text(ed(11) + " >> .pe-tit") == "Melamina blanca 2440×1830×18 mm", "planchas: nombre automático")
    pg.fill(ed(11) + " >> [data-c=material]", "Melamina")
    pg.fill(ed(11) + " >> [data-c=ancho]", "1220")
    pg.wait_for_timeout(300)
    control("Repetida" in pg.inner_text(ed(11) + " >> .pe-res"), "planchas: repetida")
    pg.fill(ed(11) + " >> [data-c=material]", "Melamina blanca")
    pg.click(ed(11) + " >> [data-acc=borrar]")
    control(pg.is_visible(".pe-confirma") and pg.locator("#planchas .perfil-ed").count() == 12, "planchas: borrar pide confirmación")
    pg.click(".pe-confirma [data-acc=si]")
    control(pg.locator("#planchas .perfil-ed").count() == 11, "planchas: borrar")
    pg.click("#plancha-nueva")
    pg.click("#hoja-planchas button[value=listo]")
    pg.wait_for_timeout(300)
    control(pg.locator("#g-plancha option").count() == 12, "planchas: la nueva vacía se descarta")
    control(pg.is_disabled("#g-precio"), "planchas DEMO: precio bloqueado")
    pg.click("#migas .volver")
    pg.wait_for_selector(".inicio")


def portones_demo(pg, base, cap):
    pg.evaluate("localStorage.removeItem('optimax-portones')")
    pg.goto(base)
    pg.wait_for_selector(".inicio")
    pg.click("a.mod[href='#portones']")
    galeria_libre(pg)
    pg.wait_for_selector("#p-lista li")
    abrir_hoja(pg)
    control(pg.input_value("#p-ancho") == "800" and pg.input_value("#p-alto") == "800", "portones: la reja de muestra de 800 × 800")
    # lo que sigue se armó con la reja de 1200 × 1000 (la muestra hasta el 26-nov)
    pg.fill("#p-ancho", "1200")
    pg.locator("#p-ancho").blur()
    pg.fill("#p-alto", "1000")
    pg.locator("#p-alto").blur()
    pg.wait_for_timeout(700)
    control(pg.locator("#p-lista li").count() == 4, "portones: la reja de muestra con 4 marcas (marco ×2, travesaño, barrote)")
    control(pg.inner_text("#p-resumen .dato-v >> nth=0") == "23", "portones: 23 piezas")
    control(pg.locator("#p-dibujo polygon").count() >= 20, "portones: elevación dibujada")
    control(pg.locator(".p-tarjeta[data-clave=tipo] .tag").count() == 0, "portones DEMO: los portones sin «PRO» (se dibujan)")
    con_candado(pg, "reja DEMO 1200 × 1000", False)
    if cap:
        pg.screenshot(path=f"{cap}/c_portones.png", full_page=True)
    # tocar un renglón marca la pieza en el dibujo
    pg.click("#p-lista li[data-m=D]")
    control(pg.locator("#p-lista li.sel").count() == 1 and pg.locator("#p-dibujo g[data-m]").count() == 1,
            "portones: tocar un renglón resalta esa marca")
    pg.click("#p-dibujo polygon[data-m=A] >> nth=0", force=True)
    control(pg.get_attribute("#p-lista li.sel", "data-m") == "A", "portones: tocar el dibujo marca el renglón")
    # portón en la DEMO (27-nov): se dibuja y se ve en 3D; la lista, las barras y las cotas con candado
    pg.click(".p-tarjeta[data-v=batiente_2]")
    pg.wait_for_timeout(700)
    control(pg.locator("#hoja-pro[open]").count() == 0 and pg.locator("#p-dibujo polygon").count() > 20,
            "portones DEMO: el portón de 2 hojas se dibuja sin pedir la PRO")
    con_candado(pg, "portón DEMO")
    texto = pg.inner_text("#p-resultado")
    control("Lista de corte" in pg.inner_text("#p-candado") and "barras" not in pg.inner_text("#p-resumen") and "kg" not in texto,
            "portón DEMO: sin barras ni kg a la vista")
    if cap:
        pg.screenshot(path=f"{cap}/c_porton_demo.png", full_page=True)
    pg.click("label:has(#p-cotas)")
    pg.wait_for_selector("#hoja-pro[open]")
    control("portones" in pg.inner_text("#pro-motivo") and not pg.is_checked("#p-cotas"), "portón DEMO: «Cotas» → hoja de compra")
    pg.keyboard.press("Escape")
    pg.click("#p-candado .btn-prim")
    pg.wait_for_selector("#hoja-pro[open]")
    control("portones" in pg.inner_text("#pro-motivo"), "portón DEMO: «Hacelo con la PRO» del candado → hoja de compra")
    pg.keyboard.press("Escape")
    pg.click("#p-3d")
    pg.wait_for_selector(".p-3d[data-piezas]", timeout=15000)
    control(int(pg.get_attribute(".p-3d", "data-piezas")) > 0 and pg.is_visible(".p-3d .p-3d-marca") and
            pg.locator(".p-3d .error-txt").count() == 0, "portón DEMO: 3D con la marca «DEMO»")
    if cap:
        pg.wait_for_timeout(600)
        pg.screenshot(path=f"{cap}/c_porton_demo_3d.png")
    pg.click(".p-3d .p-c-cerrar")
    pg.fill("#p-ancho", "6000")
    pg.locator("#p-ancho").blur()
    pg.fill("#p-alto", "2500")
    pg.locator("#p-alto").blur()
    pg.wait_for_timeout(700)
    control(pg.input_value("#p-ancho") == "6000" and pg.is_hidden("#p-error"), "portón DEMO: sin tope de medidas (6000 × 2500)")
    pg.click("#p-3d")
    pg.wait_for_selector(".p-3d[data-piezas]", timeout=15000)
    control(pg.locator(".p-3d .error-txt").count() == 0, "portón DEMO: 3D de 6000 × 2500")
    pg.click(".p-3d .p-c-cerrar")
    pg.click(".p-tarjeta[data-v=reja_ventana]")
    for k, v in (("ancho", "1200"), ("alto", "1000")):
        pg.fill(f"#p-{k}", v)
        pg.locator(f"#p-{k}").blur()
    pg.wait_for_timeout(700)
    con_candado(pg, "de vuelta en la reja 1200 × 1000", False)
    # la reja de ventana: completa hasta 1500 × 1000, más grande con candado (sin tope de medidas)
    pg.fill("#p-ancho", "2000")
    pg.locator("#p-ancho").blur()
    pg.wait_for_timeout(700)
    control(pg.input_value("#p-ancho") == "2000", "reja DEMO: sin tope, queda en 2000")
    con_candado(pg, "reja DEMO 2000 × 1000")
    control("1.500 × 1.000" in pg.inner_text("#p-candado"), "reja DEMO: el candado dice que va completa hasta 1500 × 1000")
    pg.fill("#p-ancho", "1000")
    pg.locator("#p-ancho").blur()
    pg.fill("#p-alto", "1500")
    pg.locator("#p-alto").blur()
    pg.wait_for_timeout(700)
    con_candado(pg, "reja DEMO 1000 × 1500 (girada)", False)
    pg.fill("#p-ancho", "1500")
    pg.locator("#p-ancho").blur()
    pg.fill("#p-alto", "1000")
    pg.locator("#p-alto").blur()
    pg.wait_for_timeout(700)
    con_candado(pg, "reja DEMO 1500 × 1000 (el límite)", False)
    # reja de ventana: hueco + sobresale / holgura (25-nov, Max)
    control(pg.inner_text("label[for=p-ancho]") == "Ancho del hueco" and pg.is_visible(".campo[data-k=sob_lat]") and
            pg.is_visible(".campo[data-k=holg_hueco]") and "adentro del hueco" in pg.inner_text("#p-reja-medida"),
            "reja: medidas del hueco, sobresale y holgura")
    pg.fill("#p-sob_lat", "100")
    pg.wait_for_timeout(500)
    pg.locator("#p-sob_lat").blur()
    pg.wait_for_timeout(100)
    control(pg.input_value("#p-sob_lat") == "100", "reja DEMO: con el hueco al límite puede sobresalir")
    con_candado(pg, "reja DEMO 1500 + 2 × 100 sobresale")
    pg.fill("#p-sob_lat", "0")
    pg.locator("#p-sob_lat").blur()
    pg.wait_for_timeout(600)
    con_candado(pg, "reja DEMO sin sobresalir, otra vez 1500", False)
    pg.fill("#p-ancho", "1200")
    pg.locator("#p-ancho").blur()
    pg.fill("#p-alto", "900")
    pg.locator("#p-alto").blur()
    pg.fill("#p-sob_lat", "100")
    pg.fill("#p-sob_abj", "50")
    pg.locator("#p-sob_abj").blur()
    pg.wait_for_timeout(600)
    control("1.400 × 950" in pg.inner_text("#p-reja-medida") and "sobrepuesta" in pg.inner_text("#p-reja-medida") and
            pg.is_hidden(".campo[data-k=holg_hueco]"), f"reja: sobrepuesta 1400 × 950, sin holgura ({pg.inner_text('#p-reja-medida')} · "
            f"{pg.input_value('#p-ancho')} {pg.input_value('#p-alto')} {pg.input_value('#p-sob_lat')} {pg.input_value('#p-sob_abj')})")
    control("1.400" in pg.inner_text("#p-lista"), "reja: la lista de corte sale de la reja (1400)")
    for k in ("sob_lat", "sob_abj"):
        pg.fill(f"#p-{k}", "0")
        pg.locator(f"#p-{k}").blur()
    pg.fill("#p-alto", "1000")
    pg.locator("#p-alto").blur()
    pg.fill("#p-ancho", "1500")
    pg.locator("#p-ancho").blur()
    pg.wait_for_timeout(500)
    control(pg.is_visible(".campo[data-k=holg_hueco]"), "reja: en 0 vuelve la holgura")
    # relleno chapa: sin luz, con espesor
    pg.click(".p-tarjeta[data-v=chapa]")
    pg.wait_for_timeout(500)
    control(pg.is_hidden(".campo[data-k=luz_max]") and pg.is_visible(".campo[data-k=esp_chapa]"), "portones: chapa ciega cambia los campos")
    control("chapa" in pg.inner_text("#p-datos"), "portones: peso de la chapa")
    pg.click(".p-tarjeta[data-v=rombos]")
    pg.wait_for_timeout(500)
    control(pg.is_visible(".campo[data-k=angulo]") and "trapecio" in pg.inner_text("#p-lista") or "paralelos" in pg.inner_text("#p-lista") or "punta" in pg.inner_text("#p-lista"),
            "portones: rombos con piezas en ángulo")
    # cotas y pantalla completa
    pg.check("#p-cotas")
    pg.wait_for_timeout(200)
    control(pg.locator("#p-dibujo .p-cota").count() > 3, "portones: cotas")
    pg.click("#p-ampliar")
    pg.wait_for_selector(".p-completa")
    pg.click(".p-completa [data-z='1']")
    control(pg.locator(".p-completa svg").count() == 1, "portones: pantalla completa")
    pg.click(".p-c-cerrar")
    control(pg.locator(".p-completa").count() == 0, "portones: cerrar la pantalla completa")
    ver_3d(pg, "portones DEMO", cap, "c_portones_3d", "Pared")
    # pasantes: travesaño adelante / atrás (ejemplo de Max: marco ángulo 40×40×3, travesaños y barrotes 20×20)
    pg.click(".p-tarjeta[data-v=verticales]")
    pg.select_option("#p-perfil_marco", "Ángulo 40×40×3")
    pg.select_option("#p-perfil_trav", "Tubo cuadrado 20×20×1,5")
    pg.select_option("#p-perfil_relleno", "Tubo cuadrado 20×20×1,5")
    control(pg.is_hidden(".campo[data-k=trav_lado]"), "pasantes: «Travesaños adelante / atrás» oculto a tope")
    pg.check("input[name=p-armado][value=pasantes]")
    pg.wait_for_timeout(600)
    control(pg.is_visible(".campo[data-k=trav_lado]") and pg.is_checked("input[name=p-trav_lado][value=adelante]"), "pasantes: travesaño adelante por defecto")
    def planos3d():
        pg.click("#p-3d")
        pg.wait_for_selector(".p-3d[data-planos]", timeout=15000)
        pl = json.loads(pg.get_attribute(".p-3d", "data-planos"))
        av = pg.is_visible(".p-3d-aviso")
        cu, pz = int(pg.get_attribute(".p-3d", "data-cuerpos")), int(pg.get_attribute(".p-3d", "data-piezas"))
        return pl, av, cu, pz
    pl, av, cu, pz = planos3d()
    if cap:
        pg.wait_for_timeout(500)
        pg.screenshot(path=f"{cap}/c_pasantes_adelante_3d.png")
        pg.mouse.move(100, 500)
        pg.mouse.down()
        pg.mouse.move(330, 470, steps=12)                   # gira para verlo desde atrás (ala del ángulo)
        pg.mouse.up()
        pg.wait_for_timeout(800)
        pg.screenshot(path=f"{cap}/c_pasantes_atras_vista_3d.png")
    pg.click(".p-3d .p-c-cerrar")
    cerca = lambda a, b: abs(a - b) < 0.01
    # marco de ángulo: el relleno va detrás de la cara (20 − 3 = 17); 20 + 20 no entra en los 37 mm de adentro → aviso
    control(cerca(pl["MARCO"][1], 20) and cerca(pl["TRAVESANO"][1], 17) and cerca(pl["TRAVESANO"][0], -3)
            and cerca(pl["BARRA"][1], -3) and cerca(pl["BARRA"][0], -23) and av, f"3D pasantes con ángulo: travesaño detrás de la cara, barrotes detrás ({pl})")
    control(cu == pz + 4, f"3D: el marco de ángulo con su ala ({cu} cuerpos, {pz} piezas)")
    pg.check("input[name=p-trav_lado][value=atras]")
    pg.wait_for_timeout(400)
    pl, av, cu, pz = planos3d()
    if cap:
        pg.wait_for_timeout(500)
        pg.screenshot(path=f"{cap}/c_pasantes_atras_3d.png")
    pg.click(".p-3d .p-c-cerrar")
    control(cerca(pl["BARRA"][1], 17) and cerca(pl["TRAVESANO"][1], -3) and cerca(pl["TRAVESANO"][0], -23),
            "3D pasantes con ángulo: barrotes adelante, travesaño detrás")
    pg.select_option("#p-perfil_marco", "Tubo cuadrado 40×40×2")
    pg.check("input[name=p-trav_lado][value=adelante]")
    pg.wait_for_timeout(600)
    pl, av, cu, pz = planos3d()
    pg.click(".p-3d .p-c-cerrar")
    control(cerca(pl["TRAVESANO"][1], 20) and cerca(pl["BARRA"][1], 0) and cerca(pl["BARRA"][0], -20) and not av and cu == pz,
            "3D pasantes con tubo de 40: al ras del frente, entran justo")
    pg.select_option("#p-perfil_marco", "Tubo cuadrado 30×30×1,5")
    pg.wait_for_timeout(600)
    pl, av, cu, pz = planos3d()
    control(av and "sobresalen" in pg.inner_text(".p-3d-aviso"), "3D pasantes: avisa si no entran en el marco")
    pg.click(".p-3d .p-c-cerrar")
    pg.check("input[name=p-armado][value=a_tope]")
    pg.select_option("#p-perfil_marco", "Tubo cuadrado 40×40×2")
    # chapa ciega: travesaños atrás (una chapa) o a tope (paños)
    pg.click(".p-tarjeta[data-v=chapa]")
    pg.wait_for_timeout(600)
    control(pg.is_visible(".campo[data-k=chapa_trav]") and pg.is_checked("input[name=p-chapa_trav][value=atras]")
            and pg.is_hidden(".campo[data-k=cruce]"), "chapa: «Travesaños: atrás de la chapa / a tope», atrás por defecto")
    control("Chapas a cortar: 1 de" in pg.inner_text("#p-datos"), f"chapa atrás: una chapa ({pg.inner_text('#p-datos')[:200]})")
    pl, av, cu, pz = planos3d()
    pg.click(".p-3d .p-c-cerrar")
    control(cerca(pl["CHAPA"][1], 20) and cerca(pl["TRAVESANO"][1], 18.5) and not av, f"3D chapa atrás: la chapa adelante y el travesaño detrás ({pl})")
    pg.check("input[name=p-chapa_trav][value=a_tope]")
    pg.wait_for_timeout(600)
    control("Chapas a cortar: 2 de" in pg.inner_text("#p-datos"), "chapa a tope: dos paños")
    pl, av, cu, pz = planos3d()
    pg.click(".p-3d .p-c-cerrar")
    control(cerca(pl["CHAPA"][1], 20) and cerca(pl["TRAVESANO"][1], 20), f"3D chapa a tope: paños y travesaño en el mismo plano ({pl})")
    # cuadrícula: cruzadas (por defecto) o en el mismo plano
    pg.click(".p-tarjeta[data-v=cuadricula]")
    pg.wait_for_timeout(600)
    control(pg.is_visible(".campo[data-k=cruce]") and pg.is_checked("input[name=p-cruce][value=cruzadas]") and pg.is_hidden(".campo[data-k=chapa_trav]"),
            "cuadrícula: «Cruce: cruzadas / mismo plano», cruzadas por defecto")
    n_cr = pg.locator("#p-lista li").count()
    pl, av, cu, pz = planos3d()
    if cap:
        pg.wait_for_timeout(400)
        pg.screenshot(path=f"{cap}/c_cuadricula_3d.png")
    pg.click(".p-3d .p-c-cerrar")
    control(pl["BARRA"][0] < -1, f"3D cuadrícula cruzada: una familia detrás de la otra ({pl})")
    pg.check("input[name=p-cruce][value=plano]")
    pg.wait_for_timeout(800)
    control(pg.locator("#p-lista li").count() > n_cr and "tramos" in pg.inner_text("#p-lista"), "cuadrícula en el mismo plano: horizontales en tramos")
    pl, av, cu, pz = planos3d()
    pg.click(".p-3d .p-c-cerrar")
    control(pl["BARRA"][0] > -0.01, f"3D cuadrícula en el mismo plano: una sola capa ({pl})")
    pg.check("input[name=p-cruce][value=cruzadas]")
    # vuelve como estaba (lo que sigue usa el marco 40×40×2)
    pg.select_option("#p-perfil_trav", "")
    pg.click(".p-tarjeta[data-v=rombos]")
    pg.wait_for_timeout(600)
    # botón «Frente» y listas por tipo (25-nov, Max)
    grupos = pg.eval_on_selector_all("#p-perfil_marco optgroup", "gs => gs.map((g) => g.label)")
    control(grupos[:3] == ["Tubo cuadrado", "Tubo rectangular", "Tubo redondo"], f"perfiles: listas agrupadas por tipo ({grupos})")
    control(pg.is_hidden(".p-frente[data-f=frente_marco]"), "frente: oculto con el marco cuadrado")
    pg.select_option("#p-perfil_marco", "Tubo rectangular 60×40×2")
    pg.wait_for_timeout(800)
    caja = ".p-frente[data-f=frente_marco]"
    control(pg.is_visible(caja) and pg.locator(caja + " span:not(.p-frente-rot)").all_inner_texts() == ["60", "40"]
            and pg.is_checked("input[name=p-frente_marco][value=a]"), "frente: marco rectangular → «Frente: 60 | 40», 60 por defecto")
    control("de frente" not in pg.inner_text("#p-lista"), "frente: sin girar, la lista como siempre")
    pg.check("input[name=p-frente_marco][value=b]")
    pg.wait_for_timeout(900)
    if cap:
        pg.locator(".campo[data-k=perfil_marco]").screenshot(path=f"{cap}/frente_boton.png")
        pg.locator("#p-lista").screenshot(path=f"{cap}/frente_lista.png")
    control("60×40×2 · 40 de frente" in pg.inner_text("#p-lista"), "frente: la lista dice «40 de frente»")
    control(pg.evaluate("JSON.parse(localStorage['optimax-portones']).item.frente_marco") == "b", "frente: se guarda en el trabajo")
    pl, av, cu, pz = planos3d()
    if cap:
        pg.wait_for_timeout(400)
        pg.screenshot(path=f"{cap}/frente_3d.png")
    pg.click(".p-3d .p-c-cerrar")
    control(abs((pl["MARCO"][1] - pl["MARCO"][0]) - 60) < 0.01, f"frente 3D: marco 60×40 con 40 de frente → 60 de profundidad ({pl['MARCO']})")
    pg.check("input[name=p-frente_marco][value=a]")
    pg.select_option("#p-perfil_marco", "Tubo cuadrado 40×40×2")
    pg.wait_for_timeout(800)
    control(pg.is_hidden(caja) and "de frente" not in pg.inner_text("#p-lista"), "frente: vuelve al marco cuadrado")
    # perfiles: tarjetas plegables, nombre automático, medidas que no se entienden → el marco queda sin perfil válido
    pg.click("#p-admin")
    pg.wait_for_selector("#hoja-perfiles[open]")
    ed = lambda i: f".perfil-ed >> nth={i}"
    control(pg.locator(".perfil-ed").count() == 9, "portones: 9 perfiles de ejemplo")
    control(pg.locator(".pe-cuerpo:visible").count() == 0, "perfiles: arrancan cerrados")
    # ordenados por tipo al abrir (25-nov, Max): cuadrados juntos, rectangulares juntos, de menor a mayor
    tits = pg.locator(".perfil-ed .pe-tit").all_inner_texts()
    control(tits[:4] == ["Tubo cuadrado 20×20×1,5", "Tubo cuadrado 30×30×1,5", "Tubo cuadrado 40×40×2", "Tubo rectangular 60×40×2"]
            and tits[4].startswith("Tubo redondo"), f"perfiles: ordenados por tipo al abrir ({tits})")
    im = tits.index("Tubo cuadrado 40×40×2")             # el del marco
    control(pg.inner_text(ed(3) + " >> .pe-tit") == "Tubo rectangular 60×40×2", "perfiles: nombre automático")
    pg.click(ed(im) + " >> .pe-cab")
    control(pg.locator(".pe-cuerpo:visible").count() == 1, "perfiles: tocar abre uno solo")
    pg.fill(ed(im) + " >> [data-c=medidas]", "abc")
    pg.wait_for_timeout(500)
    control("mal cargadas" in pg.inner_text(ed(im) + " >> .pe-res"), "perfiles: medidas inválidas avisan en la cabecera")
    control(pg.locator(ed(im) + " >> .pe-estado.perfil-mal").count() == 0, "perfiles: sin aviso rojo mientras se escribe")
    pg.locator(ed(im) + " >> [data-c=medidas]").blur()
    control(pg.locator(ed(im) + " >> .pe-estado.perfil-mal").count() == 1, "perfiles: aviso rojo al salir del campo")
    control(pg.is_visible("#p-error") and "medidas" in pg.inner_text("#p-error"), "portones: marco sin medidas → error")
    pg.fill(ed(im) + " >> [data-c=medidas]", "50x50x2")
    pg.wait_for_timeout(300)
    control(pg.inner_text(ed(im) + " >> .pe-tit") == "Tubo cuadrado 50×50×2", "perfiles: el nombre sigue a las medidas")
    # repetido: mismo perfil con otra barra → los dos llevan el largo; con la misma barra → «Ya tenés ese perfil»
    pg.click("#perfil-nuevo")
    control(pg.locator(".perfil-ed").count() == 10, "perfiles: agregar")
    control(pg.evaluate("document.activeElement.dataset.c") == "medidas", "perfiles: el nuevo abre con el cursor en medidas")
    control(pg.locator(ed(9) + " >> .pe-estado.perfil-mal").count() == 0, "perfiles: el nuevo vacío no avisa en rojo")
    pg.fill(ed(9) + " >> [data-c=medidas]", "50 x 50 x 2")
    pg.wait_for_timeout(300)
    control("Repetido" in pg.inner_text(ed(9) + " >> .pe-res"), "perfiles: repetido")
    pg.fill(ed(9) + " >> [data-c=largo]", "12000")
    pg.wait_for_timeout(300)
    control(pg.inner_text(ed(9) + " >> .pe-tit") == "Tubo cuadrado 50×50×2 · 12 m"
            and pg.inner_text(ed(im) + " >> .pe-tit") == "Tubo cuadrado 50×50×2 · 6 m", "perfiles: mismo perfil, otra barra → con el largo")
    # borrar pide confirmación
    pg.click(ed(9) + " >> [data-acc=borrar]")
    control(pg.locator(".perfil-ed").count() == 10 and pg.is_visible(".pe-confirma"), "perfiles: borrar pide confirmación")
    pg.click(".pe-confirma [data-acc=no]")
    control(pg.locator(".perfil-ed").count() == 10 and pg.locator(".pe-confirma").count() == 0, "perfiles: cancelar no borra")
    pg.click(ed(9) + " >> [data-acc=borrar]")
    pg.click(".pe-confirma [data-acc=si]")
    control(pg.locator(".perfil-ed").count() == 9, "perfiles: borrar")
    control(pg.inner_text(ed(im) + " >> .pe-tit") == "Tubo cuadrado 50×50×2", "perfiles: sin el repetido vuelve el nombre corto")
    pg.click(ed(im) + " >> .pe-cab")
    pg.click(ed(im) + " >> [data-acc=borrar]")
    control("marco" in pg.inner_text(".pe-confirma"), "perfiles: avisa que lo usa el marco")
    pg.click(".pe-confirma [data-acc=no]")
    # el nuevo sin medidas se descarta al tocar «Listo»
    pg.click("#perfil-nuevo")
    pg.click("#hoja-perfiles button[value=listo]")
    pg.wait_for_timeout(500)
    control(pg.is_hidden("#p-error") and pg.locator("#p-lista li").count() >= 3, "perfiles: corregir las medidas recalcula")
    control(pg.evaluate("JSON.parse(localStorage['optimax-portones']).perfiles.length") == 9, "perfiles: el nuevo vacío se descarta")
    control(pg.input_value("#p-perfil_marco") == "Tubo cuadrado 50×50×2", "perfiles: el marco sigue al nombre nuevo")
    pg.click("#p-pdf")
    pg.wait_for_selector("#hoja-pro[open]")
    control("PDF" in pg.inner_text("#pro-motivo"), "portones DEMO: PDF → hoja de compra")
    pg.keyboard.press("Escape")
    control(pg.locator("#p-perfil_marco option").count() == 9, "perfiles: los 9 se ofrecen")
    pg.click("#migas .volver")
    pg.wait_for_selector(".inicio")


ANDROID_FB = ("Mozilla/5.0 (Linux; Android 13; SM-A135M) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 "
              "Mobile Safari/537.36 [FB_IAB/FB4A;FBAV/440.0.0.0;]")
IPHONE = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 "
          "Mobile/15E148 Safari/604.1")
IPHONE_IG = IPHONE.replace("Safari/604.1", "Instagram 320.0.0.0 (iPhone14,5; iOS 17_4)")
AVISO_CHROME = """() => { const e = new Event("beforeinstallprompt", { cancelable: true }); window._prompts = 0;
  e.prompt = () => { window._prompts++; }; e.userChoice = Promise.resolve({ outcome: "dismissed" }); dispatchEvent(e); }"""


def instalar(b, base, cap):
    """Instalar (instalar.js): Chrome con beforeinstallprompt, iPhone, Facebook / Instagram, ya instalada."""
    def abrir(**kw):
        ctx = contexto(b, viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, **kw)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        return ctx, pg, errs

    # Chrome (Android): sin aviso del navegador no se ve nada; con el aviso, cartel flotante abajo (en cualquier pantalla)
    ctx, pg, errs = abrir()
    pg.goto(base)
    pg.wait_for_selector(".inicio")
    control(pg.is_hidden("#instalar") and pg.is_hidden("#btn-instalar"), "instalar: sin aviso de Chrome, no se ofrece")
    pg.evaluate(AVISO_CHROME)
    control(pg.is_visible("#instalar") and pg.is_hidden("#btn-instalar"), "instalar: aviso de Chrome → cartel flotante")
    pg.wait_for_timeout(400)                              # termina la animación de entrada
    caja_t = pg.locator("#instalar").bounding_box()
    control(pg.evaluate("getComputedStyle(document.querySelector('#instalar')).position") == "fixed" and
            caja_t["y"] + caja_t["height"] <= pg.evaluate("innerHeight"), f"instalar: el cartel flota abajo, dentro de la pantalla ({caja_t})")
    pg.mouse.wheel(0, 3000)
    pg.wait_for_timeout(300)
    ult = pg.locator(".ini-pro-tira").bounding_box()
    control(ult["y"] + ult["height"] <= pg.locator("#instalar").bounding_box()["y"],
            "instalar: el cartel deja accesible el final del inicio")
    if cap:
        pg.screenshot(path=f"{cap}/i_cartel.png")
    pg.click("#instalar-ok")
    control(pg.evaluate("window._prompts") == 1, "instalar: «Instalar» abre el de Chrome")
    pg.evaluate(AVISO_CHROME)
    pg.click("a.mod[href='#barras']")
    pg.wait_for_selector("#piezas")
    control(pg.is_visible("#instalar") and pg.is_hidden("#btn-instalar"), "instalar: en un módulo, el cartel sigue")
    pg.click("#instalar-cerrar")
    control(pg.is_hidden("#instalar") and pg.is_visible("#btn-instalar"), "instalar: × → queda el ícono al lado de Comprar PRO")
    pg.click("#migas .volver")
    pg.wait_for_selector(".inicio")
    control(pg.is_hidden("#instalar") and pg.is_visible("#btn-instalar"), "instalar: cerrado, no vuelve al cambiar de pantalla")
    cab = pg.locator(".cabecera").bounding_box()
    bi = pg.locator("#btn-instalar").bounding_box()
    control(bi["x"] + bi["width"] <= cab["width"] and pg.is_visible(".btn-pro") and pg.is_visible("#ini-trabajos"),
            "instalar: ícono, Trabajos y PRO dentro de la cabecera")
    if cap:
        pg.screenshot(path=f"{cap}/i_cabecera.png")
    pg.click("#btn-instalar")
    control(pg.evaluate("window._prompts") == 1, "instalar: el de la cabecera también instala")
    pg.reload()
    pg.wait_for_selector(".inicio")
    pg.evaluate(AVISO_CHROME)
    control(pg.is_hidden("#instalar") and pg.is_visible("#btn-instalar"), "instalar: recargar la misma pestaña no lo vuelve a mostrar")
    pg2 = ctx.new_page()
    pg2.goto(base)
    pg2.wait_for_selector(".inicio")
    pg2.evaluate(AVISO_CHROME)
    control(pg2.is_visible("#instalar"), "instalar: al abrir la app de nuevo, el cartel vuelve")
    pg2.close()
    pg.evaluate("dispatchEvent(new Event('appinstalled'))")
    control(pg.is_hidden("#instalar") and pg.is_hidden("#btn-instalar"), "instalar: instalada → se va")
    control(not errs, f"instalar Chrome: errores de JS {errs}")
    ctx.close()

    # celular angosto (360): la cabecera con el ícono, la etiqueta y Comprar PRO entra
    ctx = contexto(b, viewport={"width": 360, "height": 740}, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    pg.goto(base + "#barras")
    pg.wait_for_selector("#piezas")
    pg.evaluate(AVISO_CHROME)
    pg.click("#instalar-cerrar")
    bp, bt = pg.locator(".btn-pro").bounding_box(), pg.locator("#migas-mod").bounding_box()
    bi = pg.locator("#btn-instalar").bounding_box()
    control(pg.is_visible("#btn-instalar") and bp["x"] + bp["width"] <= 360 and bt["x"] + bt["width"] < bi["x"] and
            pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), "instalar: en 360 px la cabecera entra")
    ctx.close()

    # iPhone (Safari): tarjeta de entrada; los pasos de Compartir
    ctx, pg, errs = abrir(user_agent=IPHONE)
    pg.goto(base)
    pg.wait_for_selector(".inicio")
    control(pg.is_visible("#instalar"), "instalar iPhone: cartel sin aviso del navegador")
    pg.click("#instalar-ok")
    pg.wait_for_selector("#hoja-instalar[open]")
    control(pg.is_visible("#inst-ios") and pg.is_hidden("#inst-app") and "Agregar a inicio" in pg.inner_text("#inst-ios"),
            "instalar iPhone: pasos de Compartir → Agregar a inicio")
    if cap:
        pg.screenshot(path=f"{cap}/i_iphone.png")
    pg.keyboard.press("Escape")
    control(not errs, f"instalar iPhone: errores de JS {errs}")
    ctx.close()

    # Facebook en Android: abrir en Chrome (intent) + pasos + copiar
    ctx, pg, errs = abrir(user_agent=ANDROID_FB, permissions=["clipboard-read", "clipboard-write"])
    pg.goto(base + "#portones")
    galeria_libre(pg)
    pg.wait_for_selector("#p-lista li")
    abrir_hoja(pg)
    control(pg.is_visible("#instalar") and pg.is_hidden("#btn-instalar"), "instalar Facebook: en un módulo, el cartel")
    pg.click("#instalar-cerrar")
    pg.click("#btn-instalar")
    pg.wait_for_selector("#hoja-instalar[open]")
    href = pg.get_attribute("#inst-chrome", "href") or ""
    control(pg.is_visible("#inst-app") and pg.is_visible("#inst-chrome") and
            href.startswith("intent://localhost:") and "package=com.android.chrome" in href and "#portones" in href,
            f"instalar Facebook: «Abrir en Chrome» ({href[:60]}…)")
    control("Chrome" in pg.inner_text("#inst-nav"), "instalar Facebook: pasos con «Abrir en el navegador (Chrome)»")
    pg.click("#inst-copiar")
    pg.wait_for_selector("#inst-copiado", state="visible")
    control(pg.evaluate("navigator.clipboard.readText()") == base, "instalar Facebook: copia el enlace de la app")
    if cap:
        pg.screenshot(path=f"{cap}/i_facebook.png")
    control(not errs, f"instalar Facebook: errores de JS {errs}")
    ctx.close()

    # Instagram en iPhone: sin «Abrir en Chrome», pasos a Safari
    ctx, pg, errs = abrir(user_agent=IPHONE_IG)
    pg.goto(base)
    pg.wait_for_selector(".inicio")
    pg.click("#instalar-ok")
    pg.wait_for_selector("#hoja-instalar[open]")
    control(pg.is_visible("#inst-app") and pg.is_hidden("#inst-chrome") and "Safari" in pg.inner_text("#inst-nav"),
            "instalar Instagram (iPhone): pasos para abrir en Safari, sin el botón de Chrome")
    ctx.close()

    # ya instalada (pantalla completa): nada, aunque sea iPhone
    ctx, pg, errs = abrir(user_agent=IPHONE)
    pg.add_init_script("Object.defineProperty(navigator, 'standalone', { get: () => true })")
    pg.goto(base)
    pg.wait_for_selector(".inicio")
    control(pg.is_hidden("#instalar") and pg.is_hidden("#btn-instalar"), "instalar: ya instalada, no se ofrece")
    ctx.close()


def portones_arriba(b, base):
    """Rejas y portones (26-nov): en el celular el dibujo va arriba (como en los desarrollos), en la PC a la derecha;
    reja de ventana por defecto 800 × 800; 3D bloqueado en Brave → aviso de los escudos."""
    ctx = contexto(b, viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(base + "#portones")
    galeria_libre(pg)
    pg.wait_for_selector("#p-dibujo svg")
    abrir_hoja(pg)
    control(pg.input_value("#p-ancho") == "800" and pg.input_value("#p-alto") == "800", "portones: reja de ventana 800 × 800 por defecto")
    y = lambda sel: pg.locator(sel).bounding_box()["y"]
    control(pg.evaluate("!!document.querySelector('.b-datos #p-vista-arriba .p-elev')") and
            y(".trabajo-barra") < y(".p-elev") < y("#p-tipos"), "portones celular: el dibujo arriba, después de «Trabajo» y antes del tipo")
    control(y(".p-elev") < 844 and pg.is_visible("#p-dibujo svg"), "portones celular: el dibujo se ve sin bajar")
    control(pg.evaluate("""(() => { const v = document.querySelector('#p-vista-arriba');
      return [...v.children].map((e) => e.id || e.className).join(',') })()""") == "p-demo,p-error,p-elev",
            "portones celular: el aviso de la DEMO y los errores van arriba, con el dibujo")
    pg.fill("#p-ancho", "2000")
    pg.wait_for_timeout(500)
    control(pg.is_visible("#p-demo") and y("#p-demo") < y(".p-elev") < y("#p-tipos"), "portones celular: el aviso de la DEMO (candado), arriba")
    pg.click("#p-hoja-nav [data-sec=lista]")
    pg.wait_for_timeout(400)
    control(pg.is_visible("#p-candado") and pg.locator("#p-lista li").count() == 0, "portones celular: «Lista» con candado")
    abrir_hoja(pg)
    pg.fill("#p-ancho", "800")
    pg.locator("#p-ancho").blur()
    pg.wait_for_timeout(500)
    pg.set_viewport_size({"width": 1366, "height": 820})
    pg.wait_for_timeout(400)
    control(pg.evaluate("!!document.querySelector('.b-res #p-resultado .p-elev') && !!document.querySelector('.b-res > #p-demo')"),
            "portones: en la PC el dibujo vuelve a la columna de la derecha")
    pg.set_viewport_size({"width": 390, "height": 844})
    pg.wait_for_timeout(400)
    control(pg.evaluate("!!document.querySelector('#p-vista-arriba .p-elev')") and pg.locator("#p-vista-arriba").count() == 1,
            "portones: de vuelta en el celular, arriba otra vez")
    abrir_hoja(pg)
    pg.click(".p-tarjeta[data-v=batiente_2]")             # DEMO: se dibuja con candado
    pg.wait_for_timeout(500)
    control(pg.locator("#hoja-pro[open]").count() == 0 and pg.is_visible("#p-dibujo .p-marca-demo"), "portones celular DEMO: portón con marca «DEMO»")
    control(not errs, f"portones arriba: errores de JS {errs}")
    ctx.close()
    # Brave con WebGL bloqueado
    ctx = contexto(b, viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    pg.add_init_script("""Object.defineProperty(navigator, 'brave', { value: { isBrave: () => Promise.resolve(true) } });
      const g = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function (t, ...r) { return /webgl/.test(t) ? null : g.call(this, t, ...r); };""")
    pg.goto(base + "#portones")
    galeria_libre(pg)
    pg.wait_for_selector("#p-dibujo svg")
    abrir_hoja(pg)
    pg.click("#p-3d")
    pg.wait_for_selector(".p-3d .error-txt", timeout=15000)
    control("Brave" in pg.inner_text(".p-3d .error-txt") and "escudos" in pg.inner_text(".p-3d .error-txt"),
            "3D en Brave bloqueado: aviso de los escudos")
    pg.click(".p-3d .p-c-cerrar")
    ctx.close()


def hoja_portones(b, base, cap=None):
    """Rejas y portones en el celular con la hoja (26-nov, propuesta G): dibujo arriba + hoja de opciones + barra de 5
    botones; medidas de muestra por tipo; 3D con paredes por defecto; títulos sin repetir; «Trabajos» al lado de Inicio."""
    ctx = contexto(b, viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(base + "?pro=1#portones")
    galeria_libre(pg)
    pg.wait_for_selector("#p-dibujo svg")
    pg.wait_for_timeout(500)
    bot = lambda k: f"#p-hoja-nav [data-sec={k}]"
    abierta = lambda: not pg.evaluate("document.querySelector('#p-hoja').classList.contains('cerrada')")
    alto = lambda: pg.locator("#p-dibujo").bounding_box()["height"]
    control(pg.locator("#p-hoja-nav button").count() == 5 and
            [pg.inner_text(f"#p-hoja-nav button >> nth={k}") for k in range(5)] == ["Tipo", "Medidas", "Perfiles", "Relleno", "Lista de corte"],
            "hoja: barra de opciones y acceso a Lista de corte")
    marcados = lambda: [pg.get_attribute(f"#p-hoja-nav button >> nth={k}", "aria-current") for k in range(5)]
    control(not abierta() and "true" not in marcados() and alto() >= 150, f"hoja: empieza cerrada con el dibujo visible ({alto():.0f} px)")
    control(pg.is_visible("#p-medidas-rapidas #p-ancho") and pg.is_visible("#p-medidas-rapidas #p-alto"),
            "hoja: medidas editables debajo del dibujo con la hoja cerrada")
    if cap:
        pg.screenshot(path=f"{cap}/h_cerrada.png")
    pg.click(bot("tipo"))
    pg.wait_for_timeout(600)
    control(abierta() and marcados() == ["true", "false", "false", "false", "false"] and pg.is_visible("#p-tipos"),
            "hoja: «Tipo» la abre en el tipo")
    est_b = pg.evaluate("""[...document.querySelectorAll('#p-hoja-nav button')].map((b) => { const c = getComputedStyle(b);
      return [c.opacity, c.backgroundColor, c.borderTopWidth] })""")
    control(all(e[2] != "0px" for e in est_b) and est_b[0][1] != est_b[1][1] and est_b[-1][1] != est_b[1][1],
            "hoja: botón elegido y botón Lista de corte con estilos propios")
    a0 = alto()
    hoja_y = pg.locator("#p-hoja").bounding_box()["y"]
    caja = pg.locator(".p-elev").bounding_box()
    control(a0 >= 150 and caja["y"] + caja["height"] <= hoja_y + 2, f"hoja: el dibujo entra arriba de la hoja ({a0:.0f} px)")
    control(pg.is_visible(".btn-3d") and "3D" in pg.inner_text(".btn-3d"), "hoja: botón «Ver en 3D» destacado")
    if cap:
        pg.screenshot(path=f"{cap}/h_hoja.png")
    pg.click(bot("relleno"))
    pg.wait_for_timeout(800)
    r = pg.locator("#p-rellenos").bounding_box()
    control(pg.get_attribute(bot("relleno"), "aria-current") == "true" and hoja_y <= r["y"] < 844 - 62,
            "hoja: «Relleno» lleva a los rellenos")
    pg.click(bot("relleno"))
    pg.wait_for_timeout(500)
    control(not abierta() and alto() > a0 and "true" not in marcados(), "hoja: tocar otra vez el botón la cierra, el dibujo crece y se apagan")
    pg.click(bot("medidas"))
    pg.wait_for_timeout(800)
    control(abierta() and pg.is_visible("#p-ancho") and pg.get_attribute(bot("medidas"), "aria-current") == "true", "hoja: «Medidas» la abre")
    pg.click("#p-hoja-cerrar")
    pg.wait_for_timeout(500)
    control(not abierta(), "hoja: la × la cierra")
    pg.click("#p-dibujo polygon[data-m=A] >> nth=0", force=True)
    pg.wait_for_timeout(900)
    li = pg.locator("#p-lista li.sel")
    control(abierta() and li.count() == 1 and pg.get_attribute(bot("lista"), "aria-current") == "true" and
            hoja_y < li.bounding_box()["y"] < 844 - 62, "hoja: tocar una pieza abre la lista con su renglón a la vista")
    # medidas de muestra por tipo: reja 800 × 800, portones 3000 × 2000; las cambiadas a mano quedan
    pg.click(bot("tipo"))
    pg.wait_for_timeout(600)
    pg.click(".p-tarjeta[data-v=reja_ventana]")
    pg.wait_for_timeout(400)
    control(pg.input_value("#p-ancho") == "800" and pg.input_value("#p-alto") == "800", "medidas: la reja de muestra 800 × 800")
    pg.click(".p-tarjeta[data-v=batiente_2]")
    pg.wait_for_timeout(500)
    control(pg.input_value("#p-ancho") == "3000" and pg.input_value("#p-alto") == "2000", "medidas: al pasar a portón, 3000 × 2000")
    pg.click(".p-tarjeta[data-v=batiente_1]")
    pg.wait_for_timeout(500)
    control(pg.input_value("#p-ancho") == "3000" and pg.input_value("#p-alto") == "2000", "medidas: el de 1 hoja también 3000 × 2000")
    pg.fill("#p-ancho", "2500")
    pg.locator("#p-ancho").blur()
    pg.wait_for_timeout(400)
    pg.click(".p-tarjeta[data-v=corredizo]")
    pg.wait_for_timeout(500)
    control(pg.input_value("#p-ancho") == "2500" and pg.input_value("#p-alto") == "2000", "medidas: cambiadas a mano, se quedan")
    # 3D con paredes por defecto (9-dic, Max)
    pg.click("#p-3d")
    pg.wait_for_selector(".p-3d[data-piezas]", timeout=15000)
    control(pg.get_attribute(".p-3d", "data-entorno") == "Paredes", "3D: por defecto con paredes")
    pg.click(".p-3d .p-c-cerrar")
    # a lo ancho (PC) vuelve el formulario | resultado, sin hoja
    pg.set_viewport_size({"width": 1366, "height": 820})
    pg.wait_for_timeout(500)
    control(pg.locator("#p-hoja, #p-hoja-nav").count() == 0 and
            pg.evaluate("!!document.querySelector('.b-datos > .grupo #p-tipos') && !!document.querySelector('.b-res > #p-resultado #p-lista')"),
            "hoja: en la PC no hay hoja y todo vuelve a su lugar")
    pg.set_viewport_size({"width": 390, "height": 844})
    pg.wait_for_timeout(500)
    control(pg.locator("#p-hoja").count() == 1 and not abierta(), "hoja: de vuelta en el celular, la hoja otra vez (cerrada)")
    abrir_hoja(pg)
    # títulos sin repetir y «Trabajos» en el renglón de Inicio
    for mod, sel_ in (("portones", "#p-dibujo svg"), ("barras", "#piezas"), ("guillotina", "#piezas")):
        pg.goto(base + "?pro=1#" + mod)
        # con la transición, un instante queda el DOM del módulo anterior (barras y guillotina comparten #piezas)
        pg.wait_for_function("(n) => document.querySelector('#migas-mod')?.textContent === n",
                             arg={"portones": "Rejas y portones", "barras": "Barras y tubos", "guillotina": "Guillotina y melamina"}[mod])
        pg.wait_for_selector(sel_)
        tit = pg.locator(".titulo-figura")
        cab = pg.locator("#migas .trabajo-barra")
        control(tit.count() == 1 and "solo-lector" in (tit.get_attribute("class") or "") and tit.bounding_box()["height"] <= 1
                and cab.count() == 1 and abs(cab.bounding_box()["y"] - pg.locator("#migas .volver").bounding_box()["y"]) < 6,
                f"{mod}: sin el título repetido y «Trabajo» al lado de Inicio")
    pg.goto(base + "?pro=1#chapa")
    pg.wait_for_selector("#chapas li")
    control(pg.is_visible("#titulo-figura") and pg.locator("#migas .trabajo-barra").count() == 1, "chapa: el nombre de la figura se ve")
    pg.click("#migas .volver")
    pg.wait_for_selector(".inicio")
    control(pg.locator("#migas .trabajo-barra").count() == 0, "inicio: sin la barra de trabajos")
    control(not errs, f"hoja: errores de JS {errs}")
    ctx.close()


def tresd_repetido(b, base):
    """El 3D abierto y cerrado muchas veces (26-nov: en la tablet de Max fallaba después de un par): un solo contexto
    WebGL para toda la página, que sigue vivo."""
    ctx = contexto(b, viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    malos, ctxs = [], set()
    for modulo, boton, n in (("portones", "#p-3d", 25), ("chapa", "#z-3d", 15)):
        pg.goto(base + "#" + modulo)
        if modulo == "portones":
            galeria_libre(pg)
        pg.wait_for_selector(boton)
        for k in range(n):
            pg.click(boton)
            pg.wait_for_selector(".p-3d[data-piezas]", timeout=15000)
            pg.wait_for_timeout(120)
            ok = pg.evaluate("""() => { const c = document.querySelector('.p-3d canvas');
              const g = c && (c.getContext('webgl2') || c.getContext('webgl'));
              return !!g && !g.isContextLost() && !document.querySelector('.p-3d .error-txt') }""")
            ctxs.add(pg.get_attribute(".p-3d", "data-contextos"))
            if not ok:
                malos.append(f"{modulo} {k + 1}")
            pg.click(".p-3d .p-c-cerrar")
    control(not malos, f"3D: abrir y cerrar 40 veces sin error ({malos[:3]})")
    control(ctxs == {"1"}, f"3D: un solo contexto WebGL para toda la página ({sorted(ctxs)})")
    control(not errs, f"3D repetido: errores de JS {errs}")
    ctx.close()


def pc(b, base, cap):
    ctx = contexto(b, viewport={"width": 1366, "height": 820})
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(base + "#chapa")
    pg.wait_for_selector("#chapas li")
    if cap:
        pg.screenshot(path=f"{cap}/p_chapa.png")
    pg.goto(base)
    pg.wait_for_selector(".inicio")
    if cap:
        pg.screenshot(path=f"{cap}/p_inicio.png")
    ys = [round(pg.locator(".mod").nth(k).bounding_box()["y"]) for k in range(4)]
    control(len(set(ys)) == 1, "PC: inicio con los cuatro módulos en una fila")
    control(not errs, f"PC: errores de JS {errs}")
    ctx.close()
    # Precio de respaldo por región, independiente del precio que publique el bot.
    for zona, precio in (("America/La_Paz", "200 Bs"), ("America/Sao_Paulo", "20 USDT")):
        ctx = contexto(b, viewport={"width": 390, "height": 844}, timezone_id=zona)
        ctx.route("**/pwa/precios", lambda ruta: ruta.abort())
        pg = ctx.new_page()
        pg.goto(base + "#portones")
        galeria_libre(pg)
        pg.wait_for_selector("#p-lista li")
        abrir_hoja(pg)
        pg.click(".p-tarjeta[data-v=batiente_2]")          # DEMO (27-nov): se dibuja; la compra, desde el aviso
        pg.click("#p-demo [data-abre-pro]")
        pg.wait_for_selector("#hoja-pro[open]")
        href = pg.get_attribute("#btn-whatsapp", "href") or ""
        from urllib.parse import unquote
        texto = unquote(href)
        control("optiMAX Taller" in texto and f"({precio})" in texto and pg.inner_text("#pro-titulo") == "optiMAX Taller PRO",
                f"PRO en {zona}: {precio} ({texto[-70:]})")
        ctx.close()


def pro(b, base, cap):
    ctx = contexto(b, viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True,
                        accept_downloads=True)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pedidos = []
    pg.on("request", lambda r: pedidos.append(r.url) if "/pro/" in r.url else None)
    pg.goto(base + "?pro=1#chapa")
    pg.wait_for_selector("#chapas li")
    control(any(u.endswith("/pro/chapa/figuras.js") for u in pedidos), "PRO de desarrollo: carga pro/chapa/figuras.js")
    control(pg.is_hidden(".btn-pro"), "PRO: sin «Comprar PRO»")
    # las 12 figuras habilitadas; cada PRO se calcula y se dibuja sin error
    pg.click("#fig-actual")
    pg.wait_for_selector("#hoja-figuras[open]")
    control(pg.locator(".grilla-figs .fig-bloq").count() == 0, "PRO: ninguna figura bloqueada")
    pg.keyboard.press("Escape")
    for fid in ("t_rect_cil", "t_cil_rect", "codo_rect", "curva_directa_90", "curva_directa", "desvio_paralelo",
                "transicion_rect_red", "helicoide"):
        pg.click("#fig-actual")
        pg.wait_for_selector("#hoja-figuras[open]")
        pg.click(f".grilla-figs .fig[data-id={fid}]")
        pg.wait_for_timeout(400)
        n = pg.locator("#chapas li").count()
        trazos = pg.evaluate("document.querySelector('#vista .corte')?.getAttribute('d').length || 0")
        control(n >= 1 and trazos > 50 and pg.is_hidden("#error"), f"PRO: {fid} se calcula y se dibuja")
        # 3D (Tarea B, 25-nov): una pieza 3D por chapa a cortar
        chapas = sum(int(t.strip("×")) for t in pg.locator("#chapas li .ch-cant").all_inner_texts())
        control(pg.is_visible("#z-3d"), f"PRO: {fid} con botón 3D")
        pg.click("#z-3d")
        pg.wait_for_selector(".p-3d[data-triangulos]", timeout=15000)
        pg.wait_for_timeout(600)
        n3 = int(pg.get_attribute(".p-3d", "data-piezas"))
        control(n3 == chapas and pg.locator(".p-3d .error-txt").count() == 0, f"PRO 3D {fid}: {n3} piezas de {chapas} chapas")
        if cap:
            pg.screenshot(path=f"{cap}/pro_3d_{fid}.png")
        pg.click(".p-3d .p-c-cerrar")
        if cap:
            pg.locator(".plancha").screenshot(path=f"{cap}/pro_{fid}.png")
    # imprimir a escala (la última figura: helicoide): hojas A4 y una sola hoja
    control(pg.is_hidden("#btn-imprimir .candado"), "PRO: imprimir a escala sin candado")
    pg.click("#btn-imprimir")
    pg.wait_for_selector("#hoja-salida[open]")
    control("página" in pg.inner_text("#s-desc"), "PRO: el PDF dice cuántas páginas salen")
    pg.keyboard.press("Escape")
    n1 = bajar_pdf(pg, "#btn-imprimir", "PRO chapa: plantilla en hojas A4", "hojas", cap)
    n2 = bajar_pdf(pg, "#btn-imprimir", "PRO chapa: plantilla en una hoja", "una", cap)
    control(n1 > n2 >= 2, f"PRO chapa: en hojas A4 salen más páginas que en una sola hoja ({n1} / {n2})")
    n3 = bajar_pdf(pg, "#btn-imprimir", "PRO chapa: plano en A4", "plano", cap)
    control(n3 == pg.locator("#chapas li").count(), f"PRO chapa: plano = una página por chapa ({n3})")
    pg.click("#btn-imprimir")
    pg.wait_for_selector("#hoja-salida[open]")
    control(pg.is_checked("#hoja-salida input[value=plano]"), "PRO chapa: el PDF abre en «Plano en A4»")
    pg.keyboard.press("Escape")
    # barras con PRO: sin tope, optimizador completo y precio por pieza
    pg.evaluate("localStorage.setItem('optimax-barras', JSON.stringify({largo:'6000',corte:'3',filas:[['1200',8],['800',12],['450',20]],precio:'',reparto:false}))")
    pg.goto(base + "#barras")
    pg.wait_for_selector("#b-resumen .dato")
    control(pg.is_hidden("#b-demo"), "barras PRO: 40 piezas sin aviso")
    control(any(u.endswith("/pro/barras/optimizar.js") for u in pedidos), "barras PRO: carga el optimizador completo")
    control(pg.is_visible("#b-precio") and pg.is_hidden(".precio-pro"), "barras PRO: precio habilitado")
    pg.fill("#b-precio", "120")
    pg.wait_for_timeout(400)
    control(pg.locator("#b-costo tbody tr").count() == 3, "barras PRO: precio de cada pieza")
    if cap:
        pg.screenshot(path=f"{cap}/pro_barras.png", full_page=True)
    bajar_pdf(pg, "#b-pdf", "PRO barras: lista de corte", None, cap)
    # guillotina con PRO: búsqueda completa sin trabar, precio por pieza
    pg.evaluate("localStorage.setItem('optimax-guillotina', JSON.stringify({largo:'2440',ancho:'1220',corte:'3',refilado:'5',max:'0',rotar:true,filas:[['720','560',6],['350','560',8],['720','300',4],['400','400',5]],precio:'',reparto:false}))")
    pg.goto(base + "#guillotina")
    pg.wait_for_selector("#g-resumen .dato", timeout=10000)
    pg.wait_for_selector("#g-calc", state="hidden", timeout=10000)
    control(pg.is_hidden("#g-demo"), "guillotina PRO: 23 piezas sin aviso")
    control(any(u.endswith("/pro/guillotina/optimizar.js") for u in pedidos), "guillotina PRO: carga la búsqueda completa")
    control(pg.input_value("#g-plancha") == "" and pg.is_visible("#g-largo"), "guillotina PRO: lo guardado de antes sigue con su medida a mano")
    pg.fill("#g-precio", "450")
    pg.wait_for_timeout(2500)
    pg.wait_for_selector("#g-calc", state="hidden", timeout=10000)
    control(pg.locator("#g-costo tbody tr").count() == 4, "guillotina PRO: precio de cada pieza")
    # precio desde la plancha elegida (editor)
    pg.select_option("#g-plancha", "Melamina 2440×1220×18 mm")
    pg.wait_for_timeout(300)
    control(pg.is_visible("#g-sin-precio"), "guillotina PRO: plancha sin precio avisa")
    pg.click("#g-admin")
    pg.wait_for_selector("#hoja-planchas[open]")
    pg.click("#planchas .perfil-ed >> nth=8 >> .pe-cab")
    pg.fill("#planchas .perfil-ed >> nth=8 >> [data-c=precio]", "520")
    pg.click("#hoja-planchas button[value=listo]")
    pg.wait_for_timeout(2500)
    pg.wait_for_selector("#g-calc", state="hidden", timeout=10000)
    control(pg.locator("#g-costo tbody tr").count() == 4 and "520" in pg.inner_text("#g-pl-res"), "guillotina PRO: precio desde la plancha")
    if cap:
        pg.screenshot(path=f"{cap}/pro_guillotina.png", full_page=True)
    bajar_pdf(pg, "#g-pdf", "PRO guillotina: plan de cortes", None, cap)
    # portones con PRO: batiente de 2 hojas, barras con el optimizador completo (Worker) y costos
    pg.evaluate("localStorage.removeItem('optimax-portones')")
    pg.goto(base + "#portones")
    galeria_libre(pg)
    pg.wait_for_selector("#p-lista li")
    abrir_hoja(pg)
    control(pg.locator(".p-tarjeta[data-clave=tipo] .tag").count() == 0, "portones PRO: los portones sin «PRO»")
    pg.click(".p-tarjeta[data-v=batiente_2]")
    pg.fill("#p-ancho", "4600")
    pg.fill("#p-alto", "1800")
    pg.wait_for_timeout(600)
    pg.wait_for_selector("#p-opt", state="hidden", timeout=20000)
    control(pg.is_hidden("#p-demo") and pg.is_hidden("#p-error"), "portones PRO: portón de 4600 × 1800 sin tope")
    control(any(u.endswith("/pro/portones/tipos.js") for u in pedidos), "portones PRO: carga los tipos de portón")
    control(pg.inner_text("#p-resumen .dato-v >> nth=1") == "15", "portones PRO: 15 barras con el optimizador completo (el rápido da 16)")
    control("Pasador de piso" in pg.inner_text("#p-datos"), "portones PRO: herrajes del portón")
    ver_3d(pg, "portones PRO (batiente 2 hojas)", cap, "pro_portones_3d", "Columnas")
    pg.click("summary:has-text('Corte y costos')")
    pg.fill("#p-sold", "15")
    pg.fill("#p-pint", "40")
    pg.fill("#p-margen", "1,3")
    pg.wait_for_timeout(600)
    control(pg.locator("#p-costo tbody tr").count() == 3, "portones PRO: costo y precio")
    pg.click("#p-admin")
    control(pg.is_enabled(".perfil-ed >> nth=0 >> [data-c=precio]"), "portones PRO: precio de los perfiles")
    pg.keyboard.press("Escape")
    if cap:
        pg.screenshot(path=f"{cap}/pro_portones.png", full_page=True)
    bajar_pdf(pg, "#p-pdf", "PRO portones: lista de corte", None, cap)
    # 3D: corredizo con barrotes de macizo redondo (cilindros) y batiente con chapa ciega
    pg.click(".p-tarjeta[data-v=corredizo]")
    pg.select_option("#p-perfil_relleno", "Macizo redondo Ø12")
    pg.wait_for_timeout(1500)
    ver_3d(pg, "portones PRO (corredizo, macizo redondo)", cap, "pro_corredizo_3d", "Paredes")
    pg.click(".p-tarjeta[data-v=chapa]")
    pg.wait_for_timeout(1500)
    ver_3d(pg, "portones PRO (chapa ciega)", cap, "pro_chapa_3d", "Nada")
    # travesaño doble y paños a lo ancho (solo PWA, 26-nov)
    pg.click(".p-tarjeta[data-v=batiente_2]")
    pg.click(".p-tarjeta[data-v=verticales]")
    pg.wait_for_timeout(800)
    control(pg.is_visible(".campo[data-k=trav_modo]") and pg.is_checked("input[name=p-trav_modo][value=repartidos]")
            and pg.is_hidden(".campo[data-k=franja]") and pg.is_hidden(".campo[data-k=n_panos]"),
            "doble: «Repartidos / Doble al centro», repartidos por defecto")
    pg.check("input[name=p-trav_modo][value=doble]")
    pg.wait_for_timeout(800)
    control(pg.is_hidden(".campo[data-k=n_trav]") and pg.is_visible(".campo[data-k=franja]") and
            pg.is_visible(".campo[data-k=n_franja]") and pg.is_hidden(".campo[data-k=armado]") and
            pg.is_hidden(".campo[data-k=trav_lado]"), "doble: franja y barrotes; sin cantidad ni armado")
    pg.fill("#p-franja", "250")
    for _ in range(4):
        pg.click("[data-paso=n_franja][data-d='1']")
    pg.wait_for_timeout(1500)
    pg.wait_for_selector("#p-opt", state="hidden", timeout=20000)
    control(pg.inner_text("#p-n_franja") == "4" and "barrote de la franja" in pg.inner_text("#p-lista") and
            pg.is_hidden("#p-error"), "doble: 4 barrotes en la franja en la lista")
    item = pg.evaluate("JSON.parse(localStorage['optimax-portones']).item")
    control(item["trav_modo"] == "doble" and item["franja"] == 250 and item["n_franja"] == 4 and item["n_trav"] == 2,
            "doble: se guarda (2 travesaños para la PC)")
    ver_3d(pg, "portones PRO (travesaño doble)", cap, "pro_doble_3d", "Columnas")
    pg.click(".p-tarjeta[data-v=chapa]")
    pg.wait_for_timeout(800)
    control(pg.is_visible(".campo[data-k=n_panos]") and pg.is_hidden(".campo[data-k=chapa_trav]") and
            pg.is_visible(".campo[data-k=perfil_relleno]"), "paños: «Paños a lo ancho»; relleno por los barrotes de la franja")
    for _ in range(2):
        pg.click("[data-paso=n_panos][data-d='1']")
    pg.wait_for_timeout(1500)
    pg.wait_for_selector("#p-opt", state="hidden", timeout=20000)
    control(pg.inner_text("#p-n_panos") == "3" and "parante" in pg.inner_text("#p-lista") and pg.is_hidden("#p-error")
            and pg.inner_text("label[for=p-perfil_trav]") == "Travesaños y parantes", "paños: 3 paños con parantes")
    ver_3d(pg, "portones PRO (paños de chapa)", cap, "pro_panos_3d", "Nada")
    pg.click(".p-tarjeta[data-v=horizontales]")
    pg.wait_for_timeout(500)
    control(pg.is_hidden(".campo[data-k=trav_modo]") and pg.is_visible(".campo[data-k=n_trav]") and
            pg.is_hidden(".campo[data-k=n_panos]"), "horizontales: sin doble ni paños")
    pg.goto(base + "?pro=0")
    pg.wait_for_selector(".inicio")
    control(pg.is_visible(".btn-pro[data-abre-pro]"), "?pro=0: vuelve la DEMO")
    control(not errs, f"PRO: errores de JS {errs}")
    ctx.close()


# ------------------------------------------------------------------ trabajos (PRO) e ida y vuelta con la PC
def tarjeta(b, base):
    """Compra con tarjeta / Google Pay (Polar): solo aparece si el bot la habilita; el bot se simula con page.route."""
    cors = {"access-control-allow-origin": "*", "access-control-allow-headers": "content-type",
            "access-control-allow-methods": "GET, POST, OPTIONS"}
    for habilitada in (False, True):
        ctx = contexto(b, viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                            timezone_id="America/Argentina/Buenos_Aires")
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pedidos = []

        def bot(ruta, *_, habilitada=habilitada, pedidos=pedidos):
            if ruta.request.method == "OPTIONS":
                return ruta.fulfill(status=204, headers=cors)
            url = ruta.request.url
            pedidos.append(url.split("/pwa/")[1])
            if url.endswith("/pwa/polar/disponible"):
                cuerpo = {"disponible": True, "precio": "20 USD"} if habilitada else {"disponible": False}
            elif url.endswith("/pwa/polar/checkout"):
                cuerpo = {"orden": "OM-1001", "token": "ABCD-EFGH-IJKL",
                          "checkout_url": "https://polar.sh/checkout/polar_c_prueba"}
            elif url.endswith("/pwa/polar/estado"):
                cuerpo = {"estado": "esperando", "orden": "OM-1001"}
            else:
                cuerpo = {"error": "no simulado"}
            ruta.fulfill(status=200, headers=cors, content_type="application/json", body=json.dumps(cuerpo))

        pg.route("**/pwa/**", bot)
        pg.goto(base + "#chapa")
        pg.wait_for_selector("#chapas li")
        pg.click(".ini-pro-tira [data-abre-pro]") if pg.is_visible(".ini-pro-tira [data-abre-pro]") else pg.click(".btn-pro")
        pg.wait_for_selector("#hoja-pro[open]")
        pg.wait_for_timeout(500)
        hay = pg.locator("#pro-metodos input[value=tarjeta]").count()
        control(hay == (1 if habilitada else 0), f"tarjeta: {'aparece' if habilitada else 'no aparece'} si el bot la {'habilita' if habilitada else 'apaga'}")
        if habilitada:
            pg.locator("#pro-metodos label", has=pg.locator("input[value=tarjeta]")).click()  # un toque abre los datos
            pg.wait_for_selector("#pro-paso-pagar:not([hidden])")
            control(pg.inner_text("#pro-precio") == "20 USD", "tarjeta: el precio sale del bot")
            control(pg.is_visible("#pro-cambiar"), "pago: «Cambiar forma de pago» está a la vista")
            pg.click("#pro-cambiar")
            control(pg.is_visible("#pro-metodos"), "pago: «Cambiar forma de pago» vuelve a la lista")
            pg.locator("#pro-metodos label", has=pg.locator("input[value=tarjeta]")).click()
            pg.wait_for_selector("#pro-paso-pagar:not([hidden])")
            pg.wait_for_function("document.querySelector('#pro-ya-pague').getAttribute('aria-disabled') === 'false'")
            control(pg.get_attribute("#pro-ya-pague", "href") == "https://polar.sh/checkout/polar_c_prueba",
                    "tarjeta: el botón lleva a la página de Polar")
            control("tarjeta" in pg.inner_text("#pro-ya-pague").lower(), "tarjeta: el botón dice «Pagar con tarjeta»")
            pg.evaluate("document.querySelector('#pro-ya-pague').removeAttribute('target'); "
                        "document.querySelector('#pro-ya-pague').addEventListener('click', e => e.preventDefault())")
            pg.click("#pro-ya-pague")
            pg.wait_for_selector("#pro-paso-espera:not([hidden])")
            pg.wait_for_timeout(300)
            control(pg.is_visible("#pro-c-pagar") and pg.is_hidden("#pro-c-reenviar"),
                    "tarjeta: la espera ofrece reabrir el pago y no muestra WhatsApp")
            control("polar/estado" in " ".join(pedidos), "tarjeta: consulta el estado en /pwa/polar/estado")
            control(pg.evaluate("JSON.parse(localStorage.getItem(Object.keys(localStorage).find(k => /compra/i.test(k)))).metodo") == "tarjeta",
                    "tarjeta: la orden queda guardada con método tarjeta")
        control(not errs, f"tarjeta: sin errores de JS {errs[:1]}")
        ctx.close()


def precios_bot(b, base):
    """El precio sale del bot (/pwa/precios); sin bot, el último guardado o el de precios.js."""
    cors = {"access-control-allow-origin": "*", "access-control-allow-headers": "content-type",
            "access-control-allow-methods": "GET, POST, OPTIONS"}
    ctx = contexto(b, viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, timezone_id="America/La_Paz")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    estado = {"bot": True}

    def bot(ruta, *_):
        if ruta.request.method == "OPTIONS":
            return ruta.fulfill(status=204, headers=cors)
        if not estado["bot"] or not ruta.request.url.endswith("/pwa/precios"):
            return ruta.abort()
        ruta.fulfill(status=200, headers=cors, content_type="application/json",
                     body=json.dumps({"bs": "180 Bs", "usdt": "18 USDT"}))

    pg.route("**/pwa/**", bot)
    pg.goto(base + "#chapa")
    pg.wait_for_selector("#chapas li")
    pg.click(".btn-pro")
    pg.wait_for_selector("#hoja-pro[open]")
    pg.wait_for_function("document.querySelector('#pro-precio').textContent === '180 Bs'", timeout=4000)
    control(pg.inner_text("#pro-precio") == "180 Bs", "precios: el precio en Bs sale del bot")
    pg.click("#pro-metodos label:has(input[value=trc20])")
    control(pg.inner_text("#pro-precio") == "18 USDT", "precios: el precio en USDT sale del bot")
    estado["bot"] = False
    pg.reload()
    pg.wait_for_selector("#chapas li")
    pg.click(".btn-pro")
    pg.wait_for_selector("#hoja-pro[open]")
    pg.wait_for_timeout(500)
    control(pg.inner_text("#pro-precio") == "180 Bs", "precios: sin bot queda el último precio guardado")
    pg.evaluate("localStorage.clear()")
    pg.reload()
    pg.wait_for_selector("#chapas li")
    pg.click(".btn-pro")
    pg.wait_for_selector("#hoja-pro[open]")
    pg.wait_for_timeout(500)
    control(pg.inner_text("#pro-precio") == "200 Bs", "precios: sin bot ni guardado, el de precios.js")
    control(not errs, f"precios: sin errores de JS {errs[:1]}")
    ctx.close()


def py_pc(pcdir, codigo):
    """Corre código Python con el programa de la PC (cwd = repo nesting-cnc). Devuelve la salida (o '' si falló)."""
    r = subprocess.run([sys.executable, "-c", codigo], cwd=pcdir, env={**os.environ, "OPTIMAX_IDIOMA": "es"},
                       capture_output=True, text=True)
    if r.returncode:
        print(r.stderr[-1500:])
    return r.stdout.strip()


def bajar_nesting(pg, ruta):
    pg.click("#t-btn")
    pg.wait_for_selector("#hoja-trabajos[open]")
    with pg.expect_download() as d:
        pg.click("#t-bajar")
    d.value.save_as(ruta)
    pg.keyboard.press("Escape")


def abrir_nesting(pg, ruta):
    if not pg.locator("#hoja-trabajos[open]").count():
        pg.click("#t-btn")
        pg.wait_for_selector("#hoja-trabajos[open]")
    pg.set_input_files("#t-file", ruta)
    pg.wait_for_timeout(1200)


def trabajos(b, base, pcdir, cap=None):
    import tempfile
    tmp = tempfile.mkdtemp(prefix="trabajos_")
    ctx = contexto(b, viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True,
                        accept_downloads=True)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(base + "?pro=1#guillotina")
    pg.wait_for_selector("#g-resumen .dato", timeout=10000)
    # guardar en el equipo, «sin guardar», nuevo con confirmación, abrir de la lista
    control(pg.locator("#t-btn .candado").count() == 0 and "Sin guardar" in pg.inner_text("#t-nom-actual"), "trabajos PRO: barra sin candado")
    pg.click("#t-btn")
    pg.wait_for_selector("#hoja-trabajos[open]")
    control(pg.input_value("#t-nombre") == "Melamina", "trabajos: nombre sugerido (material)")
    pg.fill("#t-nombre", "Cocina Pérez")
    pg.click("#t-guardar")
    control("Guardado" in pg.inner_text("#t-aviso") and pg.locator(".t-item").count() == 1, "trabajos: guardar en el equipo")
    pg.keyboard.press("Escape")
    control(pg.inner_text("#t-nom-actual") == "Cocina Pérez", "trabajos: nombre del trabajo actual")
    pg.click(".pieza >> nth=0 >> .mas")
    pg.wait_for_timeout(300)
    control("(sin guardar)" in pg.inner_text("#t-nom-actual"), "trabajos: cambio sin guardar")
    pg.click("#t-btn")
    pg.click("#t-nuevo")
    control(pg.is_visible("#t-confirma"), "trabajos: nuevo con cambios pide confirmación")
    pg.click("#t-conf-si")
    pg.wait_for_timeout(600)
    control(pg.locator(".pieza").count() == 1 and pg.inner_text("#t-nom-actual") == "Sin guardar", "trabajos: nuevo")
    pg.click("#t-btn")
    pg.click(".t-abrir >> nth=0")
    pg.wait_for_timeout(800)
    control(pg.locator(".pieza").count() == 3 and pg.inner_text("#t-nom-actual") == "Cocina Pérez", "trabajos: abrir de la lista")
    control(pg.inner_text(".pieza >> nth=0 >> .cant") == "2", "trabajos: abre lo guardado, no lo cambiado")
    # «Mis trabajos» del inicio (todos los módulos juntos): abre el trabajo en su módulo
    pg.click("#t-btn")
    pg.click("#t-nuevo")
    pg.wait_for_timeout(600)
    control(pg.locator(".pieza").count() == 1 and pg.inner_text("#t-nom-actual") == "Sin guardar", "trabajos: nuevo (sin cambios, sin preguntar)")
    pg.click("#migas .volver")
    pg.wait_for_selector(".inicio")
    control(pg.is_visible(".ini-pro-activa") and pg.is_hidden(".btn-pro"), "inicio PRO: se ve «PRO activa»")
    control(pg.get_attribute("#ini-trabajos", "data-abre-pro") is None and pg.inner_text("#ini-trabajos .t-cuenta") == "1",
            "inicio PRO: Mis trabajos con la cantidad guardada")
    pg.click("#ini-trabajos")
    pg.wait_for_selector("#hoja-ini-trabajos[open]")
    item = pg.inner_text(".it-abrir")
    control(pg.locator(".it-abrir").count() == 1 and "Cocina Pérez" in item and "guillotina" in item.lower(),
            f"inicio PRO: la lista trae el trabajo y su módulo ({item!r})")
    if cap:
        pg.wait_for_timeout(400)
        pg.screenshot(path=f"{cap}/t_inicio.png")
    pg.click(".it-abrir")
    pg.wait_for_selector("#t-nom-actual")
    pg.wait_for_timeout(1000)
    control(pg.url.endswith("#guillotina") and pg.inner_text("#t-nom-actual") == "Cocina Pérez" and pg.locator(".pieza").count() == 3
            and pg.locator("#hoja-trabajos[open]").count() == 0, "inicio PRO: tocar el trabajo lo abre en su módulo")
    if cap:
        pg.screenshot(path=f"{cap}/t_barra.png")
        pg.click("#t-btn")
        pg.wait_for_selector("#hoja-trabajos[open]")
        pg.wait_for_timeout(500)                          # termina la animación de la hoja
        pg.screenshot(path=f"{cap}/t_hoja.png")
        pg.keyboard.press("Escape")
    # precio en la plancha elegida y .nesting para la PC
    pg.click("#g-admin")
    pg.click("#planchas .perfil-ed >> nth=8 >> .pe-cab")
    pg.fill("#planchas .perfil-ed >> nth=8 >> [data-c=precio]", "520")
    pg.click("#hoja-planchas button[value=listo]")
    pg.wait_for_timeout(300)
    g_pwa = os.path.join(tmp, "g_pwa.nesting")
    bajar_nesting(pg, g_pwa)
    control(os.path.getsize(g_pwa) > 100, "trabajos: descarga el .nesting de la guillotina")
    if pcdir:
        out = py_pc(pcdir, f"""
import nesting as N, guillotina as G
_, op, _ = N.cargar_proyecto({g_pwa!r})
g = op["guillotina"]
pz, _ = G.leer_texto(g["lista"])
ok = op["tipo"] == "guillotina" and g["material"] == "Melamina 2440×1220×18 mm" and abs(float(g["precio_m2"].replace(",", ".")) * 2.44 * 1.22 - 520) < 0.05
ok = ok and sorted(pz) == sorted([(600.0, 400.0, 2), (300.0, 1200.0, 2), (450.0, 450.0, 1)]) and g["rotar"] == "1"
print("OK" if ok else ("MAL", g, pz))""")
        control(out == "OK", f"PC: lee el .nesting de guillotina de la PWA ({out[:200]})")
        g_pc = os.path.join(tmp, "Chapa de la PC.nesting")
        py_pc(pcdir, f"""
import nesting as N
N.guardar_proyecto({g_pc!r}, [], {{"tipo": "guillotina", "guillotina": {{"largo": "3000", "ancho": "1500", "corte": "3",
  "refilado": "5", "max_corte": "0", "rotar": "0", "material": "Chapa negra 1,5 mm", "precio_m2": "100", "kg_m2": "11,775",
  "reparto": "1", "lista": "500\\t250\\t4\\n300\\t300\\t2"}}}}, None)""")
        abrir_nesting(pg, g_pc)
        control(pg.input_value("#g-plancha") == "" and pg.input_value("#g-largo") == "3000" and pg.input_value("#g-precio") == "450",
                "PWA: abre el .nesting de guillotina de la PC (otra medida, precio por m² → por plancha)")
        control(pg.locator(".pieza").count() == 2 and not pg.is_checked("#g-rotar") and pg.is_checked("#g-reparto"), "PWA: piezas y opciones de la PC")
        control("no está en tu lista" in pg.inner_text("#t-aviso") and pg.inner_text("#t-nom-actual") == "Chapa de la PC",
                "PWA: avisa la plancha que no está y toma el nombre del archivo")
        b_pc = os.path.join(tmp, "barras_pc.nesting")
        py_pc(pcdir, f"""
import nesting as N
N.guardar_proyecto({b_pc!r}, [], {{"tipo": "barras", "barras": {{"largo": "6000", "corte": "3", "material": "Tubo 40x40",
  "perfil": "Tubo 40x40", "precio": "180", "kg_m": "2,4", "reparto": "0", "lista": "1200\\t5\\n850\\t3"}}}}, None)""")
        abrir_nesting(pg, b_pc)
        control("barras y tubos" in pg.inner_text("#t-aviso") and pg.locator(".pieza").count() == 2,
                "PWA: un .nesting de otro módulo avisa y no cambia nada")
        pg.keyboard.press("Escape")
        # barras
        pg.goto(base + "?pro=1#barras")
        pg.wait_for_selector("#b-resumen .dato", timeout=10000)
        abrir_nesting(pg, b_pc)
        control(pg.locator(".pieza").count() == 2 and pg.input_value("#b-precio") == "180" and pg.input_value("#b-largo") == "6000",
                "PWA: abre el .nesting de barras de la PC")
        pg.keyboard.press("Escape")
        b_pwa = os.path.join(tmp, "b_pwa.nesting")
        bajar_nesting(pg, b_pwa)
        out = py_pc(pcdir, f"""
import nesting as N, barras
_, op, _ = N.cargar_proyecto({b_pwa!r})
b = op["barras"]
pz, _ = barras.leer_texto(b["lista"])
print("OK" if op["tipo"] == "barras" and sorted(pz) == [(850.0, 3), (1200.0, 5)] and b["precio"] == "180" and b["material"] == "Barra de 6000 mm" else ("MAL", b, pz))""")
        control(out == "OK", f"PC: lee el .nesting de barras de la PWA ({out[:200]})")
        # portones: la PC calcula lo mismo que la PWA
        pg.goto(base + "?pro=1#portones")
        galeria_libre(pg)
        pg.wait_for_selector("#p-lista li", timeout=10000)
        abrir_hoja(pg)
        pg.wait_for_timeout(1500)
        n_pwa = pg.locator("#p-lista li").count()
        p_pwa = os.path.join(tmp, "p_pwa.nesting")
        bajar_nesting(pg, p_pwa)
        out = py_pc(pcdir, f"""
import nesting as N, portones as P
_, op, _ = N.cargar_proyecto({p_pwa!r})
p = op["portones"]
items = [P.normalizar_item(x) for x in p["items"]]
c = P.calcular(items, P.perfiles_de(p["perfiles"]), 3.0)
print(len(c["filas"]))""")
        control(out == str(n_pwa) and n_pwa > 0, f"PC: calcula el portón de la PWA con la misma lista de corte ({out} y {n_pwa} renglones)")
        p_pc = os.path.join(tmp, "portones_pc.nesting")
        py_pc(pcdir, f"""
import nesting as N, portones as P
mats = [{{"nombre": "Tubo 50 de la PC", "forma": "tubo", "medidas": "50x50x2", "largo": 6000, "precio": 150, "kg_m": 3}},
        {{"nombre": "Mi tubo 20", "forma": "tubo", "medidas": "20x20x1,5", "largo": 6000, "precio": 40, "kg_m": 0.9}}]
it = dict(P.ITEM_DEF, tipo="reja_ventana", nombre="Reja cocina", ancho=1200, alto=1000, perfil_marco="Tubo 50 de la PC", perfil_relleno="Mi tubo 20")
it2 = dict(it, nombre="Reja baño", ancho=600)
N.guardar_proyecto({p_pc!r}, [], {{"tipo": "portones", "portones": {{"version": 1, "items": [it, it2], "corte": "4",
  "colorear": True, "cotas": True, "filtro": "Todos", "costos": {{"soldadura_m": 12, "pintura_m2": 30}}, "perfiles": mats}}}}, None)""")
        abrir_nesting(pg, p_pc)
        av = pg.inner_text("#t-aviso")
        control("2 rejas o portones" in av and "Reja cocina" in av and "1 perfil" in av, f"PWA: abre el .nesting de portones de la PC con avisos ({av[:160]})")
        control(pg.input_value("#p-perfil_marco") == "Tubo cuadrado 50×50×2" and pg.input_value("#p-perfil_relleno") == "Tubo cuadrado 20×20×1,5",
                "PWA: el portón usa los perfiles (nuevo agregado, el igual de la lista)")
        pg.keyboard.press("Escape")
    # chapa: solo en el equipo
    pg.goto(base + "?pro=1#chapa")
    pg.wait_for_selector("#chapas li")
    pg.click("#t-btn")
    control(pg.locator("#t-bajar").count() == 0, "trabajos chapa: sin .nesting")
    pg.fill("#t-nombre", "Codo prueba")
    pg.click("#t-guardar")
    pg.keyboard.press("Escape")
    inp = pg.locator("#form input >> nth=0")
    antes = inp.input_value()
    inp.fill("777")
    pg.wait_for_timeout(500)
    pg.click("#t-btn")
    pg.click(".t-abrir >> nth=0")
    control(pg.is_visible("#t-confirma"), "trabajos chapa: abrir con cambios pide confirmación")
    pg.click("#t-conf-si")
    pg.wait_for_timeout(800)
    control(pg.locator("#form input >> nth=0").input_value() == antes, "trabajos chapa: abre lo guardado")
    control(not errs, f"trabajos: errores de JS {errs}")
    ctx.close()

def item_portones(pg):
    return pg.evaluate("JSON.parse(localStorage['optimax-portones']).item")


def imagenes_ok(pg):
    """Todas las imágenes de las tarjetas de la galería existen (se piden aunque estén abajo)."""
    return pg.evaluate("""async () => {
      const srcs = [...document.querySelectorAll('#p-modelos img')].map((i) => i.getAttribute('src'));
      const r = await Promise.all(srcs.map((s) => fetch(s).then((x) => x.ok && x.headers.get('content-type').includes('webp'))));
      return srcs.length > 0 && r.every(Boolean);
    }""")


def galeria_demo(b, base, cap=None):
    """Modelos de reja y portón (27-nov) en la DEMO: galería al entrar; todos se usan (los portones con la lista con candado)."""
    ctx = contexto(b, viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.goto(base + "#portones")
    pg.wait_for_selector("#p-galeria:not([hidden])")
    control(pg.is_hidden("#p-tipos") and pg.is_hidden("#p-lista") and pg.is_hidden("#p-hoja-nav") and pg.is_hidden("#p-modelo-barra"),
            "galería: al entrar sin modelo, la galería (sin el formulario ni la barra de abajo)")
    control(pg.is_checked(".p-gal-pest input[value=porton]") and pg.is_visible("#p-gal-ley") and
            "batiente de 1 o 2 hojas" in pg.inner_text("#p-gal-ley") and "corredizo" in pg.inner_text("#p-gal-ley"),
            "galería: arranca en Portones con la leyenda de los tipos")
    control(pg.locator(".p-modelo").count() == 13 and pg.locator(".p-modelo .tag").count() == 0 and
            pg.locator(".p-modelo").first.get_attribute("data-modelo") == "libre", "galería DEMO: diseño libre + 12 portones, sin «PRO»")
    control(pg.is_hidden("#p-gal-volver"), "galería: la primera vez, sin «Volver»")
    control(imagenes_ok(pg), "galería: las imágenes de los portones existen")
    if cap:
        pg.wait_for_timeout(800)
        pg.screenshot(path=f"{cap}/m_galeria_demo.png", full_page=True)
    pg.click("[data-modelo=doble_franja]")
    control(pg.is_visible("#p-gal-det") and pg.is_hidden("#p-gal-lista") and
            "Doble con barrotes en la franja" in pg.inner_text(".p-det-tit"), "detalle: el modelo tocado")
    filas = pg.inner_text(".p-det-filas")
    control("Doble al centro" in filas and "200 mm" in filas and "6" in filas, f"detalle: qué trae ({filas!r})")
    control("corredizo" in pg.inner_text("#p-gal-det .nota"), "detalle: aclara que sirve para 1 o 2 hojas y corredizo")
    control(pg.is_visible(".p-det-girar") and pg.is_visible("[data-acc=usar]") and pg.locator(".p-det-pro").count() == 0,
            "detalle DEMO portón: «Girar en 3D» y «Usar», como en la PRO")
    if cap:
        pg.screenshot(path=f"{cap}/m_detalle_demo.png", full_page=True)
    pg.click(".p-det-girar")
    pg.wait_for_selector(".p-3d[data-piezas]", timeout=15000)
    control(int(pg.get_attribute(".p-3d", "data-piezas")) > 0 and pg.get_attribute(".p-3d", "data-piso") == "adoquin" and
            pg.is_visible(".p-3d .p-3d-marca"), "detalle DEMO portón: 3D con adoquín y la marca «DEMO»")
    pg.click(".p-3d .p-c-cerrar")
    pg.click("[data-acc=volver] >> nth=0")
    pg.click(".p-gal-pest label:has-text('Reja de ventana')")
    control(pg.is_checked(".p-gal-pest input[value=reja]") and pg.is_hidden("#p-gal-ley") and pg.is_visible("#p-gal-lista") and
            pg.locator(".p-modelo").count() == 9 and pg.locator(".p-modelo .tag").count() == 0,
            "galería: pestaña reja → 8 modelos de reja + diseño libre, sin «PRO»")
    control(imagenes_ok(pg), "galería: las imágenes de la reja existen")
    pg.click("[data-modelo=diagonales_1]")
    control(pg.is_visible(".p-det-girar") and pg.is_visible("[data-acc=usar]"), "detalle DEMO reja: «Girar en 3D» y «Usar»")
    pg.click(".p-det-girar")
    pg.wait_for_selector(".p-3d[data-piezas]", timeout=15000)
    control(pg.get_attribute(".p-3d", "data-entorno") == "Nada", "detalle: reja sin pared al abrir")
    pg.click(".p-3d-entorno label:has-text('Pared')")
    control(int(pg.get_attribute(".p-3d", "data-piezas")) > 0 and pg.get_attribute(".p-3d", "data-entorno") == "Pared" and
            pg.locator(".p-3d .error-txt").count() == 0, "detalle: «Girar en 3D» de la reja con su pared")
    pg.click(".p-3d .p-c-cerrar")
    control(item_portones(pg)["relleno"] == "verticales", "detalle: girar en 3D no cambia el trabajo")
    pg.click("[data-acc=usar]")
    pg.wait_for_selector("#p-galeria", state="hidden")
    it = item_portones(pg)
    control(it["modelo"] == "diagonales_1" and it["relleno"] == "diagonales" and it["armado"] == "pasantes" and
            it["trav_lado"] == "atras" and it["n_trav"] == 1 and it["tipo"] == "reja_ventana" and it["ancho"] == 800,
            f"usar: diagonales pasantes con el travesaño atrás, en la reja de 800 ({it['relleno']}, {it['armado']}, {it['trav_lado']})")
    control(pg.is_visible("#p-modelo-barra") and "Diagonales · 1 travesaño" in pg.inner_text("#p-modelo-barra") and
            pg.is_hidden("#p-mb-mod") and pg.is_visible("#p-hoja-nav") and pg.is_visible("#p-dibujo svg"),
            "usar: la pantalla de siempre con la barra del modelo")
    y = lambda sel: pg.locator(sel).bounding_box()["y"]
    control(y("#p-modelo-barra") < y(".p-elev"), "barra del modelo: arriba del dibujo")
    if cap:
        pg.screenshot(path=f"{cap}/m_usado_demo.png")
    pg.click("#p-hoja-nav [data-sec=relleno]")
    pg.wait_for_timeout(300)
    pg.click(".p-tarjeta[data-v=rombos]")
    pg.wait_for_timeout(300)
    control(pg.is_visible("#p-mb-mod") and "modificado" in pg.inner_text("#p-modelo-barra"), "barra: cambiar el relleno → «modificado»")
    pg.click("#p-hoja-nav [data-sec=medidas]")
    pg.click("#p-hoja-cerrar")
    pg.click("#p-modelo-barra")
    pg.wait_for_selector("#p-galeria:not([hidden])")
    control(pg.is_visible("#p-gal-volver") and pg.is_checked(".p-gal-pest input[value=reja]") and
            pg.get_attribute("[data-modelo=diagonales_1]", "aria-current") == "true", "Cambiar: galería en la reja, con el modelo marcado y «Volver»")
    pg.click("#p-gal-volver")
    pg.wait_for_selector("#p-galeria", state="hidden")
    control(item_portones(pg)["relleno"] == "rombos", "Volver: el diseño queda como estaba")
    pg.reload()
    pg.wait_for_selector("#p-dibujo svg")
    control(pg.is_hidden("#p-galeria") and pg.is_visible("#p-modelo-barra"), "recargar: con modelo elegido va directo al diseño")
    # diseño libre desde la pestaña de portones en la DEMO: el portón de muestra, con la lista con candado
    pg.evaluate("localStorage.removeItem('optimax-portones')")
    pg.reload()
    pg.wait_for_selector("#p-galeria:not([hidden])")
    pg.click("[data-modelo=libre]")
    pg.wait_for_selector("#p-galeria", state="hidden")
    pg.wait_for_selector("#p-dibujo svg")
    pg.wait_for_timeout(500)
    it = item_portones(pg)
    control(it["modelo"] == "libre" and it["tipo"] == "batiente_2" and it["ancho"] == 3000 and "Diseño libre" in pg.inner_text("#p-modelo-barra"),
            f"diseño libre DEMO desde Portones: el portón de 2 hojas de 3000 × 2000 ({it['tipo']}, {it['ancho']})")
    con_candado(pg, "diseño libre DEMO portón")
    # un modelo de portón en la DEMO: se usa y queda con candado
    pg.click("#p-modelo-barra")
    pg.wait_for_selector("#p-galeria:not([hidden])")
    pg.click("[data-modelo=chapa]")
    pg.click("[data-acc=usar]")
    pg.wait_for_selector("#p-galeria", state="hidden")
    pg.wait_for_timeout(500)
    it = item_portones(pg)
    control(it["modelo"] == "chapa" and it["relleno"] == "chapa" and it["tipo"] == "batiente_2", "usar DEMO: chapa ciega en el portón")
    con_candado(pg, "modelo chapa ciega DEMO")
    if cap:
        pg.screenshot(path=f"{cap}/m_porton_demo.png")
        pg.click("#p-hoja-nav [data-sec=lista]")
        pg.wait_for_timeout(600)
        pg.screenshot(path=f"{cap}/m_candado_demo.png")
    control(not errs, f"galería DEMO: errores de JS {errs}")
    ctx.close()


def galeria_pro(b, base, cap=None):
    """Modelos de reja y portón con la PRO: portones, 3D del modelo, aplicar conserva medidas, PC."""
    ctx = contexto(b, viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.goto(base + "?pro=1#portones")
    pg.wait_for_selector("#p-galeria:not([hidden])")
    control(pg.locator(".p-modelo").count() == 13 and pg.locator(".p-modelo .tag").count() == 0, "galería PRO: portones sin «PRO»")
    pg.click("[data-modelo=barrotes_doble]")
    pg.click(".p-det-girar")
    pg.wait_for_selector(".p-3d[data-piezas]", timeout=15000)
    control(int(pg.get_attribute(".p-3d", "data-piezas")) > 0 and pg.get_attribute(".p-3d", "data-piso") == "adoquin" and
            pg.locator(".p-3d .error-txt").count() == 0, "detalle PRO: «Girar en 3D» del portón")
    pg.click(".p-3d .p-c-cerrar")
    pg.click("[data-acc=usar]")
    pg.wait_for_selector("#p-galeria", state="hidden")
    pg.wait_for_selector("#p-dibujo svg")
    it = item_portones(pg)
    control(it["tipo"] == "batiente_2" and it["ancho"] == 3000 and it["alto"] == 2000 and it["trav_modo"] == "doble" and
            it["n_trav"] == 2, "usar PRO: de la reja de muestra al portón de 3000 × 2000 con travesaño doble")
    control(pg.is_hidden("#p-error") and pg.locator("#p-lista li").count() > 0, "usar PRO: se calcula sin errores")
    # cambiar las medidas y el tipo no es «modificado»; elegir otro modelo conserva medidas y tipo
    abrir_hoja(pg)
    pg.click(".p-tarjeta[data-v=corredizo]")
    pg.click("#p-hoja-nav [data-sec=medidas]")
    pg.fill("#p-ancho", "4200")
    pg.wait_for_timeout(500)
    control(pg.is_hidden("#p-mb-mod"), "medidas y tipo: no es «modificado»")
    pg.click("#p-hoja-cerrar")
    pg.click("#p-modelo-barra")
    pg.click("[data-modelo=chapa_panos]")
    pg.click("[data-acc=usar]")
    pg.wait_for_selector("#p-galeria", state="hidden")
    pg.wait_for_timeout(500)
    it = item_portones(pg)
    control(it["tipo"] == "corredizo" and it["ancho"] == 4200 and it["relleno"] == "chapa" and it["n_panos"] == 3 and
            it["trav_modo"] == "repartidos" and it["modelo"] == "chapa_panos", "otro modelo: conserva tipo y medidas, cambia el diseño")
    control("Chapas a cortar" in pg.inner_text("#p-datos"), "chapa en 3 paños: chapas a cortar")
    # «Nuevo» vuelve a la galería; abrir un trabajo guardado va directo al diseño
    pg.click("#t-btn")
    pg.wait_for_selector("#hoja-trabajos[open]")
    pg.fill("#t-nombre", "Portón Gómez")
    pg.click("#t-guardar")
    pg.click("#t-nuevo")
    pg.wait_for_selector("#p-galeria:not([hidden])")
    control(item_portones(pg)["modelo"] == "", "Nuevo: vuelve a la galería")
    pg.click("#t-btn")
    pg.click(".t-abrir >> nth=0")
    pg.wait_for_selector("#p-galeria", state="hidden")
    pg.wait_for_timeout(600)
    it = item_portones(pg)
    control(it["modelo"] == "chapa_panos" and it["ancho"] == 4200 and "Chapa en 3 paños" in pg.inner_text("#p-modelo-barra"),
            "abrir un trabajo: directo al diseño, con su modelo")
    control(not errs, f"galería PRO: errores de JS {errs}")
    ctx.close()
    # PC: galería en 4 columnas, detalle al lado, barra arriba del formulario
    ctx = contexto(b, viewport={"width": 1366, "height": 820})
    pg = ctx.new_page()
    pg.goto(base + "?pro=1#portones")
    pg.wait_for_selector("#p-galeria:not([hidden])")
    xs = sorted({round(pg.locator(".p-modelo").nth(i).bounding_box()["x"]) for i in range(8)})
    control(len(xs) == 4, f"galería PC: 4 columnas ({xs})")
    if cap:
        pg.wait_for_timeout(800)
        pg.screenshot(path=f"{cap}/pc_galeria.png")
    pg.click("[data-modelo=rombos]")
    img, txt = pg.locator(".p-det-img").bounding_box(), pg.locator(".p-det-txt").bounding_box()
    control(txt["x"] > img["x"] + img["width"] - 1, "detalle PC: la imagen y el texto lado a lado")
    pg.click("[data-acc=usar]")
    pg.wait_for_selector("#p-galeria", state="hidden")
    control(pg.locator(".b-datos #p-modelo-barra").count() == 1 and pg.is_visible("#p-modelo-barra") and pg.is_visible("#p-dibujo svg"),
            "PC: la barra del modelo arriba del formulario y el dibujo a la derecha")
    ctx.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--capturas")
    ap.add_argument("--chrome", default="/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None)
    ap.add_argument("--pc", help="repo del programa de la PC (nesting-cnc): prueba los .nesting de ida y vuelta")
    a = ap.parse_args()
    if a.capturas:
        os.makedirs(a.capturas, exist_ok=True)
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PUERTO), "-d", RAIZ],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)
    base = f"http://localhost:{PUERTO}/"
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(executable_path=a.chrome, args=["--no-sandbox"])
            tarjeta(b, base)
            precios_bot(b, base)
            celular(b, base, a.capturas)
            instalar(b, base, a.capturas)
            portones_arriba(b, base)
            galeria_demo(b, base, a.capturas)
            if os.path.isdir(os.path.join(RAIZ, "pro")):
                hoja_portones(b, base, a.capturas)
                galeria_pro(b, base, a.capturas)
            tresd_repetido(b, base)
            pc(b, base, a.capturas)
            if os.path.isdir(os.path.join(RAIZ, "pro")):
                pro(b, base, a.capturas)
                trabajos(b, base, a.pc, a.capturas)
            b.close()
    finally:
        srv.terminate()
    print(f"\n{ok} de {ok + mal} OK")
    sys.exit(1 if mal else 0)


if __name__ == "__main__":
    main()
