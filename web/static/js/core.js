// Shared helpers for every card module. All device / Discord text goes
// through esc() before it touches innerHTML.
export const $ = id => document.getElementById(id);
export const esc = t => String(t ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
export const ago = s => s == null ? '無資料' : s < 60 ? `${s} 秒前` : s < 3600 ? `${Math.round(s / 60)} 分前` : `${Math.round(s / 3600)} 小時前`;
export const fmt = s => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
export const kb = b => b >= 1048576 ? (b / 1048576).toFixed(1) + ' MB/s' : Math.round(b / 1024) + ' KB/s';
export const money = v => v >= 1 ? v.toLocaleString('en-US', {maximumFractionDigits: 2}) : String(v);
export const time = t => new Date(t * 1000).toLocaleTimeString('zh-TW', {hour12: false});
// folder / startup lists are blurred on screen, except the pc_test sandbox
export const PRIVATE = /^(?![\s\S]*pc_test)[\s\S]*(📂|📁|🚀 開機)/u;
export const REDUCED = matchMedia('(prefers-reduced-motion: reduce)');

// one short friendly sentence for speech bubbles (no technical tails);
// Array.from keeps emoji whole when cutting
export function clean(t) {
  const s = String(t || '').split('\n')[0].replace(/（[^）]*）|\([^)]*\)/g, '')
    .replace(/https?:\/\/\S+/g, '').split(/[；。]/)[0].trim().replace(/[，、：\s]+$/, '');
  const a = Array.from(s);
  return a.length > 46 ? a.slice(0, 45).join('') + '…' : s;
}

// restart a CSS animation class on an element
export function pulse(el, cls) {
  el.classList.remove(cls); void el.offsetWidth; el.classList.add(cls);
}

// set text; flash when it changed; numbers count up/down to the new value
// and turn green / red for a moment
export function setText(el, v, numeric) {
  v = String(v);
  if (el.dataset.v === v) return;
  const num = x => /^-?[\d,]*\.?\d+/.exec(x || '');     // leading number, unit kept
  const a = num(el.dataset.v), b = num(v);
  el.dataset.v = v;
  pulse(el.closest('.tile, li, .bubble') || el, 'flash');
  const old = a && parseFloat(a[0].replace(/,/g, '')), now = b && parseFloat(b[0].replace(/,/g, ''));
  if (!numeric || !a || !b || now === old || REDUCED.matches) { el.textContent = v; return; }
  el.classList.remove('up', 'down'); void el.offsetWidth;
  el.classList.add(now > old ? 'up' : 'down');
  const unit = v.slice(b[0].length), dp = (b[0].split('.')[1] || '').length, comma = b[0].includes(','), t0 = performance.now();
  const step = t => {
    if (el.dataset.v !== v) return;                    // a newer value took over
    const k = Math.min(1, (t - t0) / 600), e = 1 - (1 - k) ** 3, x = old + (now - old) * e;
    el.textContent = k < 1 ? (comma ? x.toLocaleString('en-US', {minimumFractionDigits: dp, maximumFractionDigits: dp}) : x.toFixed(dp)) + unit : v;
    if (k < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

// speech-bubble text: types out one character at a time (same as the desktop pet)
export function typeText(el, v) {
  v = String(v);
  if (el.dataset.v === v) return;
  el.dataset.v = v;
  pulse(el, 'flash');
  if (REDUCED.matches) { el.textContent = v; return; }
  const chars = Array.from(v);
  let n = 0;
  clearInterval(el._type);
  el._type = setInterval(() => {
    n += 2;
    el.textContent = chars.slice(0, n).join('');
    if (n >= chars.length) clearInterval(el._type);
  }, 30);
}

export const img = (el, name) => {
  if (!name) return;
  const u = '/fun_out/' + name;
  if (!el.src.endsWith(u)) { el.src = u; pulse(el, 'reveal'); }
  el.hidden = false;
};

export function toast(t) {
  const e = $('toast'); e.textContent = t; e.classList.add('show');
  clearTimeout(toast.t); toast.t = setTimeout(() => e.classList.remove('show'), 1800);
}

export async function act(intent) {
  try {
    const r = await fetch('/api/action', {method: 'POST',
      headers: {'Content-Type': 'application/json'}, body: JSON.stringify(intent)});
    toast(r.ok ? '已送出，等待 IoTtalk 裝置回應…' : '命令被拒絕（不在允許清單）');
    if (r.ok) document.dispatchEvent(new CustomEvent('sent'));
  } catch (e) { toast('Dashboard 連線中斷'); }
}
