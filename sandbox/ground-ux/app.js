// Ground setup UX prototype, slim version.
// Opens with people spotted in the picture. The admin traces one known thing, checks it once, and saves.
// Throwaway: nothing here talks to the Sentinel server.
import { SCENES } from './scenes.js';
import { Ground, fit, check, fFromFov } from './model.js';

const $ = s => document.querySelector(s);
const cv = $('#cv'), ctx = cv.getContext('2d');
const PERSON = 1.7, STEP = 5, DEG = Math.PI / 180;

// things to trace: 4 corners on the ground, or 2 wheel contact points
const REFS = {
  bay:       { label: '🅿️ Parking bay', sub: '2.5 × 5 m', n: 4, sizes: [[2.5, 5]],
               how: 'Click the 4 corners of one bay, in any order.', step: i => `Corner ${i + 1} of 4` },
  lane:      { label: '🛣️ Lane', sub: 'dash to dash', n: 4, sizes: [[3.5, 12]],
               how: 'On one lane line, click where a dash starts and where the next dash starts. Then click the same two points on the next lane line.',
               step: i => ['First dash start', 'Next dash start', 'Same on the next line', 'And the last one'][i] },
  container: { label: '📦 Container', sub: '20 or 40 ft', n: 4, sizes: [[2.44, 6.06], [2.44, 12.19]],
               how: 'Click the 4 corners where one container meets the ground, in any order. Guess the hidden one.', step: i => `Corner ${i + 1} of 4` },
  vehicle:   { label: '🚗 Car', sub: 'side on', n: 2, len: 2.7,
               how: 'On a car seen from the side, click where the front wheel and the back wheel touch the ground.',
               step: i => ['Front wheel on the ground', 'Back wheel on the ground'][i] },
};
const MOUNTS = [{ label: '🚪 Wall', m: 3 }, { label: '💡 Pole', m: 6 }, { label: '🗼 Mast', m: 12 }, { label: '🏗️ Roof / crane', m: 20 }];

const S = { scene: null, img: null, k: 1, u: 1, params: null, errs: null, measured: false, mouse: null, drag: null,
            tool: null, tracing: null, cur: [], hist: [], xs: [], hover: null };

// ---------- undo ----------
const snap = () => JSON.stringify({ pins: S.pins, refs: S.refs, mount: S.mount, adj: S.adj, chk: S.chk });
const remember = () => { S.hist.push(snap()); if (S.hist.length > 50) S.hist.shift(); undoBtn(); };
function undo() { const h = S.hist.pop(); if (!h) return; Object.assign(S, JSON.parse(h)); S.tracing = null; S.cur = []; undoBtn(); solve(); }
const undoBtn = () => { $('#t-undo').disabled = !S.hist.length; };

// ---------- scenes ----------
function spotted() {
  const W = S.scene.w, H = S.scene.h;
  return S.scene.found.filter(o => o.cls === 'person').map(o => {
    const [x1, y1, x2, y2] = o.box, cx = (x1 + x2) / 2 * W;
    return { a: [cx, y2 * H], b: [cx, y1 * H] };
  });
}
function fresh() {
  S.pins = spotted(); S.refs = []; S.mount = null; S.adj = { tilt: 0, level: 0 };
  S.chk = { pts: [], verdict: null, for: null };
  S.tool = null; S.tracing = null; S.cur = []; S.hist = []; S.hover = null; undoBtn();
  $('#saved').textContent = ''; $('#readout').hidden = true;
}
function renderScenes() {
  $('#scenes').innerHTML = SCENES.map((s, i) => `<button data-i="${i}" class="${S.scene === s ? 'on' : ''}">
    <img src="${s.img}" alt=""><small>${s.name}</small></button>`).join('');
  $('#scenes').querySelectorAll('button').forEach(b => b.onclick = () => load(SCENES[+b.dataset.i]));
}
function load(s) {
  S.scene = s; fresh();
  S.img = new Image(); S.img.onload = () => { size(); solve(); }; S.img.src = s.img;
  renderScenes();
}
function size() {
  const w = cv.parentElement.clientWidth;
  cv.width = w * devicePixelRatio; cv.height = w * S.scene.h / S.scene.w * devicePixelRatio;
  S.k = cv.width / S.scene.w; S.u = devicePixelRatio / S.k; draw();
}
addEventListener('resize', () => S.scene && size());

// ---------- fit ----------
function order4(P) {                    // corners in any click order -> going round
  const c = [P.reduce((s, p) => s + p[0], 0) / 4, P.reduce((s, p) => s + p[1], 0) / 4];
  return P.slice().sort((a, b) => Math.atan2(a[1] - c[1], a[0] - c[0]) - Math.atan2(b[1] - c[1], b[0] - c[0]));
}
function options(r) {                   // each way a traced shape could be: size, and which side is the long one
  const d = REFS[r.type]; if (d.n === 2) return [[d.len]];
  return d.sizes.flatMap(([a, b]) => [[a, b], [b, a]]);
}
function refMs(r, o) {
  if (REFS[r.type].n === 2) return [{ kind: 'length', a: r.pts[0], b: r.pts[1], metres: o[0], weight: 1.5 }];
  const [s1, s2] = o, P = r.pts, d = Math.hypot(s1, s2);
  const L = (i, j, m) => ({ kind: 'length', a: P[i], b: P[j], metres: m, weight: 1.5 });
  return [L(0, 1, s1), L(1, 2, s2), L(2, 3, s1), L(3, 0, s2), L(0, 2, d), L(1, 3, d)];
}
function solve() {
  const W = S.scene.w, H = S.scene.h;
  const people = S.pins.map(p => ({ kind: 'height', a: p.a, b: p.b, metres: PERSON, weight: 0.5 }));
  const opt = { tiltPrior: true };
  const build = ch => people.concat(...S.refs.map((r, i) => refMs(r, options(r)[ch[i]])));
  const tryFit = ch => {
    const ms = build(ch), p = fit(ms, W, H, opt), e = check(p, ms, W, H);
    return { p, e, ms, ch, rms: Math.sqrt(e.reduce((s, v) => s + (v ?? 50) ** 2, 0) / e.length) };
  };
  let best = null;
  if (people.length || S.refs.length) {
    // first shape: try every way it could be; later ones: pick the best way one at a time
    const ch = S.refs.map(() => 0);
    const pick = i => { for (let o = 0; o < options(S.refs[i]).length; o++) {
      const t = tryFit(ch.map((c, j) => j === i ? o : c)); if (!best || t.rms < best.rms) best = t; } ch[i] = best.ch[i]; };
    if (S.refs.length) S.refs.forEach((_, i) => pick(i)); else best = tryFit(ch);
  }
  if (best) { S.params = best.p; S.errs = best.e; S.choice = best.ch; S.measured = true; }
  else {         // nothing to measure: a rough guess from the camera mount, if given
    S.params = S.mount != null ? { f: fFromFov(60), pitch: 0.3, roll: 0, height_m: MOUNTS[S.mount].m } : null;
    S.errs = null; S.choice = []; S.measured = false;
  }
  if (S.params && (S.adj.tilt || S.adj.level)) {   // Advanced: the admin's own tilt and level
    S.params = { ...S.params, pitch: Math.max(-0.08, Math.min(1.5, S.params.pitch + S.adj.tilt * DEG)), roll: S.params.roll + S.adj.level * DEG };
    if (best) S.errs = check(S.params, best.ms, W, H);
  }
  render(); draw();
}
const pkey = () => S.params ? [S.params.f, S.params.pitch, S.params.roll, S.params.height_m].map(v => v.toFixed(4)).join() : '';
const gnd = () => S.params && new Ground(S.params, S.scene.w, S.scene.h);
// errors of each mark: people first, then each shape's measurements
function markErrs() {
  if (!S.errs) return { pins: [], refs: [] };
  let i = S.pins.length; const pins = S.errs.slice(0, i);
  const refs = S.refs.map(r => { const n = REFS[r.type].n === 2 ? 1 : 6, e = S.errs.slice(i, i + n); i += n; return e; });
  return { pins, refs };
}

// ---------- status ----------
function status() {
  const nP = S.pins.length, rects = S.refs.filter(r => REFS[r.type].n === 4).length, cars = S.refs.length - rects;
  if (S.tracing) {
    const d = REFS[S.tracing];
    return { q: 'none', big: `✏️ ${d.label.replace(/^\S+\s/, '')}`, p: `${d.step(S.cur.length)}. ${d.how}`, cancel: true };
  }
  if (!S.measured) return S.params
    ? { q: 'fair', big: '🟠 Rough only', p: 'Not good enough for speed rules. Trace something below to make it real.' }
    : { q: 'none', big: '✋ Need one thing', p: 'Nobody to measure from here. Trace a bay, lane, container or car below.' };
  if (S.errs.some(v => v == null || Math.abs(v) > 20))
    return { q: 'poor', big: '⚠️ Something does not fit', p: 'A red mark disagrees with the rest. Drag its dots to fit, or remove it with its ✕.' };
  const ys = S.pins.map(p => p.a[1]).concat(S.refs.filter(r => REFS[r.type].n === 2).map(r => (r.pts[0][1] + r.pts[1][1]) / 2));
  const spread = ys.length ? (Math.max(...ys) - Math.min(...ys)) / S.scene.h : 0;
  if (!rects && (nP + cars < 2 || spread < 0.15)) return { q: 'fair', big: '🟠 Rough only',
    p: nP + cars < 2 ? 'One thing is not enough. Trace a bay, lane or container below.' : 'Everything is at about the same distance. Trace a bay, lane or container below.' };
  const ok = S.chk.for === pkey();
  if (ok && S.chk.verdict === 'right') return { q: 'good', big: '✅ Ready · checked', p: 'Looks good — press Save.' };
  if (ok && S.chk.verdict === 'wrong') return { q: 'poor', big: '⚠️ Check failed', p: 'Trace one more thing below, then check again.', check: true };
  return { q: 'fair', big: '👍 Estimate ready', p: 'Check it once: measure something you know the size of.', check: true };
}
function render() {
  const st = status(), g = gnd();
  const m = S.chk.pts.length === 2 && g ? g.distance(...S.chk.pts) : undefined;
  let chk = '';
  if (S.tool === 'check') chk = m === undefined
    ? `<div class="check"><span>${S.chk.pts.length ? 'Now click the other end.' : 'Click both ends of something on the ground you know: a car, a bay line, a door.'}</span>
        <button class="btn" id="chk-stop">Cancel</button></div>`
    : `<div class="check"><span class="m">${m == null ? 'off the ground' : m.toFixed(1) + ' m'}</span><span>Is that about right?</span></div>
       <div class="check"><button class="btn" id="chk-yes">👍 Looks right</button><button class="btn" id="chk-no">👎 Looks wrong</button></div>`;
  else if (st.check) chk = `<div class="check"><button class="btn" id="chk-go">📏 Check it</button></div>`;
  $('#status').innerHTML = `<div class="status ${st.q}"><div class="big">${st.big}</div><p>${st.p}</p>
    ${st.cancel ? '<div class="check"><button class="btn" id="trace-stop">Cancel</button></div>' : ''}${chk}</div>`;
  $('#chk-go')?.addEventListener('click', () => { S.tool = 'check'; S.chk = { ...S.chk, pts: [] }; render(); draw(); });
  $('#chk-stop')?.addEventListener('click', stopCheck);
  $('#trace-stop')?.addEventListener('click', stopTrace);
  const verdict = v => () => { remember(); S.chk = { pts: [], verdict: v, for: pkey() }; S.tool = null; $('#readout').hidden = true; render(); draw(); };
  $('#chk-yes')?.addEventListener('click', verdict('right'));
  $('#chk-no')?.addEventListener('click', verdict('wrong'));

  $('#chips').innerHTML = Object.entries(REFS).map(([k, d]) => `<button class="chip ${S.tracing === k ? 'on' : ''}" data-ref="${k}">${d.label}<small>${d.sub}</small></button>`).join('');
  $('#chips').querySelectorAll('[data-ref]').forEach(b => b.onclick = () => {
    const k = b.dataset.ref; S.tool = null; S.cur = []; S.tracing = S.tracing === k ? null : k; render(); draw();
  });
  $('#how').hidden = true;

  $('#mounts').innerHTML = MOUNTS.map((m, i) => `<button class="chip ${S.mount === i ? 'on' : ''}" data-mount="${i}">${m.label} <small style="display:inline">~${m.m} m</small></button>`).join('');
  $('#mounts').querySelectorAll('[data-mount]').forEach(b => b.onclick = () => { remember(); const i = +b.dataset.mount; S.mount = S.mount === i ? null : i; solve(); });
  for (const k of ['tilt', 'level']) { $(`#a-${k}`).value = S.adj[k]; $(`#v-${k}`).textContent = `${(+S.adj[k]).toFixed(1)}°`; }
  $('#a-reset').disabled = !(S.adj.tilt || S.adj.level);
  $('#cam').textContent = S.params ? `Camera about ${S.params.height_m.toFixed(1)} m up, looking ${(S.params.pitch / DEG).toFixed(0)}° down${S.measured ? '' : ' (guessed)'}.` : 'Camera: not known yet.';
  $('#restore-people').hidden = !S.scene.found.some(o => o.cls === 'person') || S.pins.length >= spotted().length;
}
function stopTrace() { S.tracing = null; S.cur = []; render(); draw(); }
function stopCheck() { S.tool = null; S.chk = { ...S.chk, pts: [] }; $('#readout').hidden = true; render(); draw(); }

// ---------- drawing ----------
const col = e => e == null ? '#dc2626' : Math.abs(e) <= 10 ? '#16a34a' : Math.abs(e) <= 20 ? '#ea580c' : '#dc2626';
const worst = es => es.reduce((w, v) => (v == null || w == null) ? null : Math.abs(v) > Math.abs(w) ? v : w, 0);
function draw() {
  if (!S.img?.complete || !S.scene) return;
  const k = S.k;
  ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.drawImage(S.img, 0, 0, cv.width, cv.height);
  ctx.setTransform(k, 0, 0, k, 0, 0);
  const g = gnd(), E = markErrs();
  S.xs = [];
  if (g) drawGrid(g);
  S.pins.forEach((p, i) => pin(p, S.errs ? col(E.pins[i]) : '#9ca3af'));
  S.refs.forEach((r, i) => drawRef(r.pts, S.errs ? col(worst(E.refs[i])) : '#facc15', E.refs[i]));
  if (S.tracing && S.cur.length) drawRef(S.cur, '#facc15', null, true);
  if (S.tracing && S.mouse) label(REFS[S.tracing].step(S.cur.length), S.mouse[0] + 14 * S.u, S.mouse[1] - 10 * S.u, 'rgba(30,58,138,.9)');
  if (!S.tracing && S.tool !== 'check' && !S.drag && S.hover) {
    const h = S.hover;
    if (h.kind === 'pin' && S.pins[h.i]) xBtn(pinX(S.pins[h.i]), () => { remember(); S.pins.splice(h.i, 1); S.hover = null; solve(); });
    if (h.kind === 'ref' && S.refs[h.i]) xBtn(refX(S.refs[h.i]), () => { remember(); S.refs.splice(h.i, 1); S.hover = null; solve(); });
  }
  if (S.tool === 'check') {
    if (g && S.mouse) ghost(g, S.mouse);
    const a = S.chk.pts[0], b = S.chk.pts[1] ?? S.mouse;
    if (a) { dot(a, '#a3e635'); if (b) { line(a, b, 2.5, '#a3e635'); dot(b, '#a3e635');
      const d = g?.distance(a, b); label(d == null ? 'off the ground' : `${d.toFixed(1)} m`, (a[0] + b[0]) / 2 + 6 * S.u, (a[1] + b[1]) / 2 - 6 * S.u, 'rgba(63,98,18,.9)'); } }
  }
}
function line(a, b, w, c, dash) {
  ctx.beginPath(); ctx.moveTo(...a); ctx.lineTo(...b); ctx.lineWidth = w * S.u; ctx.strokeStyle = c;
  ctx.setLineDash(dash ? dash.map(d => d * S.u) : []); ctx.stroke(); ctx.setLineDash([]);
}
function label(t, x, y, bg) {
  ctx.font = `${12 * S.u}px -apple-system, sans-serif`;
  const w = ctx.measureText(t).width + 8 * S.u, h = 17 * S.u;
  ctx.fillStyle = bg; ctx.fillRect(x, y - h, w, h); ctx.fillStyle = '#fff'; ctx.fillText(t, x + 4 * S.u, y - 5 * S.u);
}
function dot(p, c, r = 6) {
  ctx.beginPath(); ctx.arc(p[0], p[1], r * S.u, 0, 7); ctx.fillStyle = c; ctx.fill();
  ctx.lineWidth = 2 * S.u; ctx.strokeStyle = '#fff'; ctx.stroke();
}
function xBtn(p, fn) {
  ctx.beginPath(); ctx.arc(p[0], p[1], 9 * S.u, 0, 7); ctx.fillStyle = 'rgba(17,24,39,.85)'; ctx.fill();
  ctx.strokeStyle = '#fff'; ctx.lineWidth = 2 * S.u; const d = 3.5 * S.u;
  ctx.beginPath(); ctx.moveTo(p[0] - d, p[1] - d); ctx.lineTo(p[0] + d, p[1] + d); ctx.moveTo(p[0] + d, p[1] - d); ctx.lineTo(p[0] - d, p[1] + d); ctx.stroke();
  S.xs.push({ p, fn });
}
function pin(p, c) { line(p.a, p.b, 3, c); dot(p.a, c, 5); dot(p.b, c, 6); }
function drawRef(P, c, errs, open) {
  const sideCol = i => errs && errs.length === 6 ? col(errs[i]) : c;
  if (P.length === 4 && !open) {
    ctx.beginPath(); P.forEach((p, i) => i ? ctx.lineTo(...p) : ctx.moveTo(...p)); ctx.closePath(); ctx.fillStyle = 'rgba(250,204,21,.16)'; ctx.fill();
    for (let i = 0; i < 4; i++) line(P[i], P[(i + 1) % 4], 3, sideCol(i));
  } else for (let i = 0; i < P.length - 1; i++) line(P[i], P[i + 1], 3, c);
  P.forEach(p => dot(p, c, 6));
}
const pinX = p => [p.b[0] + 14 * S.u, p.b[1] - 6 * S.u];
const refX = r => { const t = r.pts.reduce((m, q) => q[1] < m[1] ? q : m); return [t[0] + 16 * S.u, t[1] - 14 * S.u]; };
function ghost(g, foot) {
  const gp = g.toGround(...foot); if (!gp) return;
  const top = g.toImage(gp[0], gp[1], PERSON); if (!top) return;
  const h = foot[1] - top[1], x = foot[0]; if (h < 3) return;
  ctx.save(); ctx.globalAlpha = 0.75; ctx.strokeStyle = '#ec4899';
  ctx.lineWidth = Math.max(1.5 * S.u, h * 0.045); ctx.lineCap = 'round';
  const head = h * 0.075, hip = top[1] + h * 0.52;
  ctx.beginPath(); ctx.arc(x, top[1] + head, head, 0, 7); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(x, top[1] + head * 2); ctx.lineTo(x, hip);
  ctx.moveTo(x - h * 0.16, top[1] + h * 0.42); ctx.lineTo(x, top[1] + h * 0.24); ctx.lineTo(x + h * 0.16, top[1] + h * 0.42);
  ctx.moveTo(x - h * 0.1, foot[1]); ctx.lineTo(x, hip); ctx.lineTo(x + h * 0.1, foot[1]); ctx.stroke();
  ctx.restore();
}
// the grid lines up with the first traced shape (or car): its long side sets the direction
function gridTurn(g) {
  const r = S.refs[0]; if (!r || !S.measured) return null;
  const G = r.pts.map(p => g.toGround(...p)); if (G.some(q => !q)) return null;
  let a = G[0], b = G[1];
  if (REFS[r.type].n === 4) { const o = options(r)[S.choice[0] ?? 0]; if (o[1] > o[0]) { a = G[1]; b = G[2]; } }
  let dx = b[0] - a[0], dz = b[1] - a[1]; if (dz < 0) { dx = -dx; dz = -dz; }
  const ctr = [G.reduce((s, q) => s + q[0], 0) / G.length, G.reduce((s, q) => s + q[1], 0) / G.length];
  return { th: Math.atan2(-dx, dz), ctr };
}
function drawGrid(g) {
  const W = g.w, H = g.h, hz = g.horizon(), hy = Math.max(hz[0][1], hz[1][1]);
  const near = g.toGround(W / 2, H) || g.toGround(W / 2, Math.min(H, hy + 40)); if (!near) return;
  const farRow = Math.max(hy + 4, 0), far = g.toGround(W / 2, farRow);
  const z0 = Math.max(0.3, near[1] - STEP);
  let z1 = Math.min(far ? far[1] : 400, 400);
  for (let z = Math.ceil(z0 / STEP) * STEP, lastY = Infinity; z <= z1; z += STEP) {   // stop where lines get too close to see
    const c = g.toImage(0, z); if (!c) continue;
    if (lastY - c[1] < 7 * S.u) { z1 = z - STEP; break; } lastY = c[1];
  }
  const xs = [g.toGround(0, H), g.toGround(W, H), g.toGround(0, farRow + 2), g.toGround(W, farRow + 2)].filter(Boolean);
  const xMax = Math.min(150, Math.max(10, ...xs.map(p => Math.abs(p[0]))));
  const T = gridTurn(g), th = T && Math.abs(T.th) > 2 * DEG ? T.th : 0, cs = Math.cos(th), sn = Math.sin(th), ctr = th ? T.ctr : [0, 0];
  const toFloor = (u, v) => { const du = u - ctr[0], dv = v - ctr[1]; return [ctr[0] + du * cs - dv * sn, ctr[1] + du * sn + dv * cs]; };
  const inside = q => Math.abs(q[0]) <= xMax && q[1] >= z0 && q[1] <= z1;
  const gridLine = (a, b, c) => {
    const N = th ? 80 : 1; let prev = null;
    for (let i = 0; i <= N; i++) {
      const t = i / N, q = toFloor(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t);
      const pt = (th ? inside(q) : true) && g.toImage(q[0], q[1]);
      if (pt && prev) line(prev, pt, 1, c);
      prev = pt || null;
    }
  };
  const R = th ? Math.max(xMax, z1) * 1.5 : 0;
  const u0 = th ? ctr[0] - R : -xMax, u1 = th ? ctr[0] + R : xMax, v0 = th ? ctr[1] - R : z0, v1 = th ? ctr[1] + R : z1;
  const a = S.measured ? 1 : 0.6;   // a rough guess is drawn fainter
  ctx.save(); ctx.beginPath(); ctx.rect(0, 0, W, H); ctx.clip();
  for (let x = Math.ceil(u0 / STEP) * STEP; x <= u1; x += STEP) gridLine([x, v0], [x, v1], `rgba(34,211,238,${0.4 * a})`);
  for (let z = Math.ceil(v0 / STEP) * STEP; z <= v1; z += STEP) if (th || z > 0) gridLine([u0, z], [u1, z], `rgba(34,211,238,${0.5 * a})`);
  // distance from the camera, down the left edge
  let lastLabel = Infinity;
  for (let z = Math.ceil(z0 / STEP) * STEP; z <= z1; z += STEP) {
    let y = null; for (let yy = H - 1; yy > Math.max(hy, 0); yy -= 2) { const d = g.fromCamera(6 * S.u, yy); if (d != null && d >= z) { y = yy; break; } }
    if (y == null) continue;
    if (lastLabel - y > 26 * S.u && y > 18 * S.u) { label(`${z} m`, 6 * S.u, y - 2 * S.u, 'rgba(8,145,178,.85)'); lastLabel = y; }
  }
  if (hz[0][1] > 0 || hz[1][1] > 0) line(hz[0], hz[1], 1.5, 'rgba(255,255,255,.8)', [6, 5]);
  ctx.restore();
}

// ---------- input ----------
const pos = e => { const r = cv.getBoundingClientRect(); return [(e.clientX - r.left) / r.width * S.scene.w, (e.clientY - r.top) / r.height * S.scene.h]; };
const px = (p, q) => Math.hypot(p[0] - q[0], p[1] - q[1]) * S.k / devicePixelRatio;   // screen pixels between two picture points
function segDist(p, a, b) {
  const dx = b[0] - a[0], dy = b[1] - a[1], t = Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy || 1)));
  return px(p, [a[0] + t * dx, a[1] + t * dy]);
}
function inPoly(p, P) {
  let c = false;
  for (let i = 0, j = P.length - 1; i < P.length; j = i++)
    if ((P[i][1] > p[1]) !== (P[j][1] > p[1]) && p[0] < (P[j][0] - P[i][0]) * (p[1] - P[i][1]) / (P[j][1] - P[i][1]) + P[i][0]) c = !c;
  return c;
}
function hoverAt(p) {                   // the mark under the mouse (kept while the mouse moves onto its ✕)
  if (S.hover && S.xs.some(x => px(p, x.p) < 12)) return S.hover;
  let best = null, bd = 14;
  S.pins.forEach((pn, i) => { const d = segDist(p, pn.a, pn.b); if (d < bd) { bd = d; best = { kind: 'pin', i }; } });
  if (best) return best;
  const j = S.refs.findIndex(r => r.pts.length === 4 ? inPoly(p, r.pts) || r.pts.some((q, k) => segDist(p, q, r.pts[(k + 1) % 4]) < 10) : segDist(p, ...r.pts) < 12);
  return j >= 0 ? { kind: 'ref', i: j } : null;
}
cv.addEventListener('pointerdown', e => {
  if (e.button !== 0) return;
  const p = pos(e);
  const x = S.xs.find(x => px(p, x.p) < 12); if (x) { x.fn(); return; }
  cv.setPointerCapture(e.pointerId);
  if (S.tool === 'check') { S.chk = { ...S.chk, pts: S.chk.pts.length === 1 ? [S.chk.pts[0], p] : [p] }; render(); draw(); return; }
  if (S.tracing) {
    if (!S.cur.length) remember();
    S.cur.push(p);
    const d = REFS[S.tracing];
    if (S.cur.length === d.n) { S.refs.push({ type: S.tracing, pts: d.n === 4 ? order4(S.cur) : S.cur }); S.tracing = null; S.cur = []; solve(); }
    else { render(); draw(); }
    return;
  }
  for (const [i, r] of S.refs.entries()) { const c = r.pts.findIndex(q => px(p, q) < 12); if (c >= 0) { remember(); S.drag = { ref: i, c }; return; } }
  for (const [i, pn] of S.pins.entries()) {
    if (px(p, pn.b) < 12) { remember(); S.drag = { pin: i, end: 'b' }; return; }
    if (px(p, pn.a) < 12) { remember(); S.drag = { pin: i, end: 'a' }; return; }
  }
});
cv.addEventListener('pointermove', e => {
  const p = pos(e); S.mouse = p; const D = S.drag;
  if (D?.pin != null) S.pins[D.pin][D.end] = p;
  else if (D?.ref != null) S.refs[D.ref].pts[D.c] = p;
  else S.hover = hoverAt(p);
  if (S.tool === 'check') {
    const d = gnd()?.fromCamera(...p); $('#readout').hidden = d == null;
    if (d != null) $('#readout').textContent = `${d.toFixed(1)} m from the camera`;
  }
  cv.style.cursor = S.tracing || S.tool === 'check' ? 'crosshair' : S.hover ? 'pointer' : 'default';
  draw();
});
cv.addEventListener('pointerup', () => {
  const D = S.drag; S.drag = null;
  if (D?.ref != null && S.refs[D.ref].pts.length === 4) S.refs[D.ref].pts = order4(S.refs[D.ref].pts);
  if (D) solve();
});
cv.addEventListener('pointerleave', () => { S.mouse = null; S.hover = null; $('#readout').hidden = true; draw(); });
addEventListener('keydown', e => {
  if ((e.metaKey || e.ctrlKey) && e.key === 'z') { e.preventDefault(); undo(); }
  else if (e.key === 'Escape') { if (S.tracing) stopTrace(); else if (S.tool === 'check') stopCheck(); }
});

for (const k of ['tilt', 'level']) {
  const el = $(`#a-${k}`);
  el.addEventListener('pointerdown', remember); el.addEventListener('keydown', remember);
  el.addEventListener('input', () => { S.adj = { ...S.adj, [k]: +el.value }; solve(); });
}
$('#a-reset').onclick = () => { remember(); S.adj = { tilt: 0, level: 0 }; solve(); };
$('#restore-people').onclick = () => { remember(); S.pins = spotted(); solve(); };
$('#clear-all').onclick = () => { remember(); S.pins = []; S.refs = []; S.mount = null; S.adj = { tilt: 0, level: 0 }; S.tracing = null; S.cur = []; solve(); };
$('#t-undo').onclick = undo;
$('#save').onclick = () => {
  const st = status();
  $('#saved').textContent = !S.params ? 'Nothing to save yet: trace one thing first.'
    : st.q === 'good' ? 'Saved (prototype: nothing is stored).' : `Saved as "${st.big.replace(/^\S+\s/, '')}" (prototype: nothing is stored). Speed rules will wait for a checked setup.`;
};

load(SCENES[0]);
