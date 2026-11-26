// SmartLife Desktop Dashboard. One poll of /api/state every 2 s feeds small
// render functions (one per card). All device / Discord text goes through
// esc() before it touches innerHTML.
'use strict';
const $ = id => document.getElementById(id);
const esc = t => String(t ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const ago = s => s == null ? '無資料' : s < 60 ? `${s} 秒前` : s < 3600 ? `${Math.round(s / 60)} 分前` : `${Math.round(s / 3600)} 小時前`;
const fmt = s => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
const kb = b => b >= 1048576 ? (b / 1048576).toFixed(1) + ' MB/s' : Math.round(b / 1024) + ' KB/s';
const money = v => v >= 1 ? v.toLocaleString('en-US', {maximumFractionDigits: 2}) : String(v);
const time = t => new Date(t * 1000).toLocaleTimeString('zh-TW', {hour12: false});
// one short friendly sentence for speech bubbles (no technical tails)
const clean = t => String(t || '').split('\n')[0].replace(/（[^）]*）/g, '').replace(/https?:\/\/\S+/g, '').split(/[；。]/)[0].trim().slice(0, 46);
// set text; flash when it changed; green / red when a number went up / down
function setText(el, v, numeric) {
  v = String(v);
  if (el.textContent === v) return;
  const old = parseFloat(el.textContent.replace(/,/g, ''));
  el.textContent = v;
  const box = el.closest('.tile, li, .bubble') || el;
  box.classList.remove('flash'); void box.offsetWidth; box.classList.add('flash');
  if (numeric && !isNaN(old)) {
    const now = parseFloat(v.replace(/,/g, ''));
    el.classList.remove('up', 'down'); void el.offsetWidth;
    if (now !== old) el.classList.add(now > old ? 'up' : 'down');
  }
}
const img = (el, name) => { if (name) { const u = '/fun_out/' + name; if (!el.src.endsWith(u)) el.src = u; el.hidden = false; } };

// ---------- tabs (ARIA tablist: arrows / Home / End; #hash links) ----------
const TABS = [...document.querySelectorAll('[role=tab]')];
function showTab(id, focus) {
  TABS.forEach(t => {
    const on = t.getAttribute('aria-controls') === id;
    t.setAttribute('aria-selected', on);
    t.tabIndex = on ? 0 : -1;
    const panel = $(t.getAttribute('aria-controls'));
    panel.hidden = !on;
    if (on) { panel.classList.remove('enter'); void panel.offsetWidth; panel.classList.add('enter'); }
    if (on && focus) t.focus();
  });
  history.replaceState(null, '', '#/' + id);   // '#/x' never jump-scrolls
  try { localStorage.setItem('tab', id); } catch (e) { /* private mode */ }
}
TABS.forEach((t, k) => {
  t.onclick = () => showTab(t.getAttribute('aria-controls'));
  t.onkeydown = e => {
    const n = {ArrowRight: k + 1, ArrowLeft: k - 1, Home: 0, End: TABS.length - 1}[e.key];
    if (n === undefined) return;
    e.preventDefault();
    showTab(TABS[(n + TABS.length) % TABS.length].getAttribute('aria-controls'), true);
  };
});
let first = location.hash.replace(/^#\/?/, '');
if (!$(first)) { try { first = localStorage.getItem('tab'); } catch (e) { first = null; } }
showTab($(first) ? first : 'overview');

// ---------- actions ----------
function toast(t) {
  const e = $('toast'); e.textContent = t; e.classList.add('show');
  clearTimeout(toast.t); toast.t = setTimeout(() => e.classList.remove('show'), 1800);
}
async function act(intent) {
  try {
    const r = await fetch('/api/action', {method: 'POST',
      headers: {'Content-Type': 'application/json'}, body: JSON.stringify(intent)});
    toast(r.ok ? '已送出，等待 IoTtalk 裝置回應…' : '命令被拒絕（不在允許清單）');
  } catch (e) { toast('Dashboard 連線中斷'); }
}
const COLORS = {red: '#ff0000', orange: '#ffa500', yellow: '#ffff00', green: '#00ff00',
                cyan: '#00ffff', blue: '#0000ff', purple: '#8000ff', white: '#ffffff'};
for (const [name, hex] of Object.entries(COLORS)) {
  const b = document.createElement('button');
  b.className = 'swatch'; b.style.background = hex; b.title = name; b.setAttribute('aria-label', '燈光 ' + name);
  b.onclick = () => act({intent: 'light', color: name});
  $('swatches').appendChild(b);
}
const SCENES = [['study', '讀書'], ['lab', '實驗'], ['meeting', '會議'], ['game', '遊戲'], ['rest', '休息'], ['sleep', '睡前']];
for (const [k, label] of SCENES) {
  const b = document.createElement('button');
  b.textContent = label; if (k === 'study') b.className = 'primary';
  b.onclick = () => act({intent: 'scene', action: 'scene', value: k + ($('scenedry').checked ? ':dry' : '')});
  $('scenes').appendChild(b);
}

// ---------- pet sprite: 8 columns x 11 rows, 192x208 cells ----------
const PET = {idle: [0, 7, '待機'], waving: [3, 4, '說話中'], waiting: [6, 6, '聆聽中'],
             jumping: [4, 5, '情境觸發'], review: [8, 6, '處理中'], failed: [5, 8, '需要注意'],
             hot: [6, 6, '流汗中（CPU 滿載）'], tired: [5, 8, '該休息了']};
let petState = 'idle', petFrame = 0;
setInterval(() => {
  const [row, n] = PET[petState] || PET.idle;
  petFrame = (petFrame + 1) % n;
  $('pet').style.backgroundPosition = `${-petFrame * 192}px ${-row * 208}px`;
}, 160);

// ---------- renderers (one per card) ----------
const DEVICES = {pc: 'PCAgent', timer: 'SmartTimer', music: 'MusicPlayer', fun: 'FunHub',
                 market: 'MarketWatch', scene: 'SceneController', pose: 'PoseMonitor（選配）',
                 m2: 'M2 / WeatherReceiver'};

function renderOverview(s) {
  const p = s.pc, w = s.weather, mk = s.market && s.market.prices || {};
  const online = Object.keys(DEVICES).filter(k => s.last_seen[k] != null && s.last_seen[k] < 900).length;
  const tiles = [
    ['IoTtalk 裝置', `${online}/${Object.keys(DEVICES).length}`, '15 分鐘內有回報'],
    ['計時器', s.timer ? `${s.timer.mode === 'study' ? '專注' : '休息'} ${fmt(s.timer.remaining)}` : '未計時', s.timer && s.timer.paused ? '暫停中' : ''],
    ['Bulb', `${Math.round((s.bulb.brightness ?? 1) * 100)}%`, `rgb(${(s.bulb.color || [255, 255, 255]).join(',')})`],
    ['M2 溫度', w.temperature && w.temperature.age <= 30 ? w.temperature.value.toFixed(1) + '°C' : '過期', '遠端量測'],
    ['CPU／記憶體', p ? `${Math.round(p.cpu)}%／${Math.round(p.mem)}%` : '--', p && p.net_down != null ? `↓${kb(p.net_down)}` : ''],
    ['Spotify', s.media ? s.media.split('：').pop().replace(/（[^（]*）$/, '') : '--',
     s.media && /（(.*)）$/.test(s.media) ? s.media.match(/（([^（]*)）$/)[1] : ''],
    ['BTC', mk.BTCUSDT ? money(mk.BTCUSDT) : '--', 'USDT'],
    ['台積電', mk['S:2330.TW'] ? money(mk['S:2330.TW']) : '--', 'TWD'],
  ];
  if ($('tiles').children.length !== tiles.length) {
    $('tiles').innerHTML = tiles.map(() => '<div class="tile"><div class="k"></div><div class="v"></div><div class="s"></div></div>').join('');
  }
  tiles.forEach(([k, v, sub], i) => {
    const t = $('tiles').children[i];
    t.querySelector('.k').textContent = k;
    t.querySelector('.v').className = 'v' + (String(v).length > 12 ? ' long' : '');
    setText(t.querySelector('.v'), v, /^[\d,.]+$/.test(String(v)));
    t.querySelector('.s').textContent = sub;
  });
  const live = s.events[0] && s.now - s.events[0].time < 5;
  document.querySelectorAll('.flow').forEach(f => f.classList.toggle('live', !!live));
  if (live && s.events[0].time !== renderOverview.last) { renderOverview.last = s.events[0].time; $('pet').classList.remove('bounce'); void $('pet').offsetWidth; $('pet').classList.add('bounce'); }
  $('seen').innerHTML = Object.entries(DEVICES).map(([k, n]) => {
    const a = s.last_seen[k], cls = a == null ? 'bad' : a < 120 ? 'ok' : a < 3600 ? 'warn' : 'bad';
    return `<li><span class="dot ${cls}"></span>${esc(n)}<span class="tag" style="margin-left:auto">${ago(a)}</span></li>`;
  }).join('');
  const dl = (s.discord_log || []).slice(0, 12), top = dl[0] ? dl[0].ts : 0;
  if ($('ov_discord').dataset.top !== String(top)) {
    const prev = +($('ov_discord').dataset.top || 0);
    $('ov_discord').dataset.top = top;
    $('ov_discord').innerHTML = dl.length ? dl.map(d =>
      `<li class="${prev && d.ts > prev ? 'new' : ''}"${PRIVATE.test(d.text) ? ' style="filter:blur(6px)"' : ''}><span class="tag">${time(d.ts)}</span><span>${esc(clean(d.text) || d.text.slice(0, 46))}</span>${d.files ? '<span class="tag">📎</span>' : ''}</li>`).join('')
      : '<li class="empty">還沒有訊息</li>';
  }
  if (s.avatar !== petState) { petState = s.avatar; petFrame = 0; }
  const al = s.alerts || [];
  $('petState').textContent = al.length ? '需要注意' : (PET[petState] || PET.idle)[2];
  setText($('say_bubble'), al[0] || (s.timer ? `${s.timer.paused ? '計時暫停' : s.timer.mode === 'study' ? '專注中' : '休息中'}，剩 ${fmt(s.timer.remaining)}`
    : s.events[0] ? clean(s.events[0].text) : '今天想做什麼？'));
}

function renderLife(s) {
  const b = s.bulb, c = b.color || [255, 255, 255], lv = b.brightness ?? 1;
  const rgb = `rgb(${c.map(v => Math.round(v * lv)).join(',')})`;
  $('bulb').style.background = rgb;
  $('bulb').style.setProperty('--glow', lv > 0 ? rgb.replace('rgb', 'rgba').replace(')', ',.55)') : 'transparent');
  $('bulbText').textContent = `${Math.round(lv * 100)}%`;
  const w = s.weather, fresh = k => w[k] && w[k].age <= 30;
  $('temp').textContent = fresh('temperature') ? w.temperature.value.toFixed(1) : '過期';
  $('wx').textContent = `濕度 ${fresh('humidity') ? w.humidity.value.toFixed(1) + '%' : '過期'}　` +
    `CO₂ ${fresh('co2') ? w.co2.value.toFixed(0) + ' ppm' : '過期'}　（超過 30 秒未更新即標示過期）`;
  $('timer').textContent = s.timer ? `${s.pomodoro ? `🍅 ${s.pomodoro.k}/${s.pomodoro.n} ` : ''}${s.timer.mode === 'study' ? '專注' : '休息'} ${fmt(s.timer.remaining)}${s.timer.paused ? '（暫停）' : ''}` : '未計時';
  if (s.scene_text) setText($('scenetext'), s.scene_text);
  $('music').textContent = s.music || '尚無播放器回報';
  $('todos').innerHTML = s.todos.map(t => `<li><span class="tag">#${t.id}</span>${esc(t.title)}</li>`).join('') || '<li class="empty">沒有待辦</li>';
  $('agenda').innerHTML = s.agenda == null
    ? '<li class="empty">未設定行事曆（.env 的 CALENDAR_ICS）</li>'
    : s.agenda.map(([d, t, x]) => `<li><span class="tag">${esc(d)} ${esc(t)}</span>${esc(x)}</li>`).join('')
      || '<li class="empty">今明兩天沒有行程</li>';
}

const CAT_COLOURS = {'開發': '#286ec8', '文書': '#5aa05a', '溝通': '#e69628', '娛樂': '#c8465a', '瀏覽器': '#8264be', '其他': '#969696'};
function renderPC(s) {
  const td = s.today, p = s.pc;
  $('tscore').textContent = td && td.score != null ? `今日專注分數 ${td.score}` : '今日專注分數 --';
  $('tstats').textContent = td ? `專注 ${td.focus_min} 分｜分心 ${td.distract_min} 分｜離開 ${td.away} 次` : '';
  $('ttip').textContent = td ? td.tip : '';
  $('pcstat').className = 'bubble';
  $('pcstat').textContent = p ? `${p.locked ? '已鎖定' : p.idle >= 300 ? '閒置' : '使用中'}｜${(p.app || '無').replace(/\.exe$/i, '')}｜CPU ${Math.round(p.cpu)}%｜記憶體 ${Math.round(p.mem)}%` +
    (p.net_down == null ? '' : `｜網路 ↓${kb(p.net_down)} ↑${kb(p.net_up)}`) +
    (p.battery == null ? '' : `｜電池 ${p.battery}%${p.plugged ? '（充電）' : ''}`) : 'PCAgent 未回報（檢查 DA 與 IoTtalk 綁定）';
  $('pcuse').textContent = s.pc_usage || '';
  const wk = s.pc_week || [];
  if (wk.length) {
    const W = 280, H = 70, bw = 18, gap = W / wk.length, hi = Math.max(1, ...wk.map(d => d[1]));
    $('pcweek').innerHTML = `<line x1="0" y1="${H}" x2="${W}" y2="${H}" stroke="var(--hair)"/>` +
      wk.map(([day, h], k) => {
        const bh = h / hi * (H - 12), x = k * gap + (gap - bw) / 2;
        return `<g data-k="${k}"><rect x="${k * gap}" y="0" width="${gap}" height="${H + 20}" fill="transparent"/>` +
          (h > 0 ? `<path d="M${x},${H} v${-Math.max(bh - 4, 0)} q0,-4 4,-4 h${bw - 8} q4,0 4,4 v${Math.max(bh - 4, 0)} z" fill="var(--signal)"/>` : '') +
          `<text x="${k * gap + gap / 2}" y="${H + 14}" text-anchor="middle" font-size="10" fill="var(--gray)">${esc(day.slice(3))}</text></g>`;
      }).join('');
    $('pcweek').querySelectorAll('g').forEach(g => {
      const [day, h, top] = wk[+g.dataset.k];
      g.onmouseenter = () => { $('pcweektip').textContent = `${day}　${h.toFixed(1)} 小時` + (top ? `　最多：${top}` : ''); };
      g.onmouseleave = () => { $('pcweektip').textContent = ''; };
    });
  }
  const idle = s.pc_idle_apps || [];
  $('pcidle').innerHTML = idle.length ? idle.map(([n, mb, sec]) =>
    `<li>${esc(n.replace(/\.exe$/i, ''))}<span class="tag" style="margin-left:auto">${mb >= 1024 ? (mb / 1024).toFixed(1) + ' GB' : mb + ' MB'}・${(sec / 3600).toFixed(1)} 小時沒用</span>
     <button data-close="${esc(n)}">關閉</button></li>`).join('') : '<li class="empty">目前沒有</li>';
  $('pcidle').querySelectorAll('[data-close]').forEach(b => b.onclick = () => {
    if (confirm(`關閉 ${b.dataset.close}？程式會先詢問是否存檔，關閉前會在本機截圖`)) act({intent: 'pc', action: 'close', value: b.dataset.close});
  });
  const cats = s.life_today || {}, total = Object.values(cats).reduce((a, b) => a + b, 0);
  $('lifebars').innerHTML = total ? Object.entries(cats).sort((a, b) => b[1] - a[1]).map(([c, sec]) =>
    `<div class="bar"><span>${esc(c)}</span><div class="track"><div class="fill" style="width:${(sec / total * 100).toFixed(1)}%;background:${CAT_COLOURS[c] || '#969696'}"></div></div><span class="n">${Math.round(sec / 60)} 分</span></div>`).join('')
    : '<span class="empty">今天還沒有紀錄</span>';
  img($('lifeimg'), s.life_image);
  setText($('media'), s.media || '尚無回報（按「正在播放」）');
  const poseEv = s.events.find(e => e.source === 'pose');
  $('pose_score').textContent = s.pose_score == null ? '分數 --' : `分數 ${s.pose_score}`;
  $('pose_trend').querySelector('polyline').setAttribute('points',
    (s.pose_trend || []).map(([t, v]) => `${(200 - (s.now - t) / 3).toFixed(1)},${(40 - v * 0.4).toFixed(1)}`).join(' '));
  $('pose').textContent = poseEv ? `${poseEv.text}（${ago(Math.round(s.now - poseEv.time))}）` : '未啟動（選配功能）';
}

function renderFun(s) {
  setText($('funtext'), s.fun ? s.fun.text : '尚無結果，按下方任一按鈕');
  img($('funimg'), s.fun && s.fun.image);
  $('tickets').textContent = s.gacha ? `券 ${s.gacha.tickets} 張｜保底剩 ${s.gacha.pity} 抽` : '';
  $('quiz').textContent = s.quiz || '按「今日題目」';
}

function renderMarket(s) {
  const mp = s.market && s.market.prices ? Object.entries(s.market.prices) : [];
  if (!mp.length) {
    $('mprices').innerHTML = '<li class="empty">等待 MarketWatch 第一次回報（每分鐘）</li>';
  } else {
    if ($('mprices').dataset.keys !== mp.map(m => m[0]).join()) {
      $('mprices').dataset.keys = mp.map(m => m[0]).join();
      $('mprices').innerHTML = mp.map(([k]) => `<li>${esc(k.replace(/^S:/, '📊 '))}<span class="read" style="margin-left:auto;font-size:20px"></span></li>`).join('') +
        '<li class="muted" style="font-size:12px"></li>';
    }
    const rows = $('mprices').children;
    mp.forEach(([, v], i) => setText(rows[i].querySelector('.read'), money(v), true));
    rows[rows.length - 1].textContent = `更新於 ${s.market.time || ''}`;
  }
  setText($('mtext'), s.market_text || '尚無查詢');
  img($('mimg'), s.market_image);
}

// folder listings / startup lists are personal: blurred on screen
const PRIVATE = /📂|📁|🚀 開機/;
function renderLogs(s) {
  const dl = s.discord_log || [];
  $('logcount').textContent = dl.length ? dl.length : '';
  const seenTs = renderLogs.ts || 0;
  renderLogs.ts = dl.length ? dl[0].ts : seenTs;
  $('dlog').innerHTML = dl.length ? dl.map(d =>
    `<li class="${seenTs && d.ts > seenTs ? 'new' : ''}" style="display:block${PRIVATE.test(d.text) ? ';filter:blur(6px)' : ''}"><span class="tag">${time(d.ts)}</span> ${esc(d.text)}` +
    (d.files ? d.files.split('|').map(f => /\.png$/.test(f) ? `<img class="thumb" alt="${esc(f)}" src="/fun_out/${encodeURIComponent(f)}">` : `<span class="tag">📎 ${esc(f)}</span>`).join('') : '') +
    '</li>').join('') : '<li class="empty">還沒有訊息（bot 重啟後開始記錄）</li>';
  const seenEv = renderLogs.ev || 0;
  renderLogs.ev = s.events.length ? s.events[0].time : seenEv;
  $('events').innerHTML = s.events.map(e =>
    `<li class="${seenEv && e.time > seenEv ? 'new' : ''}"${PRIVATE.test(e.text) ? ' style="filter:blur(6px)"' : ''}><span class="tag">${time(e.time)} ${esc(e.source)}</span><span>${esc(e.text)}</span></li>`).join('')
    || '<li class="empty">沒有事件</li>';
}

async function refresh() {
  let s;
  try {
    s = await (await fetch('/api/state')).json();
  } catch (e) {
    $('offline').className = 'on'; $('power').className = 'power off';
    return;
  }
  $('offline').className = ''; $('power').className = 'power';
  $('clock').textContent = new Date(s.now * 1000).toLocaleString('zh-TW');
  const al = s.alerts || [];
  $('alerts').className = al.length ? 'on' : '';
  $('alerts').innerHTML = al.map(a => `<div><b>資料過期</b>${esc(a)}</div>`).join('');
  for (const r of [renderOverview, renderLife, renderPC, renderFun, renderMarket, renderLogs]) {
    try { r(s); } catch (e) { console.error(r.name, e); }   // one card never blanks the rest
  }
}

// M2 24 h history: small multiples, one series each (title names it)
const WXH = [['temperature', '溫度', '°C', 1], ['humidity', '濕度', '%', 1], ['co2', 'CO₂', 'ppm', 0]];
async function wxHistory() {
  let h;
  try { h = await (await fetch('/api/weather_history')).json(); } catch (e) { return; }
  const W = 300, H = 56, t0 = h.now - 86400;
  $('wxh').innerHTML = WXH.map(([k, name, unit]) => {
    const pts = h.series[k];
    if (!pts.length) return `<div class="empty">${name}：尚無歷史資料</div>`;
    const vs = pts.map(p => p[1]), lo = Math.min(...vs), hi = Math.max(...vs), span = hi - lo || 1;
    const xy = pts.map(([t, v]) => [(t - t0) / 86400 * W, H - 4 - (v - lo) / span * (H - 8)]);
    return `<div style="margin-bottom:6px"><div class="muted" style="font-size:12px">${name} 24 小時（${lo}–${hi} ${unit}）</div>
      <svg data-k="${k}" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" style="width:100%;height:${H}px;display:block" role="img" aria-label="${name} 24 小時趨勢">
        <line x1="0" y1="${H - 1}" x2="${W}" y2="${H - 1}" stroke="var(--hair)"/>
        <polyline fill="none" stroke="var(--signal)" stroke-width="2" stroke-linejoin="round" points="${xy.map(p => p.map(n => n.toFixed(1)).join(',')).join(' ')}"/>
        <line class="cross" x1="0" x2="0" y1="0" y2="${H}" stroke="var(--ink)" stroke-width="1" visibility="hidden"/>
      </svg></div>`;
  }).join('');
  $('wxh').querySelectorAll('svg').forEach(svg => {
    const [k, name, unit, dp] = WXH.find(w => w[0] === svg.dataset.k), pts = h.series[k];
    svg.onmousemove = e => {
      const r = svg.getBoundingClientRect(), t = t0 + (e.clientX - r.left) / r.width * 86400;
      const p = pts.reduce((a, b) => Math.abs(b[0] - t) < Math.abs(a[0] - t) ? b : a);
      const c = svg.querySelector('.cross'), x = (p[0] - t0) / 86400 * 300;
      c.setAttribute('x1', x); c.setAttribute('x2', x); c.setAttribute('visibility', 'visible');
      $('wxtip').textContent = `${new Date(p[0] * 1000).toLocaleTimeString('zh-TW', {hour12: false, hour: '2-digit', minute: '2-digit'})}　${name} ${p[1].toFixed(dp)} ${unit}`;
    };
    svg.onmouseleave = () => { svg.querySelector('.cross').setAttribute('visibility', 'hidden'); $('wxtip').textContent = ''; };
  });
}
wxHistory(); setInterval(wxHistory, 60000);
refresh(); setInterval(refresh, 2000);
