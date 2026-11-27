// Shared helpers for every tab: commands, toast, polling, animated readouts.
// React escapes all text, so device / Discord strings are never raw HTML.
import {useEffect, useRef, useState} from 'react';

export const ago = s => s == null ? '無資料' : s < 60 ? `${s} 秒前` : s < 3600 ? `${Math.round(s / 60)} 分前` : `${Math.round(s / 3600)} 小時前`;
export const fmt = s => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
export const kb = b => b >= 1048576 ? (b / 1048576).toFixed(1) + ' MB/s' : Math.round(b / 1024) + ' KB/s';
export const money = v => v >= 1 ? v.toLocaleString('en-US', {maximumFractionDigits: 2}) : String(v);
export const time = t => new Date(t * 1000).toLocaleTimeString('zh-TW', {hour12: false});
// folder / startup lists are blurred on screen, except the pc_test sandbox
export const PRIVATE = /^(?![\s\S]*pc_test)[\s\S]*(📂|📁|🚀 開機)/u;
export const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches ||
  document.documentElement.dataset.motion === 'off';

// one short friendly sentence for speech bubbles; Array.from keeps emoji whole
export function clean(t) {
  const s = String(t || '').split('\n')[0].replace(/（[^）]*）|\([^)]*\)/g, '')
    .replace(/https?:\/\/\S+/g, '').split(/[；。]/)[0].trim().replace(/[，、：\s]+$/, '');
  const a = Array.from(s);
  return a.length > 46 ? a.slice(0, 45).join('') + '…' : s;
}

export function pulse(el, cls) {
  if (!el) return;
  el.classList.remove(cls); void el.offsetWidth; el.classList.add(cls);
}

// ---- toast + commands ----
const listeners = new Set();
export function toast(t) { listeners.forEach(f => f(t)); }
export function Toast() {
  const [msg, setMsg] = useState(''), [show, setShow] = useState(false), timer = useRef();
  useEffect(() => {
    const f = t => { setMsg(t); setShow(true); clearTimeout(timer.current); timer.current = setTimeout(() => setShow(false), 1800); };
    listeners.add(f); return () => listeners.delete(f);
  }, []);
  return <div id="toast" role="status" className={show ? 'show' : ''}>{msg}</div>;
}

export async function post(url, body) {
  return fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
}

// every device command: whitelisted intent -> bot -> IoTtalk
export async function act(intent) {
  try {
    const r = await post('/api/action', intent);
    toast(r.ok ? '已送出，等待 IoTtalk 裝置回應…' : '命令被拒絕（不在允許清單）');
    if (r.ok) document.dispatchEvent(new CustomEvent('sent'));
  } catch (e) { toast('Dashboard 連線中斷'); }
}
window.act = act;                                // for tools/record_demo.py

// poll a JSON endpoint while `active` (and the page is visible)
export function usePoll(url, ms, active = true) {
  const [data, setData] = useState(null), [error, setError] = useState(null), busy = useRef(false);
  const load = useRef();
  load.current = async () => {
    if (!active || document.hidden || busy.current) return;
    busy.current = true;
    try {
      const r = await fetch(url), d = await r.json();
      if (!r.ok) throw new Error(d.error || r.status);
      setData(d); setError(null);
    } catch (e) { setError(e.message || String(e)); }
    finally { busy.current = false; }
  };
  useEffect(() => {
    load.current();
    const t = setInterval(() => load.current(), ms);
    const v = () => load.current();
    document.addEventListener('visibilitychange', v);
    return () => { clearInterval(t); document.removeEventListener('visibilitychange', v); };
  }, [url, ms, active]);
  return [data, error, () => load.current()];
}

// ---- animated readouts ----
// <Num>: flashes when the value changes; numbers count to the new value and
// turn green / red for a moment.
export function Num({value, numeric, className = '', as: Tag = 'span', ...rest}) {
  const el = useRef(), prev = useRef(null);
  const v = String(value);
  useEffect(() => {
    const e = el.current, old = prev.current;
    prev.current = v;
    if (old === null || old === v) { e.textContent = v; return; }
    pulse(e.closest('.tile, li, .bubble') || e, 'flash');
    const num = x => /^-?[\d,]*\.?\d+/.exec(x || '');
    const a = num(old), b = num(v);
    if (!numeric || !a || !b || reduced()) { e.textContent = v; return; }
    const from = parseFloat(a[0].replace(/,/g, '')), to = parseFloat(b[0].replace(/,/g, ''));
    if (from === to) { e.textContent = v; return; }
    e.classList.remove('up', 'down'); void e.offsetWidth; e.classList.add(to > from ? 'up' : 'down');
    const unit = v.slice(b[0].length), dp = (b[0].split('.')[1] || '').length, comma = b[0].includes(','), t0 = performance.now();
    let raf;
    const step = t => {
      const k = Math.min(1, (t - t0) / 600), x = from + (to - from) * (1 - (1 - k) ** 3);
      e.textContent = k < 1 ? (comma ? x.toLocaleString('en-US', {minimumFractionDigits: dp, maximumFractionDigits: dp}) : x.toFixed(dp)) + unit : v;
      if (k < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [v, numeric]);
  return <Tag ref={el} className={className} {...rest} />;
}

// <Typed>: speech-bubble text typed out two characters at a time
export function Typed({text, className = 'bubble', id, ...rest}) {
  const el = useRef(), prev = useRef(null);
  const v = String(text ?? '');
  useEffect(() => {
    const e = el.current;
    if (prev.current === v) return;
    const first = prev.current === null;
    prev.current = v;
    if (first || reduced()) { e.textContent = v; return; }
    pulse(e, 'flash');
    const chars = Array.from(v);
    let n = 0;
    const t = setInterval(() => { n += 2; e.textContent = chars.slice(0, n).join(''); if (n >= chars.length) clearInterval(t); }, 30);
    return () => clearInterval(t);
  }, [v]);
  return <div ref={el} id={id} className={className} {...rest} />;
}

// FunHub / MarketWatch / LifeAnalytics images drawn on this PC
export function Img({name, id, alt, className = 'img'}) {
  const el = useRef();
  useEffect(() => { if (name) pulse(el.current, 'reveal'); }, [name]);
  return <img ref={el} id={id} alt={alt} className={className} hidden={!name} src={name ? '/fun_out/' + name : undefined} />;
}

// card shell: index number, title, note
export function Card({idx, title, note, className = '', id, children, ...rest}) {
  return (
    <section className={`mod ${className}`} id={id} {...rest}>
      <h2><span className="idx">{idx}</span>{title}{note && <span className="note">{note}</span>}</h2>
      {children}
    </section>
  );
}

export const Row = ({className = '', ...p}) => <div className={`row ${className}`} {...p} />;
export const Grp = ({children, className = ''}) => <div className={`muted grp ${className}`}>{children}</div>;
export const Btn = ({intent, primary, className = '', children, ...p}) =>
  <button className={`${primary ? 'primary ' : ''}${className}`} onClick={intent ? () => act(intent) : undefined} {...p}>{children}</button>;

export const COUNTIES = ['臺北市', '新北市', '基隆市', '桃園市', '新竹市', '新竹縣', '苗栗縣', '臺中市', '彰化縣', '南投縣', '雲林縣',
  '嘉義市', '嘉義縣', '臺南市', '高雄市', '屏東縣', '宜蘭縣', '花蓮縣', '臺東縣', '澎湖縣', '金門縣', '連江縣'];
export const TRA = ['臺北', '板橋', '桃園', '中壢', '新竹', '竹南', '苗栗', '臺中', '彰化', '嘉義', '臺南', '高雄', '屏東', '宜蘭',
  '花蓮', '臺東', '基隆', '松山', '南港', '萬華', '樹林', '鶯歌', '楊梅', '湖口', '竹北', '豐原', '員林', '斗六', '新營', '新左營', '鳳山', '羅東', '瑞芳'];
export const HSR = ['南港', '臺北', '板橋', '桃園', '新竹', '苗栗', '臺中', '彰化', '雲林', '嘉義', '臺南', '左營'];
export const List = ({id, values}) => <datalist id={id}>{values.map(v =>
  Array.isArray(v) ? <option key={v[0]} value={v[0]} label={v[1]} /> : <option key={v} value={v} />)}</datalist>;
