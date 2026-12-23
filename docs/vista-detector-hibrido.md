# Vista «3 · Detector híbrido» del Mapa del sistema

Mejora visual y de solo lectura del Mapa del sistema para la sustentación. Explica
cómo una observación llega al modelo, cómo se combina con las reglas y qué decisiones
permite, según la metodología del artículo sometido (apartados 3.3–3.5, Fig. 8, Tablas 2–4).

## Enlaces

- Demo pública, vista 3: <https://marksato13.github.io/CyberFlow-Demo-GUI/#s-topologia/detector>
- Compatible: `#s-topologia` sigue abriendo «2 · Operacional».
- Cualquier vista tiene enlace estable: `#s-topologia/red`, `/detector`, `/decision`,
  `/respuesta`, `/carpetas`.
- Teclado, con el Mapa visible: teclas `1`–`6` para cambiar de vista; flechas ← → dentro del selector.

## Qué cambia

- El botón 3 (antes la vista histórica «construccion», deshabilitada) pasa a «3 · Detector híbrido».
  La vista histórica sigue en el código, oculta y sin acceso: sus cifras no son las del artículo.
- Vista 3: PCAP y EVE → depuración → IP iniciadora → observación cada 10 s (ventanas de 10, 30 y 60 s)
  → dos ramas (28 variables estandarizadas → Isolation Forest → umbral; conteos originales → cuatro
  reglas) → O lógico → registro con procedencia y propuesta. Las 3 variables de enlace no entran al
  modelo. La vía rápida de escaneo va aparte y no cuenta como quinta regla.
- «Cómo se desarrolló» despliega debajo las siete fases de 3.3, sin acciones.
- Etiqueta de procedencia en la barra: «Metodología del artículo» (vista 3), «Demostración grabada»
  (demo estática) o «Estado operativo» (panel con telemetría real).
- Vista 4: el origen de cada propuesta en el detalle (IF solo → ALERT; volumen HTTP o DNS → LIMIT;
  fuerza bruta o escaneo → BLOCK; BLOCK prevalece; PERMIT no retira restricciones; duraciones).
- Vista 5: leyenda que separa detección, propuesta, aplicación confirmada y efecto comprobado.
- Se ensancharon cuatro cajas de las vistas 4 y 5 cuyo texto ya se salía.

Todo el cambio es HTML, CSS y JavaScript dentro de `producto/scripts/engine/dashboard.py`. No se
tocan el motor, los datos, las reglas, los permisos ni la autenticación.

## Demo reproducible

`herramientas/construir_sitio.py` toma ahora la interfaz de `dashboard.py` (la misma plantilla que sirve
el panel en modo v2) y no del HTML guardado en la grabación (`--html-grabado` recupera lo anterior).
`herramientas/refrescar_interfaz.py sitio/index.html` actualiza la interfaz del sitio publicado y conserva
la grabación incrustada. Con el `dashboard.py` anterior reproduce byte a byte el `index.html` publicado.

## Discrepancias registradas (panel frente al artículo sometido)

| Lugar | Panel antes | Artículo | Tratamiento |
|---|---|---|---|
| Vista histórica «construccion» | 335 202 ventanas; 204 148 / 65 633 / 65 421 | 337 719; 203 967 / 65 553 / 65 421 | Sigue oculta; no se reescribe |
| Vista 4, regla LIMIT | «abuso HTTP» | «volumen HTTP elevado» | Renombrado en vista 4 |
| Detalle «Decisión» | anomalía del modelo → LIMIT | IF solo → ALERT, sin restricción | Corregido |
| Tabla de umbrales (Despliegue) | escaneo en ráfaga «≤10 %» | ≥0,10 puertos distintos y SYN-ACK/SYN ≤0,10 | Fuera del recorrido; sin cambio |
| Tarjetas de Modelo | cifras de la demo | ficha del estudio | Fuera del recorrido; sin cambio |

## Reversión

- Repositorio: revertir el commit de esta rama (`git revert <commit>`).
- Pages: volver a publicar el `index.html` anterior de `gh-pages` (`git revert` del commit de Pages).
- Panel instalado: restaurar la copia `dashboard.py.bak-<fecha>-vdh` y reiniciar `ppi-dashboard`.
