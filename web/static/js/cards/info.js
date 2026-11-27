// 資訊: latest InfoHub reply (weather, quake, rates, news, timetables).
// Text is escaped first; only https links are turned back into anchors.
import {$, esc} from '../core.js';

const HSR = ['南港', '臺北', '板橋', '桃園', '新竹', '苗栗', '臺中', '彰化', '雲林', '嘉義', '臺南', '左營'];
const TRA = [...document.querySelectorAll('#dl-station option')].map(o => o.value);

function fill(id, values) {
  $(id).innerHTML = values.map(v => `<option value="${esc(v)}">`).join('');
}

async function loadDistricts() {
  try {
    fill('dl-dist', await (await fetch('/api/districts?county=' + encodeURIComponent($('wcounty').value))).json());
  } catch (e) { fill('dl-dist', []); }
}

export function init() {
  $('tmode').onchange = () => {
    const hsr = $('tmode').value === 'hsr';
    fill('dl-station', hsr ? HSR : TRA);
    if (hsr && !HSR.includes($('tfrom').value)) { $('tfrom').value = '臺北'; $('tto').value = '左營'; }
  };
  $('wcounty').onchange = () => { $('wdist').value = ''; loadDistricts(); };
  loadDistricts();
}

export function render(s) {
  const t = s.info_text || '尚無查詢', el = $('infotext');
  if (el.dataset.v === t) return;
  el.dataset.v = t;
  el.innerHTML = esc(t).replace(/https:\/\/[^\s<]+/g,
    u => `<a href="${u}" target="_blank" rel="noopener noreferrer">${u.length > 48 ? u.slice(0, 45) + '…' : u}</a>`);
}
