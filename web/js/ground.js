// Ground setup for one camera (clip): mark things whose real size you know, the page fits the camera and shows
// a ground grid, a 1.7 m "ghost person" under the mouse and distances, so anyone can check the result by eye.
// One setup per camera; every rule that measures in metres (speeding, wrong direction, proximity) uses it.
import { api } from './api.js';
import { esc, toast } from './ui.js';
import { Ground } from './ground-model.js';

const MODES = {
  length: { label: 'Length on the ground', help: 'Click both ends of something lying on the ground whose length you know (a parking bay, a lane, a container). Lengths that run away from the camera help most.' },
  height: { label: 'Height of something', help: 'Click the foot (where it touches the ground), then the top of something standing upright whose height you know (a person, a door, a container).' },
  horizon: { label: 'Horizon', help: 'If you can see the sea or a long flat area meeting the sky, click two points far apart on that line. It fixes how much the camera looks down. Skip it if the horizon is hidden.' },
  ruler: { label: 'Ruler', help: 'Click two points on the ground to measure the distance between them. Use it to check against something you know.' },
  look: { label: 'Look', help: 'Move the mouse over the picture: the ghost person is 1.7 m tall at that spot, and the distance from the camera is shown. Real people should match the ghost.' },
};
const COLOURS = { ok: '#1e8e3e', meh: '#e8a10c', bad: '#d93025', none: '#9aa0a6', pend: '#ffd400' };

export async function renderGround(el, state, clipId) {
  const [clips, presets] = await Promise.all([api.clips(), api.groundPresets()]);
  const clip = clips.find(c => c.id === clipId);
  if (!clip) { el.innerHTML = '<div class="card"><p>Clip not found.</p><a href="#clips">Back to clips</a></div>'; return; }
  const saved = clip.ground;
  const S = {
    setup: structuredClone(saved?.setup || { measurements: [], camera_height_m: null, lens: 'normal', frame_t: 0 }),
    params: saved?.params || null, report: saved?.report || null,
    mode: saved?.setup?.measurements?.length ? 'look' : 'length', pending: [], ruler: [], hover: null,
    grid: true, step: 5, ghost: true, dirty: false, finding: false, depthBusy: false,
  };
  S.setup.frame_t ??= 0;

  el.innerHTML = `
    <div class="card">
      <div class="row" style="margin-bottom:10px">
        <h2 class="grow" style="margin:0">Ground setup · ${esc(clip.name)}</h2>
        <span id="g-badge"></span>
        <button id="g-back">Back to clips</button>
        ${saved ? '<button class="danger" id="g-remove">Remove setup</button>' : ''}
        <button class="primary" id="g-save">Save</button>
      </div>
      <div class="ground-editor">
        <div>
          <div class="row" style="margin-bottom:8px">
            <div class="seg" id="g-modes">${Object.entries(MODES).map(([k, m]) => `<button data-mode="${k}">${m.label}</button>`).join('')}</div>
            <span class="grow"></span>
            <label class="inline"><input type="checkbox" id="g-grid" checked> Grid every
              <select id="g-step">${[1, 2, 5, 10].map(s => `<option ${s === 5 ? 'selected' : ''}>${s}</option>`).join('')}</select> m</label>
            <label class="inline"><input type="checkbox" id="g-ghost" checked> Ghost person</label>
          </div>
          <div class="ground-help" id="g-help"></div>
          <div class="stage" id="g-stage"><img id="g-img" alt=""><canvas id="g-canvas"></canvas><div class="readout" id="g-readout" hidden></div></div>
          <div class="row" style="margin-top:8px">
            <label class="inline grow">Frame <input type="range" id="g-t" min="0" max="${Math.max(0, clip.seconds - 0.5)}" step="0.5" value="${S.setup.frame_t}" style="flex:1"></label>
            <span class="muted" id="g-tval"></span>
          </div>
        </div>
        <div class="ground-panel">
          <div class="steps">
            <b>How it works</b>
            <ol>
              <li>Press <i>Estimate from depth</i> for a first guess of the camera, or tell what you know about it.</li>
              <li>Mark 3 or more things whose real size you know, near and far, sideways and going away. Or press <i>Find people</i>.</li>
              <li>Check: grid squares should look square on the ground, and the ghost person should be as tall as real people.</li>
            </ol>
          </div>
          <h3>Camera <span class="muted">(optional)</span></h3>
          <div class="row" style="margin-bottom:8px"><button id="g-depth">Estimate from depth</button>
            <span class="muted" style="font-size:12px">Depth Anything 3 finds the lens and tilt from the frame shown; people in the clip set the height.</span></div>
          <div id="g-depthinfo"></div>
          <div class="row">
            <div><label>Mounted at</label><input type="number" id="g-camh" min="1" max="100" step="0.5" placeholder="don't know" value="${S.setup.camera_height_m ?? ''}"> <span class="muted">m above ground</span></div>
            <div><label>Lens</label><select id="g-lens">
              <option value="normal">Normal</option><option value="wide">Wide angle</option><option value="zoom">Zoomed in</option></select></div>
          </div>
          <div id="g-pending"></div>
          <div class="row" style="margin-top:12px"><h3 class="grow" style="margin:0">Measurements</h3>
            <button id="g-people">Find people in this clip</button></div>
          <div id="g-list"></div>
          <h3>Result</h3>
          <div id="g-result"></div>
        </div>
      </div>
    </div>`;

  const $ = s => el.querySelector(s);
  const img = $('#g-img'), canvas = $('#g-canvas');
  $('#g-lens').value = S.setup.lens || 'normal';
  const model = () => S.params ? new Ground(S.params, clip.width, clip.height) : null;
  const toClip = ([fx, fy]) => [fx * clip.width, fy * clip.height];        // fractions -> clip pixels

  // ---------- fitting ----------
  let solveTimer = null, solveSeq = 0;
  function changed() {
    S.dirty = true;
    clearTimeout(solveTimer);
    solveTimer = setTimeout(async () => {
      const seq = ++solveSeq;
      try {
        const r = await api.groundSolve(clip.id, S.setup);
        if (seq !== solveSeq) return;
        S.params = r.params; S.report = r.report;
      } catch (e) { toast(e.message); }
      renderPanel(); draw();
    }, 150);
    renderPanel(); draw();
  }

  // ---------- right panel ----------
  function errClass(e) { return e == null ? 'none' : Math.abs(e) <= 10 ? 'ok' : Math.abs(e) <= 20 ? 'meh' : 'bad'; }
  function renderPanel() {
    const rep = S.report, ms = S.setup.measurements;
    const q = rep?.quality || 'none';
    $('#g-badge').innerHTML = `<span class="pill q-${q}">${{ good: 'Good', fair: 'Fair', poor: 'Poor', none: 'Not set' }[q]}${rep?.error_pct != null ? ` · ±${rep.error_pct}%` : ''}</span>${S.dirty ? ' <span class="muted">unsaved</span>' : ''}`;
    // pending measurement: what is it?
    if (S.pending.length === 2 && (S.mode === 'length' || S.mode === 'height')) {
      const list = S.mode === 'length' ? presets.lengths : presets.heights;
      $('#g-pending').innerHTML = `
        <div class="pending">
          <b>New ${S.mode === 'length' ? 'length' : 'height'}: what is it?</b>
          ${(() => { const G = model(); if (!G) return '';
              const v = S.mode === 'length' ? G.distance(toClip(S.pending[0]), toClip(S.pending[1])) : G.heightOf(toClip(S.pending[0]), toClip(S.pending[1]));
              return `<div class="muted" style="font-size:12px">The current setup reads it as ${v == null ? 'off the ground' : `${v.toFixed(2)} m`}.</div>`; })()}
          <div class="row" style="margin-top:6px">
            <select id="gp-preset">${list.map(([n, m]) => `<option value="${m}">${esc(n)} (${m} m)</option>`).join('')}<option value="">Something else…</option></select>
            <input type="number" id="gp-m" min="0.1" step="0.01" value="${list[0][1]}"> <span class="muted">m</span>
          </div>
          <input id="gp-label" placeholder="Name (optional)" style="width:100%;margin-top:6px">
          <div class="row" style="margin-top:6px"><button class="primary" id="gp-add">Add</button><button id="gp-cancel">Cancel</button></div>
        </div>`;
      $('#gp-preset').onchange = e => { if (e.target.value) $('#gp-m').value = e.target.value; else $('#gp-m').focus(); };
      $('#gp-cancel').onclick = () => { S.pending = []; renderPanel(); draw(); };
      $('#gp-add').onclick = () => {
        const m = +$('#gp-m').value;
        if (!(m > 0)) { toast('Enter the real size in metres'); return; }
        const sel = $('#gp-preset');
        const label = $('#gp-label').value.trim() || (sel.value ? sel.options[sel.selectedIndex].text.replace(/ \(.*\)$/, '') : (S.mode === 'length' ? 'Length' : 'Height'));
        S.setup.measurements.push({ kind: S.mode, a: S.pending[0], b: S.pending[1], metres: m, label, weight: 1 });
        S.pending = []; changed();
      };
    } else $('#g-pending').innerHTML = '';

    // measurement list
    const rows = rep?.rows || [];
    $('#g-list').innerHTML = ms.length ? `<table class="mlist">
      <tr><th></th><th>What</th><th>Real</th><th>Model</th><th></th></tr>
      ${ms.map((m, i) => { const r = rows[i] || {}; const c = errClass(r.error_pct); return `<tr data-i="${i}">
        <td><i class="dot" style="background:${COLOURS[c]}"></i></td>
        <td>${esc(m.label)} <span class="muted">${m.kind === 'height' ? 'height' : ''}</span></td>
        <td class="nowrap">${m.kind === 'horizon' ? '<span class="muted">line</span>' : `${m.metres} m`}</td>
        <td class="nowrap">${m.kind === 'horizon' ? (r.off_pct != null ? `<span class="muted">off by ${Math.abs(r.off_pct)}%</span>` : '') : r.model != null ? `${r.model} m <span class="muted">${r.error_pct > 0 ? '+' : ''}${r.error_pct}%</span>` : '<span class="muted">—</span>'}</td>
        <td><button class="x" data-del="${i}" title="Remove">×</button></td></tr>`; }).join('')}
      </table>` : '<p class="muted">None yet. Pick <i>Length on the ground</i> or <i>Height of something</i> above the picture and click on it.</p>';
    $('#g-list').querySelectorAll('[data-del]').forEach(b => (b.onclick = () => { S.setup.measurements.splice(+b.dataset.del, 1); changed(); }));
    $('#g-list').querySelectorAll('tr[data-i]').forEach(tr => {
      tr.onmouseenter = () => { S.hi = +tr.dataset.i; draw(); };
      tr.onmouseleave = () => { S.hi = null; draw(); };
      const m = ms[+tr.dataset.i];
      if (m.t != null) { tr.style.cursor = 'pointer'; tr.title = `Found at ${m.t.toFixed(1)} s: click to show that frame`;
        tr.onclick = e => { if (e.target.closest('button')) return; $('#g-t').value = m.t; setFrame(); }; }
    });
    const dep = S.setup.depth;
    $('#g-depth').disabled = S.depthBusy;
    $('#g-depth').textContent = S.depthBusy ? 'Estimating… (about 15 s)' : dep ? 'Estimate again from depth' : 'Estimate from depth';
    $('#g-depthinfo').innerHTML = dep ? `<div class="pending" style="margin:0 0 8px">
        <b>From depth</b> (frame ${dep.frame_t.toFixed(1)} s): ${dep.params.height_m.toFixed(1)} m high, tilted
        ${(dep.params.pitch * 180 / Math.PI).toFixed(0)}° down, ${(2 * Math.atan(0.5 / dep.params.f) * 180 / Math.PI).toFixed(0)}° wide view.
        <span class="muted">${dep.scale_from === 'people' ? `Height sized from ${dep.people} people found (depth alone said ${dep.metric_height_m} m).` : 'No people found: height from depth alone, often 5–40% low.'}</span>
        <span class="muted">${ms.some(m => m.kind !== 'horizon') ? 'Your measurements refine it.' : 'Used as it is until you add measurements.'}</span>
        <button class="x" id="g-depthdel" title="Stop using the depth estimate">×</button></div>` : '';
    $('#g-depthdel')?.addEventListener('click', () => { delete S.setup.depth; changed(); });
    $('#g-people').disabled = S.finding;
    $('#g-people').textContent = S.finding ? 'Looking for people…' : 'Find people in this clip';

    // result
    if (!rep || q === 'none') {
      $('#g-result').innerHTML = `<p class="muted">${esc(rep?.advice?.[0] || 'Add measurements to see the result.')}</p>`;
    } else {
      const cam = rep.camera;
      $('#g-result').innerHTML = `
        <p style="margin:0 0 6px"><span class="pill q-${q}">${{ good: 'Good', fair: 'Fair', poor: 'Poor' }[q]}</span>
          ${rep.error_pct != null ? `Distances are typically within <b>±${rep.error_pct}%</b>.` : ''}</p>
        <p class="muted" style="margin:0 0 6px">Camera estimate: ${cam.height_m} m high, tilted ${cam.tilt_deg}° down, ${cam.fov_deg}° wide view${Math.abs(cam.roll_deg) >= 1 ? `, ${cam.roll_deg}° roll` : ''}.</p>
        <ul class="advice">${rep.advice.map(a => `<li>${esc(a)}</li>`).join('')}</ul>`;
    }
  }

  // ---------- drawing ----------
  function draw() {
    const w = (canvas.width = img.clientWidth), h = (canvas.height = img.clientHeight);
    if (!w) return;
    const g = canvas.getContext('2d');
    const sx = w / clip.width, sy = h / clip.height;
    const P = ([x, y]) => [x * sx, y * sy];                     // clip pixels -> canvas
    const G = model();
    if (G && S.grid) drawGrid(g, G, P, w, h);
    S.setup.measurements.forEach((m, i) => {
      const r = S.report?.rows?.[i];
      const col = COLOURS[errClass(r?.error_pct)];
      const a = P(toClip(m.a)), b = P(toClip(m.b));
      g.lineWidth = S.hi === i ? 5 : 3; g.strokeStyle = col;
      g.beginPath(); g.moveTo(...a); g.lineTo(...b); g.stroke();
      for (const p of [a, b]) { g.beginPath(); g.arc(...p, 4, 0, 7); g.fillStyle = col; g.fill(); }
      if (m.kind === 'horizon') { tag(g, 'your horizon', Math.min(a[0], b[0]) + 6, Math.min(a[1], b[1]) - 6, col); return; }
      if (m.kind === 'length' || S.hi === i) tag(g, `${m.label} · ${m.metres} m`, (a[0] + b[0]) / 2 + 6, (a[1] + b[1]) / 2, col);
    });
    if (S.pending.length) {
      const pts = S.pending.map(p => P(toClip(p)));
      g.strokeStyle = COLOURS.pend; g.lineWidth = 3; g.setLineDash([6, 4]);
      g.beginPath(); pts.forEach((p, i) => (i ? g.lineTo(...p) : g.moveTo(...p))); g.stroke(); g.setLineDash([]);
      pts.forEach((p, i) => { g.beginPath(); g.arc(...p, 5, 0, 7); g.fillStyle = COLOURS.pend; g.fill();
        if (S.mode === 'height') tag(g, i ? 'top' : 'foot', p[0] + 8, p[1], '#8a6d00'); });
    }
    if (S.ruler.length && G) {
      const pts = S.ruler.map(p => P(toClip(p)));
      g.strokeStyle = '#1a73e8'; g.lineWidth = 3;
      g.beginPath(); pts.forEach((p, i) => (i ? g.lineTo(...p) : g.moveTo(...p))); g.stroke();
      pts.forEach(p => { g.beginPath(); g.arc(...p, 4, 0, 7); g.fillStyle = '#1a73e8'; g.fill(); });
      if (S.ruler.length === 2) {
        const d = G.distance(toClip(S.ruler[0]), toClip(S.ruler[1]));
        tag(g, d == null ? 'off the ground' : `${d.toFixed(d < 10 ? 2 : 1)} m`, (pts[0][0] + pts[1][0]) / 2 + 8, (pts[0][1] + pts[1][1]) / 2, '#1a73e8');
      }
    }
    // hover: ghost person + distance readout
    const ro = $('#g-readout');
    if (S.hover && G) {
      const cp = [S.hover[0] / sx, S.hover[1] / sy];
      const gp = G.toGround(...cp);
      if (gp) {
        if (S.ghost) drawGhost(g, G, P, gp);
        const mpp = G.metresPerPixel(...cp);
        ro.hidden = false;
        ro.textContent = `${Math.hypot(...gp).toFixed(1)} m from the camera · 1 pixel ≈ ${mpp < 0.1 ? `${(mpp * 100).toFixed(1)} cm` : `${mpp.toFixed(2)} m`} here`;
      } else { ro.hidden = false; ro.textContent = 'Above the horizon: not on the ground'; }
    } else ro.hidden = true;
  }

  function drawGrid(g, G, P, w, h) {
    // nearest visible ground, then lines going away until they get closer than 7 px on screen (no solid band)
    let zNear = Infinity;
    for (const x of [0, clip.width / 2, clip.width]) { const p = G.toGround(x, clip.height); if (p) zNear = Math.min(zNear, p[1]); }
    if (!isFinite(zNear)) zNear = 1;
    const step = S.step, z0 = Math.max(step, Math.ceil(Math.max(zNear, 0.5) / step) * step);
    const rowY = z => { const p = G.toImage(0, z); return p ? P(p)[1] : null; };
    let zMax = z0;
    while (zMax < 500) {
      const a = rowY(zMax), b = rowY(zMax + step);
      if (a == null || b == null || Math.abs(a - b) < 7) break;
      zMax += step;
    }
    const xMax = Math.min(60 * step, 300);
    g.lineWidth = 1;
    const seg = (a, b, alpha) => {
      const pa = G.toImage(...a), pb = G.toImage(...b);
      if (!pa || !pb) return;
      g.strokeStyle = `rgba(0, 229, 255, ${alpha})`;
      g.beginPath(); g.moveTo(...P(pa)); g.lineTo(...P(pb)); g.stroke();
    };
    for (let z = z0; z <= zMax; z += step) seg([-xMax, z], [xMax, z], z % (step * 5) === 0 ? 0.8 : 0.45);
    for (let x = -xMax; x <= xMax; x += step) seg([x, z0], [x, zMax], x === 0 ? 0.8 : 0.45);
    // distance labels down the middle of the picture, never closer than 18 px to each other
    let lastY = Infinity;
    for (let z = z0; z <= zMax; z += step) {
      const p = G.toImage(0, z); if (!p) continue;
      const [cx, cy] = P(p);
      if (cy < 14 || cy > h || cx < 0 || cx > w || lastY - cy < 18) continue;
      tag(g, `${z} m`, cx + 4, cy - 2, 'rgba(0, 110, 130, .85)');
      lastY = cy;
    }
    const hz = G.horizon().map(P);
    g.setLineDash([8, 6]); g.strokeStyle = 'rgba(255, 255, 255, .8)'; g.lineWidth = 1.5;
    g.beginPath(); g.moveTo(...hz[0]); g.lineTo(...hz[1]); g.stroke(); g.setLineDash([]);
    if (hz[0][1] > 12 && hz[0][1] < h) tag(g, 'horizon', 6, hz[0][1] - 4, 'rgba(60, 60, 60, .8)');
  }

  function drawGhost(g, G, P, [x, z]) {
    const pt = (dx, up) => { const p = G.toImage(x + dx, z, up); return p ? P(p) : null; };
    const foot = pt(0, 0), hip = pt(0, 0.9), neck = pt(0, 1.45), head = pt(0, 1.6), headTop = pt(0, 1.72);
    const shL = pt(-0.22, 1.42), shR = pt(0.22, 1.42), fL = pt(-0.13, 0), fR = pt(0.13, 0);
    if (![foot, hip, neck, head, headTop, shL, shR, fL, fR].every(Boolean)) return;
    g.strokeStyle = 'rgba(255, 64, 160, .95)'; g.fillStyle = 'rgba(255, 64, 160, .35)'; g.lineWidth = 2;
    g.beginPath(); g.moveTo(...fL); g.lineTo(...hip); g.lineTo(...fR); g.stroke();                    // legs
    g.beginPath(); g.moveTo(...hip); g.lineTo(...neck); g.stroke();                                    // body
    g.beginPath(); g.moveTo(...shL); g.lineTo(...shR); g.stroke();                                     // shoulders
    const r = Math.max(2, Math.abs(headTop[1] - head[1]));
    g.beginPath(); g.arc(head[0], head[1], r, 0, 7); g.fill(); g.stroke();                             // head
    tag(g, '1.7 m', headTop[0] + r + 3, headTop[1], 'rgba(200, 30, 120, .9)');
  }

  function tag(g, text, x, y, bg) {
    g.font = '12px sans-serif';
    const tw = g.measureText(text).width;
    g.fillStyle = bg; g.fillRect(x - 2, y - 13, tw + 6, 17);
    g.fillStyle = '#fff'; g.fillText(text, x + 1, y);
  }

  // ---------- input ----------
  function setMode(m) {
    S.mode = m; S.pending = []; if (m !== 'ruler') S.ruler = [];
    $('#g-modes').querySelectorAll('button').forEach(b => b.classList.toggle('on', b.dataset.mode === m));
    $('#g-help').textContent = MODES[m].help;
    canvas.style.cursor = m === 'look' ? 'default' : 'crosshair';
    renderPanel(); draw();
  }
  const fracOf = e => {
    const r = canvas.getBoundingClientRect();
    const c = v => Math.min(1, Math.max(0, v));
    return [+c((e.clientX - r.left) / r.width).toFixed(4), +c((e.clientY - r.top) / r.height).toFixed(4)];
  };
  canvas.addEventListener('click', e => {
    const p = fracOf(e);
    if (S.mode === 'horizon') {
      S.pending.push(p);
      if (S.pending.length === 2) {
        S.setup.measurements = S.setup.measurements.filter(m => m.kind !== 'horizon');   // one horizon
        S.setup.measurements.push({ kind: 'horizon', a: S.pending[0], b: S.pending[1], metres: 0, label: 'Horizon', weight: 1 });
        S.pending = []; changed();
      } else { renderPanel(); draw(); }
    } else if (S.mode === 'length' || S.mode === 'height') {
      if (S.pending.length >= 2) S.pending = [];
      S.pending.push(p); renderPanel(); draw();
      if (S.pending.length === 2) setTimeout(() => $('#gp-m')?.focus(), 0);
    } else if (S.mode === 'ruler') {
      if (!S.params) { toast('Add measurements first: the ruler needs the ground setup'); return; }
      S.ruler = S.ruler.length >= 2 ? [p] : [...S.ruler, p]; draw();
    }
  });
  canvas.addEventListener('mousemove', e => { const r = canvas.getBoundingClientRect(); S.hover = [e.clientX - r.left, e.clientY - r.top]; draw(); });
  canvas.addEventListener('mouseleave', () => { S.hover = null; draw(); });
  $('#g-modes').querySelectorAll('button').forEach(b => (b.onclick = () => setMode(b.dataset.mode)));
  $('#g-grid').onchange = e => { S.grid = e.target.checked; draw(); };
  $('#g-step').onchange = e => { S.step = +e.target.value; draw(); };
  $('#g-ghost').onchange = e => { S.ghost = e.target.checked; draw(); };
  $('#g-camh').oninput = e => { const v = parseFloat(e.target.value); S.setup.camera_height_m = v > 0 ? v : null; changed(); };
  $('#g-lens').onchange = e => { S.setup.lens = e.target.value; changed(); };
  const setFrame = () => { S.setup.frame_t = +$('#g-t').value; $('#g-tval').textContent = `${S.setup.frame_t.toFixed(1)} s`; img.src = api.frameUrl(clip.id, S.setup.frame_t); };
  $('#g-t').oninput = setFrame;
  $('#g-people').onclick = async () => {
    S.finding = true; renderPanel();
    try {
      const found = await api.groundPeople(clip.id);
      S.setup.measurements = S.setup.measurements.filter(m => !m.auto).concat(found);
      toast(found.length ? `Added ${found.length} people as 1.7 m heights` : 'No clear, upright people found in this clip');
      if (found.length) changed();
    } catch (e) { toast(e.message); }
    S.finding = false; renderPanel();
  };
  $('#g-depth').onclick = async () => {
    S.depthBusy = true; renderPanel();
    try {
      S.setup.depth = await api.groundDepth(clip.id, S.setup.frame_t);
      toast(`Camera estimated from depth in ${S.setup.depth.seconds} s`);
      changed();
    } catch (e) { toast(e.message, 5000); }
    S.depthBusy = false; renderPanel();
  };
  $('#g-back').onclick = () => {
    if (S.dirty && !confirm('Leave without saving the ground setup?')) return;
    location.hash = 'clips';
  };
  $('#g-remove')?.addEventListener('click', async () => {
    if (!confirm('Remove the ground setup of this camera? Rules that measure in metres will stop working on it.')) return;
    await api.groundDelete(clip.id); toast('Ground setup removed'); location.hash = 'clips';
  });
  $('#g-save').onclick = async () => {
    try {
      const c = await api.groundSave(clip.id, S.setup);
      S.dirty = false; S.report = c.ground.report;
      toast(`Ground saved (${c.ground.report.quality})`); renderPanel();
    } catch (e) { toast(e.message, 4000); }
  };
  new ResizeObserver(draw).observe(img);
  img.addEventListener('load', draw);
  setFrame(); setMode(S.mode);
}
