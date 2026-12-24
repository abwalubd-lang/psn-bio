// Live links on the world map: light runs from Saudi Arabia to each country and lands as a PlayStation shape.
(() => {
  const cv = document.getElementById('links'), g = cv.getContext('2d');
  const HOME = [722, 210];                       // points are in the map picture's own 1206 x 595 pixels
  const ROUTES = [                               // to, bend, shape, seconds in flight, seconds between runs, first run
    { to: [240, 150], via: [540, 66], shape: 3, fly: 1.9, every: 4.6, at: .2 },
    { to: [394, 330], via: [610, 372], shape: 0, fly: 1.6, every: 5.3, at: 1.5 },
    { to: [1050, 160], via: [900, 56], shape: 2, fly: 1.5, every: 4.9, at: 2.7 },
    { to: [668, 204], via: [696, 158], shape: 4, fly: .7, every: 6.1, at: 3.6 },
    { to: [772, 226], via: [756, 176], shape: 0, fly: .7, every: 6.7, at: 4.4 },
  ];
  const still = matchMedia('(prefers-reduced-motion:reduce)');
  let w = 0, k = 1, u = 1, seen = true, frame = 0;
  const at = (r, t) => { const m = 1 - t; return [0, 1].map(i => (m * m * HOME[i] + 2 * m * t * r.via[i] + t * t * r.to[i]) * k) };
  const ice = a => `rgba(120,200,255,${a})`;
  const dot = ([x, y], r, a) => {
    const f = g.createRadialGradient(x, y, 0, x, y, r); f.addColorStop(0, `rgba(235,248,255,${a})`); f.addColorStop(.22, ice(a * .55)); f.addColorStop(1, ice(0));
    g.fillStyle = f; g.fillRect(x - r, y - r, r * 2, r * 2);
  };
  function shape(n, [x, y], r) {                 // 0 circle, 2 cross, 3 triangle, 4 square
    g.beginPath();
    if (!n) g.arc(x, y, r, 0, 7);
    else if (n === 2) { const d = r * .75; g.moveTo(x - d, y - d); g.lineTo(x + d, y + d); g.moveTo(x + d, y - d); g.lineTo(x - d, y + d) }
    else { for (let i = 0; i < n; i++) { const a = -Math.PI / 2 + (n === 4 ? Math.PI / 4 : 0) + i * 2 * Math.PI / n; g.lineTo(x + r * 1.15 * Math.cos(a), y + r * 1.15 * Math.sin(a)) } g.closePath() }
    g.stroke();
  }
  function draw(now) {
    g.clearRect(0, 0, cv.width, cv.height); g.globalCompositeOperation = 'lighter'; g.lineCap = 'round'; g.lineJoin = 'round';
    const home = at(ROUTES[0], 0);
    for (const r of ROUTES) {
      const end = at(r, 1), via = r.via.map(v => v * k), line = g.createLinearGradient(...home, ...end);
      line.addColorStop(0, ice(.5)); line.addColorStop(.5, ice(.27)); line.addColorStop(1, ice(.5));
      g.strokeStyle = line; g.lineWidth = u; g.beginPath(); g.moveTo(...home); g.quadraticCurveTo(...via, ...end); g.stroke();
      const age = now === null ? -1 : (now - r.at + r.every * 9) % r.every, p = age / r.fly;
      const land = age - r.fly, lit = land > 0 ? Math.max(0, 1 - land / 1.6) : 0;
      dot(end, (9 + 13 * lit) * u, .7 + .3 * lit);
      if (p >= 0 && p < 1.42) {                  // the tail keeps running into the point after the head lands
        const ease = t => t < 0 ? 0 : t > 1 ? 1 : t * t * (3 - 2 * t), head = ease(p), tail = ease(p - .42), n = 44; g.lineCap = 'butt';
        for (let i = 0; i < n; i++) {
          const a = (i + 1) / n; g.strokeStyle = `rgba(${120 + 115 * a | 0},${200 + 48 * a | 0},255,${a * a * .95})`; g.lineWidth = (.6 + 2 * a) * u;
          g.beginPath(); g.moveTo(...at(r, tail + (head - tail) * i / n)); g.lineTo(...at(r, tail + (head - tail) * a)); g.stroke();
        }
        g.lineCap = 'round';
        if (p < 1) dot(at(r, head), 15 * u, 1);
      }
      if (land > 0) for (const wait of [0, .28]) {
        const q = (land - wait) / 1.3; if (q <= 0 || q >= 1) continue;
        const out = 1 - (1 - q) ** 3, size = (4 + 22 * out) * u;
        g.globalCompositeOperation = 'source-over'; g.strokeStyle = `rgba(3,10,24,${(1 - q) * .7})`; g.lineWidth = 5 * u; shape(r.shape, end, size);   // keeps the shape clear over a bright flag
        g.globalCompositeOperation = 'lighter'; g.strokeStyle = `rgba(200,234,255,${(1 - q) * (wait ? .45 : .95)})`; g.lineWidth = 1.8 * u; shape(r.shape, end, size);
      }
    }
    dot(home, 20 * u, 1);
    if (now !== null) for (const o of [0, .5]) { const q = (now / 3 + o) % 1; g.strokeStyle = ice((1 - q) * .55); g.lineWidth = u; g.beginPath(); g.arc(...home, 34 * q * u, 0, 7); g.stroke() }
  }
  const loop = t => { draw(t / 1000); frame = requestAnimationFrame(loop) };
  function start() { cancelAnimationFrame(frame); if (still.matches) draw(null); else if (seen) frame = requestAnimationFrame(loop) }
  new ResizeObserver(() => {
    w = cv.clientWidth; const d = Math.min(devicePixelRatio || 1, 2);
    cv.width = w * d; cv.height = cv.clientHeight * d; k = w * d / 1206; u = d * Math.min(1, Math.max(.72, w / 900)); start();
  }).observe(cv);
  new IntersectionObserver(e => { seen = e.at(-1).isIntersecting; start() }).observe(cv);
  still.addEventListener('change', start);
})();
