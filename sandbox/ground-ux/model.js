// Camera ground model: pixels <-> metres on flat ground. Same maths as usecases/ground.py (keep them in step).
// params: { f (picture widths), pitch (rad, down positive), roll (rad), height_m }.
export class Ground {
  constructor(p, w, h) {
    this.p = p; this.w = w; this.h = h;
    this.f = p.f * w; this.cx = w / 2; this.cy = h / 2;
    this.cp = Math.cos(p.pitch); this.sp = Math.sin(p.pitch);
    this.cr = Math.cos(p.roll); this.sr = Math.sin(p.roll);
    this.camH = p.height_m;
  }
  ray(x, y) {
    let u = x - this.cx, v = y - this.cy;
    [u, v] = [u * this.cr + v * this.sr, -u * this.sr + v * this.cr];
    return [u, -v * this.cp - this.f * this.sp, -v * this.sp + this.f * this.cp];
  }
  toGround(x, y) {                       // -> [x, z] metres, or null above the horizon
    const [dx, dy, dz] = this.ray(x, y);
    if (dy >= -1e-9) return null;
    const t = -this.camH / dy;
    return [t * dx, t * dz];
  }
  distance(a, b) {
    const ga = this.toGround(...a), gb = this.toGround(...b);
    return ga && gb ? Math.hypot(ga[0] - gb[0], ga[1] - gb[1]) : null;
  }
  fromCamera(x, y) { const g = this.toGround(x, y); return g ? Math.hypot(...g) : null; }
  heightOf(foot, top) {
    const g = this.toGround(...foot);
    if (!g) return null;
    const [dx, dy, dz] = this.ray(...top);
    const horiz = Math.hypot(dx, dz);
    return horiz < 1e-9 ? null : this.camH + (Math.hypot(...g) / horiz) * dy;
  }
  toImage(x, z, up = 0) {                // ground metres (+ height) -> [px, py], or null behind the camera
    const py = up - this.camH;
    const down = -py * this.cp - z * this.sp, fwd = -py * this.sp + z * this.cp;
    if (fwd <= 1e-6) return null;
    let u = this.f * x / fwd, v = this.f * down / fwd;
    [u, v] = [u * this.cr - v * this.sr, u * this.sr + v * this.cr];
    return [u + this.cx, v + this.cy];
  }
  horizon() {
    const v = -this.f * Math.tan(this.p.pitch);
    return [-this.cx, this.cx].map(u => [u * this.cr - v * this.sr + this.cx, u * this.sr + v * this.cr + this.cy]);
  }
  metresPerPixel(x, y) {
    const a = this.toGround(x, y), b = this.toGround(x + 1, y);
    return a && b ? Math.hypot(a[0] - b[0], a[1] - b[1]) : null;
  }
}

// ---- fit (port of usecases/ground.py solve, prototype only) ----
export const LENSES = { zoom: 30, normal: 60, wide: 90 };
export const fFromFov = fov => 0.5 / Math.tan(fov * Math.PI / 360);
export const fovFromF = f => 2 * Math.atan(0.5 / f) * 180 / Math.PI;

function measured(g, m) {
  if (m.kind === 'length') return g.distance(m.a, m.b);
  if (m.kind === 'height') return g.heightOf(m.a, m.b);
  return null;
}

function cost(v, ms, w, h, opt) {
  const [logf, pitch, roll, logh] = v;
  if (!(pitch > -0.2 && pitch < 1.55) || Math.abs(roll) > 0.35) return 1e9;
  const g = new Ground({ f: Math.exp(logf), pitch, roll, height_m: Math.exp(logh) }, w, h);
  let c = 0;
  for (const m of ms) {
    const got = measured(g, m);
    if (got == null || got <= 0) { c += 25; continue; }
    const r = Math.log(got / m.metres);
    c += (m.weight ?? 1) * Math.min(r * r, 1) * 100;
  }
  c += ((logf - Math.log(fFromFov(opt.fov ?? 60))) / 0.5) ** 2;
  c += (roll / 0.05) ** 2;
  if (opt.tiltPrior) c += ((pitch - 0.3) / 0.35) ** 2;          // most CCTV looks 5-40 degrees down
  c += opt.height ? ((logh - Math.log(opt.height)) / (opt.heightSigma ?? 0.05)) ** 2 : ((logh - Math.log(6)) / 1.2) ** 2;
  return c;
}

function nelderMead(fn, x0, step, iters = 400) {
  const n = x0.length;
  let pts = [x0.slice()].concat(x0.map((_, i) => x0.map((x, j) => x + (i === j ? step[j] : 0))));
  let vals = pts.map(fn);
  for (let it = 0; it < iters; it++) {
    const o = vals.map((v, i) => i).sort((a, b) => vals[a] - vals[b]);
    pts = o.map(i => pts[i]); vals = o.map(i => vals[i]);
    if (Math.abs(vals[n] - vals[0]) < 1e-9) break;
    const c = x0.map((_, j) => pts.slice(0, n).reduce((s, p) => s + p[j], 0) / n);
    const at = k => c.map((cj, j) => cj + k * (cj - pts[n][j]));
    const refl = at(1), fr = fn(refl);
    if (fr < vals[0]) { const e = at(2), fe = fn(e); [pts[n], vals[n]] = fe < fr ? [e, fe] : [refl, fr]; }
    else if (fr < vals[n - 1]) { pts[n] = refl; vals[n] = fr; }
    else {
      const con = at(-0.5), fc = fn(con);
      if (fc < vals[n]) { pts[n] = con; vals[n] = fc; }
      else for (let i = 1; i <= n; i++) { pts[i] = pts[i].map((x, j) => pts[0][j] + 0.5 * (x - pts[0][j])); vals[i] = fn(pts[i]); }
    }
  }
  const i = vals.indexOf(Math.min(...vals));
  return [pts[i], vals[i]];
}

// ms: [{kind:'length'|'height', a:[px,py], b:[px,py], metres, weight}], opt: {height, fov}
export function fit(ms, w, h, opt = {}) {
  if (!ms.length) return null;
  const fn = v => cost(v, ms, w, h, opt);
  const f0 = Math.log(fFromFov(opt.fov ?? 60)), h0 = Math.log(opt.height || 6);
  let best = null;
  for (const p0 of [0.1, 0.3, 0.5, 0.8, 1.1]) for (const dh of [-0.7, 0, 0.7]) {
    let [x, v] = nelderMead(fn, [f0, p0, 0, h0 + dh], [0.3, 0.15, 0.03, 0.4]);
    [x, v] = nelderMead(fn, x, [0.05, 0.03, 0.01, 0.1]);
    if (!best || v < best[1]) best = [x, v];
  }
  const [lf, pitch, roll, lh] = best[0];
  return { f: Math.exp(lf), pitch, roll, height_m: Math.exp(lh) };
}

// per measurement: what the camera model makes of it
export function check(p, ms, w, h) {
  const g = new Ground(p, w, h);
  return ms.map(m => { const got = measured(g, m); return got == null ? null : 100 * (got / m.metres - 1); });
}
