"""Recorre el sitio estático como lo haría un visitante y avisa de errores.

    docker run --rm -v "$PWD:/w" -w /w mcr.microsoft.com/playwright/python:v1.55.0-noble \
      sh -c "pip install -q playwright==1.55.0 && python herramientas/probar_sitio.py"

Sirve sitio/ bajo /CyberFlow-Demo-GUI/ (como GitHub Pages; con BASE=<url>
prueba en cambio el sitio publicado), abre cada vista en
los dos modos del panel y falla si hay errores de JavaScript o peticiones a la
API que la grabación no cubre. Guarda capturas en /w/.prueba-sitio/.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

SECCIONES = ["s-salud", "s-escenario", "s-alertas", "s-bloqueos", "s-topologia", "s-vivo",
             "s-decisiones", "s-actividad", "s-variables", "s-modelo", "s-scores",
             "s-aprendizaje", "s-comparacion", "s-despliegue", "s-simulacion"]


def main() -> int:
    raiz = Path("/tmp/srv")
    raiz.mkdir(exist_ok=True)
    enlace = raiz / "CyberFlow-Demo-GUI"
    if not enlace.exists():
        os.symlink(Path("sitio").resolve(), enlace)
    srv = subprocess.Popen([sys.executable, "-m", "http.server", "8000", "-d", str(raiz)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)
    salida = Path(".prueba-sitio")
    salida.mkdir(exist_ok=True)
    problemas: list[str] = []
    try:
        with sync_playwright() as p:
            nav = p.chromium.launch()
            for modo in ("operativo", "desarrollo"):
                ctx = nav.new_context(viewport={"width": 1500, "height": 950})
                ctx.add_init_script(
                    "try{localStorage.setItem('cyberflow_modo','%s');"
                    "localStorage.setItem('cf_tour_visto','1');}catch(e){}" % modo)
                pag = ctx.new_page()
                pag.on("pageerror", lambda e, m=modo: problemas.append(f"{m} JS: {e}"))
                pag.on("console", lambda c, m=modo: problemas.append(f"{m} consola: {c.text}")
                       if c.type in ("error", "warning") else None)
                pag.on("requestfailed", lambda r, m=modo: problemas.append(f"{m} fallo red: {r.url}"))
                pag.on("response", lambda r, m=modo: problemas.append(f"{m} HTTP {r.status}: {r.url}")
                       if r.status >= 400 else None)
                # Arranca en pleno escaneo (?t=), para ver alertas y respuestas.
                base = os.environ.get("BASE", "http://127.0.0.1:8000/CyberFlow-Demo-GUI/")
                pag.goto(base + "?t=" + os.environ.get("T", ""),
                         wait_until="networkidle")
                for s in SECCIONES:
                    # El panel navega con su delegado de clics sobre a[href="#s-..."].
                    if pag.evaluate("(() => { const e = document.getElementById('%s');"
                                    " return !e || e.hidden; })()" % s):
                        print(modo, s, "(no existe en este modo)")
                        continue
                    pag.evaluate("(() => { const a = document.createElement('a'); a.href = '#%s';"
                                 " document.body.appendChild(a); a.click(); a.remove(); })()" % s)
                    pag.wait_for_timeout(7000)
                    if not pag.evaluate("document.getElementById('%s').classList.contains('pag-activa')" % s):
                        problemas.append(f"{modo}: la vista {s} no se abrió")
                    pag.screenshot(path=str(salida / f"{modo}-{s}.png"))
                    print(modo, s, "ok", flush=True)
                ctx.close()
            nav.close()
    finally:
        srv.terminate()
    vistos = []
    for x in problemas:
        if x not in vistos:
            vistos.append(x)
    for x in vistos:
        print("PROBLEMA", x)
    return 1 if vistos else 0


if __name__ == "__main__":
    raise SystemExit(main())
