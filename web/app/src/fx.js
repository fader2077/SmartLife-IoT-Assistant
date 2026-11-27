// Motion layer. Everything here is decoration on top of working cards and
// stops completely with "reduce motion" (Windows: 動畫效果 off).
//  - boot: cards power on one by one when the page opens
//  - background: faint circuit grid; orange data packets run along it,
//    a burst fires whenever a command is sent or an IoTtalk event arrives
//  - pointer: light follows the cursor on cards, ripple on button press
const REDUCED = {get matches() { return matchMedia("(prefers-reduced-motion: reduce)").matches || document.documentElement.dataset.motion === "off"; }};

const cv = document.createElement('canvas');
cv.id = 'bg'; cv.setAttribute('aria-hidden', 'true');
document.body.prepend(cv);
const g = cv.getContext('2d');
let W = 0, H = 0, STEP = 48, packets = [], last = 0;

function size() {
  const r = devicePixelRatio || 1;
  W = innerWidth; H = innerHeight; STEP = Math.max(36, Math.round(W / 40));
  cv.width = W * r; cv.height = H * r; g.setTransform(r, 0, 0, r, 0, 0);
}

function spawn(n = 1, hot = false) {
  for (let i = 0; i < n; i++) {
    const horiz = Math.random() < .5;
    packets.push({
      horiz, hot,
      x: horiz ? 0 : Math.round(Math.random() * W / STEP) * STEP,
      y: horiz ? Math.round(Math.random() * H / STEP) * STEP : 0,
      v: (hot ? 5 : 1.4) * (W / 1920 + .5), life: 1,
    });
  }
}
export const burst = () => spawn(10, true);

function frame(t) {
  requestAnimationFrame(frame);
  if (REDUCED.matches || document.hidden) return;
  if (t - last < 33) return;                       // ~30 fps is plenty
  last = t;
  g.clearRect(0, 0, W, H);
  const ink = getComputedStyle(document.documentElement).getPropertyValue('--hair');
  g.fillStyle = ink;
  for (let x = 0; x <= W; x += STEP) for (let y = 0; y <= H; y += STEP) g.fillRect(x - .5, y - .5, 1.2, 1.2);
  if (Math.random() < .05) spawn();
  packets = packets.filter(p => p.life > 0 && p.x <= W + 40 && p.y <= H + 40);
  for (const p of packets) {
    p.horiz ? p.x += p.v : p.y += p.v;
    if (p.hot) p.life -= .006;
    const len = p.hot ? 90 : 46;
    const gr = p.horiz ? g.createLinearGradient(p.x - len, 0, p.x, 0) : g.createLinearGradient(0, p.y - len, 0, p.y);
    gr.addColorStop(0, 'rgba(233,106,38,0)');
    gr.addColorStop(1, `rgba(233,106,38,${p.hot ? .75 * p.life : .35})`);
    g.strokeStyle = gr; g.lineWidth = p.hot ? 2 : 1.2;
    g.beginPath();
    p.horiz ? (g.moveTo(p.x - len, p.y), g.lineTo(p.x, p.y)) : (g.moveTo(p.x, p.y - len), g.lineTo(p.x, p.y));
    g.stroke();
  }
}

export function initFx() {
  size(); addEventListener('resize', size);
  spawn(6); requestAnimationFrame(frame);
  document.addEventListener('sent', burst);
  // boot sequence: header line draws, then cards light up in order
  document.body.classList.add('boot');
  setTimeout(() => document.body.classList.remove('boot'), 1600);
  // cursor light on cards
  document.addEventListener('pointermove', e => {
    const m = e.target.closest && e.target.closest('.mod');
    if (!m) return;
    const r = m.getBoundingClientRect();
    m.style.setProperty('--mx', `${e.clientX - r.left}px`);
    m.style.setProperty('--my', `${e.clientY - r.top}px`);
  });
  // ripple from the press point
  document.addEventListener('pointerdown', e => {
    const b = e.target.closest && e.target.closest('button');
    if (!b || REDUCED.matches) return;
    const r = b.getBoundingClientRect(), s = document.createElement('span');
    s.className = 'ripple';
    s.style.left = `${e.clientX - r.left}px`; s.style.top = `${e.clientY - r.top}px`;
    b.appendChild(s); setTimeout(() => s.remove(), 600);
  });
}
