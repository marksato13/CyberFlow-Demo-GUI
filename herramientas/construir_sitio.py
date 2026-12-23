"""Arma el sitio estático (GitHub Pages) a partir de una grabación.

    python herramientas/construir_sitio.py sitio-grabacion [--html-grabado]

Lee la grabación de herramientas/grabar_sitio.py y deja en sitio/:
  index.html          el HTML del panel (vista de administrador, sin login)
                      con la grabación incrustada y el reproductor delante
  datos/b/*.json      las respuestas de la API, una vez cada una
  demo-estatica.js    el reproductor (ya versionado, no se genera)

La interfaz sale por omisión de producto/scripts/engine/dashboard.py (la misma
plantilla que sirve el panel en modo v2), no del HTML guardado en la grabación:
así un cambio visual del panel no se pierde en la siguiente compilación. Con
--html-grabado se usa el index.html de la grabación tal cual (comportamiento
anterior). Para refrescar solo la interfaz del sitio ya publicado, sin volver a
grabar, ver herramientas/refrescar_interfaz.py.
"""
from __future__ import annotations

import gzip
import importlib.util
import json
import shutil
import sys
import warnings
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SITIO = RAIZ / "sitio"
PANEL = RAIZ / "producto" / "scripts" / "engine" / "dashboard.py"
REPO = "https://github.com/marksato13/CyberFlow-Demo-GUI"
REGLAS = [("port_scan", "Escaneo de puertos"), ("brute_force", "Fuerza bruta"),
          ("http_abuse", "Abuso HTTP")]


def saltos(grab: Path, indice: dict) -> tuple[list[dict], float]:
    """Momentos de la grabación donde empieza cada ataque (para «Ir a»)."""
    vistos: set[str] = set()
    primeros: dict[str, float] = {}
    for foto in indice["fotogramas"]:
        h = foto["r"].get("/api/decisions?limit=600")
        if not h or h in vistos:
            continue
        vistos.add(h)
        for d in json.loads((grab / "b" / (h + ".json")).read_text("utf-8")):
            t = float(d.get("logged_at") or 0)
            for x in [d.get("heuristico")] + list(d.get("heuristicos") or []):
                n = x.get("heuristico") if isinstance(x, dict) else x
                if n:
                    primeros[n] = min(primeros.get(n, t), t)
    t0 = indice["t_ini"]
    out = [{"nombre": nombre, "t": max(primeros[r] - t0 - 20, 0)}
           for r, nombre in REGLAS if r in primeros]
    if len(out) == 3:
        # El escenario «fp» no dispara reglas: llega el mismo intervalo después del
        # abuso HTTP que hay entre los ataques (ciclo.sh deja 240 s entre ellos).
        out.append({"nombre": "Kali legítima (fp)", "t": out[2]["t"] + (out[2]["t"] - out[1]["t"])})
    inicio = max(min([s["t"] for s in out], default=60) - 30, 0)
    return sorted(out, key=lambda s: s["t"]), inicio


def html_del_panel(panel: Path = PANEL) -> str:
    """El HTML que el panel sirve a un administrador en modo v2 (solo lectura).

    Importa dashboard.py sin arrancarlo (main() no se ejecuta al importar) y
    reproduce lo que hace al servir «/»: recorte por rol, modo v2 y sesión.
    """
    spec = importlib.util.spec_from_file_location("panel_cyberflow", panel)
    mod = importlib.util.module_from_spec(spec)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        spec.loader.exec_module(mod)
    html = mod.html_solo_lectura_v2(mod.html_por_rol(mod.HTML, "admin"))
    sesion = json.dumps({"usuario": "anonimo", "rol": "admin"}).replace("<", "\\u003c")
    return html.replace("__SESION__", sesion)


def preparar_html(html: str, indice: dict) -> str:
    """Adapta el HTML del panel a Pages: sin login y con el reproductor delante."""
    # Sin login: la sesión que pinta el panel es la de un administrador de demo.
    html = html.replace('"usuario": "anonimo"', '"usuario": "demo pública"')
    # «Salir» no tiene sentido sin sesión y su POST daría 405 en Pages.
    html = html.replace('<form method="post" action="/logout"><button class="btn-salir" type="submit">Salir</button></form>',
                        '<span class="btn-salir" title="Demo pública: sin usuario ni contraseña">Demo pública</span>')
    cabeza = ("<script>window.__GRABACION__=%s;</script>\n"
              '<script src="demo-estatica.js"></script>\n'
              % json.dumps(indice, separators=(",", ":")).replace("<", "\\u003c"))
    # Justo tras <meta charset>: antes de cualquier script del panel.
    i = html.index("<meta charset=\"utf-8\">") + len("<meta charset=\"utf-8\">")
    return html[:i] + "\n" + cabeza + html[i:]


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    html_grabado = "--html-grabado" in sys.argv[1:]
    grab = Path(args[0] if args else "sitio-grabacion")
    indice = json.loads((grab / "indice.json").read_text("utf-8"))
    lista, inicio = saltos(grab, indice)
    indice.update(saltos=lista, inicio=inicio, repo=REPO)

    datos = SITIO / "datos"
    if datos.exists():
        shutil.rmtree(datos)
    # Cada respuesta en gzip: el JSON del panel se repite mucho entre fotogramas
    # y comprime ~10x. El navegador lo abre con DecompressionStream.
    (datos / "b").mkdir(parents=True)
    for f in (grab / "b").glob("*.json"):
        (datos / "b" / (f.name + ".gz")).write_bytes(gzip.compress(f.read_bytes(), 9, mtime=0))

    html = (grab / "index.html").read_text("utf-8") if html_grabado else html_del_panel()
    (SITIO / "index.html").write_text(preparar_html(html, indice), "utf-8", newline="\n")
    (SITIO / ".nojekyll").write_text("")

    n = len(list((datos / "b").glob("*.gz")))
    peso = sum(f.stat().st_size for f in (datos / "b").glob("*.gz")) / 1e6
    print(f"sitio listo: {len(indice['fotogramas'])} fotogramas, {n} respuestas, {peso:.1f} MB")
    print("saltos:", lista, "inicio:", inicio)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
