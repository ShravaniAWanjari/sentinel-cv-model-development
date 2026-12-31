// Workforce activity report (FE-OP-20): opens instead of the alert clip for report alerts.
// Tabs: Activity zones (the clip with ranked zones over it and a people-present chart synced to it),
// Movement corridors (ground-aligned corridors and pedestrian-vehicle overlap; a top-down flow map when the camera
// has a ground setup, the camera picture as the evidence view; drawn by flow-view.js),
// Detection playback (the box-annotated clip).
// Live (default): zones, ranking and numbers come from the last few seconds before the playing frame, so they move
// as activity moves. Whole clip: the totals for the entire clip.
// Tracked IDs, occupancy, visits and dwell are different numbers and are shown apart.
// All numbers come from the use case's report; the server only saves the frame and its occluder cut-out.
import { api } from './api.js';
import { esc } from './ui.js';
import { cameraLayers, groundMap } from './flow-view.js';

const ICON = {
  people: '<path d="M16 19v-1.5a3.5 3.5 0 0 0-3.5-3.5h-5A3.5 3.5 0 0 0 4 17.5V19"/><circle cx="10" cy="7.5" r="3.5"/><path d="M20 19v-1.5a3.5 3.5 0 0 0-2.6-3.4M15.5 4.2a3.5 3.5 0 0 1 0 6.6"/>',
  clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
  avg: '<path d="M4 19h16"/><path d="M4 14h4v5H4zM10 9h4v10h-4zM16 12h4v7h-4z"/>',
  peak: '<path d="M3 18l5-6 4 3 6-8 3 3"/><path d="M15 7h3v3"/>',
  tag: '<path d="M4 12V4h8l8 8-8 8z"/><circle cx="8.5" cy="8.5" r="1.3"/>',
};
const icon = k => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">${ICON[k]}</svg>`;

export function openReport(a) {
  const d = a.data || {}, [W, H] = d.size || [16, 9];
  const windows = d.windows || [], span = windows.length ? Math.round(windows[0].end - windows[0].start) : 0;
  const length = d.duration_s ?? (d.timeline?.length ? d.timeline[d.timeline.length - 1][0] : 0);
  const series = smooth(d.timeline || []);
  const routes = d.corridors || [], ov = d.overlap || { areas: [] };
  const stage = `aspect-ratio:${W}/${H};width:min(100%, calc(56vh * ${W} / ${H}))`;
  const mapped = !!d.camera && routes.some(r => r.ground);
  const frame = a.layers?.frame || a.layers?.backdrop || a.snapshot;
  let scope = windows.length ? 'live' : 'all', selected = null, shownKey = null, route = routes.length ? 0 : null;
  let flowView = mapped ? 'map' : 'camera';

  const el = document.createElement('div');
  el.className = 'big viewer';
  el.innerHTML = `
    <div class="panel wa" role="dialog" aria-label="Workforce activity">
      <header class="wa-head">
        <h2>Workforce activity</h2>
        <span class="wa-sub">${esc(a.usecase)} · ${esc(a.clip_name)} · ${Math.round(length)} s observed</span>
        <span class="grow"></span>
        <nav class="wa-tabs">
          <button data-tab="zones" class="on">Activity zones</button>
          <button data-tab="routes">Movement corridors</button>
          ${a.video ? '<button data-tab="clip">Detection playback</button>' : ''}
        </nav>
        <button class="wa-x" data-x aria-label="Close">✕</button>
      </header>
      <div class="wa-body">
        <div class="wa-main">
          <div class="wa-stats" data-stats></div>
          <section data-pane="zones">
            <div class="wa-stage" style="${stage}">
              <video data-raw src="/api/clips/${a.clip_id}/video" controls muted playsinline preload="auto"></video>
              <div class="wa-overlay" data-overlay></div>
              <p class="wa-empty" data-empty hidden>Nobody stayed in one place long enough to mark an activity zone.</p>
            </div>
            <div class="wa-chart"><h3>People present <span class="muted">(occupancy, validated tracks)</span></h3><div data-chart></div></div>
          </section>
          <section data-pane="routes" hidden>
            <div class="wa-stage" style="${stage}" data-flow-camera ${mapped ? 'hidden' : ''}>
              <img src="${api.snapshotUrl(frame)}" alt="">
              <svg class="wa-flow" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" data-under></svg>
              ${a.layers?.occluders ? `<img class="wa-occ" src="${api.snapshotUrl(a.layers.occluders)}" alt="">` : ''}
              <svg class="wa-flow" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" data-over></svg>
              ${legend(`Movement corridors · ${Math.round(length)} s`)}
              ${routes.length || ov.areas.length ? '' : '<p class="wa-empty">No route was walked by enough people to count as a corridor.</p>'}
            </div>
            ${mapped ? `<div class="wa-stage wa-map" style="${stage}" data-flow-map>
              <svg class="wa-flow" data-map preserveAspectRatio="xMidYMid meet"></svg>
              ${legend('Top-down flow map · ground plane')}
            </div>` : ''}
            <div class="wa-flow-foot">
              ${mapped ? `<span class="wa-scope"><button data-flow="map" class="on">Flow map</button><button data-flow="camera">Camera view</button></span>` : ''}
              <span class="muted">${mapped ? 'Corridors are worked out on the ground in metres; the camera view shows the same corridors projected onto the picture.' : (a.layers?.occluders ? '' : 'Routes are drawn over people and vehicles: no segmentation model for occlusion.')}</span>
            </div>
          </section>
          ${a.video ? `<section data-pane="clip" hidden>
            <div class="wa-stage" style="${stage}"><video data-boxes src="${api.videoUrl(a.video)}" controls muted playsinline preload="metadata"></video></div>
            <p class="wa-legend">What the model saw: one video frame per analysed frame (${a.fps || 5} per second). Yellow boxes are people.</p>
          </section>` : ''}
        </div>
        <aside class="wa-side" data-side="zones">
          <div class="wa-side-head">
            <h3>Busiest areas</h3>
            ${windows.length ? `<span class="wa-scope"><button data-scope="live" class="on">Live</button><button data-scope="all">Whole clip</button></span>` : ''}
          </div>
          <p class="muted" data-when></p>
          <ol class="wa-rank" data-rank></ol>
          <div data-selected></div>
          <p class="wa-note">${(d.zones || []).some(z => z.auto) ? 'Zones are found automatically from where people spent their time. Draw and name zones on the rule to compare your own areas.<br><br>' : ''}
            Tracked IDs are not unique people: a person whose track breaks can count twice. Occupancy counts who is present at the same moment.</p>
        </aside>
        <aside class="wa-side" data-side="routes" hidden>
          <h3>Route ranking</h3>
          <p class="muted">Whole clip · one trip = one person walking at least half the route · only routes with ${d.min_trips ?? 3}+ trips</p>
          <ol class="wa-routes-list">
            ${routes.map((r, i) => `<li><button data-route="${i}" class="${i === route ? 'sel' : ''}">
              <i></i>
              <span class="rt"><b>${esc(r.id)}</b> ${esc(cap(r.from))}${r.from_zone ? ` (${esc(r.from_zone)})` : ''} → ${esc(cap(r.to))}${r.to_zone ? ` (${esc(r.to_zone)})` : ''}</span>
              <span class="rc">${r.trips} trips</span>
              ${r.width_m != null ? `<span class="rn">${r.width_m} m wide · ${r.length_m} m long${r.speed_mps != null ? ` · ${r.speed_mps} m/s` : ''}</span>` : ''}
            </button></li>`).join('') || '<li class="muted wa-none">No route was walked by enough people</li>'}
          </ol>
          <h4>Pedestrian–vehicle overlap</h4>
          <p class="wa-ov-sum">${ov.person_seconds ? `<b>${dur(ov.person_seconds)}</b> of person-time near vehicles · <b>${ov.people}</b> ${ov.people === 1 ? 'person' : 'people'}` : 'No person stood where a vehicle had just been.'}</p>
          <ul class="wa-ov-list">${(ov.areas || []).map(v => `<li><b>${esc(v.id)}</b> ${esc(cap(area(v.box)))} · ${dur(v.seconds)} · ${v.people} ${v.people === 1 ? 'person' : 'people'} · from ${clock(v.first_t)}</li>`).join('')}</ul>
          <p class="wa-note">${d.calibrated ? 'Widths, lengths and speeds use this camera\'s ground setup.' : 'No ground setup for this camera: corridors are measured in the picture, so there is no top-down map and no widths, lengths or speeds in metres. Add one with the ground button on the Clips page.'}</p>
        </aside>
      </div>
    </div>`;
  document.body.appendChild(el);

  const $ = s => el.querySelector(s);
  const raw = $('[data-raw]'), boxes = $('[data-boxes]'), overlay = $('[data-overlay]');
  raw.addEventListener('error', () => { if (a.video && !raw.dataset.fallback) { raw.dataset.fallback = 1; raw.src = api.videoUrl(a.video); } });
  const close = () => { document.removeEventListener('keydown', keys); removeEventListener('resize', draw); el.remove(); };
  const keys = e => { if (e.key === 'Escape') close(); };
  document.addEventListener('keydown', keys);
  el.addEventListener('click', e => { if (e.target === el) close(); });
  $('[data-x]').onclick = close;

  el.querySelectorAll('[data-tab]').forEach(b => (b.onclick = () => {
    const tab = b.dataset.tab;
    el.querySelectorAll('[data-tab]').forEach(x => x.classList.toggle('on', x === b));
    el.querySelectorAll('[data-pane]').forEach(p => (p.hidden = p.dataset.pane !== tab));
    $('[data-side="zones"]').hidden = tab === 'routes';
    $('[data-side="routes"]').hidden = tab !== 'routes';
    if (tab !== 'zones') raw.pause();
    if (tab !== 'clip') boxes?.pause();
    if (tab === 'zones') draw();
  }));
  el.querySelectorAll('[data-scope]').forEach(b => (b.onclick = () => {
    scope = b.dataset.scope;
    el.querySelectorAll('[data-scope]').forEach(x => x.classList.toggle('on', x === b));
    update(true);
    cursor?.(raw.currentTime || 0);
  }));
  // corridors: the same selection on the camera picture and the ground map
  const drawFlow = () => {
    const cam = cameraLayers(routes, ov.areas || [], W, H, route);
    $('[data-under]').innerHTML = cam.under;
    $('[data-over]').innerHTML = cam.over;
    if (mapped) { const m = groundMap(d, route); $('[data-map]').setAttribute('viewBox', m.viewBox); $('[data-map]').innerHTML = m.svg; }
    el.querySelectorAll('[data-route]').forEach(x => x.classList.toggle('sel', +x.dataset.route === route));
  };
  const pick = i => { route = i; drawFlow(); };
  el.querySelectorAll('[data-route]').forEach(b => (b.onclick = () => pick(+b.dataset.route)));
  el.querySelectorAll('[data-flow]').forEach(b => (b.onclick = () => {
    flowView = b.dataset.flow;
    el.querySelectorAll('[data-flow]').forEach(x => x.classList.toggle('on', x === b));
    $('[data-flow-map]').hidden = flowView !== 'map';
    $('[data-flow-camera]').hidden = flowView !== 'camera';
  }));
  $('[data-pane="routes"]').addEventListener('click', e => {      // click a route or its label to select it
    const g = e.target.closest('[data-r]');
    if (g) pick(+g.dataset.r);
  });
  drawFlow();

  // what to show now: the window ending at or before the playing time (the first one until it has filled up)
  const now = () => {
    if (scope === 'all') return { key: 'all', zones: d.zones || [] };
    const t = raw.currentTime || 0;
    let w = windows[0];
    for (const x of windows) { if (x.end <= t + 0.05) w = x; else break; }
    return { key: `w${w.end}`, ...w };
  };

  function update(force) {
    const v = now(), t = raw.currentTime || 0;
    $('[data-stats]').innerHTML = scope === 'all'
      ? stat('tag', d.people ?? 0, 'tracked IDs', 'tracks, not unique people')
        + stat('avg', num(d.avg_occupancy), 'average occupancy', 'people present at once')
        + stat('peak', d.peak_occupancy ?? 0, 'peak occupancy', 'most present at once')
        + stat('clock', dur(d.person_seconds), 'total person-time', `over ${Math.round(length)} s`)
      : stat('people', valueAt(series, t), 'people present now', `at ${clock(t)}`)
        + stat('avg', num(v.avg_occupancy), 'average occupancy', `last ${span} s`)
        + stat('peak', v.peak_occupancy ?? 0, 'peak occupancy', `last ${span} s`)
        + stat('clock', dur(v.person_seconds), 'person-time', `last ${span} s`);
    if (!force && v.key === shownKey) return;
    shownKey = v.key;
    $('[data-when]').textContent = scope === 'all'
      ? 'Whole clip, ranked by share of person-time'
      : `Last ${span} s (${clock(v.start)}–${clock(v.end)}), updates as the clip plays`;
    const zs = v.zones;
    if (!zs.some(z => z.id === selected)) selected = zs[0]?.id ?? null;
    drawZones(zs);
    $('[data-empty]').hidden = zs.length > 0;
    $('[data-rank]').innerHTML = zs.map(z => `<li><button data-zone="${esc(z.id)}">
        <span class="n">${esc(z.id)}</span><span class="name">${esc(z.name)}</span><span class="s">${Math.round(z.seconds)} s</span>
        <span class="bar"><i style="width:${Math.max(2, z.share * 100)}%"></i></span><span class="p">${pct(z.share)}</span>
      </button></li>`).join('') || '<li class="muted wa-none">No activity zones</li>';
    el.querySelectorAll('.wa-rank [data-zone]').forEach(b => (b.onclick = () => select(b.dataset.zone)));
    select(selected);
  }

  // zones over the clip: one element per zone id, so a zone that moves between windows glides to its new place
  function drawZones(zs) {
    const keep = new Set();
    zs.forEach((z, i) => {
      const id = String(z.id);
      keep.add(id);
      let n = overlay.querySelector(`[data-id="${CSS.escape(id)}"]`);
      if (!n) {
        n = document.createElement('div');
        n.className = 'wa-zone entering';
        n.dataset.id = id;
        n.innerHTML = `<div class="wa-shape"></div><span class="wa-line"></span><span class="wa-dot"></span><button class="wa-tag"></button>`;
        n.querySelector('.wa-shape').onclick = n.querySelector('.wa-tag').onclick = () => select(n.dataset.id);
        overlay.appendChild(n);
        requestAnimationFrame(() => n.classList.remove('entering'));
      }
      n.classList.remove('leaving');
      const xs = z.polygon.map(p => p[0]), ys = z.polygon.map(p => p[1]);
      const [x0, y0, x1, y1] = z.box || [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
      Object.assign(n.style, { left: `${x0 * 100}%`, top: `${y0 * 100}%`, width: `${(x1 - x0) * 100}%`, height: `${(y1 - y0) * 100}%` });
      const shape = n.querySelector('.wa-shape');
      if (!z.box && !shape.firstChild) {             // a zone drawn on the rule keeps its own outline
        shape.classList.add('poly');
        shape.innerHTML = `<svg viewBox="0 0 1 1" preserveAspectRatio="none"><polygon points="${z.polygon.map(([x, y]) => `${(x - x0) / (x1 - x0)},${(y - y0) / (y1 - y0)}`).join(' ')}"/></svg>`;
      }
      n.querySelector('.wa-tag').innerHTML = `<b>${esc(z.id)}</b> ${esc(z.name)} · ${pct(z.share)}${i === 0 ? ' time spent' : ''}`;
      n.style.zIndex = 10 - i;
    });
    placeTags(zs);
    overlay.querySelectorAll('.wa-zone').forEach(n => {
      if (keep.has(n.dataset.id)) return;
      n.classList.add('leaving');
      setTimeout(() => n.classList.contains('leaving') && n.remove(), 400);
    });
  }

  // labels sit above their zone; one that would cover a higher-ranked label goes below its zone instead
  function placeTags(zs) {
    const W0 = overlay.clientWidth, H0 = overlay.clientHeight, placed = [];
    zs.forEach(z => {
      const n = overlay.querySelector(`[data-id="${CSS.escape(String(z.id))}"]`), tag = n?.querySelector('.wa-tag');
      if (!tag) return;
      const xs = z.polygon.map(p => p[0]), ys = z.polygon.map(p => p[1]);
      const [x0, y0, x1, y1] = z.box || [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
      const tw = tag.offsetWidth, th = tag.offsetHeight, cx = (x0 + x1) / 2 * W0;
      const rect = top => ({ l: cx - tw / 2, r: cx + tw / 2, t: top, b: top + th });
      const hits = r => placed.some(q => r.l < q.r && r.r > q.l && r.t < q.b && r.b > q.t);
      // above, below, then slid sideways (at most until the line would miss the label), above then below
      const up = y0 * H0 - 14 - th, down = y1 * H0 + 14, cands = [];
      for (const top of [up, down]) cands.push([top, 0]);
      for (const top of [up, down]) placed.forEach(q => {
        const left = q.l - 4 - (cx + tw / 2), right = q.r + 4 - (cx - tw / 2);
        for (const dx of [left, right]) if (Math.abs(dx) < tw / 2 - 12) cands.push([top, dx]);
      });
      const fits = ([top, dx]) => { const r = rect(top); r.l += dx; r.r += dx; return top >= 0 && r.l >= 0 && r.r <= W0 && !hits(r); };
      const [top, dx] = cands.find(fits) || cands[0];
      const r = rect(top); r.l += dx; r.r += dx;
      n.classList.toggle('below', top === down && top !== up);
      tag.style.marginLeft = dx ? `${Math.round(dx)}px` : '';
      placed.push(r);
    });
  }

  function select(id) {
    selected = id;
    el.querySelectorAll('.wa-rank [data-zone]').forEach(x => x.classList.toggle('sel', x.dataset.zone === String(id)));
    overlay.querySelectorAll('.wa-zone').forEach(x => x.classList.toggle('sel', x.dataset.id === String(id)));
    const z = now().zones.find(q => String(q.id) === String(id));
    $('[data-selected]').innerHTML = z ? `
      <h4>Selected zone: ${esc(z.id)} ${esc(z.name)}</h4>
      <div class="wa-kv">
        <div><span>Activity share</span><b>${pct(z.share)}</b></div>
        <div><span>Person-time</span><b>${dur(z.seconds)}</b></div>
        ${scope === 'live' ? `<div><span>Occupancy now</span><b>${z.occupancy_now ?? 0}</b></div>` : `<div><span>Average occupancy</span><b>${num(z.avg_occupancy)}</b></div>`}
        <div><span>Peak occupancy</span><b>${z.peak_occupancy ?? 0}</b></div>
        <div><span>Visits (footfall)</span><b>${z.visits ?? z.visitors}</b></div>
        <div><span>Average dwell</span><b>${z.avg_dwell_s != null ? dur(z.avg_dwell_s) : '—'}</b></div>
      </div>
      <p class="wa-cong">${z.congestion_s ? `Congested for <b>${dur(z.congestion_s)}</b>` : 'Not congested'} <span class="muted">(${d.congestion_people ?? 'set'}+ people at once; set on the rule)</span></p>` : '';
  }

  // people-present chart, drawn to the box's width; its cursor follows the clip, a click seeks the clip
  const box = $('[data-chart]');
  let cursor = null;
  function draw() {
    const w = box.clientWidth, h = 130, L = 34, R = 12, T = 26, B = 26;
    if (!w || !series.length) { box.innerHTML = series.length ? '' : '<p class="muted">No frames.</p>'; return; }
    const tMax = Math.max(Math.ceil(length - 0.05), 1), top = niceMax(Math.max(...series.map(p => p[1]), 1));
    const x = t => L + (w - L - R) * t / tMax, y = n => T + (h - T - B) * (1 - n / top);
    const tStep = niceStep(tMax / 8), nStep = niceStep(top / 4);
    let path = `M${x(series[0][0])},${y(series[0][1])}`;
    series.forEach(([t, n], i) => { if (i) path += `H${x(t)}V${y(n)}`; });
    path += `H${x(tMax)}`;
    const ticksT = [], ticksN = [];
    for (let t = 0; t <= tMax + 1e-6; t += tStep) ticksT.push(t);
    for (let n = 0; n <= top + 1e-6; n += nStep) ticksN.push(n);
    box.innerHTML = `<svg width="${w}" height="${h}" class="wa-svg">
      ${ticksN.map(n => `<line class="grid" x1="${L}" x2="${w - R}" y1="${y(n)}" y2="${y(n)}"/><text x="${L - 6}" y="${y(n) + 4}" text-anchor="end">${n}</text>`).join('')}
      ${ticksT.map(t => `<line class="grid v" x1="${x(t)}" x2="${x(t)}" y1="${T}" y2="${h - B}"/><text x="${x(t)}" y="${h - 8}" text-anchor="middle">${clock(t)}</text>`).join('')}
      ${d.avg_occupancy ? `<line class="avg" x1="${L}" x2="${w - R}" y1="${y(d.avg_occupancy)}" y2="${y(d.avg_occupancy)}"/><text class="avgt" x="${w - R}" y="${y(d.avg_occupancy) - 4}" text-anchor="end">average ${num(d.avg_occupancy)}</text>` : ''}
      <rect class="win" data-win y="${T}" height="${h - T - B}" width="0"/>
      <path class="line" d="${path}"/>
      <g data-cursor><line class="cur" y1="${T - 2}" y2="${h - B}"/><circle r="4.5"/><rect class="tip" x="-30" y="2" width="60" height="18" rx="4"/><text class="tipt" y="15" text-anchor="middle"></text></g>
      <rect class="hit" x="${L}" y="0" width="${w - L - R}" height="${h}"/>
    </svg>`;
    const g = box.querySelector('[data-cursor]'), win = box.querySelector('[data-win]');
    cursor = t => {
      const n = valueAt(series, t);
      g.setAttribute('transform', `translate(${x(Math.min(t, tMax))},0)`);
      g.querySelector('circle').setAttribute('cy', y(n));
      g.querySelector('.tipt').textContent = `${clock(t)} · ${n}`;
      const v = now();                               // shade the seconds the live zones are taken from
      if (scope === 'live' && v.end != null) { win.setAttribute('x', x(v.start)); win.setAttribute('width', x(v.end) - x(v.start)); }
      else win.setAttribute('width', 0);
    };
    box.querySelector('.hit').onclick = e => {
      const r = e.currentTarget.getBoundingClientRect();
      raw.currentTime = Math.max(0, Math.min(tMax, (e.clientX - r.left) / r.width * tMax));
    };
    cursor(raw.currentTime || 0);
  }
  ['timeupdate', 'seeked', 'loadedmetadata'].forEach(ev => raw.addEventListener(ev, () => { update(); cursor?.(raw.currentTime); }));
  addEventListener('resize', draw);
  update(true);
  requestAnimationFrame(draw);
}

// corridors as wide soft bands with a line and an arrow, labelled with their trips; overlap areas dashed amber
function legend(title) {
  return `<div class="wa-flow-legend"><b>${esc(title)}</b>
    <span><i class="ln"></i>Pedestrian flow</span><span><i class="ln on"></i>Selected route</span><span><i class="ht"></i>Vehicle overlap</span></div>`;
}

function stat(k, v, label, sub) { return `<div class="wa-stat">${icon(k)}<div><b>${v}</b><span>${label}</span>${sub ? `<small>${sub}</small>` : ''}</div></div>`; }
function pct(f) { return `${Math.round((f || 0) * 100)}%`; }
function num(v) { return v == null ? '—' : (Math.round(v * 10) / 10).toString(); }
function cap(s) { return s ? s.charAt(0).toUpperCase() + s.slice(1) : ''; }
function area([x0, y0, x1, y1]) {
  const AREAS = [['top left', 'top middle', 'top right'], ['middle left', 'centre', 'middle right'], ['bottom left', 'bottom middle', 'bottom right']];
  return AREAS[Math.min(2, Math.floor((y0 + y1) / 2 * 3))][Math.min(2, Math.floor((x0 + x1) / 2 * 3))];
}
function dur(sec) {
  if (sec == null) return '—';
  if (sec < 60) return `${Math.round(sec)}s`;
  const m = Math.floor(sec / 60), s = Math.round(sec % 60);
  return m < 60 ? `${m}m ${s}s` : `${Math.floor(m / 60)}h ${m % 60}m`;
}
function clock(t) { const s = Math.round(t); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; }
function niceStep(x) { const p = 10 ** Math.floor(Math.log10(x || 1)), f = x / p; return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * p; }
function niceMax(x) { const s = niceStep(x / 4); return Math.ceil(x / s) * s; }
// median of 5 frames, so a person missed for one frame does not dip the line
function smooth(tl) {
  return tl.map(([t], i) => {
    const w = tl.slice(Math.max(0, i - 2), i + 3).map(p => p[1]).sort((a, b) => a - b);
    return [t, w[Math.floor(w.length / 2)]];
  });
}
function valueAt(series, t) { let n = series[0]?.[1] ?? 0; for (const [st, sn] of series) { if (st > t) break; n = sn; } return n; }
