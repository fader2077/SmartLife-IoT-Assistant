// 總覽: status tiles, assistant, IoTtalk flow + device last-seen, latest Discord posts.
import {$, esc, ago, fmt, kb, money, time, clean, setText, typeText, pulse, PRIVATE} from '../core.js';
import {setPet, petLabel} from '../pet.js';
import {burst} from '../fx.js';

export const DEVICES = {pc: 'PCAgent', timer: 'SmartTimer', music: 'MusicPlayer', fun: 'FunHub',
                        market: 'MarketWatch', scene: 'SceneController', info: 'InfoHub', auto: 'AutoEngine', pose: 'PoseMonitor（選配）',
                        m2: 'M2 / WeatherReceiver'};
let lastEvent = null;

function tiles(s) {
  const p = s.pc, w = s.weather, mk = s.market && s.market.prices || {};
  const online = Object.keys(DEVICES).filter(k => s.last_seen[k] != null && s.last_seen[k] < 900).length;
  const media = s.media || '';
  return [
    ['IoTtalk 裝置', `${online}/${Object.keys(DEVICES).length}`, '15 分鐘內有回報'],
    ['計時器', s.timer ? `${s.timer.mode === 'study' ? '專注' : '休息'} ${fmt(s.timer.remaining)}` : '未計時', s.timer && s.timer.paused ? '暫停中' : ''],
    ['Bulb', `${Math.round((s.bulb.brightness ?? 1) * 100)}%`, `rgb(${(s.bulb.color || [255, 255, 255]).join(',')})`],
    ['M2 溫度', w.temperature && w.temperature.age <= 30 ? w.temperature.value.toFixed(1) + '°C' : '過期', '遠端量測'],
    ['CPU／記憶體', p ? `${Math.round(p.cpu)}%／${Math.round(p.mem)}%` : '--', p && p.net_down != null ? `↓${kb(p.net_down)}` : ''],
    ['Spotify', media ? media.split('：').pop().replace(/（[^（]*）$/, '') : '--', (media.match(/（([^（]*)）$/) || [])[1] || ''],
    ['BTC', mk.BTCUSDT ? money(mk.BTCUSDT) : '--', 'USDT'],
    ['台積電', mk['S:2330.TW'] ? money(mk['S:2330.TW']) : '--', 'TWD'],
  ];
}

export function render(s) {
  const list = tiles(s), box = $('tiles');
  if (box.children.length !== list.length) {
    box.innerHTML = list.map(() => '<div class="tile"><div class="k"></div><div class="v"></div><div class="s"></div></div>').join('');
  }
  list.forEach(([k, v, sub], i) => {
    const t = box.children[i];
    t.querySelector('.k').textContent = k;
    t.querySelector('.v').className = 'v' + (String(v).length > 12 ? ' long' : '');
    setText(t.querySelector('.v'), v, /^[\d,.]+$/.test(String(v)));
    t.querySelector('.s').textContent = sub;
  });

  // a fresh IoTtalk event: packets run through the flow, pet hops, background bursts
  const ev = s.events[0], live = ev && s.now - ev.time < 5;
  document.querySelectorAll('.flow').forEach(f => f.classList.toggle('live', !!live));
  if (live && ev.time !== lastEvent) {
    if (lastEvent !== null) { pulse($('pet'), 'bounce'); burst(); }
    lastEvent = ev.time;
  } else if (lastEvent === null) lastEvent = ev ? ev.time : 0;

  $('seen').innerHTML = Object.entries(DEVICES).map(([k, n]) => {
    const a = s.last_seen[k], cls = a == null ? 'bad' : a < 120 ? 'ok' : a < 3600 ? 'warn' : 'bad';
    return `<li><span class="dot ${cls}"></span>${esc(n)}<span class="tag" style="margin-left:auto">${ago(a)}</span></li>`;
  }).join('');

  const dl = (s.discord_log || []).slice(0, 12), top = dl[0] ? dl[0].ts : 0, ul = $('ov_discord');
  if (ul.dataset.top !== String(top)) {
    const prev = +(ul.dataset.top || 0);
    ul.dataset.top = top;
    ul.innerHTML = dl.length ? dl.map(d =>
      `<li class="${prev && d.ts > prev ? 'new' : ''}"${PRIVATE.test(d.text) ? ' style="filter:blur(6px)"' : ''}><span class="tag">${time(d.ts)}</span><span>${esc(clean(d.text) || d.text.slice(0, 46))}</span>${d.files ? '<span class="tag">📎</span>' : ''}</li>`).join('')
      : '<li class="empty">還沒有訊息</li>';
  }

  setPet(s.avatar);
  const al = s.alerts || [];
  $('petState').textContent = al.length ? '需要注意' : petLabel();
  typeText($('say_bubble'), clean(al[0]) || (s.timer ? `${s.timer.paused ? '計時暫停' : s.timer.mode === 'study' ? '專注中' : '休息中'}，剩 ${fmt(s.timer.remaining)}`
    : (ev && clean(ev.text)) || '今天想做什麼？'));
}
