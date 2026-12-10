"""Arma el sitio estático (GitHub Pages) a partir de una grabación.

    python herramientas/construir_sitio.py sitio-grabacion

Lee la grabación de herramientas/grabar_sitio.py y deja en sitio/:
  index.html          el HTML real del panel (vista de administrador, sin login)
                      con la grabación incrustada y el reproductor delante
  datos/b/*.json      las respuestas de la API, una vez cada una
  demo-estatica.js    el reproductor (ya versionado, no se genera)
"""
from __future__ import annotations

import gzip
import json
import shutil
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SITIO = RAIZ / "sitio"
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


def main() -> int:
    grab = Path(sys.argv[1] if len(sys.argv) > 1 else "sitio-grabacion")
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

    html = (grab / "index.html").read_text("utf-8")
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
    html = html[:i] + "\n" + cabeza + html[i:]
    (SITIO / "index.html").write_text(html, "utf-8")
    (SITIO / ".nojekyll").write_text("")

    n = len(list((datos / "b").glob("*.gz")))
    peso = sum(f.stat().st_size for f in (datos / "b").glob("*.gz")) / 1e6
    print(f"sitio listo: {len(indice['fotogramas'])} fotogramas, {n} respuestas, {peso:.1f} MB")
    print("saltos:", lista, "inicio:", inicio)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
