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
