// 紀錄: every Discord post the bot made, every device event back through IoTtalk.
// Lists rebuild only when something new arrives; new rows slide in.
import {$, esc, time, PRIVATE} from '../core.js';

let seenTs = 0, seenEv = 0;

export function render(s) {
  const dl = s.discord_log || [];
  $('logcount').textContent = dl.length ? dl.length : '';
  const top = dl.length ? dl[0].ts : 0;
  if (top !== seenTs || !$('dlog').dataset.done) {
    $('dlog').dataset.done = 1;
    $('dlog').innerHTML = dl.length ? dl.map(d =>
      `<li class="${seenTs && d.ts > seenTs ? 'new' : ''}"${PRIVATE.test(d.text) ? ' style="filter:blur(6px)"' : ''}><span class="tag">${time(d.ts)}</span> ${esc(d.text)}` +
      (d.files ? d.files.split('|').map(f => /\.png$/.test(f) ? `<img class="thumb" alt="${esc(f)}" src="/fun_out/${encodeURIComponent(f)}">` : `<span class="tag">📎 ${esc(f)}</span>`).join('') : '') +
      '</li>').join('') : '<li class="empty">還沒有訊息（bot 重啟後開始記錄）</li>';
    seenTs = top;
  }
  const evTop = s.events.length ? s.events[0].time : 0;
  if (evTop !== seenEv || !$('events').dataset.done) {
    $('events').dataset.done = 1;
    $('events').innerHTML = s.events.map(e =>
      `<li class="${seenEv && e.time > seenEv ? 'new' : ''}"${PRIVATE.test(e.text) ? ' style="filter:blur(6px)"' : ''}><span class="tag">${time(e.time)} ${esc(e.source)}</span><span>${esc(e.text)}</span></li>`).join('')
      || '<li class="empty">沒有事件</li>';
    seenEv = evTop;
  }
}
