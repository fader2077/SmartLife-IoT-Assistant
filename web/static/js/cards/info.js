// 資訊: latest InfoHub reply (weather, quake, rates, news, timetables).
// Text is escaped first; only https links are turned back into anchors.
import {$, esc} from '../core.js';

export function render(s) {
  const t = s.info_text || '尚無查詢', el = $('infotext');
  if (el.dataset.v === t) return;
  el.dataset.v = t;
  el.innerHTML = esc(t).replace(/https:\/\/[^\s<]+/g,
    u => `<a href="${u}" target="_blank" rel="noopener noreferrer">${u.length > 48 ? u.slice(0, 45) + '…' : u}</a>`);
}
