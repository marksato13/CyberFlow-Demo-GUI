"""Graba el panel en marcha para publicarlo como sitio estático.

Corre DENTRO del contenedor del sensor (tiene Python y ve el panel en
127.0.0.1:8788) mientras la Kali hace su ciclo de ataques:

    docker compose cp herramientas/grabar_sitio.py sensor:/tmp/grabar_sitio.py
    docker compose exec sensor python /tmp/grabar_sitio.py --minutos 21 --salida /tmp/grabacion
    docker compose cp sensor:/tmp/grabacion ./sitio-grabacion

Cada --paso segundos pide a la API lo mismo que pide el panel y lo guarda como
un «fotograma». Los cuerpos idénticos se guardan una sola vez (por su SHA-256),
así que la grabación ocupa poco aunque el panel repita la misma respuesta.
Después, herramientas/construir_sitio.py arma el sitio con estos datos.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

PANEL = "http://127.0.0.1:8788"
IPS_ESCENARIO = ["10.10.20.30", "10.10.20.21", "10.10.20.22"]
IP_VACIA = "10.10.20.99"  # plantilla de «IP sin actividad» para cualquier otra IP

POR_FOTOGRAMA = [
    "/api/status",
    "/api/score-histogram",
    "/api/activity?range=1h",
    "/api/decisions?limit=600",
    "/api/acciones",
    "/api/lista-blanca",
    "/api/demo/estado",
]
CADA_3 = ["/api/activity?range=24h", "/api/vivo?abierta=1&todos=1&limite=3000"]
FIJOS = [
    "/api/despliegue", "/api/aprendizaje", "/api/artefactos", "/api/escenarios",
    "/api/variables", "/api/comparacion", "/api/trazabilidad",
]


def pedir(ruta: str, crudo: bool = False):
    with urllib.request.urlopen(PANEL + ruta, timeout=120) as r:
        datos = r.read()
    return datos if crudo else json.loads(datos)


class Almacen:
    def __init__(self, raiz: Path) -> None:
        self.dir = raiz / "b"
        self.dir.mkdir(parents=True, exist_ok=True)

    def guardar(self, obj) -> str:
        cuerpo = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        h = hashlib.sha256(cuerpo).hexdigest()[:16]
        f = self.dir / (h + ".json")
        if not f.exists():
            f.write_bytes(cuerpo)
        return h


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutos", type=float, default=21)
    ap.add_argument("--paso", type=float, default=10)
    ap.add_argument("--salida", type=Path, default=Path("/tmp/grabacion"))
    a = ap.parse_args()
    a.salida.mkdir(parents=True, exist_ok=True)
    alm = Almacen(a.salida)

    (a.salida / "index.html").write_bytes(pedir("/", crudo=True))
    fijos = {}
    for ruta in FIJOS:
        fijos[ruta] = alm.guardar(pedir(ruta))
    # El código fuente que el modo desarrollador deja abrir: solo los de texto.
    artefactos = pedir("/api/artefactos")
    for lista in artefactos.values():
        for art in lista if isinstance(lista, list) else []:
            ruta = art.get("ruta")
            if ruta:
                q = "/api/archivo?ruta=" + urllib.parse.quote(ruta, safe="")
                try:
                    fijos[q] = alm.guardar(pedir(q))
                except Exception as ex:  # noqa: BLE001
                    print("archivo sin grabar", ruta, ex)

    t_ini = time.time()
    cursores = {"0": {}, "1": {}}
    fotogramas = []
    n = 0
    while time.time() - t_ini < a.minutos * 60:
        t = time.time()
        r = {}
        rutas = list(POR_FOTOGRAMA) + (CADA_3 if n % 3 == 0 else [])
        rutas += ["/api/escenario?ip=%s" % ip for ip in IPS_ESCENARIO + [IP_VACIA]]
        for ruta in rutas:
            real = ruta
            if ruta.startswith("/api/escenario"):
                real = ruta + "&desde=%d" % t_ini
            try:
                r[ruta] = alm.guardar(pedir(real))
            except Exception as ex:  # noqa: BLE001
                print("fallo", ruta, ex)
        for todos, cur in cursores.items():
            q = {"abierta": "1", "todos": todos, **{k: str(v) for k, v in cur.items()}}
            try:
                d = pedir("/api/vivo/flujo?" + urllib.parse.urlencode(q))
                cursores[todos] = d.get("cursor") or {}
                r["/api/vivo/flujo?todos=" + todos] = alm.guardar(d)
            except Exception as ex:  # noqa: BLE001
                print("fallo flujo", ex)
        fotogramas.append({"t": round(t, 3), "r": r})
        n += 1
        print("fotograma %d  t+%4.0fs  %d rutas" % (n, t - t_ini, len(r)), flush=True)
        indice = {"t_ini": t_ini, "t_fin": time.time(), "paso": a.paso,
                  "fijos": fijos, "fotogramas": fotogramas}
        (a.salida / "indice.json").write_text(json.dumps(indice, separators=(",", ":")))
        time.sleep(max(0.0, a.paso - (time.time() - t)))
    print("listo:", n, "fotogramas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
