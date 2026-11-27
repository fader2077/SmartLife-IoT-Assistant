// 生活: Bulb, M2 + 24 h history, SmartTimer, SmartScene, MusicPlayer, todos / agenda.
import {$, esc, fmt, act, setText, typeText} from '../core.js';

const COLORS = {red: '#ff0000', orange: '#ffa500', yellow: '#ffff00', green: '#00ff00',
                cyan: '#00ffff', blue: '#0000ff', purple: '#8000ff', white: '#ffffff'};
const SCENES = [['study', '讀書'], ['lab', '實驗'], ['meeting', '會議'], ['game', '遊戲'], ['rest', '休息'], ['sleep', '睡前']];
let peak = {mode: '', s: 0};
const WXH = [['temperature', '溫度', '°C', 1], ['humidity', '濕度', '%', 1], ['co2', 'CO₂', 'ppm', 0]];

export function init() {
  for (const [name, hex] of Object.entries(COLORS)) {
    const b = document.createElement('button');
    b.className = 'swatch'; b.style.background = hex; b.title = name; b.setAttribute('aria-label', '燈光 ' + name);
    b.onclick = () => act({intent: 'light', color: name});
    $('swatches').appendChild(b);
  }
  for (const [k, label] of SCENES) {
    const b = document.createElement('button');
    b.textContent = label; if (k === 'study') b.className = 'primary';
    b.onclick = () => act({intent: 'scene', action: 'scene', value: k + ($('scenedry').checked ? ':dry' : '')});
    $('scenes').appendChild(b);
  }
  wxHistory(); setInterval(wxHistory, 60000);
}

// values computed inside IoTtalk (Join functions), stale after 5 min
function derived(d, now) {
  const fresh = x => x && now - x.timestamp < 300;
  const r = d && d.rain, t = d && d.temp_diff, out = [];
  out.push(fresh(r) ? `<span class="${r.alert ? 'warn' : ''}">${r.sim ? '🧪 模擬 ' : ''}☔ ${esc(r.place)} 降雨 <b class="num">${r.value}%</b>` +
    `${r.alert ? '（≥60%：Join 30 判定要帶傘）' : '（&lt;60%）'}</span>` : '<span class="muted">☔ 降雨機率：等待 InfoHub（每分鐘）</span>');
  out.push(fresh(t) ? `<span>🌡️ M2 − 氣象署 溫差 <b class="num">${t.value > 0 ? '+' : ''}${t.value}°C</b>（Join 31）</span>`
    : '<span class="muted">🌡️ 溫差：等待 M2 與 InfoHub 都有新值</span>');
  return out.join('');
}

export function render(s) {
  const fx = derived(s.derived, s.now);
  if ($('iotfx').dataset.v !== fx) { $('iotfx').dataset.v = fx; $('iotfx').innerHTML = fx; }
  const b = s.bulb, c = b.color || [255, 255, 255], lv = b.brightness ?? 1;
  const rgb = `rgb(${c.map(v => Math.round(v * lv)).join(',')})`;
  $('bulb').style.background = rgb;
  $('bulb').style.setProperty('--glow', lv > 0 ? rgb.replace('rgb', 'rgba').replace(')', ',.55)') : 'transparent');
  setText($('bulbText'), `${Math.round(lv * 100)}%`, true);
  const w = s.weather, fresh = k => w[k] && w[k].age <= 30;
  setText($('temp'), fresh('temperature') ? w.temperature.value.toFixed(1) : '過期', true);
  $('wx').textContent = `濕度 ${fresh('humidity') ? w.humidity.value.toFixed(1) + '%' : '過期'}　` +
    `CO₂ ${fresh('co2') ? w.co2.value.toFixed(0) + ' ppm' : '過期'}　（超過 30 秒未更新即標示過期）`;
  const tm = s.timer;
  $('timer').textContent = tm ? `${s.pomodoro ? `🍅 ${s.pomodoro.k}/${s.pomodoro.n} ` : ''}${tm.mode === 'study' ? '專注' : '休息'} ${fmt(tm.remaining)}${tm.paused ? '（暫停）' : ''}` : '未計時';
  // bar under the timer drains as time runs out (length = longest remaining seen
  // for this session; the API has no total)
  const ring = $('timer').closest('.mod'), key = tm ? tm.mode : '';
  if (key !== peak.mode || !tm || tm.remaining > peak.s) peak = {mode: key, s: tm ? tm.remaining : 0};
  ring.style.setProperty('--left', tm && peak.s ? tm.remaining / peak.s : 0);
  ring.classList.toggle('running', !!tm && !tm.paused);
  if (s.scene_text) typeText($('scenetext'), s.scene_text);
  typeText($('music'), s.music || '尚無播放器回報');
  $('todos').innerHTML = s.todos.map(t => `<li><span class="tag">#${t.id}</span>${esc(t.title)}</li>`).join('') || '<li class="empty">沒有待辦</li>';
  $('agenda').innerHTML = s.agenda == null
    ? '<li class="empty">未設定行事曆（.env 的 CALENDAR_ICS）</li>'
    : s.agenda.map(([d, t, x]) => `<li><span class="tag">${esc(d)} ${esc(t)}</span>${esc(x)}</li>`).join('')
      || '<li class="empty">今明兩天沒有行程</li>';
}

// M2 24 h history: small multiples, one series each (title names it); lines draw in
async function wxHistory() {
  let h;
  try { h = await (await fetch('/api/weather_history')).json(); } catch (e) { return; }
  const W = 300, H = 56, t0 = h.now - 86400;
  $('wxh').innerHTML = WXH.map(([k, name, unit]) => {
    const pts = h.series[k];
    if (!pts.length) return `<div class="empty">${name}：尚無歷史資料</div>`;
    const vs = pts.map(p => p[1]), lo = Math.min(...vs), hi = Math.max(...vs), span = hi - lo || 1;
    const xy = pts.map(([t, v]) => [(t - t0) / 86400 * W, H - 4 - (v - lo) / span * (H - 8)]);
    return `<div class="spark"><div class="muted small">${name} 24 小時（${lo}–${hi} ${unit}）</div>
      <svg data-k="${k}" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="${name} 24 小時趨勢">
        <line x1="0" y1="${H - 1}" x2="${W}" y2="${H - 1}" stroke="var(--hair)"/>
        <polyline class="draw" pathLength="1" fill="none" stroke="var(--signal)" stroke-width="2" stroke-linejoin="round" vector-effect="non-scaling-stroke" points="${xy.map(p => p.map(n => n.toFixed(1)).join(',')).join(' ')}"/>
        <line class="cross" x1="0" x2="0" y1="0" y2="${H}" stroke="var(--ink)" stroke-width="1" visibility="hidden"/>
      </svg></div>`;
  }).join('');
  $('wxh').querySelectorAll('svg').forEach(svg => {
    const [k, name, unit, dp] = WXH.find(w => w[0] === svg.dataset.k), pts = h.series[k];
    svg.onmousemove = e => {
      const r = svg.getBoundingClientRect(), t = t0 + (e.clientX - r.left) / r.width * 86400;
      const p = pts.reduce((a, b) => Math.abs(b[0] - t) < Math.abs(a[0] - t) ? b : a);
      const c = svg.querySelector('.cross'), x = (p[0] - t0) / 86400 * W;
      c.setAttribute('x1', x); c.setAttribute('x2', x); c.setAttribute('visibility', 'visible');
      $('wxtip').textContent = `${new Date(p[0] * 1000).toLocaleTimeString('zh-TW', {hour12: false, hour: '2-digit', minute: '2-digit'})}　${name} ${p[1].toFixed(dp)} ${unit}`;
    };
    svg.onmouseleave = () => { svg.querySelector('.cross').setAttribute('visibility', 'hidden'); $('wxtip').textContent = ''; };
  });
}
