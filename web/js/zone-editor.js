// Draw zones on a clip frame: click to add points, "Close zone" to finish. Points are kept as fractions (0-1).
export class ZoneEditor {
  constructor(stage, img, zones = [], onChange = () => {}) {
    this.img = img; this.zones = zones.map(z => ({ name: z.name, polygon: z.polygon.map(p => [...p]) }));
    this.points = []; this.onChange = onChange;
    this.corners = 0;          // when set (e.g. 4), a zone has exactly that many points, numbered, and closes itself
    this.nextName = () => '';
    this.canvas = document.createElement('canvas');
    stage.appendChild(this.canvas);
    stage.parentElement.addEventListener('click', e => this.add(e));   // padded wrapper: edge clicks still land
    new ResizeObserver(() => this.draw()).observe(img);
    img.addEventListener('load', () => this.draw());
  }
  add(e) {
    const r = this.canvas.getBoundingClientRect();
    const clamp = v => Math.min(1, Math.max(0, v));          // a click just outside the picture snaps to its edge
    if (this.corners && this.points.length >= this.corners) return;
    this.points.push([+clamp((e.clientX - r.left) / r.width).toFixed(4), +clamp((e.clientY - r.top) / r.height).toFixed(4)]);
    if (this.corners && this.points.length === this.corners) { this.close(this.nextName()); return; }
    this.draw();
  }
  close(name) {
    if (this.points.length < (this.corners === 2 ? 2 : 3) || (this.corners && this.points.length !== this.corners)) return false;
    this.zones.push({ name: name || `Zone ${this.zones.length + 1}`, polygon: this.points });
    this.points = []; this.draw(); this.onChange(this.zones); return true;
  }
  undo() { this.points.pop(); this.draw(); }
  remove(i) { this.zones.splice(i, 1); this.draw(); this.onChange(this.zones); }
  draw() {
    const c = this.canvas, w = (c.width = this.img.clientWidth), h = (c.height = this.img.clientHeight);
    const g = c.getContext('2d');
    const path = (pts, closed) => { g.beginPath(); pts.forEach(([x, y], i) => (i ? g.lineTo(x * w, y * h) : g.moveTo(x * w, y * h))); if (closed) g.closePath(); };
    for (const z of this.zones) {
      path(z.polygon, true); g.fillStyle = 'rgba(217,48,37,.22)'; g.fill(); g.strokeStyle = '#d93025'; g.lineWidth = 2; g.stroke();
      g.fillStyle = '#fff'; g.font = '13px sans-serif'; g.fillText(z.name, z.polygon[0][0] * w + 4, z.polygon[0][1] * h - 4);
      if (this.corners) this.numbers(g, z.polygon, w, h, '#d93025');
      if (z.polygon.length === 2) this.sides(g, z.polygon, w, h);
    }
    if (this.points.length) {
      path(this.points, false); g.strokeStyle = '#ffd400'; g.lineWidth = 2; g.stroke();
      for (const [x, y] of this.points) { g.beginPath(); g.arc(x * w, y * h, 4, 0, 7); g.fillStyle = '#ffd400'; g.fill(); }
      if (this.corners) this.numbers(g, this.points, w, h, '#8a6d00');
    }
  }
  sides(g, [[x1, y1], [x2, y2]], w, h) {   // a line: mark side A (left going from point 1 to 2) and side B
    const dx = (x2 - x1) * w, dy = (y2 - y1) * h, n = Math.hypot(dx, dy) || 1;
    const mx = (x1 + x2) / 2 * w, my = (y1 + y2) / 2 * h, nx = dy / n * 22, ny = -dx / n * 22;
    g.font = 'bold 14px sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle';
    for (const [t, sx, sy] of [['A', mx + nx, my + ny], ['B', mx - nx, my - ny]]) {
      g.beginPath(); g.arc(sx, sy, 10, 0, 7); g.fillStyle = 'rgba(0,0,0,.65)'; g.fill(); g.fillStyle = '#fff'; g.fillText(t, sx, sy);
    }
    g.textAlign = 'start'; g.textBaseline = 'alphabetic';
  }
  numbers(g, pts, w, h, bg) {           // corner numbers 1..n, so the user can tell the ends apart
    g.font = 'bold 12px sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle';
    pts.forEach(([x, y], i) => {
      g.beginPath(); g.arc(x * w, y * h, 9, 0, 7); g.fillStyle = bg; g.fill();
      g.fillStyle = '#fff'; g.fillText(String(i + 1), x * w, y * h + 0.5);
    });
    g.textAlign = 'start'; g.textBaseline = 'alphabetic';
  }
}
