// Movement corridors drawing (FE-OP-20): the same corridors on the camera picture and on a top-down ground map.
// Visual language of a spatial-analysis layer, not a detection demo:
//   - a corridor is a thin-edged band as wide as its walkers actually spread, with small chevrons for direction
//   - neutral grey for routes, cyan for the selected one, amber hatching for pedestrian-vehicle overlap
//     (red is kept for confirmed violations, which this report does not make)
//   - minimal ids (R01) with a short leader; only the selected route says how many trips it has
// Everything here is drawing only: all geometry comes from the use case's report.
// cameraLayers(): SVG markup for under and over the occluder picture, in picture pixels.
// groundMap(): SVG for the top-down map, in metres scaled to a fixed width.

export const FLOW = {
  edge: 'rgba(241,245,249,.78)', band: 'rgba(226,232,240,.14)', chev: 'rgba(241,245,249,.9)',
  sel: '#22d3ee', selBand: 'rgba(34,211,238,.17)', selChev: '#a5f3fc',
  overlap: '#f0b429', violation: '#ef4444',
};

const dist = (a, b) => Math.hypot(b[0] - a[0], b[1] - a[1]);
const pathD = (pts, close) => pts.length ? 'M' + pts.map(p => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(' L') + (close ? ' Z' : '') : '';
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

// a point and heading a fraction of the way along a polyline
function along(pts, f) {
  const seg = pts.slice(1).map((p, k) => dist(pts[k], p));
  const total = seg.reduce((a, b) => a + b, 0);
  let left = f * total;
  for (let k = 0; k < seg.length; k++) {
    if (left <= seg[k] || k === seg.length - 1) {
      const g = seg[k] ? clamp(left / seg[k], 0, 1) : 0, a = pts[k], b = pts[k + 1];
      return { p: [a[0] + (b[0] - a[0]) * g, a[1] + (b[1] - a[1]) * g], ang: Math.atan2(b[1] - a[1], b[0] - a[0]), total };
    }
    left -= seg[k];
  }
  return { p: pts[0], ang: 0, total };
}

// half the corridor's width a fraction of the way along it
function halfWidth(left, right, f) {
  const n = Math.min(left.length, right.length);
  if (!n) return 0;
  const k = Math.round(f * (n - 1));
  return dist(left[k], right[k]) / 2;
}

function corridor(c, on, u) {
  const { pts, left, right } = c;
  const edge = on ? FLOW.sel : FLOW.edge, chev = on ? FLOW.selChev : FLOW.chev;
  let out = '';
  if (left.length >= 2 && right.length >= 2) {
    out += `<path d="${pathD([...left, ...right.slice().reverse()], true)}" fill="${on ? FLOW.selBand : FLOW.band}"/>`;
    out += `<path d="${pathD(left)}" fill="none" stroke="${edge}" stroke-width="${(on ? 1.6 : 1.1) * u}" stroke-linecap="round"/>`;
    out += `<path d="${pathD(right)}" fill="none" stroke="${edge}" stroke-width="${(on ? 1.6 : 1.1) * u}" stroke-linecap="round"/>`;
  } else {                                                   // an older report without widths: the centre line
    out += `<path d="${pathD(pts)}" fill="none" stroke="${edge}" stroke-width="${1.6 * u}" stroke-dasharray="${6 * u} ${4 * u}"/>`;
  }
  // chevrons every ~70 px along the centre line, sized to the local width (smaller further away)
  const total = along(pts, 1).total, gap = (on ? 64 : 96) * u;
  for (let s = Math.min(36 * u, total / 2); s < total - 22 * u; s += gap) {
    const f = s / total, { p, ang } = along(pts, f);
    const k = clamp(halfWidth(left, right, f) * 0.4, 2.6 * u, 6 * u);
    const one = `M${-k * 0.7},${-k} L${k * 0.3},0 L${-k * 0.7},${k}`;
    out += `<g transform="translate(${p[0].toFixed(1)},${p[1].toFixed(1)}) rotate(${(ang * 180 / Math.PI).toFixed(1)})" fill="none" stroke="${chev}" stroke-width="${1.4 * u}" stroke-linecap="round" stroke-linejoin="round"><path d="${one}" transform="translate(${-k * 0.6},0)"/><path d="${one}" transform="translate(${k * 0.6},0)"/></g>`;
  }
  // small open ends where the route starts and stops
  for (const [f, e] of [[0, pts[0]], [1, pts[pts.length - 1]]]) {
    const rx = clamp(halfWidth(left, right, f) * 0.55, 5 * u, 13 * u);
    out += `<ellipse cx="${e[0].toFixed(1)}" cy="${e[1].toFixed(1)}" rx="${rx.toFixed(1)}" ry="${(rx * 0.48).toFixed(1)}" fill="rgba(15,23,42,.55)" stroke="${edge}" stroke-width="${1.4 * u}"/>`;
  }
  return `<g data-r="${c.i}" class="${on ? 'on' : ''}">${out}</g>`;
}

function hatch(id, u) {
  return `<pattern id="${id}" patternUnits="userSpaceOnUse" width="${7 * u}" height="${7 * u}" patternTransform="rotate(45)">
    <line x1="0" y1="0" x2="0" y2="${7 * u}" stroke="${FLOW.overlap}" stroke-width="${1.3 * u}" stroke-opacity=".85"/></pattern>`;
}

function overlapArea(v, u, hid) {
  return `<g class="wa-ov2"><path d="${pathD(v.poly, true)}" fill="rgba(240,180,41,.08)"/>
    <path d="${pathD(v.poly, true)}" fill="url(#${hid})"/>
    <path d="${pathD(v.poly, true)}" fill="none" stroke="${FLOW.overlap}" stroke-width="${1.2 * u}" stroke-opacity=".9"/></g>`;
}

// labels: route ids on a short leader, the selected one with its trips, and overlap tags; none cover each other
function labels(cs, areas, sel, u, W, H) {
  const taken = [], out = [];
  const fits = b => b.x >= 2 && b.y >= 2 && b.x + b.w <= W - 2 && b.y + b.h <= H - 2 &&
    !taken.some(q => b.x < q.x + q.w + 4 * u && b.x + b.w + 4 * u > q.x && b.y < q.y + q.h + 4 * u && b.y + b.h + 4 * u > q.y);
  const order = cs.map((c, i) => i).sort((a, b) => (b === sel) - (a === sel));          // the selected one first
  for (const i of order) {
    const c = cs[i], on = i === sel;
    const text = on ? `${c.id} · ${c.trips} trips` : c.id;
    const fs = (on ? 15 : 12.5) * u, w = (on ? text.length * 8.4 + 22 : text.length * 7.6 + 16) * u, h = (on ? 28 : 22) * u;
    let pick = null;
    for (const f of [0.45, 0.3, 0.6, 0.2, 0.75, 0.38, 0.52]) {
      const { p } = along(c.pts, f), hw = halfWidth(c.left, c.right, f);
      for (const up of [true, false]) {
        const lead = hw + (on ? 30 : 20) * u, y = up ? p[1] - lead - h : p[1] + lead;
        const b = { x: p[0] - w / 2, y, w, h };
        if (fits(b)) { pick = { b, p, up }; break; }
      }
      if (pick) break;
    }
    if (!pick) { const { p } = along(c.pts, 0.45); pick = { b: { x: p[0] - w / 2, y: p[1] - 40 * u - h, w, h }, p, up: true }; }
    taken.push(pick.b);
    const { b, p } = pick, ly = pick.up ? b.y + b.h : b.y;
    out.push(`<g class="wa-lab ${on ? 'on' : ''}" data-r="${i}">
      <line x1="${p[0].toFixed(1)}" y1="${p[1].toFixed(1)}" x2="${p[0].toFixed(1)}" y2="${ly.toFixed(1)}" stroke="${on ? FLOW.sel : 'rgba(241,245,249,.85)'}" stroke-width="${1.2 * u}"/>
      <circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="${2.6 * u}" fill="${on ? FLOW.sel : '#f1f5f9'}"/>
      <rect x="${b.x.toFixed(1)}" y="${b.y.toFixed(1)}" width="${b.w.toFixed(1)}" height="${b.h.toFixed(1)}" rx="${(on ? 6 : h / 2) .toFixed(1)}"
        fill="${on ? 'rgba(15,23,42,.88)' : 'rgba(248,250,252,.94)'}" stroke="${on ? FLOW.sel : 'rgba(15,23,42,.25)'}" stroke-width="${1 * u}"/>
      <text x="${(b.x + b.w / 2).toFixed(1)}" y="${(b.y + b.h / 2 + fs * 0.36).toFixed(1)}" text-anchor="middle"
        style="font-size:${fs.toFixed(1)}px" fill="${on ? '#f8fafc' : '#0f172a'}">${text}</text></g>`);
  }
  for (const v of areas) {
    const text = `Overlap · ${v.label}`, fs = 12.5 * u, w = (text.length * 7.2 + 30) * u, h = 22 * u;
    const xs = v.poly.map(p => p[0]), ys = v.poly.map(p => p[1]);
    const cx = (Math.min(...xs) + Math.max(...xs)) / 2, top = Math.min(...ys), bottom = Math.max(...ys);
    const tries = [[cx - w / 2, bottom - h - 6 * u], [cx - w / 2, bottom + 6 * u], [cx - w / 2, top - h - 6 * u], [cx - w / 2, (top + bottom) / 2 - h / 2]];
    const b = tries.map(([x, y]) => ({ x, y, w, h })).find(fits) || { x: tries[0][0], y: tries[0][1], w, h };
    taken.push(b);
    out.push(`<g class="wa-lab"><rect x="${b.x.toFixed(1)}" y="${b.y.toFixed(1)}" width="${w.toFixed(1)}" height="${h.toFixed(1)}" rx="${5 * u}" fill="rgba(15,23,42,.88)" stroke="rgba(240,180,41,.7)" stroke-width="${1 * u}"/>
      <path d="M${b.x + 11 * u},${b.y + h / 2 - 4.5 * u} l${4.5 * u},${4.5 * u} l${-4.5 * u},${4.5 * u} l${-4.5 * u},${-4.5 * u} z" fill="${FLOW.overlap}"/>
      <text x="${(b.x + 21 * u).toFixed(1)}" y="${(b.y + h / 2 + fs * 0.36).toFixed(1)}" style="font-size:${fs.toFixed(1)}px" fill="#f8fafc">${text}</text></g>`);
  }
  return out.join('');
}

const secs = s => (s < 60 ? `${Math.round(s)} s` : `${Math.floor(s / 60)} min ${Math.round(s % 60)} s`);

// The camera picture: returns { under, over } SVG content in picture pixels (W x H).
// `under` goes below the occluder picture (so routes pass behind people and vehicles), `over` above it.
export function cameraLayers(routes, areas, W, H, sel) {
  const u = W / 1280;
  const px = pts => (pts || []).map(([x, y]) => [x * W, y * H]);
  const cs = routes.map((r, i) => ({ i, id: r.id, trips: r.trips, pts: px(r.points), left: px(r.left), right: px(r.right) }));
  const vs = areas.map(v => ({ id: v.id, label: secs(v.seconds),
    poly: v.polygon?.length ? px(v.polygon) : px([[v.box[0], v.box[1]], [v.box[2], v.box[1]], [v.box[2], v.box[3]], [v.box[0], v.box[3]]]) }));
  const order = cs.filter(c => c.i !== sel).concat(cs.filter(c => c.i === sel));       // the selected one on top
  const under = `<defs>${hatch('wa-hatch-c', u)}</defs>${vs.map(v => overlapArea(v, u, 'wa-hatch-c')).join('')}${order.map(c => corridor(c, c.i === sel, u)).join('')}`;
  return { under, over: labels(cs, vs, sel, u, W, H) };
}

// The top-down ground map: SVG markup and its viewBox. Metres: x sideways, z away from the camera (up on the map).
export function groundMap(d, sel) {
  const cam = d.camera || { fov: [] };
  const routes = (d.corridors || []).filter(r => r.ground);
  const areas = (d.overlap?.areas || []).filter(v => v.ground_polygon);
  const zones = (d.zones || []).filter(z => z.ground_polygon);
  // fit the map to where the activity is (not the whole field of view), at least 12 m across
  let all = [...routes.flatMap(r => [...r.ground.left, ...r.ground.right]), ...areas.flatMap(v => v.ground_polygon),
             ...zones.flatMap(z => z.ground_polygon)];
  if (!all.length) all = [...cam.fov, [0, 0]];
  const xs = all.map(p => p[0]), zs = all.map(p => p[1]);
  const VW = 1280, VH = 720;
  let x0 = Math.min(...xs), x1 = Math.max(...xs), z0 = Math.min(...zs), z1 = Math.max(...zs);
  const span = Math.max(12, (x1 - x0) * 1.35, (z1 - z0) * 1.35 * VW / VH);           // metres across the map
  const mx = (x0 + x1) / 2, mz = (z0 + z1) / 2, s = VW / span;
  x0 = mx - span / 2; x1 = mx + span / 2; z0 = mz - span * VH / VW / 2; z1 = mz + span * VH / VW / 2;
  const P = ([x, z]) => [(x - x0) * s, (z1 - z) * s];
  const u = 1.35;
  let out = `<defs>${hatch('wa-hatch-m', u)}</defs><rect width="${VW}" height="${VH}" fill="#0f172a"/>`;
  // grid every 5 or 10 m, labelled along the camera axis
  const stepM = span > 80 ? 20 : span > 40 ? 10 : span > 16 ? 5 : 2;
  for (let x = Math.ceil(x0 / stepM) * stepM; x <= x1; x += stepM) {
    const [a] = P([x, 0]);
    out += `<line x1="${a}" y1="0" x2="${a}" y2="${VH}" stroke="rgba(148,163,184,${x === 0 ? .22 : .09})" stroke-width="1"/>`;
  }
  for (let z = Math.ceil(z0 / stepM) * stepM; z <= z1; z += stepM) {
    const [, b] = P([0, z]);
    out += `<line x1="0" y1="${b}" x2="${VW}" y2="${b}" stroke="rgba(148,163,184,.09)" stroke-width="1"/>`;
    if (z > 0) out += `<text x="${VW - 10}" y="${b - 5}" text-anchor="end" class="wa-map-tick">${z} m from camera</text>`;
  }
  if (cam.fov.length) out += `<path d="${pathD(cam.fov.map(P), true)}" fill="rgba(148,163,184,.07)" stroke="rgba(148,163,184,.35)" stroke-width="1" stroke-dasharray="5 4"/>`;
  for (const z of zones) {
    const pts = z.ground_polygon.map(P), c = pts.reduce((a, p) => [a[0] + p[0] / pts.length, a[1] + p[1] / pts.length], [0, 0]);
    out += `<path d="${pathD(pts, true)}" fill="rgba(96,165,250,.08)" stroke="rgba(96,165,250,.45)" stroke-width="1" stroke-linejoin="round"/>
      <text x="${c[0]}" y="${c[1] + 4}" text-anchor="middle" class="wa-map-zone">${z.id}</text>`;
  }
  const vs = areas.map(v => ({ id: v.id, label: secs(v.seconds), poly: v.ground_polygon.map(P) }));
  out += vs.map(v => overlapArea(v, u, 'wa-hatch-m')).join('');
  const cs = (d.corridors || []).map((r, i) => r.ground && ({ i, id: r.id, trips: r.trips, pts: r.ground.centre.map(P), left: r.ground.left.map(P), right: r.ground.right.map(P) })).filter(Boolean);
  out += cs.filter(c => c.i !== sel).concat(cs.filter(c => c.i === sel)).map(c => corridor(c, c.i === sel, u)).join('');
  // the camera at the foot of its mast
  const [cx, cy] = P([0, 0]);
  if (cx >= 0 && cx <= VW && cy >= 0 && cy <= VH) {
    out += `<g class="wa-map-cam"><circle cx="${cx}" cy="${cy}" r="6" fill="#f8fafc"/><circle cx="${cx}" cy="${cy}" r="11" fill="none" stroke="rgba(248,250,252,.5)"/>
      <text x="${cx + 16}" y="${cy + 4}">Camera</text></g>`;
  } else {                                                   // off the map: an arrow at the edge pointing to it
    const ex = clamp(cx, 70, VW - 70), ey = clamp(cy, 30, VH - 18);
    out += `<g class="wa-map-cam"><path d="M${ex - 7},${ey - 8} L${ex + 7},${ey - 8} L${ex},${ey}" fill="#f8fafc"/>
      <text x="${ex + 14}" y="${ey - 2}">Camera · ${Math.max(0, Math.round(z0))} m back</text></g>`;
  }
  // scale bar
  const bar = stepM * s;
  out += `<g class="wa-map-scale" transform="translate(24,${VH - 28})"><line x1="0" y1="0" x2="${bar}" y2="0" stroke="#e2e8f0" stroke-width="2"/>
    <line x1="0" y1="-5" x2="0" y2="5" stroke="#e2e8f0" stroke-width="2"/><line x1="${bar}" y1="-5" x2="${bar}" y2="5" stroke="#e2e8f0" stroke-width="2"/>
    <text x="${bar / 2}" y="-9" text-anchor="middle">${stepM} m</text></g>`;
  out += labels(cs, vs, sel, u, VW, VH);
  return { svg: out, viewBox: `0 0 ${VW} ${VH}` };
}
