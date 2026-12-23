"""Refresca la interfaz del sitio publicado sin volver a grabar la demo.

    python herramientas/refrescar_interfaz.py <index.html publicado> [salida]

Toma el index.html de gh-pages, conserva la grabación incrustada
(window.__GRABACION__: fotogramas, saltos e inicio) y sustituye el resto por la
interfaz actual de producto/scripts/engine/dashboard.py, con las mismas
adaptaciones que construir_sitio.py (sin login, reproductor delante). Los datos
grabados (datos/b/*.json.gz) y demo-estatica.js no se tocan.

Sin «salida», reescribe el fichero de entrada. Imprime el SHA-256 antes y después.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from construir_sitio import html_del_panel, preparar_html  # noqa: E402

PREFIJO = "<script>window.__GRABACION__="


def grabacion_de(html: str) -> dict:
    i = html.index(PREFIJO) + len(PREFIJO)
    j = html.index(";</script>", i)
    return json.loads(html[i:j])


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    entrada = Path(sys.argv[1])
    salida = Path(sys.argv[2]) if len(sys.argv) > 2 else entrada
    viejo = entrada.read_bytes()
    indice = grabacion_de(viejo.decode("utf-8"))
    nuevo = preparar_html(html_del_panel(), indice)
    # La grabación tiene que salir idéntica: solo cambia la interfaz.
    assert grabacion_de(nuevo) == indice, "la grabación incrustada cambió"
    salida.write_text(nuevo, "utf-8", newline="\n")  # LF también en Windows
    print("antes  ", hashlib.sha256(viejo).hexdigest(), entrada)
    print("después", hashlib.sha256(salida.read_bytes()).hexdigest(), salida)
    print("fotogramas:", len(indice.get("fotogramas", [])), "· saltos:", len(indice.get("saltos", [])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
