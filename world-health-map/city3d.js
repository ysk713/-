/* 3Dの街（試作）: 東京・パリ・ナイロビのミニチュア。
   外の部品・画像・モデルは使わず、街の形をその場で計算して作り、WebGL2 で描く。
   「3Dの街」を開いたときだけ app.js が読み込む。位置と大きさは見た目優先で、縮尺は正確ではない。 */
"use strict";
(() => {
  const R = 60;            // 街をのせる丸い台の半径
  const TAU = Math.PI * 2;
  // 面の種類（シェーダーで描き分ける）
  const PLAIN = 0, WINDOW = 1, LAMP = 2, WATER = 3, FLAT = 4, HOUSE = 5;

  /* ---------- 小さな道具 ---------- */
  const rgbCache = new Map();
  const rgb = (h) => {
    if (typeof h !== "string") return h;
    let v = rgbCache.get(h);
    if (!v) { const n = parseInt(h.slice(1), 16); v = [(n >> 16) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255]; rgbCache.set(h, v); }
    return v;
  };
  const shade = (h, k) => rgb(h).map((x) => Math.min(1, x * k));
  const makeRng = (seed) => () => { seed |= 0; seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const norm = (a) => { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
  const rect = (x, z, w, d, rot = 0) => {
    const c = Math.cos(rot), s = Math.sin(rot);
    return [[-w / 2, -d / 2], [w / 2, -d / 2], [w / 2, d / 2], [-w / 2, d / 2]].map(([a, b]) => [x + a * c - b * s, z + a * s + b * c]);
  };
  const ring = (x, z, r, n = 12, rot = 0, rz = r) => Array.from({ length: n }, (_, i) => [x + r * Math.cos(rot + (i / n) * TAU), z + rz * Math.sin(rot + (i / n) * TAU)]);
  const inside = (poly, x, z) => {
    let hit = false;
    for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
      const [xi, zi] = poly[i], [xj, zj] = poly[j];
      if ((zi > z) !== (zj > z) && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) hit = !hit;
    }
    return hit;
  };
  // 点をなめらかにつなぐ（Catmull-Rom）
  const smooth = (pts, closed = false, step = 8) => {
    const out = [], n = pts.length, at = (i) => (closed ? pts[(i + n) % n] : pts[Math.max(0, Math.min(n - 1, i))]);
    for (let i = 0; i < (closed ? n : n - 1); i++) {
      const [a, b, c, d] = [at(i - 1), at(i), at(i + 1), at(i + 2)];
      for (let k = 0; k < step; k++) {
        const t = k / step;
        out.push([0, 1].map((q) => 0.5 * (2 * b[q] + (c[q] - a[q]) * t + (2 * a[q] - 5 * b[q] + 4 * c[q] - d[q]) * t * t + (3 * b[q] - a[q] - 3 * c[q] + d[q]) * t * t * t)));
      }
    }
    if (!closed) out.push(pts[n - 1]);
    return out;
  };
  const distTo = (path, x, z, closed = false) => {
    let best = 1e9;
    for (let i = 0; i < path.length - (closed ? 0 : 1); i++) {
      const [ax, az] = path[i], [bx, bz] = path[(i + 1) % path.length];
      const dx = bx - ax, dz = bz - az, l = dx * dx + dz * dz || 1;
      const t = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / l));
      best = Math.min(best, Math.hypot(x - ax - dx * t, z - az - dz * t));
    }
    return best;
  };
  // 乗り物の道: 道のりから位置と向きを出す
  const makeTrack = (pts, closed, y = 0) => {
    const p = closed ? [...pts, pts[0]] : pts, acc = [0];
    for (let i = 1; i < p.length; i++) acc.push(acc[i - 1] + Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]));
    const len = acc[acc.length - 1];
    return { len, at(s) {
      s = ((s % len) + len) % len;
      let i = 1; while (i < acc.length - 1 && acc[i] < s) i++;
      const t = (s - acc[i - 1]) / (acc[i] - acc[i - 1] || 1), a = p[i - 1], b = p[i];
      return { x: a[0] + (b[0] - a[0]) * t, z: a[1] + (b[1] - a[1]) * t, y, rot: Math.atan2(b[1] - a[1], b[0] - a[0]) };
    } };
  };

  /* ---------- 立体を組み立てる ---------- */
  class Mesh {
    constructor(rng) { this.v = []; this.rng = rng || Math.random; }
    tri(a, b, c, n, col, kind = PLAIN, ua = [0, 0], ub = [0, 0], uc = [0, 0]) {
      for (const [p, u] of [[a, ua], [b, ub], [c, uc]]) this.v.push(p[0], p[1], p[2], n[0], n[1], n[2], col[0], col[1], col[2], u[0], u[1], kind);
    }
    // 平らな四角い面。mid（立体の中心）と反対側を表にする
    quad(a, b, c, d, col, mid, kind = PLAIN, uv) {
      let n = norm(cross(sub(b, a), sub(c, a)));
      if (!isFinite(n[0]) || Math.hypot(...n) < 0.5) n = norm(cross(sub(c, a), sub(d, a)));
      const f = [(a[0] + b[0] + c[0] + d[0]) / 4, (a[1] + b[1] + c[1] + d[1]) / 4, (a[2] + b[2] + c[2] + d[2]) / 4];
      if (mid && dot(n, sub(f, mid)) < 0) n = [-n[0], -n[1], -n[2]];
      const u = uv || [[0, 0], [0, 0], [0, 0], [0, 0]];
      this.tri(a, b, c, n, col, kind, u[0], u[1], u[2]);
      this.tri(a, c, d, n, col, kind, u[0], u[2], u[3]);
    }
    flat(poly, y, color, kind = FLAT, center) {
      const col = rgb(color), n = poly.length;
      const c = center || [poly.reduce((s, p) => s + p[0], 0) / n, poly.reduce((s, p) => s + p[1], 0) / n];
      for (let i = 0; i < n; i++) { const p = poly[i], q = poly[(i + 1) % n]; this.tri([c[0], y, c[1]], [p[0], y, p[1]], [q[0], y, q[1]], [0, 1, 0], col, kind); }
    }
    // 柱: 底の形を y0 から y1 まで立ち上げる。s は上の面の縮み（0 で円すい）
    prism(poly, y0, y1, color, { top, s = 1, kind = PLAIN } = {}) {
      const n = poly.length, col = rgb(color);
      const cx = poly.reduce((t, p) => t + p[0], 0) / n, cz = poly.reduce((t, p) => t + p[1], 0) / n;
      const up = poly.map(([x, z]) => [cx + (x - cx) * s, cz + (z - cz) * s]);
      const mid = [cx, (y0 + y1) / 2 - (s < 1 ? (y1 - y0) * 2 : 0), cz];
      let u = Math.floor(this.rng() * 400) * 3;
      for (let i = 0; i < n; i++) {
        const a = poly[i], b = poly[(i + 1) % n], c = up[(i + 1) % n], d = up[i], w = Math.hypot(b[0] - a[0], b[1] - a[1]);
        this.quad([a[0], y0, a[1]], [b[0], y0, b[1]], [c[0], y1, c[1]], [d[0], y1, d[1]], col, mid, kind, [[u, 0], [u + w, 0], [u + w, y1 - y0], [u, y1 - y0]]);
        u += w;
      }
      if (s > 0.001) this.flat(up, y1, top || shade(col, 1.06), PLAIN);
    }
    box(x, z, w, d, y0, y1, color, o = {}) { this.prism(rect(x, z, w, d, o.rot || 0), y0, y1, color, o); }
    cyl(x, z, r, y0, y1, color, o = {}) { this.prism(ring(x, z, r, o.n || 12, o.rot || 0), y0, y1, color, o); }
    dome(x, z, r, y, color, { h = r, n = 12, steps = 4 } = {}) {
      for (let i = 0; i < steps; i++) {
        const a = (i / steps) * Math.PI / 2, b = ((i + 1) / steps) * Math.PI / 2, ra = r * Math.cos(a), rb = r * Math.cos(b);
        this.prism(ring(x, z, ra, n), y + h * Math.sin(a), y + h * Math.sin(b), color, { s: i === steps - 1 ? 0 : rb / ra });
      }
    }
    // 切り妻の屋根
    gable(x, z, w, d, y, h, color, rot = 0) {
      const [a, b, c, e] = rect(x, z, w, d, rot), col = rgb(color), m = [x, y, z];
      const p = [(a[0] + e[0]) / 2, (a[1] + e[1]) / 2], q = [(b[0] + c[0]) / 2, (b[1] + c[1]) / 2];
      const P = [p[0], y + h, p[1]], Q = [q[0], y + h, q[1]], f = (v) => [v[0], y, v[1]];
      this.quad(f(a), f(b), Q, P, col, m); this.quad(f(e), f(c), Q, P, col, m);
      this.tri(f(a), f(e), P, norm(sub([p[0], 0, p[1]], [x, 0, z])), shade(col, 0.95)); this.tri(f(b), f(c), Q, norm(sub([q[0], 0, q[1]], [x, 0, z])), shade(col, 0.95));
    }
    // 2点をつなぐ棒（鉄塔・橋のケーブル）
    beam(p, q, t, color, t2 = t, kind = PLAIN) {
      const d = norm(sub(q, p)), side = norm(cross(d, Math.abs(d[1]) > 0.95 ? [1, 0, 0] : [0, 1, 0])), up = cross(side, d), col = rgb(color);
      const mid = [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2, (p[2] + q[2]) / 2];
      const c = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, b]) => [0, 1, 2].map((i) => (side[i] * a + up[i] * b) / 2));
      for (let i = 0; i < 4; i++) {
        const a = c[i], b = c[(i + 1) % 4], o = (e, k, w) => [e[0] + k[0] * w, e[1] + k[1] * w, e[2] + k[2] * w];
        this.quad(o(p, a, t), o(p, b, t), o(q, b, t2), o(q, a, t2), col, mid, kind);
      }
    }
    // 道・川: 線に沿った帯
    ribbon(path, w, y, color, kind = FLAT, closed = false) {
      const n = path.length, col = rgb(color), side = path.map((_, i) => {
        const a = path[closed ? (i - 1 + n) % n : Math.max(0, i - 1)], b = path[closed ? (i + 1) % n : Math.min(n - 1, i + 1)];
        const l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
        return [(-(b[1] - a[1]) / l) * w / 2, ((b[0] - a[0]) / l) * w / 2];
      });
      for (let i = 0; i < n - (closed ? 0 : 1); i++) {
        const j = (i + 1) % n, p = path[i], q = path[j], s = side[i], t = side[j];
        const A = [p[0] + s[0], y, p[1] + s[1]], B = [p[0] - s[0], y, p[1] - s[1]], C = [q[0] - t[0], y, q[1] - t[1]], D = [q[0] + t[0], y, q[1] + t[1]];
        this.tri(A, B, C, [0, 1, 0], col, kind); this.tri(A, C, D, [0, 1, 0], col, kind);
      }
    }
    // 高架（線路・高速道路）
    viaduct(path, w, y, color, closed = false, gap = 5) {
      const n = path.length, dy = 0.35;
      this.ribbon(path, w, y, color, FLAT, closed);
      for (let i = 0; i < n - (closed ? 0 : 1); i++) {
        const p = path[i], q = path[(i + 1) % n], l = Math.hypot(q[0] - p[0], q[1] - p[1]) || 1, s = [(-(q[1] - p[1]) / l) * w / 2, ((q[0] - p[0]) / l) * w / 2];
        for (const k of [1, -1]) this.tri2(p, q, s, k, y - dy, y + 0.12, shade(color, 0.82));
      }
      let run = gap;
      for (let i = 1; i < n; i++) { run += Math.hypot(path[i][0] - path[i - 1][0], path[i][1] - path[i - 1][1]); if (run >= gap && Math.hypot(...path[i]) < R - 1) { run = 0; this.box(path[i][0], path[i][1], 0.4, 0.4, 0, y - dy, shade(color, 0.78)); } }
    }
    tri2(p, q, s, k, y0, y1, col) {
      const n = norm([s[0] * k, 0, s[1] * k]), a = [p[0] + s[0] * k, y0, p[1] + s[1] * k], b = [q[0] + s[0] * k, y0, q[1] + s[1] * k], c = [b[0], y1, b[2]], d = [a[0], y1, a[2]];
      this.tri(a, b, c, n, col, FLAT); this.tri(a, c, d, n, col, FLAT);
    }
    tree(x, z, size, color, kind = "round") {
      const r = this.rng() * TAU, h = size;
      if (kind === "acacia") {
        this.beam([x, 0, z], [x + 0.15, h * 0.75, z], 0.16 * size, "#8a6a4a", 0.1 * size);
        this.beam([x, h * 0.4, z], [x + 0.6 * size, h * 0.78, z + 0.2], 0.09 * size, "#8a6a4a");
        this.prism(ring(x + 0.1, z, 1.05 * size, 8, r), h * 0.74, h * 0.98, color, { s: 0.72 });
        return;
      }
      this.box(x, z, 0.14 * size, 0.14 * size, 0, h * 0.35, "#94745a");
      if (kind === "cone") { this.prism(ring(x, z, 0.42 * size, 6, r), h * 0.25, h * 1.25, color, { s: 0 }); return; }
      this.prism(ring(x, z, 0.34 * size, 6, r), h * 0.28, h * 0.6, color, { s: 1.35 });
      this.prism(ring(x, z, 0.46 * size, 6, r), h * 0.6, h * 1.02, shade(color, 1.05), { s: 0.5 });
    }
  }

  /* ---------- 街づくりの共通部分 ---------- */
  function startCity(seed, { ground, edge, under }) {
    const rng = makeRng(seed), m = new Mesh(rng);
    m.flat(ring(0, 0, R, 72), 0, ground, PLAIN);
    m.prism(ring(0, 0, R, 72).reverse(), -1.6, 0, edge, { s: 1, top: ground });
    m.prism(ring(0, 0, R - 0.6, 72), -5, -1.6, under);
    return { rng, m, blocks: [], movers: [], labels: [] };
  }
  const pick = (rng, a) => a[Math.floor(rng() * a.length)];
  // 碁盤の目に区画を並べ、川・公園・名所にかからない所だけ建物を建てる
  function fillBlocks(city, { size, gap, rot = 0, plate, blocked, build }) {
    const c = Math.cos(rot), s = Math.sin(rot), n = Math.ceil(R / size) + 1;
    for (let i = -n; i <= n; i++) for (let j = -n; j <= n; j++) {
      const x = (i * c - j * s) * size, z = (i * s + j * c) * size, half = size * 0.62;
      if (Math.hypot(x, z) > R - half - 0.6 || blocked(x, z, half)) continue;
      const w = size - gap, col = typeof plate === "function" ? plate(x, z) : plate;
      if (col) city.m.box(x, z, w, w, 0, 0.14, col, { rot });
      build(x, z, w, rot);
    }
  }
  function scatter(city, n, zone, blocked, make) {
    for (let k = 0, tries = 0; k < n && tries < n * 12; tries++) {
      const [x, z] = zone();
      if (Math.hypot(x, z) > R - 1.5 || blocked(x, z)) continue;
      make(x, z); k++;
    }
  }
  const discZone = (rng, x, z, r) => () => { const a = rng() * TAU, d = r * Math.sqrt(rng()); return [x + d * Math.cos(a), z + d * Math.sin(a)]; };
  const car = (color, long = 1) => { const m = new Mesh(makeRng(1)); m.box(0, 0, 1.1 * long, 0.55, 0.08, 0.38, color); m.box(-0.05, 0, 0.62 * long, 0.48, 0.38, 0.64, "#e9f3f7"); m.box(0.56 * long, 0, 0.04, 0.4, 0.18, 0.3, "#fff2c0", { kind: LAMP }); return m; };
  const trainCar = (body, stripe) => { const m = new Mesh(makeRng(2)); m.box(0, 0, 2.5, 0.8, 0.1, 0.98, body, { top: "#c3cdd2" }); m.box(0, 0, 2.52, 0.83, 0.3, 0.46, stripe); m.box(0, 0, 2.2, 0.83, 0.58, 0.8, "#ffe9a8", { kind: LAMP }); return m; };
  const boat = () => { const m = new Mesh(makeRng(3)); m.prism([[-1.5, -0.45], [1, -0.45], [1.8, 0], [1, 0.45], [-1.5, 0.45]], 0.05, 0.4, "#ffffff"); m.box(-0.3, 0, 1.7, 0.6, 0.4, 0.75, "#ffe9a8", { kind: LAMP, top: "#8fb8c9" }); return m; };
  const run = (city, track, mesh, n, speed, { side = 0, cars = 1, pitch = 2.65 } = {}) => {
    for (let i = 0; i < n; i++) for (let k = 0; k < cars; k++) city.movers.push({ mesh: Array.isArray(mesh) ? mesh[(i + k) % mesh.length] : mesh, track, speed, side, start: (i / n) * track.len - Math.sign(speed) * k * pitch });
  };
  const label = (city, x, y, z, ja, en, dja, den) => city.labels.push({ p: [x, y, z], ja, en, dja, den });

  /* ---------- 名所の形（ミニチュアと実際の建物の両方で使う） ---------- */
  const tokyoTower = (m, x, z, h, w, red, white) => {
      const prof = (t) => w * Math.pow(1 - t, 1.9) + 0.22, N = 9;
      for (let i = 0; i < N; i++) {
        const a = (i / N), b = (i + 1) / N, A = prof(a), B = prof(b), col = i % 2 && i > 3 ? white : red, th = 0.42 - a * 0.26;
        const ca = rect(x, z, A * 2, A * 2, 0.3), cb = rect(x, z, B * 2, B * 2, 0.3);
        for (let k = 0; k < 4; k++) {
          const q = (k + 1) % 4, P = (c, y) => [c[0], y * h * 0.82, c[1]];
          m.beam(P(ca[k], a), P(cb[k], b), th, col, th * 0.92);
          if (i) m.beam(P(ca[k], a), P(ca[q], a), th * 0.7, col);
          m.beam(P(ca[k], a), P(cb[q], b), th * 0.5, col); m.beam(P(ca[q], a), P(cb[k], b), th * 0.5, col);
        }
      }
      m.box(x, z, prof(0.42) * 2.6, prof(0.42) * 2.6, h * 0.35, h * 0.41, "#f7f4ec", { rot: 0.3, kind: LAMP }); m.box(x, z, 1.1, 1.1, h * 0.66, h * 0.7, "#f7f4ec", { rot: 0.3, kind: LAMP });
      m.beam([x, h * 0.8, z], [x, h, z], 0.22, white, 0.08);
    };
  const eiffelTower = (m, x, z) => { const h = 23, col = "#a9805c", rot = 0.75;
      const prof = (t) => 3.5 * Math.pow(1 - t, 2.3) + 0.16, N = 11, th = (t) => 0.46 * (1 - t) + 0.1;
      for (let i = 0; i < N; i++) { const a = i / N, b = (i + 1) / N, A = rect(x, z, prof(a) * 2, prof(a) * 2, rot), B = rect(x, z, prof(b) * 2, prof(b) * 2, rot), P = (c, t) => [c[0], t * h * 0.94, c[1]];
        for (let k = 0; k < 4; k++) { const q = (k + 1) % 4; m.beam(P(A[k], a), P(B[k], b), th(a), col, th(b));
          if (i < 2) { // 足もとは4本の脚に分かれる
            const mixP = (u, v, t) => [u[0] + (v[0] - u[0]) * t, u[1] + (v[1] - u[1]) * t], t0 = 0.3, A1 = mixP(A[k], A[q], t0), B1 = mixP(B[k], B[q], t0), A2 = mixP(A[q], A[k], t0), B2 = mixP(B[q], B[k], t0);
            m.beam(P(A1, a), P(B1, b), 0.26, col); m.beam(P(A2, a), P(B2, b), 0.26, col); m.beam(P(A[k], a), P(B1, b), 0.15, col); m.beam(P(A[q], a), P(B2, b), 0.15, col); m.beam(P(A1, a), P(B[k], b), 0.15, col); m.beam(P(A2, a), P(B[q], b), 0.15, col);
          } else { m.beam(P(A[k], a), P(A[q], a), th(a) * 0.6, col); m.beam(P(A[k], a), P(B[q], b), th(a) * 0.45, col); m.beam(P(A[q], a), P(B[k], b), th(a) * 0.45, col); } } }
      for (const [t, w] of [[0.19, 5], [0.37, 3]]) m.box(x, z, w, w, t * h * 0.94, t * h * 0.94 + 0.5, "#b98f69", { rot, kind: LAMP });
      for (let k = 0; k < 4; k++) { const A = rect(x, z, prof(0) * 1.7, prof(0) * 1.7, rot), p = A[k], q = A[(k + 1) % 4]; for (let i = 0; i < 8; i++) { const f = (t) => [p[0] + (q[0] - p[0]) * t, 0.6 + 3 * Math.sin(Math.PI * t), p[1] + (q[1] - p[1]) * t]; m.beam(f(i / 8), f((i + 1) / 8), 0.2, col); } }
      m.box(x, z, 0.8, 0.8, h * 0.9, h * 0.93, "#b98f69", { rot, kind: LAMP }); m.beam([x, h * 0.92, z], [x, h + 0.6, z], 0.2, col, 0.06); };
  const arcDeTriomphe = (m, x, z) => { const rot = 0.485, c = Math.cos(rot), s = Math.sin(rot), at = (a, b) => [x + a * c - b * s, z + a * s + b * c]; for (const k of [-1, 1]) m.box(...at(0, k * 1.15), 1.7, 1, 0, 2.7, "#eee3cd", { rot }); m.box(x, z, 1.7, 3.3, 2.7, 4, "#f2e8d4", { rot }); m.box(x, z, 1.95, 3.55, 3.45, 3.62, "#ddd0b6", { rot }); };

  /* ---------- 東京 ---------- */
  function tokyo() {
    const city = startCity(11, { ground: "#d9dcdb", edge: "#a9c08a", under: "#b59a7c" }), { m, rng } = city;
    const bay = [...smooth([[6, 66], [12, 48], [18, 35], [28, 28], [42, 26], [66, 18]]), [80, 80]];
    const inBay = (x, z) => inside(bay, x, z);
    const sumida = smooth([[20, -64], [24, -46], [31, -31], [28, -14], [25, 4], [27, 18], [30, 32]]);
    const isle = ring(33.5, 42.5, 7.2, 14, 0.4, 4.6);
    const loop = smooth([[17, 5], [16, -13], [13, -28], [-6, -37], [-25, -31], [-26, -8], [-22, 20], [-9, 35], [6, 31], [14, 19]], true, 6);
    const chuo = [[17, 3], [8, -13], [-10, -14], [-25, -8], [-60, -12]];
    const fuji = [-49, 20];
    m.flat(bay, 0.05, "#8fc4e6", WATER, [56, 56]);
    m.ribbon(sumida, 4.2, 0.06, "#8fc4e6", WATER);
    m.prism(isle, 0, 0.35, "#cfe0b4");
    // 皇居: 堀と森
    m.flat(ring(-1, 0, 10, 28), 0.05, "#8fc4e6", WATER); m.prism(ring(-1, 0, 8.2, 28), 0, 0.5, "#a8cf94");
    m.box(-2, -1, 3.4, 3, 0.5, 1.3, "#b9b7ae", { s: 0.86 }); m.box(-2, -1, 2.5, 2.1, 1.3, 2.1, "#fbfaf5"); m.gable(-2, -1, 3.2, 2.8, 2.1, 0.9, "#6f8b8a"); m.box(-2, -1, 1.5, 1.2, 2.5, 3.4, "#fbfaf5"); m.gable(-2, -1, 2.1, 1.9, 3.4, 0.8, "#6f8b8a");
    // 明治神宮の森と鳥居
    m.prism(ring(-33, 10, 6.4, 20), 0, 0.2, "#9cc58a");
    for (const s of [-1, 1]) m.beam([-29.5 + s * 1, 0.2, 14], [-29.5 + s * 0.85, 2.6, 14], 0.3, "#d9694f"); m.box(-29.5, 14, 3.4, 0.45, 2.5, 2.85, "#d9694f"); m.box(-29.5, 14, 2.4, 0.3, 1.9, 2.1, "#d9694f");
    // 富士山（遠くに見える山を、台の端に小さく置く）
    m.prism(ring(...fuji, 9, 20), 0, 6.4, "#8fa9c6", { s: 0.42 }); m.prism(ring(...fuji, 3.78, 20), 6.4, 9, "#ffffff", { s: 0.42 });
    // 線路
    m.viaduct(loop, 1.5, 1.5, "#c8ccce", true); m.viaduct(smooth(chuo), 1.2, 1.5, "#c8ccce");
    const ring1 = makeTrack(loop, true, 1.5);
    run(city, ring1, trainCar("#dfe5e6", "#8bc53f"), 3, 5, { cars: 4, side: 0 });
    run(city, makeTrack(smooth(chuo), false, 1.5), trainCar("#dfe5e6", "#f2843c"), 1, 5.5, { cars: 4 });

    // 東京タワー
    tokyoTower(m, 2, 21, 19, 3.1, "#ee6a45", "#fbf7f0");
    // 東京スカイツリー
    const sk = [39, -25];
    for (let i = 0; i < 10; i++) { const r0 = 2.1 - i * 0.13, r1 = 2.1 - (i + 1) * 0.13, y0 = i * 2.1, y1 = y0 + 2.1; for (let k = 0; k < 6; k++) { const a = (k / 6) * TAU, b = ((k + 1) / 6) * TAU, P = (r, t, y) => [sk[0] + r * Math.cos(t), y, sk[1] + r * Math.sin(t)]; m.beam(P(r0, a, y0), P(r1, a, y1), 0.2, "#eef3f6"); m.beam(P(r0, a, y0), P(r1, b, y1), 0.12, "#dfe8ee"); m.beam(P(r1, a, y1), P(r1, b, y1), 0.12, "#dfe8ee"); } }
    m.cyl(...sk, 0.75, 0, 27, "#e3ebf0", { s: 0.7 }); m.prism(ring(...sk, 1.1, 16), 19.6, 20.6, "#dfe8ee", { s: 2 }); m.cyl(...sk, 2.2, 20.6, 21.6, "#bfe6f5", { n: 16, kind: LAMP }); m.prism(ring(...sk, 0.9, 16), 24.6, 25.2, "#dfe8ee", { s: 1.7 }); m.cyl(...sk, 1.5, 25.2, 25.9, "#bfe6f5", { n: 16, kind: LAMP }); m.beam([sk[0], 25.9, sk[1]], [sk[0], 33, sk[1]], 0.5, "#eef3f6", 0.12);
    // 浅草寺
    const as = [19, -30.5];
    m.box(as[0], as[1], 4.4, 3.2, 0, 0.4, "#cfc9bd"); m.box(as[0], as[1], 3.6, 2.4, 0.4, 1.7, "#d9583f"); m.gable(as[0], as[1], 5, 3.8, 1.7, 1.5, "#7d8a92");
    for (let i = 0; i < 5; i++) { m.box(as[0] - 4, as[1], 1.5 - i * 0.12, 1.5 - i * 0.12, i * 1.05, i * 1.05 + 0.75, "#d9583f"); m.box(as[0] - 4, as[1], 2.5 - i * 0.2, 2.5 - i * 0.2, i * 1.05 + 0.75, i * 1.05 + 1.05, "#7d8a92", { s: 0.6 }); } m.beam([as[0] - 4, 5.2, as[1]], [as[0] - 4, 6.9, as[1]], 0.16, "#e0b84d");
    // 都庁
    const tc = [-38, -3];
    m.box(tc[0], tc[1], 3, 6, 0, 7, "#c9cfd6", { kind: WINDOW }); for (const s of [-1, 1]) { m.box(tc[0], tc[1] + s * 2, 2.3, 2, 7, 12.2, "#c9cfd6", { kind: WINDOW }); m.prism(rect(tc[0], tc[1] + s * 2, 1.7, 1.7, Math.PI / 4), 12.2, 14, "#d8dde2", { kind: WINDOW }); }
    // 東京駅（赤れんが）
    m.box(13.2, 4, 1.8, 8.4, 0, 1.6, "#c4705a", { kind: HOUSE }); for (const s of [-1, 1]) { m.cyl(13.2, 4 + s * 3.2, 1.2, 1.6, 2, "#c4705a", { n: 8 }); m.dome(13.2, 4 + s * 3.2, 1.25, 2, "#6d7780", { n: 8, steps: 3 }); } m.gable(13.2, 4, 1.9, 4, 1.6, 0.8, "#6d7780", 0);
    // レインボーブリッジ
    const b0 = [14.5, 41], b1 = [28.5, 43], bp = (t) => [b0[0] + (b1[0] - b0[0]) * t, b0[1] + (b1[1] - b0[1]) * t];
    m.viaduct([bp(-0.1), bp(0.5), bp(1.05)], 1.4, 2.2, "#f4f6f7", false, 99);
    for (const t of [0.22, 0.78]) { const p = bp(t); for (const s of [-0.7, 0.7]) m.box(p[0] - s * 0.14, p[1] + s, 0.35, 0.35, 0, 6.2, "#f8fafb"); m.box(p[0], p[1], 0.35, 1.7, 5.5, 5.9, "#f8fafb", { rot: 0.14 }); }
    for (let i = 0; i < 24; i++) { const y = (t) => (t < 0.22 ? 2.3 + 3.8 * Math.pow(t / 0.22, 1.4) : t > 0.78 ? 2.3 + 3.8 * Math.pow((1 - t) / 0.22, 1.4) : 2.7 + 3.4 * Math.pow(Math.abs(t - 0.5) / 0.28, 2)), a = i / 24, b = (i + 1) / 24, P = bp(a), Q = bp(b); m.beam([P[0], y(a), P[1]], [Q[0], y(b), Q[1]], 0.12, "#ffffff", 0.12, LAMP); if (i % 2) m.beam([P[0], 2.2, P[1]], [P[0], y(a), P[1]], 0.06, "#ffffff"); }
    // お台場の観覧車
    const fw = [36.5, 41.5]; for (let i = 0; i < 16; i++) { const a = (i / 16) * TAU, b = ((i + 1) / 16) * TAU, P = (t, r = 2.5) => [fw[0] + r * Math.cos(t), 3.3 + r * Math.sin(t), fw[1]]; m.beam(P(a), P(b), 0.16, "#ff9db0", 0.16, LAMP); m.beam([fw[0], 3.3, fw[1]], P(a), 0.05, "#ffffff"); const p = P(a, 2.7); m.box(p[0], p[2], 0.4, 0.4, p[1] - 0.2, p[1] + 0.2, pick(rng, ["#ffd66b", "#7fd3cb", "#ff9db0", "#8fb8f0"])); } for (const s of [-1, 1]) m.beam([fw[0] + s * 1.4, 0.3, fw[1]], [fw[0], 3.3, fw[1]], 0.2, "#e6ecef");
    m.box(32.6, 44, 3, 1.8, 0.35, 2.6, "#cfd9e4", { kind: WINDOW }); m.box(30.6, 41.4, 1.6, 1.6, 0.35, 3.6, "#e4d9cf", { kind: WINDOW });

    const hubs = [[-37, -4, 9, 13], [14, -2, 8, 11], [-26, 24, 7, 9], [-22, -31, 6, 9], [2, 14, 9, 8], [-3, 36, 6, 9], [18, 14, 7, 8]];
    const blocked = (x, z, r = 0) => Math.hypot(x + 1, z) < 10.4 + r || inBay(x + r * 0.7, z + r * 0.7) || inBay(x, z) || distTo(sumida, x, z) < 2.4 + r || Math.hypot(x + 33, z - 10) < 6.6 + r || Math.hypot(x - 2, z - 21) < 3.4 + r || Math.hypot(x - sk[0], z - sk[1]) < 2.4 + r || Math.hypot(x - as[0] + 1.8, z - as[1]) < 4.3 + r || Math.hypot(x - tc[0], z - tc[1]) < 3.2 + r || (Math.abs(x - 13.2) < 1.2 + r && Math.abs(z - 4) < 4.4 + r) || Math.hypot(x - fuji[0], z - fuji[1]) < 9.4 + r || distTo(loop, x, z, true) < 0.9 + r * 0.72 || distTo(chuo, x, z) < 0.8 + r * 0.72;
    fillBlocks(city, { size: 4.4, gap: 0.9, rot: 0.12, plate: "#ccd1d2", blocked, build(x, z, w, rot) {
      let hub = 0; for (const [hx, hz, hr, hh] of hubs) hub = Math.max(hub, hh * Math.exp(-Math.pow(Math.hypot(x - hx, z - hz) / hr, 2)));
      if (rng() < 0.05) { for (let i = 0; i < 4; i++) m.tree(x + (rng() - 0.5) * w * 0.8, z + (rng() - 0.5) * w * 0.8, 1.2 + rng() * 0.5, rng() < 0.4 ? "#f6bccb" : "#93bf84"); return; }
      if (hub > 3.5) { const h = hub * (0.55 + rng() * 0.6); m.box(x, z, w * 0.72, w * (0.5 + rng() * 0.25), 0.14, h, pick(rng, ["#b8cbdc", "#c8d6df", "#a9bfd2", "#d6d3cc", "#bfcdc9"]), { rot, kind: WINDOW }); if (rng() < 0.5) m.box(x, z, w * 0.3, w * 0.25, h, h + 0.5, "#aab3b8", { rot }); return; }
      const c = Math.cos(rot), s = Math.sin(rot), q = w / 4;
      for (const [a, b] of [[-q, -q], [q, -q], [-q, q], [q, q]]) {
        if (rng() < 0.12) { m.tree(x + a, z + b, 1.1, "#93bf84"); continue; }
        const X = x + a * c - b * s, Z = z + a * s + b * c, h = 0.9 + rng() * 1.5 + hub * 0.7, bw = w * 0.4;
        m.box(X, Z, bw * (0.8 + rng() * 0.3), bw * (0.8 + rng() * 0.3), 0.14, h, pick(rng, ["#efe6da", "#e6e2dc", "#f3ece1", "#dfe3e6", "#ead8ca", "#d9e2dd"]), { rot, kind: h > 2 ? WINDOW : HOUSE });
      }
    } });
    scatter(city, 46, discZone(rng, -1, 0, 7.6), (x, z) => Math.hypot(x + 2, z + 1) < 2.8, (x, z) => m.tree(x, z, 1.3 + rng() * 0.7, rng() < 0.25 ? "#f6bccb" : pick(rng, ["#7fb274", "#8cbd80", "#74a86d"])));
    scatter(city, 42, discZone(rng, -33, 10, 6), (x, z) => Math.hypot(x + 29.5, z - 14) < 2.2, (x, z) => m.tree(x, z, 1.6 + rng() * 0.9, pick(rng, ["#6fa568", "#7fb274", "#649a60"])));
    for (let i = 6; i < sumida.length - 8; i += 1) for (const s of [-1, 1]) m.tree(sumida[i][0] + s * 2.75, sumida[i][1], 1.05, "#f6bccb");
    scatter(city, 12, discZone(rng, 33.5, 42.5, 6.4), (x, z) => !inside(isle, x, z) || Math.hypot(x - 36.5, z - 41.5) < 1.8 || Math.hypot(x - 32.6, z - 44) < 2 || Math.hypot(x - 30.6, z - 41.4) < 1.4, (x, z) => m.tree(x, z, 1.1, "#8cbd80"));
    run(city, makeTrack([[24, -46], [31, -31], [28, -14], [25, 4], [27, 18], [27, 40], [22, 56]], false, 0.05), boat(), 2, 1.2);
    label(city, 2, 20, 21, "東京タワー", "Tokyo Tower", "1958年に完成した高さ333メートルの電波塔。", "A 333 m broadcasting tower completed in 1958.");
    label(city, sk[0], 34, sk[1], "東京スカイツリー", "Tokyo Skytree", "2012年に開業。高さ634メートルで、日本一高い建造物。", "Opened in 2012. At 634 m, the tallest structure in Japan.");
    label(city, as[0], 8, as[1], "浅草寺", "Senso-ji", "都内で最も古いとされるお寺。五重塔が並んで立つ。", "Regarded as Tokyo's oldest temple, with a five-storey pagoda beside it.");
    label(city, -2, 6, -1, "皇居", "Imperial Palace", "江戸城の跡にあり、堀と緑に囲まれている。櫓は、イメージで置いたもの。", "On the site of Edo Castle, ringed by moats. The keep shown is only illustrative.");
    label(city, tc[0], 15, tc[1], "都庁（新宿）", "Tokyo Metropolitan Government", "新宿の高層ビル街にある、2本の塔の庁舎。", "The twin-towered city hall among Shinjuku's skyscrapers.");
    label(city, 21.5, 7.6, 42, "レインボーブリッジ", "Rainbow Bridge", "1993年に開通。芝浦とお台場を結ぶ吊り橋。", "A suspension bridge opened in 1993, linking Shibaura and Odaiba.");
    label(city, fuji[0], 10, fuji[1], "富士山（遠景）", "Mt. Fuji (far away)", "本当は約100キロ西。晴れた日に見える姿を、台の端に置いた。", "Really about 100 km to the west; placed here as the view on a clear day.");
    return city;
  }

  /* ---------- パリ ---------- */
  function paris() {
    const city = startCity(23, { ground: "#e3ddd2", edge: "#b3c795", under: "#c2a888" }), { m, rng } = city;
    const seine = smooth([[54, 50], [40, 31], [26, 17], [12, 6], [0, 0], [-12, -5.5], [-22, -5], [-29, 3], [-34, 16], [-44, 27], [-66, 30]]);
    const W = 4.4, cite = [11.5, 5.7], citeRot = 0.72;
    const eif = [-20.5, 6], arc = [-29, -22], conc = [-10, -12], louvre = [4, -7.5], sacre = [9, -39], inval = [-9, 9], pan = [15, 22], defense = [-46, -34], luxe = [6, 22];
    const ell = (x, z, a, b, rot, n = 24) => ring(0, 0, a, n, 0, b).map(([u, v]) => [x + u * Math.cos(rot) - v * Math.sin(rot), z + u * Math.sin(rot) + v * Math.cos(rot)]);
    m.ribbon(seine, W, 0.05, "#93c1da", WATER); m.flat(ell(...cite, 9.4, 4.9, citeRot), 0.06, "#93c1da", WATER);
    m.prism(ell(...cite, 6.6, 2.4, citeRot), 0, 0.3, "#e9e2d5");
    // 凱旋門と放射状の大通り、シャンゼリゼ
    const avenues = []; for (let i = 0; i < 12; i++) { const a = 0.485 + (i / 12) * TAU; if (i === 0) continue; avenues.push([arc, [arc[0] + 13 * Math.cos(a), arc[1] + 13 * Math.sin(a)]]); }
    const champs = [arc, conc, louvre];
    const south = [[-9, 13], [-4, 26], [2, 44], [6, 62]], east = [[7, -6], [22, -4], [40, 0], [62, 2]], north = [[-1, -12], [4, -26], [8, -34]], pont = [[6, -4], [15, 15], [20, 30], [28, 58]];
    for (const a of avenues) m.ribbon(a, 1.3, 0.04, "#cfcac2"); for (const a of [south, east, north, pont]) m.ribbon(smooth(a), 1.6, 0.04, "#cfcac2"); m.ribbon([arc, conc], 2.6, 0.05, "#c9c4bc"); m.flat(ring(...arc, 3.8, 28), 0.055, "#c9c4bc");
    const roads = [...avenues, [arc, conc], south, east, north, pont];
    for (const [x, z, r] of [[-12, -5.5, -1.2], [-28.5, 2, -0.35], [-1, -0.5, -1.1], [27, 18, -0.7]]) { m.box(x, z, 6.6, 1.3, 0.35, 0.62, "#f0e8da", { rot: r }); for (const k of [-1.4, 1.4]) m.box(x + k * Math.cos(r), z + k * Math.sin(r), 0.5, 1.2, 0, 0.35, "#ddd4c4", { rot: r }); }
    eiffelTower(m, ...eif);
    const mars = rect(-14.6, 12.2, 9.4, 4.6, 0.8); m.prism(mars, 0, 0.12, "#a9cf92"); m.box(-14.6, 12.2, 9.2, 0.7, 0.12, 0.15, "#eadfc8", { rot: 0.8 });
    // トロカデロ（対岸の広場）
    for (let i = 0; i < 9; i++) { const a = 2.5 + i * 0.22; m.box(-31 + 5.4 * Math.cos(a), -2 + 5.4 * Math.sin(a), 1.1, 1.3, 0, 1.7, "#efe5d2", { rot: a, kind: HOUSE }); }
    arcDeTriomphe(m, ...arc);
    // コンコルド広場・チュイルリー・ルーブル
    m.prism(ring(...conc, 3, 20), 0, 0.1, "#ddd6ca"); m.box(...conc, 0.45, 0.45, 0.1, 3.4, "#e7cf9d", { s: 0.6, rot: 0.3 }); m.prism(rect(conc[0], conc[1], 0.27, 0.27, 0.3), 3.4, 3.7, "#e6b94a", { s: 0 });
    const tuil = [(conc[0] + louvre[0]) / 2 + 0.4, (conc[1] + louvre[1]) / 2 + 0.1], tr = Math.atan2(louvre[1] - conc[1], louvre[0] - conc[0]); m.box(...tuil, 5.4, 3.4, 0, 0.13, "#a9cf92", { rot: tr });
    { const c = Math.cos(tr), s = Math.sin(tr), at = (a, b) => [louvre[0] + a * c - b * s, louvre[1] + a * s + b * c]; for (const k of [-1, 1]) { m.box(...at(0.4, k * 2.5), 7, 1.1, 0, 1.9, "#eadcc0", { rot: tr, kind: HOUSE }); m.box(...at(0.4, k * 2.5), 7, 1.1, 1.9, 2.5, "#8d9aa8", { rot: tr, s: 0.8 }); } m.box(...at(4.4, 0), 1.2, 6.1, 0, 2, "#eadcc0", { rot: tr, kind: HOUSE }); m.box(...at(4.4, 0), 1.2, 6.1, 2, 2.7, "#8d9aa8", { rot: tr, s: 0.8 }); m.prism(rect(...at(0.6, 0), 1.9, 1.9, tr), 0, 1.35, "#bfe6f2", { s: 0, kind: LAMP }); }
    // ノートルダム
    { const r = citeRot, c = Math.cos(r), s = Math.sin(r), at = (a, b) => [cite[0] + (a + 1.8) * c - b * s, cite[1] + (a + 1.8) * s + b * c], st = "#efe6d3"; m.box(...at(0.5, 0), 4.2, 1.4, 0.3, 2.3, st, { rot: r }); const g = at(0.5, 0); m.gable(g[0], g[1], 4.2, 1.5, 2.3, 0.9, "#8292a0", r); m.box(...at(0.9, 0), 1, 2.3, 0.3, 2.2, st, { rot: r }); for (const k of [-0.55, 0.55]) m.box(...at(-1.9, k), 0.95, 0.85, 0.3, 4.1, st, { rot: r }); const f = at(0.9, 0); m.prism(ring(f[0], f[1], 0.28, 6), 3, 6, "#74838f", { s: 0 }); const a2 = at(2.6, 0); m.cyl(a2[0], a2[1], 0.7, 0.3, 2.2, st, { n: 8 });
      for (const k of [-6.2, -4.6]) m.box(...at(k, 0), 1.2, 2, 0.3, 2, "#eadcc0", { rot: r, kind: HOUSE }); }
    // サクレ・クール
    m.prism(ring(...sacre, 8, 24), 0, 1.6, "#a9cf92", { s: 0.72 }); m.prism(ring(...sacre, 5.4, 24), 1.6, 3, "#b8d8a2", { s: 0.68 });
    { const [x, z] = sacre, w = "#fdfbf5"; m.box(x, z, 3.2, 3.6, 3, 5, w); m.cyl(x, z, 1.05, 5, 6.2, w); m.dome(x, z, 1.1, 6.2, w, { h: 2.1 }); m.beam([x, 8.2, z], [x, 9.2, z], 0.24, w, 0.08); for (const [a, b] of [[-1.1, -1.3], [1.1, -1.3], [-1.1, 1.3], [1.1, 1.3]]) { m.cyl(x + a, z + b, 0.45, 5, 5.6, w, { n: 8 }); m.dome(x + a, z + b, 0.48, 5.6, w, { h: 0.95, n: 8, steps: 3 }); } for (let i = 0; i < 6; i++) m.box(x, z + 3 + i * 0.6, 1.6, 0.6, 0, 3 - i * 0.48, "#efe8da"); }
    // オペラ座・アンヴァリッド・パンテオン・モンパルナス
    m.box(-2, -21, 4, 5, 0, 2.3, "#eadcc0", { kind: HOUSE }); m.dome(-2, -21, 1.6, 2.3, "#8fc0ae", { h: 1.2 }); m.gable(-2, -22.4, 4, 2, 2.3, 1.2, "#8fc0ae");
    m.box(...inval, 5, 3, 0, 1.8, "#eadcc0", { kind: HOUSE }); m.cyl(...inval, 1.1, 1.8, 3.3, "#efe6d3"); m.dome(...inval, 1.15, 3.3, "#e6b94a", { h: 1.6 }); m.beam([inval[0], 4.8, inval[1]], [inval[0], 6.3, inval[1]], 0.26, "#e6b94a", 0.06);
    m.box(...pan, 3.4, 3.4, 0, 1.9, "#efe6d3"); m.cyl(...pan, 1.2, 1.9, 3.2, "#efe6d3"); m.dome(...pan, 1.25, 3.2, "#a9b4bd", { h: 1.3 });
    m.box(-4.5, 33, 2.6, 1.7, 0, 9.5, "#7c7469", { kind: WINDOW, rot: 0.2 });
    // ラ・デファンス
    { const [x, z] = defense; for (const k of [-1, 1]) m.box(x + k * 1.5, z - k * 1.2, 1, 3, 0, 5.4, "#f3f4f2", { rot: 0.485 + Math.PI / 2 - 0.4, kind: WINDOW }); m.box(x, z, 4.8, 3, 4.6, 5.6, "#f3f4f2", { rot: -0.67 }); for (const [a, b, h] of [[5, -2, 9], [7, 2, 7], [2.5, 5, 8], [-3.5, 5, 6.5], [8, 6, 10], [4, 9, 7.5]]) m.box(x + a, z + b, 2, 2, 0, h, pick(rng, ["#a9bfd2", "#b8cbdc", "#93abc0"]), { kind: WINDOW, rot: 0.5 }); }

    const parks = [[-49, 2, 9.5, 60], [49, 15, 8.5, 46], [luxe[0], luxe[1], 4.6, 26], [30, -31, 5, 24], [6, 50, 4.5, 20]];
    for (const [x, z, r] of parks) m.prism(ring(x, z, r, 26), 0, 0.14, "#a9cf92");
    m.flat(ring(-50, 3, 2.6, 16, 0, 1.4), 0.17, "#93c1da", WATER); m.flat(ring(49, 16, 2.4, 16, 0, 1.5), 0.17, "#93c1da", WATER); m.flat(ring(...luxe, 0.9, 12), 0.17, "#93c1da", WATER);
    const near = (p, x, z, d) => Math.hypot(x - p[0], z - p[1]) < d;
    const blocked = (x, z, r = 0) => distTo(seine, x, z) < W / 2 + 0.5 + r * 0.9 || near(cite, x, z, 7.6 + r) || near(eif, x, z, 4.6 + r) || near([-14.6, 12.2], x, z, 4.6 + r) || near([-32.5, -2.5], x, z, 4.4 + r) || near(arc, x, z, 3.6 + r) || near(conc, x, z, 3 + r) || near(tuil, x, z, 3 + r) || near(louvre, x, z, 4.4 + r) || near([7.5, -6.5], x, z, 2.6 + r) || near(sacre, x, z, 7.8 + r) || near([-2, -21], x, z, 3.1 + r) || near(inval, x, z, 2.8 + r) || near(pan, x, z, 2.3 + r) || near([-4.5, 33], x, z, 1.6 + r) || near([defense[0] + 2.5, defense[1] + 3], x, z, 8 + r) || parks.some((p) => near(p, x, z, p[2] + r)) || roads.some((a) => distTo(a, x, z) < 0.7 + r * 0.8);
    fillBlocks(city, { size: 3.5, gap: 0.62, rot: 0.485, plate: null, blocked, build(x, z, w, rot) {
      // オスマン様式: 高さのそろったクリーム色の建物と、青灰色の屋根
      const h = 1.75 + rng() * 0.45, d = w * (0.78 + rng() * 0.2), col = pick(rng, ["#f1e6d0", "#eee0c6", "#f4ebd9", "#e9dcc3", "#f0e2cf"]);
      if (rng() < 0.06) { m.box(x, z, w, w, 0, 0.12, "#b5d5a0", { rot }); for (let i = 0; i < 3; i++) m.tree(x + (rng() - 0.5) * 2, z + (rng() - 0.5) * 2, 1.1, "#86b579"); return; }
      m.box(x, z, w, d, 0, h, col, { rot, kind: HOUSE }); m.box(x, z, w, d, h, h + 0.55, pick(rng, ["#8b99a8", "#94a1ae", "#8291a1"]), { rot, s: 0.74 });
      if (rng() < 0.6) m.box(x + (rng() - 0.5), z + (rng() - 0.5), 0.22, 0.22, h + 0.3, h + 0.95, "#c98b6b", { rot });
    } });
    for (const [x, z, r, n] of parks) scatter(city, n, discZone(rng, x, z, r - 0.4), (a, b) => Math.hypot(a - x, (b - z) * 1.3) < (n > 40 ? 3 : 1.4), (a, b) => m.tree(a, b, 1.2 + rng() * 0.7, pick(rng, ["#7fb274", "#8cbd80", "#74a86d"])));
    for (let i = 1; i < 12; i++) for (const s of [-1, 1]) { const t = i / 12, dx = conc[0] - arc[0], dz = conc[1] - arc[1], l = Math.hypot(dx, dz); if (t * l < 4 || t * l > l - 3) continue; m.tree(arc[0] + dx * t - (dz / l) * s * 1.75, arc[1] + dz * t + (dx / l) * s * 1.75, 1.15, "#86b579"); }
    for (let i = 0; i < 6; i++) for (const s of [-1, 1]) { const a = (i - 2.5) * 1.6, c = Math.cos(0.8), q = Math.sin(0.8); m.tree(-14.6 + a * c - s * 1.9 * q, 12.2 + a * q + s * 1.9 * c, 1.1, "#7fb274"); }
    for (let i = 0; i < 4; i++) for (const s of [-1, 1]) { const a = (i - 1.5) * 1.3; m.tree(tuil[0] + a * Math.cos(tr) - s * Math.sin(tr) * 1.2, tuil[1] + a * Math.sin(tr) + s * Math.cos(tr) * 1.2, 1, "#86b579"); }
    run(city, makeTrack(smooth([[54, 50], [40, 31], [26, 17], [19, 13.2], [13.8, 12], [9, 8.3], [4.6, 4.2], [-3, -1.6], [-12, -5.5], [-22, -5], [-29, 3], [-34, 16], [-44, 27], [-66, 30]]), false, 0.05), boat(), 3, 1.3);
    const cars = [car("#f4a6a0"), car("#8fb8f0"), car("#ffffff"), car("#ffd66b")];
    run(city, makeTrack([arc, conc], false, 0.06), cars, 4, 2.6, { side: 0.55 }); run(city, makeTrack([conc, arc], false, 0.06), cars, 4, 2.4, { side: 0.55 });
    for (const a of [south, east]) { const p = smooth(a); run(city, makeTrack(p, false, 0.05), cars, 5, 2.4, { side: 0.38 }); run(city, makeTrack([...p].reverse(), false, 0.05), cars, 4, 2.2, { side: 0.38 }); }
    label(city, eif[0], 24.4, eif[1], "エッフェル塔", "Eiffel Tower", "1889年の万国博覧会のために建てられた。高さ330メートル。", "Built for the 1889 World's Fair. 330 m tall.");
    label(city, arc[0], 5.4, arc[1], "凱旋門", "Arc de Triomphe", "1836年に完成。12本の大通りがここから広がる。", "Completed in 1836; twelve avenues radiate from it.");
    label(city, cite[0] + 1, 7, cite[1] + 1, "ノートルダム大聖堂", "Notre-Dame", "シテ島に立つゴシックの聖堂。2019年の火災のあと、2024年12月に再開した。", "The Gothic cathedral on the Île de la Cité, reopened in December 2024 after the 2019 fire.");
    label(city, louvre[0], 4, louvre[1], "ルーブル美術館", "Louvre", "かつての王宮。中庭のガラスのピラミッドは1989年に完成。", "A former royal palace. The glass pyramid in its courtyard dates from 1989.");
    label(city, sacre[0], 10, sacre[1], "サクレ・クール寺院", "Sacré-Cœur", "モンマルトルの丘の上に立つ、白いドームの聖堂。", "The white-domed basilica on top of Montmartre.");
    label(city, inval[0], 7, inval[1], "アンヴァリッド", "Les Invalides", "金色のドームの下に、ナポレオンの墓がある。", "Napoleon's tomb lies beneath its golden dome.");
    label(city, defense[0] + 3, 11, defense[1] + 3, "ラ・デファンス", "La Défense", "市の西にある、高層ビルの集まる業務地区。", "The high-rise business district west of the city.");
    return city;
  }

  /* ---------- ナイロビ ---------- */
  function nairobi() {
    const city = startCity(37, { ground: "#d8cfb4", edge: "#c08a63", under: "#a96f4e" }), { m, rng } = city;
    const river = smooth([[-64, -20], [-40, -15], [-20, -15], [0, -13], [20, -15], [42, -8], [66, -6]]);
    const parkEdge = smooth([[-64, 33], [-34, 31], [-8, 29], [18, 27], [44, 32], [66, 30]]);
    const parkPoly = [...parkEdge, [70, 90], [-70, 90]];
    const express = smooth([[66, 22], [40, 20], [20, 13], [6, 11], [-5, 8.6], [-15.5, -1], [-26, -13], [-44, -24], [-66, -36]]);
    const rail = smooth([[66, 38], [40, 36], [18, 40], [-6, 47], [-30, 66]]);
    const kicc = [2, 4], times = [9.5, -3.5], britam = [-22, 11], uap = [-26, 6.5], uhuru = [-9, 0], karura = [-12, -42];
    m.flat(parkPoly, 0.04, "#dfcf8f", FLAT, [0, 62]);
    m.ribbon(river, 2, 0.06, "#8fbcc4", WATER);
    // ウフル公園
    m.prism(ring(...uhuru, 6, 24), 0, 0.14, "#a8cd86"); m.flat(ring(-9.5, 1, 2.6, 18, 0, 1.6), 0.17, "#8fc4d6", WATER);
    m.prism(ring(...karura, 13, 28), 0, 0.14, "#94bd7c");
    // KICC: 丸い塔と、とがり屋根の円形ホール
    { const [x, z] = kicc, c = "#d8a988"; m.box(x + 1, z, 7, 5, 0, 1, "#cfa183"); m.cyl(x, z, 1.75, 1, 12.6, c, { n: 20, kind: WINDOW }); m.prism(ring(x, z, 1.75, 20), 12.6, 13.3, c, { s: 1.45 }); m.cyl(x, z, 2.55, 13.3, 14.2, "#e6bfa0", { n: 20, kind: LAMP }); m.cyl(x, z, 1.5, 14.2, 14.9, c, { n: 16 }); m.beam([x, 14.9, z], [x, 17, z], 0.16, "#f2ede4", 0.06);
      m.prism(ring(x + 4.2, z + 0.6, 1.5, 14), 0, 1.6, c, { s: 1.25 }); m.prism(ring(x + 4.2, z + 0.6, 2.05, 14), 1.6, 4.6, "#b98465", { s: 0 }); }
    // タイムズタワー
    { const [x, z] = times; m.box(x, z, 2.6, 2.6, 0, 14.5, "#dfe3e2", { kind: WINDOW }); m.box(x, z, 1.2, 2.9, 0, 15.3, "#9fb9c9", { kind: WINDOW }); m.box(x, z, 1.4, 1.4, 15.3, 16.4, "#dfe3e2"); m.beam([x, 16.4, z], [x, 19, z], 0.18, "#f2f2f2", 0.06); }
    // ブリタムタワー: 上にいくほど細い三角の塔
    { const [x, z] = britam; m.prism(rect(x, z, 3.4, 3.4, 0.3), 0, 17, "#b5cfdb", { s: 0.42, kind: WINDOW }); m.prism(rect(x, z, 1.43, 1.43, 0.3), 17, 18.2, "#e9eef0", { s: 0.6 }); m.beam([x, 18, z], [x, 23, z], 0.36, "#eef2f3", 0.08); }
    // UAPオールドミューチュアルタワー
    m.box(...uap, 2.6, 2.2, 0, 14, "#9fc0b2", { kind: WINDOW, rot: 0.2 }); m.box(uap[0] + 0.5, uap[1], 1.4, 2.3, 14, 15.6, "#b7d1c6", { rot: 0.2, kind: WINDOW });
    // 国会議事堂の時計塔・モスク
    m.box(-2.6, 5.6, 2.4, 1.6, 0, 1.3, "#e8dcc4", { kind: HOUSE }); m.box(-2.6, 5.6, 0.8, 0.8, 1.3, 4.2, "#e8dcc4"); m.box(-2.6, 5.6, 0.95, 0.95, 4.2, 4.5, "#7a9a8a");
    m.box(3.5, -5, 2.4, 2, 0, 1.3, "#f4f1e8"); for (const k of [-0.8, 0, 0.8]) m.dome(3.5 + k, -5, k ? 0.42 : 0.6, 1.3, "#dfe7e4", { n: 10, steps: 3 }); for (const k of [-1.3, 1.3]) { m.cyl(3.5 + k, -4, 0.2, 0, 3, "#f4f1e8", { n: 8 }); m.dome(3.5 + k, -4, 0.26, 3, "#dfe7e4", { n: 8, steps: 2 }); }
    // 高速道路と鉄道（国立公園の中を高架で通る）
    m.viaduct(express, 2, 2, "#d5d3cc"); m.viaduct(rail, 1, 2.6, "#d9d6cd", false, 4);
    const bus = (a, b) => { const q = new Mesh(makeRng(4)); q.box(0, 0, 1.7, 0.7, 0.1, 0.95, a); q.box(0, 0, 1.72, 0.72, 0.3, 0.42, b); q.box(-0.05, 0, 1.4, 0.73, 0.58, 0.8, "#dff1f5"); return q; };
    const fleet = [bus("#f28aa0", "#ffe27a"), car("#ffffff"), bus("#7fc7e6", "#ff9d5c"), car("#f4c04f"), bus("#b7e08a", "#e4637c"), car("#a8b5c0")];
    run(city, makeTrack(express, false, 2.02), fleet, 9, 3, { side: 0.5 }); run(city, makeTrack([...express].reverse(), false, 2.02), fleet, 8, 2.8, { side: 0.5 });
    run(city, makeTrack(rail, false, 2.62), trainCar("#f2ece2", "#d9694f"), 1, 5, { cars: 6 });

    const near = (p, x, z, d) => Math.hypot(x - p[0], z - p[1]) < d;
    const blocked = (x, z, r = 0) => inside(parkPoly, x, z + r + 0.6) || distTo(river, x, z) < 1.3 + r * 0.9 || near(uhuru, x, z, 6 + r) || near(karura, x, z, 13 + r) || near([kicc[0] + 1.8, kicc[1]], x, z, 4.5 + r) || near(times, x, z, 1.7 + r) || near(britam, x, z, 2.2 + r) || near(uap, x, z, 1.8 + r) || near([-2.6, 5.6], x, z, 1.4 + r) || near([3.5, -5], x, z, 1.8 + r) || distTo(express, x, z) < 1 + r * 0.8;
    const roof = ["#d98b6c", "#c97d63", "#e0a07c", "#8fb0a8", "#b9c3c4", "#d6a35f"];
    fillBlocks(city, { size: 4.2, gap: 0.95, rot: -0.1, plate: (x, z) => (Math.hypot(x - 5, z) < 13 ? "#cbc7bb" : "#bcd09a"), blocked, build(x, z, w, rot) {
      const cbd = 9.5 * Math.exp(-Math.pow(Math.hypot(x - 5, z - 1) / 9, 2)), hill = 8 * Math.exp(-Math.pow(Math.hypot(x + 23, z - 11) / 6, 2)), west = 7 * Math.exp(-Math.pow(Math.hypot(x + 27, z + 25) / 7, 2)), t = Math.max(cbd, hill, west);
      if (t > 2.4) { const h = 1.4 + t * (0.5 + rng() * 0.6); m.box(x, z, w * 0.75, w * (0.55 + rng() * 0.2), 0.14, h, pick(rng, ["#e6dcc8", "#c8d6dc", "#d9cfc0", "#b8cfd4", "#e3c9b2", "#ece7db"]), { rot, kind: WINDOW }); m.tree(x + w * 0.42, z + w * 0.4, 0.95, "#86b06c"); return; }
      const leafy = z < -8, dense = x > 14, k = dense ? 4 : leafy ? 2 : 3, c = Math.cos(rot), s = Math.sin(rot), q = w / 4;
      [[-q, -q], [q, q], [q, -q], [-q, q]].forEach(([a, b], i) => {
        const X = x + a * c - b * s, Z = z + a * s + b * c;
        if (i >= k || rng() < 0.1) { m.tree(X, Z, 1.2 + rng() * 0.8, rng() < 0.3 ? "#b79bd8" : pick(rng, ["#86b06c", "#79a662", "#97bb78"])); return; }
        if (dense && rng() < 0.45) { m.box(X, Z, w * 0.42, w * 0.38, 0.14, 1.6 + rng() * 1.4, pick(rng, ["#e9d9bf", "#dccfb9", "#e6c7ac"]), { rot, kind: HOUSE }); return; }
        const r2 = rot + (rng() < 0.5 ? 0 : Math.PI / 2); m.box(X, Z, w * 0.36, w * 0.28, 0.14, 0.75, pick(rng, ["#f3e9d8", "#efe0cc", "#f6f0e4"]), { rot: r2, kind: HOUSE }); m.gable(X, Z, w * 0.42, w * 0.36, 0.75, 0.5, pick(rng, roof), r2);
      });
    } });
    scatter(city, 120, discZone(rng, ...karura, 12.6), () => false, (x, z) => m.tree(x, z, 1.6 + rng() * 1, pick(rng, ["#6d9f5e", "#7dac69", "#5f9257"])));
    scatter(city, 22, discZone(rng, ...uhuru, 5.6), (x, z) => Math.hypot(x + 9.5, (z - 1) * 1.4) < 3.2 || distTo(express, x, z) < 1.8, (x, z) => m.tree(x, z, 1.2 + rng() * 0.5, rng() < 0.4 ? "#b79bd8" : "#86b06c"));
    // 国立公園: アカシアの木と動物
    const wild = () => [(rng() - 0.5) * 100, 33 + rng() * 26], spot = [], clear = (x, z) => !inside(parkPoly, x, z - 2) || distTo(rail, x, z) < 2.2 || spot.some((p) => Math.hypot(p[0] - x, p[1] - z) < 3);
    const pond = [-20, 40]; m.flat(ring(...pond, 4, 18, 0, 2.2), 0.07, "#8fbcc4", WATER); spot.push(pond, [pond[0] - 3, pond[1]], [pond[0] + 3, pond[1]]);
    scatter(city, 34, wild, clear, (x, z) => { spot.push([x, z]); m.tree(x, z, 1.25 + rng() * 0.5, pick(rng, ["#93ad62", "#86a35a", "#a2b96f"]), "acacia"); });
    const giraffe = (x, z, r) => { const c = Math.cos(r), s = Math.sin(r), P = (a, y, b = 0) => [x + (a * c - b * s) * 1.25, y * 1.25, z + (a * s + b * c) * 1.25], col = "#e8b765"; for (const [a, b] of [[-0.4, -0.16], [-0.4, 0.16], [0.4, -0.16], [0.4, 0.16]]) m.beam(P(a, 0, b), P(a, 1.15, b), 0.11, "#dca957"); m.beam(P(-0.55, 1.3), P(0.55, 1.5), 0.42, col); m.beam(P(0.5, 1.5), P(0.95, 2.9), 0.24, col, 0.16); m.beam(P(0.88, 2.95), P(1.3, 2.8), 0.22, "#d9a04f", 0.14); for (const [a, y] of [[-0.35, 1.56], [0, 1.63], [0.3, 1.69]]) m.beam(P(a - 0.08, y), P(a + 0.08, y + 0.02), 0.2, "#b57a3e"); };
    const zebra = (x, z, r) => { const c = Math.cos(r), s = Math.sin(r), P = (a, y, b = 0) => [x + a * c - b * s, y, z + a * s + b * c]; for (const [a, b] of [[-0.32, -0.12], [-0.32, 0.12], [0.32, -0.12], [0.32, 0.12]]) m.beam(P(a, 0, b), P(a, 0.5, b), 0.09, "#f4f2ee"); for (let i = 0; i < 6; i++) m.beam(P(-0.48 + i * 0.16, 0.65), P(-0.32 + i * 0.16, 0.65), 0.32, i % 2 ? "#4a4650" : "#f8f6f2"); m.beam(P(0.42, 0.75), P(0.68, 1.12), 0.18, "#f8f6f2"); m.beam(P(0.62, 1.12), P(0.9, 1), 0.17, "#4a4650"); };
    const elephant = (x, z, r, k = 1) => { const c = Math.cos(r), s = Math.sin(r), P = (a, y, b = 0) => [x + (a * c - b * s) * k, y * k, z + (a * s + b * c) * k], col = "#a5aab2"; for (const [a, b] of [[-0.55, -0.3], [-0.55, 0.3], [0.5, -0.3], [0.5, 0.3]]) m.beam(P(a, 0, b), P(a, 0.8, b), 0.3 * k, col); m.beam(P(-0.85, 1.25), P(0.75, 1.3), 1 * k, col); m.beam(P(0.7, 1.45), P(1.4, 1.4), 0.75 * k, "#adb2ba", 0.55 * k); m.beam(P(1.35, 1.3), P(1.65, 0.3), 0.26 * k, col, 0.14 * k); for (const b of [-0.5, 0.5]) m.beam(P(0.85, 1.75, b), P(0.75, 1.05, b * 1.15), 0.3 * k, "#b9bec5"); };
    [[-6, 37, 0.4], [-3, 39.5, 2.6], [25, 46, 3.6], [28, 44, 0.8]].forEach((a) => giraffe(...a)); [[6, 35, 0.2], [8.2, 36.6, 0.5], [5, 37.6, 2.9], [10.5, 34.6, 3.3], [-32, 45, 1]].forEach((a) => zebra(...a)); [[-14.5, 43, 2.8, 1], [-12, 45.2, 2.9, 0.65], [-24, 44.5, 5, 1]].forEach((a) => elephant(...a));
    label(city, kicc[0], 17.6, kicc[1], "ケニヤッタ国際会議場（KICC）", "KICC", "1973年に完成。丸い塔と、とがり屋根のホールが街の目印。", "Completed in 1973; its round tower and cone-roofed hall are the city's emblem.");
    label(city, times[0], 19.6, times[1], "タイムズタワー", "Times Tower", "2000年ごろに完成した、高さ約140メートルのビル。", "A tower of about 140 m, completed around 2000.");
    label(city, britam[0], 23.6, britam[1], "ブリタムタワー", "Britam Tower", "アッパーヒル地区に立つ、高さ約200メートルのビル。", "A tower of about 200 m in the Upper Hill district.");
    label(city, uhuru[0], 3.4, uhuru[1], "ウフル公園", "Uhuru Park", "「ウフル」はスワヒリ語で自由という意味。街の中心にある公園。", "The park in the city centre; \"uhuru\" is Swahili for freedom.");
    label(city, karura[0], 4.6, karura[1], "カルラの森", "Karura Forest", "街の北に広がる森。散歩道や滝がある。", "A forest on the north side of the city, with trails and a waterfall.");
    label(city, 6, 4.4, 42, "ナイロビ国立公園", "Nairobi National Park", "1946年にできた、市街地のすぐ隣にある国立公園。キリンやシマウマがいる（ゾウは、近くの保護施設にちなんで置いた）。", "Founded in 1946, right beside the city, with giraffes and zebras. (The elephants are a nod to the nearby orphanage.)");
    return city;
  }

  /* ---------- 実際の建物（OpenStreetMap の形と高さ） ---------- */
  // 建物は数が多いので、1点24バイトの詰めた形で持つ（ふつうの Mesh は48バイト）
  const PQ = 500, UQ = 64;
  class Packed {
    constructor() { this.n = 0; this.grow(1 << 17); }
    grow(cap) { const b = new ArrayBuffer(cap * 24); if (this.i8) new Uint8Array(b).set(new Uint8Array(this.i8.buffer)); this.cap = cap; this.i16 = new Int16Array(b); this.i8 = new Int8Array(b); this.u8 = new Uint8Array(b); }
    pt(x, y, z, n, col, u = 0, v = 0, kind = PLAIN) {
      if (this.n === this.cap) this.grow(this.cap * 2);
      const s = this.n * 12, b = this.n * 24; this.n++;
      this.i16[s] = Math.round(x * PQ); this.i16[s + 1] = Math.round(y * PQ); this.i16[s + 2] = Math.round(z * PQ);
      this.i8[b + 8] = Math.round(n[0] * 127); this.i8[b + 9] = Math.round(n[1] * 127); this.i8[b + 10] = Math.round(n[2] * 127);
      this.u8[b + 12] = Math.min(255, col[0] * 255); this.u8[b + 13] = Math.min(255, col[1] * 255); this.u8[b + 14] = Math.min(255, col[2] * 255);
      this.i16[s + 8] = Math.round(u * UQ); this.i16[s + 9] = Math.round(v * UQ); this.i16[s + 10] = kind;
    }
    data() { return new Uint8Array(this.i8.buffer, 0, this.n * 24); }
    wall(a, b, y0, y1, col, u, scale, kind) {
      const dx = b[0] - a[0], dz = b[1] - a[1], w = Math.hypot(dx, dz); if (w < 1e-4) return u;
      const n = [dz / w, 0, -dx / w], u1 = u + w * scale[0], h = (y1 - y0) * scale[1];
      this.pt(a[0], y0, a[1], n, col, u, 0, kind); this.pt(b[0], y0, b[1], n, col, u1, 0, kind); this.pt(b[0], y1, b[1], n, col, u1, h, kind);
      this.pt(a[0], y0, a[1], n, col, u, 0, kind); this.pt(b[0], y1, b[1], n, col, u1, h, kind); this.pt(a[0], y1, a[1], n, col, u, h, kind);
      return u1;
    }
    face(tris, y, col, kind = PLAIN) { for (const p of tris) this.pt(p[0], y, p[1], [0, 1, 0], col, 0, 0, kind); }
    quad(a, b, c, d, col) {   // 専用の形の面（向きは上・外を優先）
      let n = cross(sub(b, a), sub(c, a)); if (Math.hypot(...n) < 1e-9) n = cross(sub(c, a), sub(d, a)); if (Math.hypot(...n) < 1e-9) return;
      n = norm(n); if (n[1] < 0) n = n.map((v) => -v);
      for (const p of [a, b, c, a, c, d]) this.pt(p[0], p[1], p[2], n, col);
    }
    bar(a, b, w, col) {   // a から b への細い角材
      const d = norm(sub(b, a)), s = norm(cross(d, Math.abs(d[1]) > 0.9 ? [1, 0, 0] : [0, 1, 0])).map((v) => v * w / 2), t = norm(cross(s, d)).map((v) => v * w / 2);
      const k = [[1, 1], [1, -1], [-1, -1], [-1, 1]].map(([i, j]) => s.map((v, q) => v * i + t[q] * j)), add = (p, q) => p.map((v, i) => v + q[i]);
      for (let i = 0; i < 4; i++) { const p = k[i], q = k[(i + 1) % 4]; this.quad(add(a, p), add(b, p), add(b, q), add(a, q), col); }
    }
    // 面を上の点・上の輪へすぼめる（とがり屋根・ドーム）
    taper(ring0, y0, ring1, y1, col) {
      for (let i = 0; i < ring0.length; i++) {
        const j = (i + 1) % ring0.length, a = [ring0[i][0], y0, ring0[i][1]], b = [ring0[j][0], y0, ring0[j][1]], c = [ring1[j][0], y1, ring1[j][1]], d = [ring1[i][0], y1, ring1[i][1]];
        let n = norm(cross(sub(b, a), sub(d, a))); if (n[1] < 0) n = n.map((v) => -v);
        for (const p of [a, b, c, a, c, d]) this.pt(p[0], p[1], p[2], n, col);
      }
    }
  }
  const area2 = (r) => { let a = 0; for (let i = 0, j = r.length - 1; i < r.length; j = i++) a += r[j][0] * r[i][1] - r[i][0] * r[j][1]; return a; };
  const turnOf = (a, b, c) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
  // 多角形（穴あり）を三角形に分ける。返すのは3点ずつ並べた点の列
  function triangulate(outer, holes = []) {
    let p = outer.slice();
    if (holes.length) {
      const maxX = (h) => h.reduce((m, q, i) => (q[0] > h[m][0] ? i : m), 0);
      const list = holes.map((h) => ({ h, i: maxX(h) })).sort((a, b) => b.h[b.i][0] - a.h[a.i][0]);
      for (const { h, i } of list) {   // 穴を、見える外側の点とつないで1本の輪にする
        const m = h[i], order = p.map((q, k) => [Math.hypot(q[0] - m[0], q[1] - m[1]), k]).sort((a, b) => a[0] - b[0]);
        const hits = (q) => { for (const r of [p, h]) for (let a = 0, b = r.length - 1; a < r.length; b = a++) { const A = r[a], B = r[b]; if (A === q || B === q || A === m || B === m || (A[0] === q[0] && A[1] === q[1]) || (B[0] === q[0] && B[1] === q[1])) continue; if (turnOf(m, q, A) * turnOf(m, q, B) < 0 && turnOf(A, B, m) * turnOf(A, B, q) < 0) return true; } return false; };
        const k = (order.find(([, j]) => !hits(p[j])) || order[0])[1];
        p = [...p.slice(0, k + 1), ...h.slice(i), ...h.slice(0, i + 1), ...p.slice(k)];
      }
    }
    const out = [], n = p.length, prev = p.map((_, i) => (i + n - 1) % n), next = p.map((_, i) => (i + 1) % n);
    let left = n, i = 0, miss = 0;
    while (left > 3) {
      const a = prev[i], c = next[i], A = p[a], B = p[i], C = p[c], t = turnOf(A, B, C); let ear = t > 0;
      if (ear) for (let k = next[c]; k !== a; k = next[k]) { const q = p[k]; if ((q[0] === A[0] && q[1] === A[1]) || (q[0] === B[0] && q[1] === B[1]) || (q[0] === C[0] && q[1] === C[1])) continue; if (turnOf(A, B, q) >= 0 && turnOf(B, C, q) >= 0 && turnOf(C, A, q) >= 0) { ear = false; break; } }
      if (ear || Math.abs(t) < 1e-9 || miss > left) { if (t > 0) out.push(A, B, C); next[a] = c; prev[c] = a; left--; i = c; miss = 0; if (miss > left) break; } else { i = c; miss++; }
    }
    if (turnOf(p[prev[i]], p[i], p[next[i]]) > 0) out.push(p[prev[i]], p[i], p[next[i]]);
    return out;
  }
  // 専用に作った形を、大きさと場所を変えて置く
  const stamp = (m, make, x, z, sx, sy = sx) => { const t = new Mesh(makeRng(5)); make(t); for (let i = 0; i < t.v.length; i += 12) m.v.push(t.v[i] * sx + x, t.v[i + 1] * sy, t.v[i + 2] * sx + z, ...t.v.slice(i + 3, i + 9), t.v[i + 9], t.v[i + 10], t.v[i + 11]); };

  // 作り込んでいない都市の色の型（地域の壁・屋根・地面の色）。どの都市がどの型かは app.js の CITY3D_WORLD にある
  const LOOK = {
    gulf: { ground: "#e8ddc4", edge: "#d6c39a", under: "#c9a679", big: ["#b5cddd", "#c9dbe4", "#e6dccb", "#d5dde0"], small: ["#f3e8d2", "#eeddc0", "#f7f0e2"], roof: ["#dcd6c8", "#d0ccc2", "#e4ddcf"], tall: 28 },
    arid: { ground: "#e0d3b8", edge: "#b9b684", under: "#bd946a", big: ["#dfcfb4", "#d4d3cb", "#e8dac0"], small: ["#ecd9b8", "#e2caa2", "#f2e5cd", "#d9bd96"], roof: ["#d3c4a6", "#c9b998", "#ddd0b6"], tall: 26 },
    sand: { ground: "#e1d6bf", edge: "#b1b985", under: "#bd9569", big: ["#ead9b9", "#dfcda9", "#d2d6d4", "#f0e4cb"], small: ["#efdcb6", "#e6cd9f", "#f4e8cf", "#dfc39a"], roof: ["#cfae8c", "#d8cbb2", "#c3b8a4", "#dcc3a2"], tall: 34 },
    limestone: { ground: "#e2dac8", edge: "#aeb983", under: "#bd986d", big: ["#efe5d0", "#e4d8c0", "#d6dbdb", "#f4edde"], small: ["#f1e3c6", "#ead8b6", "#f6eedb", "#e2cda9"], roof: ["#ddd1ba", "#d2c6b0", "#d9a184", "#e6dcc8"], tall: 36 },
    med: { ground: "#e1d8c7", edge: "#a6ba80", under: "#b98f68", big: ["#ecdabc", "#e6cba8", "#dcd8ce", "#f1e5cf"], small: ["#f0dcb8", "#e9c7a0", "#f4e7ce", "#e5b795", "#eed6c0"], roof: ["#cf8d6c", "#c98263", "#d99e7f", "#c8b5a0"], tall: 42 },
    whitemed: { ground: "#e3dccb", edge: "#a9ba82", under: "#bf986c", big: ["#f1ece0", "#dfe0dc", "#e9dfcc", "#cfd9dd"], small: ["#f9f5ea", "#f3ead8", "#fbf8f1", "#eee0c8", "#e9e6dc"], roof: ["#e2dac9", "#d6cebd", "#cf9a7c", "#e9e2d3"], tall: 34 },
    redroof: { ground: "#dedace", edge: "#9abd80", under: "#b18f6e", big: ["#e8dcc4", "#d8d6ce", "#efe5d2", "#dfcaa9"], small: ["#f1e0bc", "#ead0a6", "#f5ebd6", "#e6c3a2", "#e2e0d2"], roof: ["#c97a5c", "#bd6f53", "#d38c6e", "#c48268"], tall: 44 },
    central: { ground: "#dbd9d0", edge: "#97bb80", under: "#ae8d6e", big: ["#dfd6c4", "#c7d2d8", "#e9e0cf", "#cfd1cd"], small: ["#eee0c4", "#e6d2b0", "#f2e9d8", "#dcc2a4", "#dedcd3"], roof: ["#a87f6e", "#959a9d", "#b48b77", "#a5a39d"], tall: 40 },
    piter: { ground: "#dad8cf", edge: "#9abb82", under: "#ab8b6d", big: ["#efdba6", "#e8cf98", "#f3e8cc", "#dcc7a8"], small: ["#f1dc9f", "#ebc98f", "#f5e8c6", "#e2b596", "#cfe0d2", "#ecd8c4"], roof: ["#95a19b", "#9a8a80", "#87959b", "#a79489"], tall: 45 },
    brick: { ground: "#d9d8d1", edge: "#94bb7d", under: "#a98a6e", big: ["#cfbfae", "#c4d0d8", "#dfd3c2", "#cbb09b"], small: ["#cf9c82", "#dcb399", "#c18a72", "#eadcc6", "#d8a88d", "#e6d3bb"], roof: ["#8f8b8a", "#a8705d", "#9b9a98", "#b27f6a"], tall: 38 },
    stone: { ground: "#d9d7cf", edge: "#8fb87a", under: "#a8896c", big: ["#d3c7b2", "#c6cdd0", "#ddd2bf"], small: ["#d6c7aa", "#c9b897", "#e0d4bc", "#bfae92", "#d9cdb8"], roof: ["#7f868c", "#8b9196", "#969490", "#777f86"], tall: 45 },
    nordic: { ground: "#d9d9d3", edge: "#94b97f", under: "#a88b70", big: ["#e6d9bd", "#d2d8d9", "#eadfc9", "#d9c3a4"], small: ["#f0d79f", "#e9c08c", "#e3a98a", "#f4e8cd", "#d8dfd6", "#eecfae"], roof: ["#7f8d8c", "#b3705a", "#8f9495", "#a37c6b", "#7fa28f"], tall: 44 },
    iceland: { ground: "#d6dad4", edge: "#9cbc86", under: "#8d8078", big: ["#dfe3e3", "#c9d5da", "#ece6d9"], small: ["#f7f5ee", "#e9e2d2", "#dfe9ee", "#f1dfc4", "#e6d0c6"], roof: ["#c0614f", "#5f8f7e", "#5d83a6", "#8b9194", "#d9dcda", "#b5785f"], tall: 28 },
    east: { ground: "#dad8cf", edge: "#9dbb84", under: "#aa8a6c", big: ["#e4dac6", "#cfd6d8", "#ebe2d2", "#d8c9b4"], small: ["#efdfba", "#e6cfa6", "#f2e8d4", "#dcbda0", "#dfe1da"], roof: ["#9ba3a1", "#a98a7a", "#8fa093", "#b3b1aa"], tall: 32 },
    tuff: { ground: "#dfd6c6", edge: "#a8b983", under: "#b58a68", big: ["#e0b9a0", "#d9ab90", "#e8cdb8", "#d5d3cc"], small: ["#e6b89c", "#dba88b", "#efd0b8", "#e9dcc6", "#cf9a80"], roof: ["#b8a497", "#c4b3a4", "#a99a90"], tall: 36 },
    marble: { ground: "#e2dfd5", edge: "#a5bd86", under: "#b8946c", big: ["#f8f6ef", "#eef0ee", "#f3efe4"], small: ["#fbf9f3", "#f1ecdf", "#f6f3ea"], roof: ["#e4e2da", "#d9d8d1", "#d8c58a", "#b9cbd2"], tall: 30 },
    white: { ground: "#d9dbd2", edge: "#94bd7c", under: "#b17d5a", big: ["#eeece4", "#d5dcdf", "#f4f2ea", "#c9d6dc"], small: ["#f3eee2", "#e7ddcb", "#f8f5ec", "#dfd0bd"], roof: ["#d2d3cd", "#c3c6c3", "#dedcd4", "#b9a797"], tall: 24 },
    glass: { ground: "#d8d9d5", edge: "#94bd7f", under: "#a98c70", big: ["#b1c8d8", "#c5d6df", "#a2bace", "#d8d5cb", "#bccfd6"], small: ["#e9dfcf", "#dcc5ac", "#f1eadd", "#cfae97"], roof: ["#bdbfbd", "#cac9c3", "#adb1b1"], tall: 32 },
    namerica: { ground: "#d7d7d3", edge: "#98bb82", under: "#a88b70", big: ["#b6c8d6", "#d6cbba", "#c7d3d9", "#c9ab95", "#a8bccc"], small: ["#d3a68c", "#e2d2bd", "#c2937b", "#ebe2d3"], roof: ["#bab9b5", "#c7c5bf", "#abacaa", "#cfccc4"], tall: 30 },
    latin: { ground: "#dcd7cb", edge: "#95bd7d", under: "#b17d5b", big: ["#e8dfcf", "#cdd7db", "#efe7d9", "#dccbb6"], small: ["#f4dfb6", "#eec7a0", "#f6ecd8", "#d9ddc8", "#efb9a0", "#cfe0e0"], roof: ["#cc8162", "#c4775a", "#c9c5bb", "#d89a7b"], tall: 34 },
    andes: { ground: "#dcd3c2", edge: "#a2b880", under: "#b0785a", big: ["#dfcdb4", "#cdd5d7", "#e8dbc6"], small: ["#e8b896", "#f0d6b0", "#dca182", "#f5e9d3", "#e3c7a6"], roof: ["#c0745a", "#cb866a", "#c5beb1", "#b46b54"], tall: 32 },
    carib: { ground: "#dfd9c8", edge: "#93bf7c", under: "#c49d70", big: ["#eee5d3", "#d3dfe0", "#f3d9b8"], small: ["#f7e0a8", "#f2bfa6", "#bfe0d8", "#f8f0dc", "#f0cfd0", "#c9dcea"], roof: ["#c9c7be", "#c8735a", "#d7d3c8", "#a9b8b5"], tall: 24 },
    africa: { ground: "#dcd2ba", edge: "#a3bb7c", under: "#b0734f", big: ["#e6dcc8", "#c8d6dc", "#d9cfc0", "#ece7db"], small: ["#f3e9d8", "#efdcc2", "#f6f0e4", "#e8d3b6", "#e6c7a4"], roof: ["#c9c5ba", "#d3cdbf", "#c2c2bd"], tin: ["#c98a6c", "#b9bdb9", "#d3a184", "#a9b3b0"], tall: 20 },
    earth: { ground: "#dec9a4", edge: "#b8b27c", under: "#b56f48", big: ["#dcc3a0", "#e6d5b8", "#cfd2cc"], small: ["#dfb98c", "#d2a577", "#e9cda6", "#c79768", "#ecdabb"], roof: ["#cfae86", "#c49e76", "#dbc09c"], tin: ["#c7b299", "#bfc0b9", "#cb9c78"], tall: 22 },
    highland: { ground: "#dbcdb4", edge: "#a6b87c", under: "#b0603f", big: ["#e2cbae", "#d8d2c4"], small: ["#dc9f7e", "#ebc6a2", "#cf8c6c", "#f1ddc0", "#e3b08e"], roof: ["#b7654b", "#c47458", "#a95d46", "#c9a48c"], tall: 28 },
    southasia: { ground: "#dbd2bc", edge: "#98bb7a", under: "#b1845f", big: ["#e3d3be", "#cfd6d8", "#ecdfca"], small: ["#f0dcb8", "#e6bf9a", "#f5ebd6", "#dba98a", "#d6ddd0"], roof: ["#cbc1ae", "#bfb5a2", "#c98a6c", "#d6cdbc"], tall: 28 },
    nepal: { ground: "#dbd0bb", edge: "#9bb97c", under: "#ae7d5a", big: ["#dcc4a8", "#d6d6d0"], small: ["#cf8f70", "#dda684", "#e8caa8", "#c27f62", "#ead9c0", "#dfe0d4"], roof: ["#b9b2a4", "#b5674d", "#c9c2b3", "#c67c5f"], tall: 26 },
    seasia: { ground: "#dcd6c6", edge: "#93bf7b", under: "#b1835f", big: ["#c8d5da", "#e8decc", "#d6dad7"], small: ["#f4e3c4", "#eed0a8", "#f7f1e6", "#dfe3d4", "#ebc4aa"], roof: ["#cc8162", "#c27457", "#c9c4b9", "#d79a7a", "#b3b6b1"], tall: 26 },
    tropic: { ground: "#d9d9cd", edge: "#89bf76", under: "#b28a64", big: ["#cbd9de", "#ebe3d5", "#b9cfd9"], small: ["#f6ecd9", "#efdcc3", "#f9f5ec", "#dbe6e0", "#f0cfb8"], roof: ["#c98a6d", "#cdccc5", "#b9c1be", "#d9a487"], tall: 26 },
    island: { ground: "#dcdac6", edge: "#8cc279", under: "#cbb083", big: ["#e9e6da", "#cfdde0"], small: ["#f8f3e4", "#e6efe8", "#f5e2c4", "#d3e6e6", "#f1d3c4"], roof: ["#a9bdb8", "#cfd1cb", "#c9806a", "#8fb0ae", "#dcd9ce"], tall: 20 },
    china: { ground: "#d9d9d3", edge: "#9abf84", under: "#ad8d6e", big: ["#b8ccd9", "#d3d5cf", "#c5d5dc", "#e0d8ca"], small: ["#e8dccb", "#ddccb8", "#efe7da", "#d3b9a2"], roof: ["#bfc1bd", "#b3b7b6", "#cdcbc3", "#b98873"], tall: 32 },
    korea: { ground: "#dad9d1", edge: "#98bf82", under: "#ae8d6d", big: ["#d5d9d8", "#bccdd7", "#e6e0d5"], small: ["#ece3d6", "#dfd1c0", "#d2ab95", "#f2ece1", "#dfe4e2"], roof: ["#b5c2ae", "#c3c3bc", "#a9b6b8", "#cbb7a6"], tall: 28 },
  };
  const REAL = {
    tokyo: { ground: "#dcdedc", edge: "#a9c08a", under: "#b59a7c", yaw: 0.6, big: ["#b8cbdc", "#c8d6df", "#a9bfd2", "#d6d3cc", "#bfcdc9", "#cbd3dc"], small: ["#efe6da", "#e6e2dc", "#f3ece1", "#dfe3e6", "#ead8ca", "#e9e7e2"], roof: ["#d3d6d6", "#c9cdce", "#dcdcd8", "#c4cbc8"], tall: 24,
      extra: (m, at) => stamp(m, (t) => tokyoTower(t, 0, 0, 19, 3.1, "#ee6a45", "#fbf7f0"), ...at(35.65858, 139.74544), 0.62, 0.81) },
    paris: { ground: "#e6e0d5", edge: "#b3c795", under: "#c2a888", yaw: 0.45, big: ["#f1e6d0", "#eee0c6", "#f4ebd9", "#e9dcc3"], small: ["#f1e6d0", "#eee0c6", "#f4ebd9", "#e9dcc3", "#f0e2cf"], roof: ["#8b99a8", "#94a1ae", "#8291a1", "#9aa5b0"], tall: 40, mansard: true,
      extra: (m, at) => { stamp(m, (t) => eiffelTower(t, 0, 0), ...at(48.85826, 2.2945), 0.72, 0.645); stamp(m, (t) => arcDeTriomphe(t, 0, 0), ...at(48.87379, 2.29504), 0.577); } },
    nairobi: { ground: "#d9d0b8", edge: "#c08a63", under: "#a96f4e", yaw: 0.3, big: ["#e6dcc8", "#c8d6dc", "#d9cfc0", "#b8cfd4", "#e3c9b2", "#ece7db"], small: ["#f3e9d8", "#efe0cc", "#f6f0e4", "#e8dcc6"], roof: ["#c9c5ba", "#d3cdbf", "#c2c2bd"], tin: ["#d98b6c", "#c97d63", "#e0a07c", "#8fb0a8", "#b9c3c4"], tall: 16 },
    beijing: { ground: "#dcd8cd", edge: "#a9c08a", under: "#b08d6e", yaw: 0.2, big: ["#d9d3c6", "#c9d2d8", "#e2dccf", "#cfd6d6"], small: ["#d8d2c8", "#e0d6c8", "#cfc9c0", "#d9b8a6"], roof: ["#b9b5ac", "#c3beb3", "#aeaba5", "#cbc5b8"], tall: 34,
      // 故宮は、赤い壁と黄色い瑠璃瓦の色にする
      zones: [{ box: [39.9070, 116.3856, 39.9229, 116.3966], wall: ["#cf7a64", "#c9705c", "#d68a72"], roof: ["#e6b752", "#dfae48", "#ebc265"] }] },
    bangkok: { ground: "#ded9ca", edge: "#9fc487", under: "#b08e68", yaw: 0.5, big: ["#e9e2d2", "#d3dbe0", "#f0e6d6", "#c9d5d8"], small: ["#f5ead6", "#f0dfc6", "#f7f1e6", "#e6d8c8", "#f1d9cc"], roof: ["#d08a66", "#c97a58", "#cfc9bd", "#c2bfb6", "#dba07a"], tall: 26,
      // ワット・アルンの仏塔は建物として登録されていないので、形を作って置く
      extra: (m, at, P, S) => {
        const [cx, cz] = at(13.74372, 100.48893), ring = (x, z, q) => [[1, 0.4], [0.4, 1], [-0.4, 1], [-1, 0.4], [-1, -0.4], [-0.4, -1], [0.4, -1], [1, -0.4]].map(([a, b]) => [x + a * q * S, z + b * q * S]);
        const spire = (x, z, h, w) => { const st = [[1, 0], [0.92, 0.1], [0.74, 0.12], [0.66, 0.26], [0.48, 0.29], [0.36, 0.48], [0.27, 0.52], [0.21, 0.8], [0.08, 0.9], [0, 1]]; for (let j = 1; j < st.length; j++) P.taper(ring(x, z, w * st[j - 1][0]), h * S * st[j - 1][1], ring(x, z, w * st[j][0]), h * S * st[j][1], rgb(j % 2 ? "#e9e2d3" : "#d6cdbb")); };
        spire(cx, cz, 67, 25); for (const [a, b] of [[1, 1], [1, -1], [-1, 1], [-1, -1]]) spire(cx + a * 32 * S, cz + b * 32 * S, 27, 8);
      } },
    delhi: { ground: "#dbd3bd", edge: "#a7bf83", under: "#b48a66", yaw: 0.15, big: ["#e3d3c0", "#d6cfc4", "#e8ddcc", "#cbd3d6"], small: ["#f2ead9", "#ecdcc6", "#e9cdb4", "#f5efe3"], roof: ["#d2c9b8", "#c8bfae", "#dcd4c4"], tall: 24, zones: [{ box: [28.6122, 77.2287, 28.6136, 77.2303], wall: ["#e2c49c"], roof: ["#e8cfab"], plain: true }] },
    singapore: { ground: "#dadcd6", edge: "#8fc07c", under: "#b0906c", yaw: 0.7, big: ["#b9cfdc", "#c9d9e0", "#a8c2d2", "#dcdcd6", "#c2d2cf"], small: ["#f3e9da", "#efe3d2", "#f7f0e6", "#e6ddd0"], roof: ["#d2d5d2", "#c6cbca", "#cf9274", "#d9dad4"], tall: 30 },
    london: { ground: "#dcdad2", edge: "#9fc08a", under: "#ad8d70", yaw: 0.6, big: ["#d9d0bf", "#c4d0d8", "#e2dac9", "#cfd2d0"], small: ["#e6dcc8", "#d9b99e", "#efe6d6", "#d6c6b0", "#c9a48a"], roof: ["#8d929a", "#989ca2", "#a39a92", "#858b94"], tall: 40 },
    rome: { ground: "#e2d9c6", edge: "#aebf86", under: "#b8906a", yaw: 0.5, big: ["#ecd3ac", "#e8c79c", "#f1dfc0", "#e6bf96"], small: ["#ecd3ac", "#e8c79c", "#f1dfc0", "#e9b991", "#f3e6cf"], roof: ["#d69a76", "#d08f6b", "#dda685", "#cc9576"], tall: 45,
      // コロッセオと、フォロ・ロマーノなどの遺跡は石の色にする
      zones: [{ box: [41.8890, 12.4906, 41.8914, 12.4940], wall: ["#e3cda6"], roof: ["#eddcbd"] }, { box: [41.8868, 12.4838, 41.8938, 12.4905], wall: ["#dcc5a0", "#d3b994", "#e3cfae"], roof: ["#e3d2b3", "#dac7a6"] }] },
    newyork: { ground: "#d6d6d4", edge: "#a3bd8c", under: "#a98d74", yaw: 0.65, big: ["#b7c8d8", "#d8cdbd", "#c5b5a2", "#a9bccd", "#cdd3d6", "#c9a995"], small: ["#cfa58d", "#dcc9b2", "#c08f78", "#e2d6c4"], roof: ["#b9b8b4", "#c6c4be", "#aaaba9", "#cfcdc6"], tall: 30 },
    saopaulo: { ground: "#dcd7cc", edge: "#8fbb7a", under: "#b07a58", yaw: 0.8, big: ["#ece4d6", "#d6dcdf", "#e3d6c6", "#f1ece2", "#c9d3d8"], small: ["#f3e6d3", "#efd9c2", "#f7efe3", "#e9cdb8"], roof: ["#d29a7c", "#cfcbc2", "#c6c3bb", "#d8d3c8"], tall: 80 },
    dubai: { ground: "#e8ddc4", edge: "#d6c39a", under: "#c9a679", yaw: 0.4, big: ["#b5cddd", "#c9dbe4", "#a5c0d3", "#e6dccb", "#d5dde0"], small: ["#f3e8d2", "#eeddc0", "#f7f0e2"], roof: ["#dcd6c8", "#d0ccc2", "#e4ddcf"], tall: 26 },
    cairo: { ground: "#e2d5b8", edge: "#a9b87c", under: "#c09a6a", yaw: 0.5, big: ["#e3d0ae", "#d9c6a6", "#eadcc2", "#cfd2cf"], small: ["#e6d2ae", "#dcc49c", "#efe0c4", "#d8bd98"], roof: ["#d2c2a2", "#c8b896", "#dccdb0"], tall: 30 },
    seoul: { ground: "#dbd9d0", edge: "#a3bf86", under: "#b08e6e", yaw: 0.15, big: ["#c3d0d8", "#dcd8ce", "#b4c7d4", "#e3ded3"], small: ["#ece4d8", "#e0d6c8", "#d8c3b2", "#e6e2da"], roof: ["#b9bcba", "#c9c7bf", "#a9b0b1", "#cfcac0"], tall: 30,
      // 景福宮は、朱色の柱の壁と灰色の瓦の色にする
      zones: [{ box: [37.5759, 126.9742, 37.5835, 126.9797], wall: ["#c98a72", "#bf7f69", "#d39a80"], roof: ["#7f8a8c", "#8a9496", "#75807f"], plain: true }] },
    shanghai: { ground: "#d9d9d3", edge: "#9fc087", under: "#ad8e70", yaw: 0.9, big: ["#b3cad9", "#c6d7df", "#a3bdd0", "#d6d3c9", "#bccdd0"], small: ["#eadfce", "#e2d3bf", "#d8c1ab", "#efe7da"], roof: ["#c3c5c2", "#b8bcbb", "#d0cec6"], tall: 30,
      // 東方明珠塔は、桃色の玉と灰色の柱に近い色にする
      zones: [{ box: [31.24150, 121.49480, 31.24228, 121.49572], wall: ["#cf8ba0", "#c9718c", "#d9b3bd"], roof: ["#d59cac"], plain: true }] },
    hongkong: { ground: "#d6d8d3", edge: "#83b374", under: "#a88a68", yaw: 0.35, big: ["#b5cbd9", "#e0d9cc", "#c7d6dc", "#e8ddd0", "#a9c1cf", "#d9cfc4"], small: ["#efe3d3", "#e6d6c4", "#f3ebdf", "#dccabb"], roof: ["#c9cbc7", "#bcc0bf", "#d5d2ca"], tall: 45 },
    taipei: { ground: "#dadad3", edge: "#8fbd7c", under: "#ac8d6d", yaw: 0.6, big: ["#b7ccda", "#c8d8df", "#a8c0d1", "#d9dad5", "#cfd6d2"], small: ["#e9e1d5", "#dfd5c8", "#f0e9de", "#d6cdc2"], roof: ["#bfc2be", "#cdcac1", "#b3b8b6", "#c99a82"], tall: 26 },
    jakarta: { ground: "#dcd6c6", edge: "#94c07c", under: "#b1845f", yaw: 0.4, big: ["#bdd0da", "#d9dcd9", "#e6ddcd", "#aec6d3"], small: ["#f4e9d8", "#efdcc6", "#f7f1e6", "#e9cfba"], roof: ["#cf8a68", "#c67c5b", "#d99b7a", "#cac5ba"], tall: 24, zones: [{ box: [-6.17570, 106.82688, -6.17512, 106.82746], wall: ["#efebe2"], roof: ["#e2b84f"], plain: true }] },
    manila: { ground: "#dbd6c8", edge: "#97bf80", under: "#b08b66", yaw: 0.45, big: ["#d8dcdb", "#e8dfcf", "#c4d1d6", "#e2d2c0"], small: ["#f0e6d4", "#e9d7c0", "#f5efe3", "#dcc4ae"], roof: ["#c4bfb4", "#c98f74", "#b5b6b1", "#d1cbbf"], tall: 26 },
    hanoi: { ground: "#dcd6c5", edge: "#93bc7b", under: "#b0855f", yaw: 0.55, big: ["#d5dbdb", "#ead9b8", "#c8d4d8", "#eee3cf"], small: ["#f2dfae", "#ecd39b", "#f6ead0", "#e8c9a0", "#dfe0d6"], roof: ["#cb7f60", "#bf7355", "#d6906f", "#c9c3b7"], tall: 26 },
    kualalumpur: { ground: "#d8dad1", edge: "#7fb56e", under: "#b07d58", yaw: 0.75, big: ["#b4ccda", "#cddbe0", "#dcd9d0", "#a6bfd0"], small: ["#f1e8d9", "#eadbc8", "#f6f0e5", "#dfccba"], roof: ["#cb8f73", "#c9cac5", "#bcbfbc", "#d5d2c9"], tall: 30, zones: [{ box: [3.15259, 101.70349, 3.15313, 101.70403], wall: ["#dcd6ca"], roof: ["#cfc8bb"], plain: true }] },
    sydney: { ground: "#d9d8d0", edge: "#93bb7a", under: "#c09a72", yaw: 0.1, big: ["#b9cddb", "#d6d2c6", "#c8d6de", "#a9c1d2", "#e0d3bf"], small: ["#e6d3b5", "#dcc39f", "#efe3d0", "#d3b090"], roof: ["#bfc1be", "#cfccc3", "#b2b7b8", "#c9947a"], tall: 34, zones: [{ box: [-33.85499, 151.20870, -33.85413, 151.20974], wall: ["#d9c6a8"], roof: ["#cbb797"], plain: true }, { box: [-33.85039, 151.21153, -33.84953, 151.21257], wall: ["#d9c6a8"], roof: ["#cbb797"], plain: true }],
      // オペラハウスの貝がらの屋根と、ハーバーブリッジのアーチは、形を作って置く
      extra: (m, at, P, S) => {
        const tile = rgb("#f7f3ea"), glass = rgb("#9db4bf"), steel = rgb("#8d979c");
        const o = at(-33.85678, 151.2153), shell = (x, n, dir, w, h, len, base = 12) => {   // x・n: 開いた口の場所（東・北 m）、dir: 口の向き（北から時計回りの度）
          const a = dir * Math.PI / 180, ux = Math.sin(a), un = Math.cos(a), N = 7, K = 8;
          const pt = (t, q) => { const wd = w * (0.12 + 0.88 * t), up = h * Math.pow(t, 0.8) * (1 - Math.pow(Math.abs(q), 1.7)), f = (t - 1) * len + up * 0.22; return [o[0] + (x + ux * f + un * wd * q) * S, (base + up) * S, o[1] - (n + un * f - ux * wd * q) * S]; };
          for (let i = 0; i < N; i++) for (let j = 0; j < K; j++) P.quad(pt(i / N, j / K * 2 - 1), pt((i + 1) / N, j / K * 2 - 1), pt((i + 1) / N, (j + 1) / K * 2 - 1), pt(i / N, (j + 1) / K * 2 - 1), tile);
          const back = (p) => [p[0] - ux * 3 * S, p[1], p[2] + un * 3 * S], foot = back(pt(1, 0)); foot[1] = base * S;
          for (let j = 0; j < K; j++) P.quad(foot, back(pt(1, j / K * 2 - 1)), back(pt(1, (j + 1) / K * 2 - 1)), foot, glass);
        };
        shell(-29, 44, 0, 21, 34, 30); shell(-29, 20, 0, 25, 53, 40); shell(-30, -8, 0, 21, 38, 34); shell(-31, -62, 180, 20, 28, 30);
        shell(38, 22, 25, 16, 27, 24); shell(29, 3, 25, 19, 42, 32); shell(19, -19, 25, 16, 30, 27); shell(1, -58, 205, 15, 22, 24);
        shell(-54, -72, 15, 9, 13, 14); shell(-60, -94, 195, 9, 12, 14);
        // 橋: 2枚の弓なりの骨組み
        const c = at(-33.85225, 151.21065), A = [-113, -229], B = [121, 223], L2 = Math.hypot(B[0] - A[0], B[1] - A[1]), dx = (B[0] - A[0]) / L2, dn = (B[1] - A[1]) / L2, n2 = 18;
        const at2 = (t, side, y) => [c[0] + (A[0] + dx * L2 * t + dn * side) * S, y * S, c[1] - (A[1] + dn * L2 * t - dx * side) * S], top = (t) => 70 + 64 * (1 - (2 * t - 1) ** 2), low = (t) => 8 + 108 * (1 - (2 * t - 1) ** 2);
        for (const side of [-15, 15]) for (let i = 0; i <= n2; i++) {
          const t = i / n2, u = (i + 1) / n2;
          P.bar(at2(t, side, low(t)), at2(t, side, top(t)), 1.6 * S, steel); if (low(t) > 14) P.bar(at2(t, side, 11), at2(t, side, low(t)), 0.9 * S, steel);
          if (i < n2) { P.bar(at2(t, side, top(t)), at2(u, side, top(u)), 3 * S, steel); P.bar(at2(t, side, low(t)), at2(u, side, low(u)), 3.4 * S, steel); P.bar(at2(t, side, t < 0.5 ? top(t) : low(t)), at2(u, side, t < 0.5 ? low(u) : top(u)), 1.4 * S, steel); }
          if (side > 0) P.bar(at2(t, -15, top(t)), at2(t, 15, top(t)), 1.4 * S, steel);
        }
      } },
    istanbul: { ground: "#ddd5c3", edge: "#a5b985", under: "#b58f6c", yaw: 0.7, big: ["#e6dccb", "#d9d0c0", "#cfd4d3"], small: ["#efe0c8", "#e8cfae", "#f4ead8", "#dfbd9e", "#e3d6c6"], roof: ["#cd8462", "#c47957", "#d79472", "#bf8568"], tall: 40,
      // アヤソフィアは赤みのある壁、ブルーモスクは灰色の石、丸屋根は鉛の色にする
      zones: [{ box: [41.0078, 28.9790, 41.0093, 28.9811], wall: ["#e2ab8f", "#dba285"], roof: ["#8f9ba3", "#98a3aa"], plain: true }, { box: [41.0046, 28.9755, 41.0063, 28.9783], wall: ["#d9d6cd", "#cfccc3"], roof: ["#8d9aa5", "#97a3ad"], plain: true }, { box: [41.0152, 28.9628, 41.0172, 28.9652], wall: ["#ddd8cb", "#d2cdc0"], roof: ["#8d9aa5", "#97a3ad"], plain: true }] },
    moscow: { ground: "#dbd8cf", edge: "#9dbb84", under: "#ab8a6c", yaw: 0.35, big: ["#e6dac3", "#d3d7d8", "#efe3cb", "#d9c8b0"], small: ["#f0dfb8", "#e9cfa2", "#f3e8d2", "#e3b99a", "#dfe0d8"], roof: ["#8fa093", "#9aa3a3", "#a58a7c", "#8b979c"], tall: 34,
      // クレムリンの中は黄色い壁と緑の屋根、赤の広場の北と聖ワシリイは赤れんがの色にする
      zones: [{ box: [55.74406, 37.60454, 55.74514, 37.60646], wall: ["#f6f3ea"], roof: ["#e0b54a"], plain: true }, { box: [55.7519, 37.6222, 55.7532, 37.6240], wall: ["#cf7a62", "#7fa88f", "#e6d3a8", "#c96b58"], roof: ["#5f9c7c", "#d9ad4e", "#c96b58", "#5b87b5"], plain: true }, { box: [55.7549, 37.6168, 55.7560, 37.6187], wall: ["#c9705c", "#c06651"], roof: ["#c9ccc9"] }, { box: [55.7486, 37.6120, 55.7545, 37.6205], wall: ["#f0d58f", "#ecd9a6", "#f3e4bd"], roof: ["#7fa88f", "#8bb199", "#78a088"] }] },
    berlin: { ground: "#dad8d0", edge: "#93b97c", under: "#ad8c6d", yaw: 0.4, big: ["#dad3c5", "#c6d1d7", "#e5dccb", "#cfd0cc"], small: ["#ecdfc6", "#e4d0b2", "#f0e7d6", "#d9bfa4", "#dcdad2"], roof: ["#b98872", "#9a9fa2", "#a8a6a0", "#c0957e"], tall: 36, zones: [{ box: [52.52062, 13.40913, 52.52102, 13.40977], wall: ["#d3d3d0"], roof: ["#c3c5c6"], plain: true }] },
    madrid: { ground: "#e0d6c4", edge: "#a6ba80", under: "#b98d66", yaw: 0.5, big: ["#ecd8b8", "#e6c8a2", "#f0e2cb", "#dcd6ca"], small: ["#efd9b4", "#e8c49a", "#f3e4c8", "#e2b48e", "#f1dcc4"], roof: ["#d3a184", "#ca9679", "#dbae93", "#c9a58d", "#d8b9a0"], tall: 48 },
    vienna: { ground: "#dedad0", edge: "#9abd82", under: "#b18f70", yaw: 0.45, big: ["#e9e0cc", "#d9d8d2", "#f0e7d6", "#e2d3b8"], small: ["#f0e4c6", "#e9d7b0", "#f4ecda", "#e3cda8", "#e6e3da"], roof: ["#a9796a", "#9b8780", "#b38774", "#8f9598"], tall: 44 },
    athens: { ground: "#e2dac8", edge: "#b1b981", under: "#bf9a70", yaw: 0.3, big: ["#ece3d2", "#e0d8c9", "#f3ecde", "#d8d7d0"], small: ["#f4ecdc", "#eee0c8", "#f8f3e8", "#e8d6bd"], roof: ["#d9cfbd", "#cf9676", "#e3dac9", "#d0c8b8"], tall: 32,
      // アクロポリスと古代の神殿は大理石の色にする
      zones: [{ box: [37.9704, 23.7245, 37.9724, 23.7288], wall: ["#efe0bf", "#e8d6b1"], roof: ["#f1e6cb", "#e9dcbd"], plain: true }, { box: [37.9750, 23.7207, 37.9760, 23.7221], wall: ["#e8d2a8"], roof: ["#eddcb8"], plain: true }] },
    washington: { ground: "#dbd9cf", edge: "#8fbb78", under: "#ad8c6c", yaw: 0.55, big: ["#e4ddcf", "#d6d4cb", "#cdd5d8", "#ebe4d6"], small: ["#eee7d9", "#d9b7a0", "#e6dccb", "#f2eee4"], roof: ["#c4c1b8", "#b7b7b2", "#d1cdc3"], tall: 26,
      // ホワイトハウスは白くする
      zones: [{ box: [38.88937, -77.03538, 38.88959, -77.03510], wall: ["#f1eee6"], roof: ["#e6e2d8"], plain: true }, { box: [38.8970, -77.0383, 38.8982, -77.0350], wall: ["#fbfaf5"], roof: ["#e9e8e2"] }] },
    toronto: { ground: "#d7d8d4", edge: "#97bb80", under: "#a88b70", yaw: 0.2, big: ["#b3c8d7", "#c7d6de", "#d3d0c7", "#a5bccd", "#c9b29f"], small: ["#d9b39a", "#e4d6c3", "#c99a80", "#ece3d5"], roof: ["#b9bab7", "#c6c5bf", "#abadad"], tall: 32, zones: [{ box: [43.64228, -79.38746, 43.64286, -79.38666], wall: ["#cfccc4"], roof: ["#bdbab2"], plain: true }] },
    mexicocity: { ground: "#dbd4c6", edge: "#98b97c", under: "#b0805f", yaw: 0.6, big: ["#dcd3c4", "#c7d2d6", "#e8dccb", "#d2c0ae"], small: ["#ecd6b6", "#e3bb98", "#f2e6d2", "#d9a58a", "#e6cfa6"], roof: ["#c9b9a4", "#c88f74", "#d3c8b6", "#bdb8ae"], tall: 26 },
    buenosaires: { ground: "#dcd8ce", edge: "#9dbb80", under: "#ae8a69", yaw: 0.8, big: ["#e4dccd", "#c6d2d9", "#efe7d9", "#d3cfc5"], small: ["#f1e6d2", "#e8d6bd", "#f5eee1", "#dfc4a8"], roof: ["#c7c4bb", "#c98e74", "#b9bab6", "#d4cfc4"], tall: 36, zones: [{ box: [-34.60380, -58.38172, -34.60364, -58.38152], wall: ["#f3f0e8"], roof: ["#e6e2d8"], plain: true }] },
    capetown: { ground: "#dcd6c8", edge: "#a3b981", under: "#b98a66", yaw: 0.15, big: ["#cfd8da", "#e4dccd", "#bccdd6", "#ebe4d7"], small: ["#f5ecdd", "#f0d9c0", "#f8f3ea", "#e9c5ae", "#dfe5df"], roof: ["#c3c1b9", "#b4b8b7", "#cf987c", "#d3cec3"], tall: 28 },
  };
  const files = new Map();
  function fetchCity(k) {
    if (!files.has(k)) files.set(k, (async () => {
      const r = await fetch(`data/city3d/${k}.dat?v=20261231i`); if (!r.ok) throw new Error(`city3d ${r.status}`);
      const buf = await r.arrayBuffer(), z = new Uint8Array(buf);
      // 配信する側が先に展開していることもあるので、gzip の印があるときだけ展開する
      return z[0] === 0x1f && z[1] === 0x8b ? new Uint8Array(await new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer()) : z;
    })().catch((e) => { files.delete(k); throw e; }));
    return files.get(k);
  }
  function realCity(k, d) {
    const style = REAL[k], city = startCity(3, style), { m, rng } = city, hl = new DataView(d.buffer, d.byteOffset).getUint32(0, true), head = JSON.parse(new TextDecoder().decode(d.subarray(4, 4 + hl)));
    const S = R / head.r, M = 1 / S;   // 1 = 約22m
    let i = 4 + hl, lx = 0, lz = 0;
    const u = () => { let v = 0, k2 = 1, b; do { b = d[i++]; v += (b & 127) * k2; k2 *= 128; } while (b & 128); return v; }, sg = () => { const v = u(); return v & 1 ? -(v + 1) / 2 : v / 2; };
    const path = (n, q) => { const o = []; const f = S / q; for (let j = 0; j < n; j++) { lx += sg(); lz += sg(); o.push([lx * f, lz * f]); } return o; };
    const P = city.packed = new Packed(), at = (la, lo) => [(lo - head.lon) * 111320 * Math.cos(head.lat * Math.PI / 180) * S, -(la - head.lat) * 110950 * S];
    const zones = (style.zones || []).map((q) => ({ ...q, a: at(q.box[0], q.box[1]), b: at(q.box[2], q.box[3]) }));   // 色を変える区域（南西・北東の角）
    const orient = (r, pos) => ((area2(r) > 0) === pos ? r : r.reverse());
    for (let b = u(); b > 0; b--) {
      const f = u(), top = u() / 2 * S, lo = f & 2 ? u() / 2 * S : 0, rf = (f >> 3) & 3, rh = rf ? u() / 2 * S : 0, holes = f & 4 ? u() : 0;
      const rs = []; for (let j = 0; j <= holes; j++) rs.push(orient(path(u(), 4), j === 0));
      const h = (top - lo) * M, size = Math.abs(area2(rs[0])) / 2 * M * M, big = top * M > style.tall, low = style.tin && size < 420 && h < 9;
      const p0 = rs[0][0], zone = zones.find((q) => p0[0] > q.a[0] && p0[0] < q.b[0] && p0[1] < q.a[1] && p0[1] > q.b[1]);
      const col = rgb(pick(rng, zone ? zone.wall : big ? style.big : style.small)), roof = rgb(pick(rng, zone ? zone.roof : low ? style.tin : style.roof)), kind = f & 32 || zone?.plain ? PLAIN : big ? WINDOW : HOUSE;
      const sc = big ? [M / (3.3 * 1.9), M / (3.6 * 1.75)] : [M / (3.4 * 1.55), M / (3.3 * 1.5)], eave = top - rh, attic = style.mansard && !(f & 32) && !rf && h > 12 && !lo ? 3.4 * S : 0;
      let w = Math.floor(rng() * 180);
      for (const r of rs) for (let a = 0; a < r.length; a++) { const p = r[a], q = r[(a + 1) % r.length]; if (attic) P.wall(p, q, eave - attic, eave, roof, 0, [0, 0], PLAIN); w = P.wall(p, q, lo, eave - attic, col, w, sc, kind); }
      if (rf) {
        const c = [rs[0].reduce((s, p) => s + p[0], 0) / rs[0].length, rs[0].reduce((s, p) => s + p[1], 0) / rs[0].length], to = (t) => rs[0].map((p) => [c[0] + (p[0] - c[0]) * t, c[1] + (p[1] - c[1]) * t]);
        const steps = rf === 2 ? [[1, 0], [0.87, 0.5], [0.5, 0.87], [0, 1]] : [[1, 0], [0, 1]];
        for (let j = 1; j < steps.length; j++) P.taper(to(steps[j - 1][0]), eave + rh * steps[j - 1][1], to(steps[j][0]), eave + rh * steps[j][1], roof);
      } else P.face(triangulate(rs[0], rs.slice(1)), top, roof);
    }
    const layer = (y, color, kind) => { for (let n = u(); n > 0; n--) { const rs = []; for (let c = u(), j = 0; j < c; j++) rs.push(orient(path(u(), 2), j === 0)); P.face(triangulate(rs[0], rs.slice(1)), y, rgb(color), kind); } };
    layer(0.045, "#93c6e2", WATER); layer(0.02, "#aed394", FLAT);   // ファイルの並び順（水・緑）。高さの差で重なりを決める
    const ways = [];
    for (let n = u(); n > 0; n--) {
      const t = u(), wd = u() * S, g = path(u(), 2), cls = t & 3, high = !!(t & 4), up = high && cls === 0;
      const y = up ? 0.5 : high ? 0.075 : 0.05 + (3 - cls) * 0.004, n2 = g.length;
      const col = rgb(cls === 3 ? "#9a948c" : up ? "#c6c9cb" : cls < 2 ? "#c3c2bf" : "#cbc9c4");
      const side = g.map((_, j) => { const a = g[Math.max(0, j - 1)], b = g[Math.min(n2 - 1, j + 1)], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; return [-(b[1] - a[1]) / l * wd / 2, (b[0] - a[0]) / l * wd / 2]; });
      for (let j = 0; j + 1 < n2; j++) {
        const p = g[j], q = g[j + 1], s = side[j], e = side[j + 1], A = [p[0] + s[0], p[1] + s[1]], B = [p[0] - s[0], p[1] - s[1]], C = [q[0] - e[0], q[1] - e[1]], D = [q[0] + e[0], q[1] + e[1]];
        P.face([A, B, C, A, C, D], y, col, FLAT);
        if (up) { P.wall(A, D, y - 0.12, y + 0.05, shade(col, 0.85), 0, [0, 0], FLAT); P.wall(C, B, y - 0.12, y + 0.05, shade(col, 0.85), 0, [0, 0], FLAT); }
      }
      let len = 0; for (let j = 1; j < n2; j++) len += Math.hypot(g[j][0] - g[j - 1][0], g[j][1] - g[j - 1][1]);
      if (cls < 2 && len > 5) ways.push({ g, y: y + 0.005, len, wd });
    }
    const greens = ["#86b579", "#7fb274", "#8fbf82", "#79ab6d"].map(rgb), bark = rgb("#94745a");
    for (const [x, z] of path(u(), 1)) {   // 木は点を減らした簡単な形
      const h = (7 + rng() * 6) * S, r = h * 0.36, g = pick(rng, k === "nairobi" && rng() < 0.12 ? [rgb("#b79bd8")] : greens), a = rng() * TAU, mid = [], low2 = [], tip = [];
      for (let j = 0; j < 5; j++) { const t = a + (j / 5) * TAU; mid.push([x + r * Math.cos(t), z + r * Math.sin(t)]); low2.push([x + r * 0.45 * Math.cos(t), z + r * 0.45 * Math.sin(t)]); tip.push([x, z]); }
      P.taper(low2, h * 0.25, mid, h * 0.58, g); P.taper(mid, h * 0.58, tip, h, g);
      P.wall([x - r * 0.12, z], [x + r * 0.12, z], 0, h * 0.35, bark, 0, [0, 0], PLAIN);
    }
    style.extra?.(m, at, P, S);
    // 車は本物の道の上を走らせる
    const tiny = (c) => { const q = new Mesh(makeRng(6)); stamp(q, (t) => { t.v = c.v.slice(); }, 0, 0, 0.26); return q; };
    const cars = ["#f4a6a0", "#8fb8f0", "#ffffff", "#ffd66b"].map((c) => tiny(car(c)));
    ways.sort((a, b) => b.len - a.len).slice(0, 26).forEach((w, j) => run(city, makeTrack(w.g, false, w.y), cars.slice(j % 4).concat(cars), Math.min(4, Math.ceil(w.len / 6)), 1.1 + (j % 3) * 0.2, { side: Math.min(0.12, w.wd * 0.2) }));
    let star = 4;   // 先頭の4つ（いちばん有名な名所）は、重なったときに優先して出す
    for (const [x, z, h, tier, kind, ja, en, dja, den] of head.names) {
      const [kj, ke] = head.kinds[kind], mark = kind === "hospital" ? "🏥 " : "";
      label(city, x * S, h * S + 0.4, z * S, mark + ja, mark + (en || ja), dja || kj, den || ke); city.labels[city.labels.length - 1].tier = tier; if (tier === 1 && star > 0) city.labels[city.labels.length - 1].star = star--;
    }
    city.info = head;
    return city;
  }

  const CITIES = {
    tokyo: { ja: "東京", en: "Tokyo", a2: "JP", make: tokyo, yaw: 0.5 },
    paris: { ja: "パリ", en: "Paris", a2: "FR", make: paris, yaw: 0.35 },
    nairobi: { ja: "ナイロビ", en: "Nairobi", a2: "KE", make: nairobi, yaw: 0.25 },
    // ここから下は「実際の建物」だけ（ミニチュアは無い）
    beijing: { ja: "北京", en: "Beijing", a2: "CN" }, bangkok: { ja: "バンコク", en: "Bangkok", a2: "TH" }, delhi: { ja: "ニューデリー", en: "New Delhi", a2: "IN" }, singapore: { ja: "シンガポール", en: "Singapore", a2: "SG" },
    london: { ja: "ロンドン", en: "London", a2: "GB" }, rome: { ja: "ローマ", en: "Rome", a2: "IT" }, newyork: { ja: "ニューヨーク", en: "New York", a2: "US" }, saopaulo: { ja: "サンパウロ", en: "São Paulo", a2: "BR" },
    dubai: { ja: "ドバイ", en: "Dubai", a2: "AE" }, cairo: { ja: "カイロ", en: "Cairo", a2: "EG" },
    seoul: { ja: "ソウル", en: "Seoul", a2: "KR" }, shanghai: { ja: "上海", en: "Shanghai", a2: "CN" }, hongkong: { ja: "香港", en: "Hong Kong", a2: "HK" }, taipei: { ja: "台北", en: "Taipei", a2: "TW" },
    jakarta: { ja: "ジャカルタ", en: "Jakarta", a2: "ID" }, manila: { ja: "マニラ", en: "Manila", a2: "PH" }, hanoi: { ja: "ハノイ", en: "Hanoi", a2: "VN" }, kualalumpur: { ja: "クアラルンプール", en: "Kuala Lumpur", a2: "MY" },
    sydney: { ja: "シドニー", en: "Sydney", a2: "AU" }, istanbul: { ja: "イスタンブール", en: "Istanbul", a2: "TR" }, moscow: { ja: "モスクワ", en: "Moscow", a2: "RU" }, berlin: { ja: "ベルリン", en: "Berlin", a2: "DE" },
    madrid: { ja: "マドリード", en: "Madrid", a2: "ES" }, vienna: { ja: "ウィーン", en: "Vienna", a2: "AT" }, athens: { ja: "アテネ", en: "Athens", a2: "GR" }, washington: { ja: "ワシントンD.C.", en: "Washington, D.C.", a2: "US" },
    toronto: { ja: "トロント", en: "Toronto", a2: "CA" }, mexicocity: { ja: "メキシコシティ", en: "Mexico City", a2: "MX" }, buenosaires: { ja: "ブエノスアイレス", en: "Buenos Aires", a2: "AR" }, capetown: { ja: "ケープタウン", en: "Cape Town", a2: "ZA" },
  };
  // 都市の一覧は地域ごとに分ける（地域は国の表 countries.json の region）
  const REGIONS = [["asia", "アジア", "Asia"], ["oceania", "オセアニア", "Oceania"], ["middle_east", "中東", "Middle East"], ["africa", "アフリカ", "Africa"], ["europe", "ヨーロッパ", "Europe"], ["north_america", "北米・カリブ", "North America & Caribbean"], ["south_america", "南米", "South America"]];
  // app.js の一覧（id・国・名前・色の型）から、作り込んでいない都市を足す
  function addCities(list) {
    for (const c of list) {
      if (CITIES[c.id] || !LOOK[c.look]) continue;
      let n = 7; for (const ch of c.id) n = (n * 31 + ch.charCodeAt(0)) % 997;
      CITIES[c.id] = { ja: c.ja, en: c.en, a2: c.a2 };
      REAL[c.id] = { ...LOOK[c.look], yaw: 0.1 + n / 997 * 0.8 };
    }
  }

  /* ---------- 描画（WebGL2） ---------- */
  const mul = (a, b) => { const o = new Float32Array(16); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3]; return o; };
  const perspective = (fov, asp, n, f) => { const t = 1 / Math.tan(fov / 2); return new Float32Array([t / asp, 0, 0, 0, 0, t, 0, 0, 0, 0, (f + n) / (n - f), -1, 0, 0, (2 * f * n) / (n - f), 0]); };
  const ortho = (s, n, f) => new Float32Array([1 / s, 0, 0, 0, 0, 1 / s, 0, 0, 0, 0, 2 / (n - f), 0, 0, 0, (f + n) / (n - f), 1]);
  const lookAt = (e, t) => { const z = norm(sub(e, t)), x = norm(cross([0, 1, 0], z)), y = cross(z, x); return new Float32Array([x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -dot(x, e), -dot(y, e), -dot(z, e), 1]); };
  const IDENT = new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]);

  const VS = `#version 300 es
layout(location=0) in vec3 p; layout(location=1) in vec3 n; layout(location=2) in vec3 c; layout(location=3) in vec3 u;
uniform mat4 VP, M, S; uniform vec2 K; out vec3 vN, vC, vU, vP; out vec4 vS;
void main(){ vec4 w = M * vec4(p*K.x,1.); vN = mat3(M)*n; vC = c; vU = vec3(u.xy*K.y, u.z); vP = w.xyz; vS = S * vec4(w.xyz + vN*.12, 1.); gl_Position = VP * w; }`;
  const FS = `#version 300 es
precision highp float; precision highp sampler2DShadow;
in vec3 vN, vC, vU, vP; in vec4 vS; uniform sampler2DShadow shadow; uniform vec3 sun; uniform float night, time; out vec4 o;
float hash(vec2 q){ return fract(sin(dot(q, vec2(41.3, 289.1)))*43758.5453); }
void main(){
  int k = int(vU.z + .5);
  if ((k==3||k==4) && dot(vP.xz,vP.xz) > ${(R * R).toFixed(1)}) discard;
  vec3 col = vC, glow = vec3(0.); vec3 N = normalize(vN);
  if (k==1 || k==5) {
    vec2 g = k==1 ? vec2(1.9,1.75) : vec2(1.55,1.5), q = vU.xy*g; vec2 f = fract(q), fw = fwidth(q)+1e-4;
    vec2 lo = k==1 ? vec2(.14,.24) : vec2(.32,.3), hi = k==1 ? vec2(.86,.8) : vec2(.68,.78);
    vec2 a = smoothstep(lo-fw,lo+fw,f)*(1.-smoothstep(hi-fw,hi+fw,f));
    float far = clamp(max(fw.x,fw.y)*1.6-.35,0.,1.), avg = (hi.x-lo.x)*(hi.y-lo.y);
    float win = mix(a.x*a.y, avg, far), lit = mix(step(k==1?.42:.5, hash(floor(q))), .5, far);
    vec3 glass = k==1 ? mix(vC*.72, vec3(.55,.74,.86), .5) : vC*.62;
    col = mix(col, glass, win*(k==1?.8:.75));
    glow = mix(vec3(1.,.8,.45), vec3(1.,.93,.75), hash(floor(q)+7.))*win*lit*night*.95;
  }
  if (k==2) glow = vC*vec3(1.,.86,.62)*night*.75;
  if (k==3) { float w = sin(vP.x*1.7+time*.9)+sin(vP.z*2.1-time*.7)+sin((vP.x+vP.z)*1.1+time*.5); col += .011*w; }
  vec3 s = vS.xyz/vS.w*.5+.5; float sh = 0.;
  for (int i=-1;i<=1;i++) for (int j=-1;j<=1;j++) sh += texture(shadow, vec3(s.xy+vec2(i,j)/2048., s.z-.0012));
  sh = (s.x<0.||s.x>1.||s.y<0.||s.y>1.) ? 1. : sh/9.;
  float d = max(dot(N,sun),0.)*sh, up = N.y*.5+.5;
  vec3 day = mix(vec3(.60,.58,.62), vec3(.72,.76,.80), up) + vec3(.44,.40,.33)*d;
  vec3 nit = mix(vec3(.17,.17,.29), vec3(.25,.28,.43), up) + vec3(.13,.16,.25)*d;
  o = vec4(min(col*mix(day,nit,night) + glow, vec3(1.)), 1.);
}`;
  const SVS = `#version 300 es
layout(location=0) in vec3 p; layout(location=3) in vec3 u; uniform mat4 S; uniform vec2 K;
void main(){ gl_Position = S*vec4(p*K.x,1.); if (u.z>2.5&&u.z<4.5&&p.y*K.x<.3) gl_Position = vec4(2.,2.,2.,1.); }`;
  const SFS = `#version 300 es
precision mediump float; void main(){}`;

  class View {
    constructor(canvas) {
      const gl = this.gl = canvas.getContext("webgl2", { alpha: true, antialias: true, powerPreference: "low-power" });
      if (!gl) throw new Error("no-webgl2");
      this.canvas = canvas;
      const prog = (v, f) => { const p = gl.createProgram(); for (const [t, s] of [[gl.VERTEX_SHADER, v], [gl.FRAGMENT_SHADER, f]]) { const h = gl.createShader(t); gl.shaderSource(h, s); gl.compileShader(h); if (!gl.getShaderParameter(h, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(h)); gl.attachShader(p, h); } gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p)); return p; };
      this.main = prog(VS, FS); this.depth = prog(SVS, SFS);
      this.loc = Object.fromEntries(["VP", "M", "S", "sun", "night", "time", "shadow", "K"].map((k) => [k, gl.getUniformLocation(this.main, k)])); this.dS = gl.getUniformLocation(this.depth, "S"); this.dK = gl.getUniformLocation(this.depth, "K");
      this.tex = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, this.tex); gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, 2048, 2048);
      for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE], [gl.TEXTURE_COMPARE_FUNC, gl.LEQUAL]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
      this.fbo = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, this.fbo); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, this.tex, 0); gl.drawBuffers([gl.NONE]); gl.readBuffer(gl.NONE); gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      this.sun = norm([-0.55, 0.95, 0.5]);
      this.S = mul(ortho(66, 20, 220), lookAt(this.sun.map((v) => v * 120), [0, 0, 0]));
      this.vaos = [];
    }
    upload(mesh) {
      const gl = this.gl, data = new Float32Array(mesh.v), vao = gl.createVertexArray(), buf = gl.createBuffer();
      gl.bindVertexArray(vao); gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
      for (let i = 0; i < 4; i++) { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, 3, gl.FLOAT, false, 48, i * 12); }
      gl.bindVertexArray(null);
      const g = { vao, buf, n: data.length / 12, bytes: data.byteLength }; this.vaos.push(g); return g;
    }
    uploadPacked(p) {
      const gl = this.gl, data = p.data(), vao = gl.createVertexArray(), buf = gl.createBuffer();
      gl.bindVertexArray(vao); gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
      [[gl.SHORT, false, 0], [gl.BYTE, true, 8], [gl.UNSIGNED_BYTE, true, 12], [gl.SHORT, false, 16]].forEach(([t, nz, o], i) => { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, 3, t, nz, 24, o); });
      gl.bindVertexArray(null);
      const g = { vao, buf, n: p.n, bytes: data.byteLength, k: [1 / PQ, 1 / UQ] }; this.vaos.push(g); return g;
    }
    load(city) {
      const gl = this.gl;
      for (const g of this.vaos) { gl.deleteVertexArray(g.vao); gl.deleteBuffer(g.buf); } this.vaos = [];
      this.world = [this.upload(city.m)]; city.m.v = null; if (city.packed) { this.world.push(this.uploadPacked(city.packed)); city.packed = null; }
      const seen = new Map(); this.movers = city.movers.map((c) => { if (!seen.has(c.mesh)) seen.set(c.mesh, this.upload(c.mesh)); return { ...c, g: seen.get(c.mesh) }; });
      // 影は動かないので、街を読み込んだときに1回だけ描く
      gl.bindFramebuffer(gl.FRAMEBUFFER, this.fbo); gl.viewport(0, 0, 2048, 2048); gl.clear(gl.DEPTH_BUFFER_BIT); gl.enable(gl.DEPTH_TEST); gl.useProgram(this.depth); gl.uniformMatrix4fv(this.dS, false, this.S); for (const g of this.world) { gl.uniform2fv(this.dK, g.k || [1, 1]); gl.bindVertexArray(g.vao); gl.drawArrays(gl.TRIANGLES, 0, g.n); } gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    }
    draw(VP, time, night) {
      const gl = this.gl, L = this.loc;
      gl.viewport(0, 0, this.canvas.width, this.canvas.height); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); gl.enable(gl.DEPTH_TEST);
      gl.useProgram(this.main); gl.bindTexture(gl.TEXTURE_2D, this.tex); gl.uniform1i(L.shadow, 0); gl.uniformMatrix4fv(L.VP, false, VP); gl.uniformMatrix4fv(L.S, false, this.S); gl.uniform3fv(L.sun, this.sun); gl.uniform1f(L.night, night); gl.uniform1f(L.time, time);
      gl.uniformMatrix4fv(L.M, false, IDENT); for (const g of this.world) { gl.uniform2fv(L.K, g.k || [1, 1]); gl.bindVertexArray(g.vao); gl.drawArrays(gl.TRIANGLES, 0, g.n); }
      gl.uniform2f(L.K, 1, 1);
      for (const c of this.movers) {
        const p = c.track.at(c.start + c.speed * time), cs = Math.cos(p.rot), sn = Math.sin(p.rot), x = p.x - sn * c.side, z = p.z + cs * c.side;
        if (Math.hypot(x, z) > R - 1.4) continue;   // 台の外にははみ出さない
        gl.uniformMatrix4fv(L.M, false, new Float32Array([cs, 0, sn, 0, 0, 1, 0, 0, -sn, 0, cs, 0, x, p.y, z, 1])); gl.bindVertexArray(c.g.vao); gl.drawArrays(gl.TRIANGLES, 0, c.g.n);
      }
      gl.bindVertexArray(null);
    }
    dispose() { this.gl.getExtension("WEBGL_lose_context")?.loseContext(); }
  }

  /* ---------- 画面 ---------- */
  const CSS = `
.c3d{position:fixed;inset:0;z-index:900;display:flex;flex-direction:column;overflow:hidden;color:#1b1530;background:linear-gradient(#cfe9f7,#eef8f6 62%,#fdf3e3);transition:background-color .4s;touch-action:none;overscroll-behavior:contain;-webkit-user-select:none;user-select:none}
.c3d.night{color:#fff;background:linear-gradient(#1b1a3d,#2c2a57 60%,#4a3a68)}
.c3d canvas{position:absolute;inset:0;width:100%;height:100%;cursor:grab;outline-offset:-4px}.c3d canvas:active{cursor:grabbing}
.c3d-top,.c3d-bottom{position:relative;z-index:2;display:flex;flex-wrap:wrap;gap:8px;align-items:center;pointer-events:none;padding:12px max(14px,env(safe-area-inset-right)) 0 max(14px,env(safe-area-inset-left))}
.c3d-top{padding-top:calc(12px + env(safe-area-inset-top))}.c3d-bottom{margin-top:auto;padding-bottom:calc(14px + env(safe-area-inset-bottom));justify-content:center}
.c3d button{pointer-events:auto;font:inherit;font-weight:600;font-size:15px;min-height:44px;padding:6px 16px;border-radius:999px;border:2px solid #1b1530;background:#fff;color:#1b1530;cursor:pointer}
.c3d select{pointer-events:auto;max-width:calc(100% - 52px);text-overflow:ellipsis;font:inherit;font-weight:700;font-size:17px;min-height:44px;padding:6px 38px 6px 16px;border-radius:999px;border:2px solid #1b1530;color:#1b1530;cursor:pointer;-webkit-appearance:none;appearance:none;background:#fff url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='14' height='9'%3E%3Cpath d='M1 1l6 6 6-6' fill='none' stroke='%231b1530' stroke-width='2.4'/%3E%3C/svg%3E") no-repeat right 15px center}.c3d select:focus-visible{outline:3px solid #ffd23f;outline-offset:2px}.c3d button[hidden]{display:none}
.c3d-bottom::after{content:"";order:1;flex-basis:100%}.c3d-hint{order:2}
.c3d button[aria-pressed=true]{background:#08706b;color:#fff}.c3d button:focus-visible{outline:3px solid #ffd23f;outline-offset:2px}
.c3d .c3d-close{margin-left:auto;width:44px;padding:0;font-size:22px;line-height:1}
.c3d-labels{position:absolute;inset:0;z-index:1;pointer-events:none;overflow:hidden}
.c3d .c3d-label{position:absolute;left:0;top:0;min-height:32px;padding:2px 11px;font-size:13px;white-space:nowrap;border-width:1.5px;background:rgba(255,255,255,.93)}
.c3d .c3d-label[aria-pressed=true]{background:#ffd23f;color:#1b1530}
.c3d-info{position:relative;z-index:2;margin:auto auto 0;max-width:min(440px,calc(100% - 28px));padding:10px 16px;border-radius:16px;border:2px solid #1b1530;background:#fff;color:#1b1530;font-size:15px;line-height:1.6}
.c3d-info strong{display:block;font-size:17px}.c3d-info:not([hidden])~.c3d-bottom{margin-top:10px}
.c3d-kinds{display:flex;gap:8px;flex-basis:100%}
.c3d-wait{position:absolute;z-index:3;left:50%;top:45%;transform:translate(-50%,-50%);width:max-content;max-width:calc(100% - 40px);padding:12px 18px;border-radius:14px;border:2px solid #1b1530;background:#fff;color:#1b1530;font-size:15px}.c3d-hint a{pointer-events:auto;color:#08706b}
.c3d-hint{max-width:100%;padding:3px 12px;border-radius:12px;background:rgba(255,255,255,.86);color:#1b1530;text-align:center;font-size:13px}.c3d-msg{position:absolute;inset:0;display:grid;place-items:center;padding:24px;text-align:center;font-size:17px;line-height:1.7}
@media(max-width:600px){.c3d-top button{padding:6px 13px}.c3d-bottom button{padding:6px 12px;font-size:14px}}`;

  let open = null;
  function show(id, { lang = "ja", onclose, cities = [], country = () => null } = {}) {
    open?.close(); addCities(cities);
    const L = (ja, en) => (lang === "en" ? en : ja), D = document, h = (tag, a = {}, ...kids) => { const e = D.createElement(tag); for (const [k, v] of Object.entries(a)) k.startsWith("on") ? e.addEventListener(k.slice(2), v) : e.setAttribute(k, v); e.append(...kids); return e; };
    if (!D.getElementById("c3d-css")) D.head.append(h("style", { id: "c3d-css" }, CSS));
    const back = D.activeElement, calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const canvas = h("canvas", { tabindex: "0", role: "img" }), labelBox = h("div", { class: "c3d-labels" }), info = h("div", { class: "c3d-info", role: "status" }); info.hidden = true;
    const s = { yaw: 0, pitch: 0.62, zoom: 1, target: [0, 2, 0], goal: null, spin: !calm, night: false, nightMix: 0, names: true, time: 0, picked: null, labels: [], dead: false, dirty: true, city: id, real: false, turn: 0 };
    const btn = (text, on, press) => { const b = h("button", { type: "button", onclick: on }, text); if (press != null) b.setAttribute("aria-pressed", press); return b; };
    // 開いた都市と同じ国の都市をいちばん上に、そのあと地域ごとに国の名前の順で並べる
    const groups = () => {
      const all = Object.entries(CITIES).map(([k, c]) => { const n = country(c.a2); return { k, a2: c.a2, region: n?.region || "asia", name: L(c.ja, c.en), land: n ? L(n.ja, n.en) : "" }; });
      const opt = (c, full) => h("option", { value: c.k }, full && c.land && c.land !== c.name ? L(`${c.land}・${c.name}`, `${c.land} – ${c.name}`) : c.name);
      const same = all.filter((c) => c.a2 === CITIES[id]?.a2), cmp = new Intl.Collator(lang).compare, rest = all.filter((c) => same.length < 2 || !same.includes(c)).sort((a, b) => cmp(a.land, b.land));
      return [...(same.length > 1 ? [h("optgroup", { label: L(`${same[0].land}の都市`, `Cities in ${same[0].land}`) }, ...same.map((c) => opt(c, false)))] : []),
        ...REGIONS.map(([r, ja, en]) => h("optgroup", { label: L(ja, en) }, ...rest.filter((c) => c.region === r).map((c) => opt(c, true)))).filter((g) => g.children.length)];
    };
    const cityPick = h("select", { "aria-label": L("都市を選ぶ", "Choose a city"), onchange: () => load(cityPick.value) }, ...groups());
    const kinds = [btn(L("ミニチュア", "Miniature"), () => load(s.city, false), "true"), btn(L("実際の建物", "Real buildings"), () => load(s.city, true), "false")], hint = h("div", { class: "c3d-hint" }), wait = h("div", { class: "c3d-wait", role: "status" }); wait.hidden = true;
    const bNight = btn(L("🌙 夜にする", "🌙 Night"), () => { s.night = !s.night; root.classList.toggle("night", s.night); bNight.textContent = s.night ? L("☀️ 昼にする", "☀️ Day") : L("🌙 夜にする", "🌙 Night"); s.dirty = true; });
    const bSpin = btn(L("⟳ 自動で回す", "⟳ Auto-rotate"), () => { s.spin = !s.spin; bSpin.setAttribute("aria-pressed", s.spin); }, s.spin);
    const bNames = btn(L("🏷 名前", "🏷 Names"), () => { s.names = !s.names; bNames.setAttribute("aria-pressed", s.names); labelBox.hidden = !s.names; s.dirty = true; }, true);
    const bAll = btn(L("⟲ 全体を見る", "⟲ Whole city"), () => reset());
    const bottom = h("div", { class: "c3d-bottom" });
    const root = h("div", { class: "c3d", role: "dialog", "aria-modal": "true", "aria-label": L("3Dの街（試作）", "3D cities (trial)") }, canvas, labelBox,
      h("div", { class: "c3d-top" }, cityPick, h("button", { type: "button", class: "c3d-close", "aria-label": L("閉じる", "Close"), onclick: () => close() }, "×"), h("div", { class: "c3d-kinds", role: "group", "aria-label": L("街の作り方", "City style") }, ...kinds)), wait, info,
      bottom);
    bottom.append(bNight, bSpin, bNames, bAll, hint);
    D.body.append(root);
    const overflow = D.body.style.overflow; D.body.style.overflow = "hidden";
    let view = null;
    try { view = new View(canvas); } catch (e) { console.error(e); root.prepend(h("div", { class: "c3d-msg" }, L("この端末のブラウザでは、3Dの表示が使えません。", "3D graphics are not available in this browser."))); }

    function reset() { s.goal = { target: [0, 2, 0], zoom: 1 }; pickLabel(null); }
    function pickLabel(l) {
      s.picked = l; s.dirty = true; info.hidden = !l;
      for (const q of s.labels) q.el?.setAttribute("aria-pressed", q === l);
      if (!l) return;
      info.replaceChildren(h("strong", {}, L(l.ja, l.en)), L(l.dja, l.den));
      s.goal = { target: [l.p[0], l.p[1] * 0.42, l.p[2]], zoom: s.real ? Math.max(3.6, s.zoom) : 2.7 };
    }
    const mark = () => { cityPick.value = s.city; kinds.forEach((b, i) => b.setAttribute("aria-pressed", !!i === s.real)); kinds[0].hidden = !CITIES[s.city].make; };
    async function load(k, real = s.real) {
      if (!view) return;
      real ||= !CITIES[k].make;
      const c = CITIES[k], turnNo = ++s.turn;
      s.city = k; s.real = real; mark();
      let city, t0 = performance.now();
      if (real) {
        wait.hidden = false; wait.textContent = L("建物のデータを読み込んでいます…", "Loading building data…");
        try { const d = await fetchCity(k); if (s.dead || turnNo !== s.turn) return; t0 = performance.now(); city = realCity(k, d); } catch (e) {
          console.error(e); if (s.dead || turnNo !== s.turn) return;
          s.real = !!view.city?.info; s.city = view.city?.id || k; mark();
          wait.textContent = typeof DecompressionStream === "undefined" ? L("この端末では「実際の建物」を表示できません。iPhone は iOS 16.4 以降が必要です。東京・パリ・ナイロビのミニチュアは見られます。", "Real buildings can't be shown on this device (iPhone needs iOS 16.4 or later). The Tokyo, Paris and Nairobi miniatures still work.") : s.city !== k ? L(`${c.ja}の建物のデータを読み込めませんでした。もう一度、都市を選んでください。`, `Couldn't load the building data for ${c.en}. Choose the city again.`): L("建物のデータを読み込めませんでした。もう一度「実際の建物」を押してください。", "Couldn't load the building data. Tap \"Real buildings\" to try again."); return;
        }
      } else city = c.make();
      wait.hidden = true;
      view.load(city); view.city = { id: k, info: city.info };
      const tall = root.clientHeight > root.clientWidth;   // 縦長の画面では少し近くから見下ろす
      s.time = 0; s.yaw = real ? REAL[k].yaw : c.yaw; s.pitch = tall ? 0.85 : 0.62; s.zoom = tall ? 1.15 : 1; s.target = [0, 2, 0]; s.goal = null; s.picked = null; info.hidden = true; s.dirty = true;
      s.labels = city.labels.map((l) => ({ tier: 1, ...l, el: null, w: 0, on: false }));
      labelBox.replaceChildren();
      canvas.setAttribute("aria-label", L(`${c.ja}の3Dの街。矢印キーで回す`, `3D model of ${c.en}. Use the arrow keys to turn it`));
      if (real) {
        const { n, known, r } = city.info, no = (v) => v.toLocaleString("en-US");
        const touch = matchMedia("(pointer:coarse)").matches;
        hint.replaceChildren(L(`近づくと名前が増えます。${touch ? "二本指" : "Shift＋ドラッグ"}で移動。半径${(r / 1000).toFixed(1)}km・${no(n)}棟（高さの登録は${no(known)}棟、ほかは推定） `, `Zoom in for more names; ${touch ? "two fingers" : "Shift-drag"} to move. ${(r / 1000).toFixed(1)} km radius, ${no(n)} buildings (${no(known)} with recorded heights, the rest estimated). `),
          h("a", { href: "https://www.openstreetmap.org/copyright", target: "_blank", rel: "noopener noreferrer" }, "© OpenStreetMap contributors"));
      } else hint.textContent = L("ドラッグで回す・二本指かホイールで拡大。位置と大きさは正確ではありません（試作）", "Drag to turn, pinch or scroll to zoom. Not to scale (trial).");
      api.stats = { city: k, real, buildMs: Math.round(performance.now() - t0), triangles: view.vaos.reduce((a, g) => a + g.n / 3, 0), gpuMB: +(view.vaos.reduce((a, g) => a + g.bytes, 0) / 1048576).toFixed(2) };
    }
    function frame(now) {
      if (s.dead) return;
      raf = requestAnimationFrame(frame);
      const dt = Math.min(0.05, (now - last) / 1000 || 0); last = now;
      if (!view || D.hidden || !view.world) return;
      if (!calm) { s.time += dt; s.dirty = true; }
      if (s.spin && !pointers.size) { s.yaw += dt * 0.09; s.dirty = true; }
      const n = s.night ? 1 : 0; if (s.nightMix !== n) { s.nightMix += Math.sign(n - s.nightMix) * Math.min(Math.abs(n - s.nightMix), calm ? 1 : dt * 2.2); s.dirty = true; }
      if (s.goal) { const k = calm ? 1 : 1 - Math.exp(-dt * 5); let far = Math.abs(s.goal.zoom - s.zoom); s.zoom += (s.goal.zoom - s.zoom) * k; for (let i = 0; i < 3; i++) { s.target[i] += (s.goal.target[i] - s.target[i]) * k; far += Math.abs(s.goal.target[i] - s.target[i]); } if (far < 0.01) s.goal = null; s.dirty = true; }
      const dpr = Math.min(devicePixelRatio || 1, 2), w = root.clientWidth, H = root.clientHeight, W2 = Math.round(w * dpr), H2 = Math.round(H * dpr);
      if (canvas.width !== W2 || canvas.height !== H2) { canvas.width = W2; canvas.height = H2; s.dirty = true; }
      if (!s.dirty) return; s.dirty = false;
      const asp = w / H, fov = 0.6, fit = 66 / Math.sin(fov / 2) / Math.min(1.18, asp * 1.02), dist = fit / s.zoom, cp = Math.cos(s.pitch);
      const eye = [s.target[0] + dist * cp * Math.sin(s.yaw), s.target[1] + dist * Math.sin(s.pitch), s.target[2] + dist * cp * Math.cos(s.yaw)];
      const VP = mul(perspective(fov, asp, Math.max(2, dist - 140), dist + 140), lookAt(eye, s.target));
      view.draw(VP, s.time, s.nightMix);
      if (s.names) placeLabels(VP, w, H, dist);
    }
    // 名前の札: 大事なもの・手前のものから置き、重なるものは隠す。細かい名前は近づくと出る
    const ruler = D.createElement("canvas").getContext("2d");
    function makeLabel(q) {
      q.el = btn(L(q.ja, q.en), () => pickLabel(s.picked === q ? null : q), String(s.picked === q)); q.el.className = "c3d-label"; q.el.style.visibility = "hidden"; labelBox.append(q.el);
    }
    function placeLabels(VP, w, H, dist) {
      const floor = (info.hidden ? bottom : info).offsetTop - 4, used = [], q = [], tier = s.zoom >= 4.2 ? 3 : s.zoom >= 1.9 ? 2 : 1, most = Math.max(9, Math.round(w * H / 30000));
      for (const l of s.labels) {
        const [x, top, z] = l.p; if (l !== s.picked && l.tier > tier) continue;
        for (const k of top > 3 ? [1, 0.7, 0.45, 0.2] : [1]) {   // 屋上が画面の上に切れる高い建物は、札を下げて付ける
          const y = top * k, W = VP[3] * x + VP[7] * y + VP[11] * z + VP[15]; if (W <= 0 || (l !== s.picked && l.tier > 1 && W > dist * 1.3)) break;
          const sy = (0.5 - (VP[1] * x + VP[5] * y + VP[9] * z + VP[13]) / W * 0.5) * H; if (sy < 150 && k > 0.2 && top > 3) continue;
          q.push({ l, W, sx: ((VP[0] * x + VP[4] * y + VP[8] * z + VP[12]) / W * 0.5 + 0.5) * w, sy, rank: l === s.picked ? -1 : l.star ? 1 - l.star * 0.2 : l.tier }); break;
        }
      }
      q.sort((a, b) => a.rank - b.rank || (a.W - (a.l.on ? 4 : 0)) - (b.W - (b.l.on ? 4 : 0)));   // いま出ている札を少し優先して、ちらつきを防ぐ
      const now = new Set();
      for (const { l, W, sx, sy } of q) {
        if (used.length >= most) break;
        if (sx < 0 || sx > w || sy < 110 || sy > floor + 40) continue;
        if (!l.w) { if (!ruler.set) { makeLabel(l); ruler.font = getComputedStyle(l.el).font; ruler.set = true; } l.w = Math.ceil(ruler.measureText(L(l.ja, l.en)).width) + 26; }
        const lw = l.w / 2 + 3, box = [sx - lw, sy - 38, sx + lw, sy - 2];
        if (!(W > 0 && box[0] > 0 && box[2] < w && box[1] > 110 && box[3] < floor) || used.some((u) => box[0] < u[2] && box[2] > u[0] && box[1] < u[3] && box[3] > u[1])) continue;
        if (!l.el) makeLabel(l);
        used.push(box); now.add(l); l.el.style.transform = `translate(${Math.round(sx - l.w / 2)}px,${Math.round(sy - 36)}px)`;
      }
      for (const l of s.labels) { const on = now.has(l); if (l.el && (on !== l.on || !on)) l.el.style.visibility = on ? "" : "hidden"; l.on = on; }
    }
    const zoomBy = (k) => { s.zoom = Math.max(0.75, Math.min(s.real ? 14 : 6, s.zoom * k)); s.goal = null; s.dirty = true; };
    const turn = (dx, dy) => { s.yaw -= dx; s.pitch = Math.max(0.16, Math.min(1.45, s.pitch + dy)); s.dirty = true; };
    // 見ている場所を横に動かす（画面の動きに地面がついてくる）
    const pan = (dx, dy) => {
      const w = root.clientWidth, H = root.clientHeight, dist = 66 / Math.sin(0.3) / Math.min(1.18, w / H * 1.02) / s.zoom, k = 2 * dist * Math.tan(0.3) / H, f = dy * k / Math.max(0.35, Math.sin(s.pitch)), sn = Math.sin(s.yaw), cs = Math.cos(s.yaw);
      let x = s.target[0] - dx * k * cs - f * sn, z = s.target[2] + dx * k * sn - f * cs; const far = Math.hypot(x, z), lim = R * 0.95; if (far > lim) { x *= lim / far; z *= lim / far; }
      s.target = [x, s.target[1], z]; s.goal = null; s.dirty = true;
    };
    const pointers = new Map(); let gap = 0;
    canvas.addEventListener("contextmenu", (e) => e.preventDefault());
    canvas.addEventListener("pointerdown", (e) => { canvas.setPointerCapture(e.pointerId); pointers.set(e.pointerId, [e.clientX, e.clientY]); gap = 0; });
    canvas.addEventListener("pointermove", (e) => {
      const p = pointers.get(e.pointerId); if (!p) return;
      const dx = e.clientX - p[0], dy = e.clientY - p[1]; p[0] = e.clientX; p[1] = e.clientY;
      if (pointers.size === 1) { if (e.buttons === 2 || e.shiftKey) { pan(dx, dy); return; } turn(dx * 0.006, dy * 0.005); return; }
      const [a, b] = [...pointers.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]); if (gap && d) zoomBy(d / gap); gap = d; pan(dx / 2, dy / 2);
    });
    for (const t of ["pointerup", "pointercancel", "lostpointercapture"]) canvas.addEventListener(t, (e) => { pointers.delete(e.pointerId); gap = 0; });
    canvas.addEventListener("wheel", (e) => { e.preventDefault(); zoomBy(Math.exp(-e.deltaY * 0.0015)); }, { passive: false });
    canvas.addEventListener("webglcontextlost", (e) => { e.preventDefault(); if (!s.dead) close(); });
    const onKey = (e) => {
      if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(); return; }
      if (e.key === "Tab") { const f = [...root.querySelectorAll("button,select,canvas")].filter((b) => b.offsetParent && b.style.visibility !== "hidden"), a = f[0], z = f[f.length - 1]; if (e.shiftKey && D.activeElement === a) { e.preventDefault(); z.focus(); } else if (!e.shiftKey && D.activeElement === z) { e.preventDefault(); a.focus(); } return; }
      const k = { ArrowLeft: () => turn(-0.12, 0), ArrowRight: () => turn(0.12, 0), ArrowUp: () => turn(0, 0.08), ArrowDown: () => turn(0, -0.08), "+": () => zoomBy(1.2), "=": () => zoomBy(1.2), "-": () => zoomBy(1 / 1.2) }[e.key];
      if (k) { e.preventDefault(); e.stopPropagation(); k(); }
    };
    D.addEventListener("keydown", onKey, true);
    function close() {
      if (s.dead) return; s.dead = true; open = null;
      cancelAnimationFrame(raf); D.removeEventListener("keydown", onKey, true); D.body.style.overflow = overflow; root.remove(); view?.dispose(); back?.focus?.(); onclose?.();
    }
    let last = 0, raf = requestAnimationFrame(frame);
    load(CITIES[id] ? id : "tokyo"); canvas.focus({ preventScroll: true });
    open = { close, state: s, load };
    return open;
  }

  const api = window.City3D = { open: show, cities: CITIES, stats: null, get current() { return open; } };
})();
