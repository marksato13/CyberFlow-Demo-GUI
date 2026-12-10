/*
 * CyberFlow · reproductor de la demo estática.
 *
 * El panel real (dashboard.py) pide sus datos a /api/... cada pocos segundos.
 * En GitHub Pages no hay servidor, así que este script, que se carga ANTES que
 * el panel, sustituye fetch() y responde con una grabación real de la demo en
 * Docker (herramientas/grabar_sitio.py), fotograma a fotograma.
 *
 * El reloj del navegador se traslada al momento de la grabación: así «hace 2 min»,
 * las caducidades y las gráficas cuadran igual que cuando se grabó.
 */
(function () {
  'use strict';
  const G = window.__GRABACION__;
  if (!G) return;
  const fotos = G.fotogramas;
  const duracion = G.t_fin - G.t_ini;
  const params = new URLSearchParams(location.search);
  const desfase = Math.min(Math.max(Number(params.get('t') || G.inicio || 0), 0), duracion - 5);
  const realFetch = window.fetch.bind(window);
  const RealDate = Date;
  const carga = RealDate.now();
  const MSG = 'Demo estática: esta acción no está disponible en la versión publicada. ' +
              'Clona el repositorio y ejecuta demo.ps1 para usarla en vivo.';

  // ------------------------------------------------------------ reloj virtual
  const virtual = () => (G.t_ini + desfase) * 1000 + (RealDate.now() - carga);
  class FDate extends RealDate {
    constructor(...a) { if (a.length === 0) super(virtual()); else super(...a); }
    static now() { return virtual(); }
  }
  window.Date = FDate;

  function indiceActual() {
    const t = virtual() / 1000;
    let lo = 0, hi = fotos.length - 1, r = 0;
    while (lo <= hi) {
      const m = (lo + hi) >> 1;
      if (fotos[m].t <= t) { r = m; lo = m + 1; } else hi = m - 1;
    }
    return r;
  }

  // Al terminar la grabación vuelve a empezar (conservando la vista abierta).
  setInterval(() => {
    if (virtual() / 1000 > G.t_fin) {
      const p = new URLSearchParams(location.search);
      p.set('t', String(G.inicio || 0));
      location.replace(location.pathname + '?' + p.toString() + location.hash);
    }
  }, 2000);

  // ------------------------------------------------------------ datos
  const cache = new Map();
  function blob(h) {
    if (cache.has(h)) { const v = cache.get(h); cache.delete(h); cache.set(h, v); return v; }
    while (cache.size > 150) cache.delete(cache.keys().next().value);  // memoria acotada
    {
      cache.set(h, realFetch('datos/b/' + h + '.json.gz').then(r => {
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).text();
      }));
    }
    return cache.get(h);
  }
  const json = (cuerpo, status) => new Response(
    typeof cuerpo === 'string' ? cuerpo : JSON.stringify(cuerpo),
    { status: status || 200, headers: { 'Content-Type': 'application/json' } });

  // Busca la clave en el fotograma actual y, si no está (rutas grabadas cada
  // 3 fotogramas), en los anteriores; si tampoco, entre las fijas.
  function buscar(clave) {
    for (let i = indiceActual(); i >= 0; i--) if (fotos[i].r[clave]) return fotos[i].r[clave];
    for (let i = 0; i < fotos.length; i++) if (fotos[i].r[clave]) return fotos[i].r[clave];
    return G.fijos[clave] || null;
  }

  const archivos = {};
  for (const k of Object.keys(G.fijos)) {
    if (k.startsWith('/api/archivo?ruta=')) archivos[decodeURIComponent(k.slice(18))] = G.fijos[k];
  }

  // «Datos en vivo» pide incrementos con un cursor: se entregan los fotogramas
  // nuevos desde la última petición, y las tramas salen al ritmo de su hora.
  const flujo = { '0': { ultimo: -1, cola: { pcap: [], eve: [] } }, '1': { ultimo: -1, cola: { pcap: [], eve: [] } } };
  async function servirFlujo(todos) {
    const st = flujo[todos] || flujo['0'];
    const clave = '/api/vivo/flujo?todos=' + todos;
    const idx = indiceActual();
    const desde = st.ultimo < 0 ? Math.max(idx - 1, 0) : st.ultimo + 1;
    let base = null;
    for (let i = desde; i <= idx; i++) {
      if (!fotos[i].r[clave]) continue;
      const d = JSON.parse(await blob(fotos[i].r[clave]));
      base = d;
      for (const f of ['pcap', 'eve']) st.cola[f].push(...d[f].filas);
    }
    st.ultimo = idx;
    if (!base) {
      for (let i = idx; i >= 0 && !base; i--) if (fotos[i].r[clave]) base = JSON.parse(await blob(fotos[i].r[clave]));
      if (!base) return json({ error: 'sin captura grabada' });
    }
    const ahora = virtual() / 1000;
    const out = { servidor: ahora, segundos_calculo: 0.01, cursor: { demo: idx } };
    for (const f of ['pcap', 'eve']) {
      const listas = st.cola[f].filter(r => !(r.ts > ahora));
      st.cola[f] = st.cola[f].filter(r => r.ts > ahora);
      const c = Object.assign({}, base[f], { filas: listas, aportan: listas.filter(r => r.estado === 'aporta' || (r.aportes && r.aportes.length)).length });
      if (f === 'pcap') { c.nuevas = listas.length; c.estados = {}; for (const r of listas) c.estados[r.estado || 'otro'] = (c.estados[r.estado || 'otro'] || 0) + 1; }
      else { c.nuevos = listas.length; c.tipos = {}; for (const r of listas) { const t = r.tipo || r.event_type || 'otro'; c.tipos[t] = (c.tipos[t] || 0) + 1; } }
      if (listas.length) c.ultimo_ts = listas[listas.length - 1].ts || c.ultimo_ts;
      out[f] = c;
    }
    return json(out);
  }

  window.fetch = async function (entrada, opciones) {
    const url = typeof entrada === 'string' ? entrada : (entrada && entrada.url) || String(entrada);
    const metodo = String((opciones && opciones.method) || (entrada && entrada.method) || 'GET').toUpperCase();
    let u;
    try { u = new URL(url, location.href); } catch (e) { return realFetch(entrada, opciones); }
    const ruta = u.pathname.replace(/^.*?(\/api\/)/, '/api/');
    if (!/\/api\//.test(u.pathname)) return realFetch(entrada, opciones);
    if (metodo !== 'GET') return json({ ok: false, motivo: MSG, error: MSG }, 200);
    const q = u.searchParams;

    if (ruta === '/api/vivo/flujo') return servirFlujo(q.get('todos') === '1' ? '1' : '0');
    if (ruta === '/api/archivo') {
      const h = archivos[q.get('ruta') || ''];
      return h ? json(await blob(h)) : json({ ruta: q.get('ruta'), contenido: null, nota: 'no incluido en la demo estática' });
    }
    if (ruta === '/api/escenario') {
      const ip = q.get('ip') || '';
      const h = buscar('/api/escenario?ip=' + ip);
      if (h) return json(await blob(h));
      const v = buscar('/api/escenario?ip=10.10.20.99');
      if (!v) return json({ error: 'sin datos para ' + ip });
      return json((await blob(v)).split('10.10.20.99').join(ip));
    }
    if (ruta === '/api/demo/limpieza') return json({ ok: false, estado: 'no-disponible', motivo: MSG });

    let clave = ruta;
    if (ruta === '/api/activity') clave += '?range=' + (q.get('range') || '1h');
    else if (ruta === '/api/decisions') clave += '?limit=600';
    else if (ruta === '/api/vivo') clave += '?abierta=1&todos=1&limite=3000';
    const h = buscar(clave);
    if (!h) { console.warn('[demo estática] sin grabación para', url); return json({ error: 'no disponible en la demo estática' }); }
    let cuerpo = await blob(h);
    if (ruta === '/api/decisions' && (q.has('desde') || q.has('hasta'))) {
      // Consulta por periodo: se filtra la lista grabada en el navegador.
      // Mismo formato que consultar_periodo() del panel.
      const desdeQ = q.get('desde') ? Number(q.get('desde')) : null;
      const hastaQ = q.get('hasta') ? Number(q.get('hasta')) : null;
      const lista = JSON.parse(cuerpo);
      const todas = Array.isArray(lista) ? lista : [];
      const ts = todas.map(d => Number(d.logged_at || 0));
      const sel = todas.filter(d => {
        const t = Number(d.logged_at || 0);
        return (desdeQ == null || t >= desdeQ) && (hastaQ == null || t <= hastaQ);
      });
      cuerpo = JSON.stringify({
        desde: desdeQ, hasta: hastaQ,
        registro_desde: ts.length ? Math.min(...ts) : null,
        registro_hasta: ts.length ? Math.max(...ts) : null,
        total: sel.length, truncado: false, limite: 600, decisiones: sel,
      });
    }
    return json(cuerpo);
  };

  // ------------------------------------------------------------ aviso visible
  function aviso() {
    const caja = document.createElement('div');
    caja.id = 'demoEstatica';
    const saltos = (G.saltos || []).map(s =>
      '<a href="?t=' + Math.round(s.t) + location.hash + '">' + s.nombre + '</a>').join(' · ');
    caja.innerHTML =
      '<b>DEMO ESTÁTICA</b> · grabación real del laboratorio Docker (' +
      Math.round(duracion / 60) + ' min, se repite) · <span id="demoReloj"></span>' +
      (saltos ? '<br>Ir a: ' + saltos : '') +
      '<br><a href="' + (G.repo || '#') + '" target="_blank" rel="noopener">Correrla en vivo con Docker →</a>' +
      '<button type="button" aria-label="Ocultar aviso">×</button>';
    const est = document.createElement('style');
    est.textContent =
      '#demoEstatica{position:fixed;left:50%;transform:translateX(-50%);bottom:12px;z-index:99999;max-width:420px;' +
      'font:12px/1.5 system-ui,sans-serif;color:#e2e8f0;background:rgba(15,23,42,.94);' +
      'border:1px solid #f59e0b;border-radius:10px;padding:8px 30px 8px 12px;box-shadow:0 6px 20px rgba(0,0,0,.35)}' +
      '#demoEstatica b{color:#fbbf24}#demoEstatica a{color:#5eead4}' +
      '#demoEstatica button{position:absolute;top:4px;right:6px;background:none;border:0;color:#94a3b8;font-size:16px;cursor:pointer}' +
      '#demoEstatica.min{padding:4px 10px}#demoEstatica.min br,#demoEstatica.min a,#demoEstatica.min #demoReloj,#demoEstatica.min button{display:none}';
    document.head.appendChild(est);
    document.body.appendChild(caja);
    caja.querySelector('button').onclick = () => caja.classList.add('min');
    caja.onclick = (e) => { if (caja.classList.contains('min') && e.target === caja) caja.classList.remove('min'); };
    const reloj = caja.querySelector('#demoReloj');
    const pinta = () => {
      const s = Math.max(0, Math.round(virtual() / 1000 - G.t_ini));
      reloj.textContent = 'minuto ' + Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0');
    };
    pinta(); setInterval(pinta, 1000);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', aviso);
  else aviso();
})();
