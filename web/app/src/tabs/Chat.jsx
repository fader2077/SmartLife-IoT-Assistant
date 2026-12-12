// AI 助理: chat page like ChatGPT / Claude (layout from the user's animal_disease_assistant
// frontend): conversations on the left, messages in the middle, composer at the bottom.
// Every message is an InfoHub "ask" command with the chat's last turns, so it goes
// TimerCommand-I -> IoTtalk Join 28 -> InfoHub (LLM + read-only tools) -> Join 29.
// The answer arrives whole through IoTtalk; it is typed out here once it lands.
import {useEffect, useRef, useState} from 'react';
import {TabPanel} from '../App.jsx';
import {post, toast, reduced} from '../lib.jsx';

const EXAMPLES = [
  ['🌦', '天氣', '明天臺北會下雨嗎？'], ['🌡', '測站＋M2', '戶外測站跟室內現在幾度？'],
  ['₿', '行情', '比特幣現在多少？'], ['🚄', '車票', '明天早上臺北到新竹的高鐵'],
  ['🖥', '電腦', '我電腦現在狀況如何？'], ['⚡', '電費', '這台電腦今天用了多少電、多少錢？'],
  ['✅', '待辦', '我還有哪些待辦？'], ['📰', '新聞', '今天科技新聞有什麼？'],
  ['💱', '匯率', '日圓現在匯率多少？'], ['🎴', '抽卡規劃', '星鐵墊了70抽，大保底，要幾抽才穩？'], ['⏰', '排程', '每天早上8點告訴我天氣'],
];
const TOOL = {weather: '天氣', station: '測站＋M2', crypto: '幣價', stock: '台股', train: '車票', pc: '電腦狀況',
  power: '耗電電費', todos: '待辦', schedule: '排程', quake: '地震', rate: '匯率', news: '新聞', bus: '公車',
  concert: '演唱會', game: '抽卡規劃'};
const getJSON = u => fetch(u).then(r => r.ok ? r.json() : Promise.reject(r.status));

// light formatting: **bold**, https links, "- " bullets; React escapes everything else
function Inline({t}) {
  return t.split(/(\*\*[^*]+\*\*|https:\/\/\S+)/g).map((p, i) =>
    p.startsWith('**') ? <b key={i}>{p.slice(2, -2)}</b> :
    p.startsWith('https://') ? <a key={i} href={p} target="_blank" rel="noopener noreferrer">{p.length > 48 ? p.slice(0, 45) + '…' : p}</a> : p);
}
function Md({text}) {
  return text.split('\n').map((l, i) => {
    const b = l.match(/^\s*(?:[-•*]|\d+[.)、])\s+(.*)/);
    return b ? <div key={i} className="pl-4 -indent-3">• <Inline t={b[1]} /></div>
      : l.trim() ? <p key={i} className="my-1"><Inline t={l} /></p> : <div key={i} className="h-2" />;
  });
}

// newly arrived answer: typed out a few characters at a time (answers already there show at once)
function Reveal({text, animate, onTick}) {
  const [n, setN] = useState(animate && !reduced() ? 0 : Infinity);
  const chars = useRef(Array.from(text)).current;
  useEffect(() => {
    if (n >= chars.length) return;
    const t = setTimeout(() => { setN(n + 3); onTick?.(); }, 16);
    return () => clearTimeout(t);
  }, [n]);
  return <div className={n < chars.length ? 'caret' : ''}><Md text={n >= chars.length ? text : chars.slice(0, n).join('')} /></div>;
}

function Meta({m}) {
  const x = m.meta || {};
  if (x.error === 'timeout') return null;
  return <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[.78rem] text-gray">
    {(x.tools || []).map(t => <span key={t} className="chip">🔧 {TOOL[t] || t}</span>)}
    {x.tools && !x.tools.length && <span className="chip">沒用工具</span>}
    {x.model && <span className="chip">{x.local === false ? '☁' : '💻'} {x.model}</span>}
    {x.secs > 0 && <span className="chip num">AI {x.secs}s</span>}
    {x.roundtrip > 0 && <span className="chip num" title="TimerCommand-I → Join 28 → InfoHub → Join 29 → TimerNotify-O">IoTtalk 往返 {x.roundtrip}s</span>}
  </div>;
}

function useVoice(onText) {
  const [rec, setRec] = useState(false), mr = useRef(null);
  const toggle = async () => {
    if (rec) { mr.current?.stop(); return; }
    let stream;
    try { stream = await navigator.mediaDevices.getUserMedia({audio: true}); }
    catch { return toast('無法使用麥克風（瀏覽器沒有授權）'); }
    const chunks = [], m = new MediaRecorder(stream);
    m.ondataavailable = e => chunks.push(e.data);
    m.onstop = async () => {
      stream.getTracks().forEach(t => t.stop());
      setRec(false); toast('辨識中（本機 faster-whisper）…');
      const data = await new Promise(ok => { const r = new FileReader(); r.onload = () => ok(r.result); r.readAsDataURL(new Blob(chunks)); });
      const res = await post('/api/voice', {data});
      const text = res.ok ? (await res.json()).text : '';
      text ? onText(text) : toast('沒有聽到內容，請再說一次');
    };
    mr.current = m; m.start(); setRec(true); toast('錄音中… 說完再按一次（最長 30 秒）');
    setTimeout(() => m.state === 'recording' && m.stop(), 30000);
  };
  return [rec, toggle];
}

export default function Chat({from}) {
  const [list, setList] = useState([]), [cid, setCid] = useState(null), [msgs, setMsgs] = useState([]);
  const [q, setQ] = useState(''), [jobs, setJobs] = useState([]), [side, setSide] = useState(false);
  const scroller = useRef(), box = useRef(), seen = useRef(new Set()), fresh = useRef(new Set());
  const pending = msgs.some(m => m.role === 'assistant' && m.text == null);

  const loadList = () => getJSON('/api/chats').then(l => { setList(l); return l; }).catch(() => []);
  const loadMsgs = id => id && getJSON('/api/chats/' + id).then(ms => {
    ms.forEach(m => { if (m.role === 'assistant' && m.text != null && !seen.current.has(m.id) && seen.current.has('p' + m.id)) fresh.current.add(m.id);
                      if (m.text == null) seen.current.add('p' + m.id); else seen.current.add(m.id); });
    setMsgs(ms);
  }).catch(() => {});

  useEffect(() => {
    loadList().then(l => {
      let id = null;
      try { id = +localStorage.getItem('chat') || null; } catch (e) { /* private mode */ }
      setCid(l.some(c => c.id === id) ? id : l[0]?.id ?? null);
      const t = window.__chatAsk;                     // a question sent from the 資訊 tab
      if (t) { window.__chatAsk = null; send(t, true); }
    });
    const j = () => getJSON('/api/agent/jobs').then(setJobs).catch(() => {});
    j(); const t = setInterval(j, 10000); return () => clearInterval(t);
  }, []);
  useEffect(() => {
    seen.current = new Set(); fresh.current = new Set(); setMsgs([]);
    if (cid) { loadMsgs(cid); try { localStorage.setItem('chat', cid); } catch (e) { /* private mode */ } }
  }, [cid]);
  useEffect(() => {                                   // poll fast while a reply is on its way
    if (!cid) return;
    const t = setInterval(() => { loadMsgs(cid); if (!pending) loadList(); }, pending ? 1200 : 6000);
    return () => clearInterval(t);
  }, [cid, pending]);
  const bottom = () => { const e = scroller.current; if (e) e.scrollTop = e.scrollHeight; };
  useEffect(bottom, [msgs.length, pending]);

  async function newChat() {
    const r = await post('/api/chats', {}); const {id} = await r.json();
    await loadList(); setCid(id); setSide(false); setTimeout(() => box.current?.focus());
    return id;
  }
  async function send(text, newOne) {
    const t = (text ?? q).trim().slice(0, 200);
    if (!t || pending) return;
    const id = newOne || !cid ? await newChat() : cid;
    setQ('');
    const r = await post('/api/chats/' + id, {text: t});
    if (!r.ok) return toast('沒送出：問題是空的或對話不存在');
    loadMsgs(id); loadList();
  }
  async function rename(c) {
    const t = prompt('對話名稱', c.title); if (!t?.trim()) return;
    await post('/api/chats', {id: c.id, title: t.trim()}); loadList();
  }
  async function remove(c) {
    if (!confirm(`刪除「${c.title}」？`)) return;
    await post('/api/chats', {id: c.id, delete: true});
    const l = await loadList(); if (c.id === cid) setCid(l[0]?.id ?? null);
  }
  const lastQ = [...msgs].reverse().find(m => m.role === 'user')?.text;
  const [rec, mic] = useVoice(t => send(t));
  const grow = e => { e.style.height = 'auto'; e.style.height = Math.min(e.scrollHeight, 160) + 'px'; };

  return (
    <TabPanel id="ai" from={from} className="md:grid-cols-1 desk:grid-rows-[1fr]">
      <section className="mod chat col-span-full !p-0 desk:!overflow-hidden" id="aichat">
        <div className="grid min-h-[70vh] flex-1 md:grid-cols-[15.5rem_1fr] desk:min-h-0">
          <aside className={`side flex-col border-hair md:flex md:border-r ${side ? 'flex' : 'hidden'}`}>
            <div className="p-3"><button className="primary w-full" id="chatnew" onClick={newChat}>＋ 新對話</button></div>
            <div className="min-h-0 flex-1 overflow-y-auto px-2" id="chatlist">
              {list.length === 0 && <p className="muted small px-2">還沒有對話</p>}
              {list.map(c => <div key={c.id} className={`conv ${c.id === cid ? 'on' : ''}`} onClick={() => { setCid(c.id); setSide(false); }}>
                <div className="min-w-0 flex-1"><div className="truncate">{c.title}</div>
                  <div className="text-[.72rem] text-gray">{c.n} 則｜{new Date(c.updated * 1000).toLocaleString('zh-TW', {month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false})}</div></div>
                <button className="icon" title="重新命名" aria-label="重新命名" onClick={e => { e.stopPropagation(); rename(c); }}>✎</button>
                <button className="icon" title="刪除" aria-label="刪除對話" onClick={e => { e.stopPropagation(); remove(c); }}>✕</button>
              </div>)}
            </div>
            <div className="border-t border-hair p-3 text-[.78rem] text-gray" id="chatjobs">
              <b className="font-medium text-ink">⏰ 排程</b>（答案貼到 Discord）
              {jobs.length ? jobs.map(j => <div key={j.id} className="mt-1 flex items-center gap-1"><span className="min-w-0 flex-1 truncate" title={j.question}>#{j.id} {j.when}：{j.question}</span>
                <button className="icon" title="取消排程" aria-label={'取消排程 ' + j.id} onClick={() => send('取消排程 ' + j.id)}>✕</button></div>)
                : <div className="mt-1">沒有。試試「每天早上8點告訴我天氣」</div>}
              <div className="mt-2">💻 本機 LLM，工具全部唯讀，不會控制任何東西</div>
            </div>
          </aside>

          <div className="flex min-h-0 min-w-0 flex-col">
            <div className="flex items-center gap-2 border-b border-hair px-4 py-2 md:hidden">
              <button className="small" onClick={() => setSide(!side)}>☰ 對話</button>
              <span className="truncate text-[.9rem]">{list.find(c => c.id === cid)?.title || 'AI 助理'}</span>
            </div>
            <div ref={scroller} className="min-h-0 flex-1 overflow-y-auto px-4 py-5" id="chatmsgs">
              <div className="mx-auto flex max-w-[46rem] flex-col gap-5">
                {msgs.length === 0 && <div className="py-8 text-center" id="chatwelcome">
                  <div className="mb-3 text-[2.6rem]">🤖</div>
                  <div className="text-[1.35rem] font-medium">SmartLife AI 助理</div>
                  <p className="muted mx-auto mt-2 max-w-[30rem]">用真實資料回答：天氣、戶外測站與 M2、幣價台股、臺鐵高鐵、電腦狀況與電費、待辦。每個問題都經 IoTtalk 送到 InfoHub。</p>
                  <div className="mx-auto mt-5 grid max-w-[38rem] grid-cols-2 gap-2.5 text-left md:grid-cols-4">
                    {EXAMPLES.map(([i, k, x]) => <button key={x} className="ex" onClick={() => send(x)}>
                      <span className="text-[1.1rem]">{i}</span><b className="block text-[.85rem] font-medium">{k}</b><span className="text-[.78rem] text-gray">{x}</span></button>)}
                  </div>
                </div>}
                {msgs.map(m => m.role === 'user'
                  ? <div key={m.id} className="msg user self-end">{m.text}</div>
                  : <div key={m.id} className="flex gap-3">
                    <div className="avatar">🤖</div>
                    <div className="min-w-0 flex-1 pt-0.5">
                      {m.text == null
                        ? <div className="text-gray"><span className="dots"><i /><i /><i /></span>
                            <span className="ml-2 text-[.85rem]">{m.meta?.stage || '送出中'}</span></div>
                        : <><div className={`answer ${m.meta?.error ? 'text-gray' : ''}`}>
                              <Reveal text={m.text} animate={fresh.current.has(m.id)} onTick={bottom} /></div>
                            <Meta m={m} />
                            <div className="acts mt-1 flex gap-1">
                              <button className="icon" title="複製" aria-label="複製回答" onClick={() => navigator.clipboard?.writeText(m.text).then(() => toast('已複製'))}>⧉</button>
                              {m.id === msgs.at(-1).id && lastQ && <button className="icon" title="重新回答" aria-label="重新回答" onClick={() => send(lastQ)}>↻</button>}
                            </div></>}
                    </div>
                  </div>)}
              </div>
            </div>
            <div className="px-4 pb-4 pt-2">
              <div className="composer mx-auto max-w-[46rem]">
                <textarea ref={box} id="chatq" rows={1} maxLength={200} value={q} aria-label="問題"
                          placeholder={pending ? 'AI 查資料中…' : '問點什麼（Enter 送出，Shift+Enter 換行）'}
                          onChange={e => { setQ(e.target.value); grow(e.target); }}
                          onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(); } }} />
                <button id="chatmic" className={`icon big ${rec ? 'rec' : ''}`} onClick={mic} aria-pressed={rec} title="語音提問（本機轉文字）">{rec ? '⏹' : '🎤'}</button>
                <button id="chatsend" className="primary send" onClick={() => send()} disabled={pending || !q.trim()} aria-label="送出">↑</button>
              </div>
              <p className="muted mx-auto mt-1.5 max-w-[46rem] text-center text-[.72rem]">問題 → TimerCommand-I → IoTtalk Join 28 → InfoHub（AI＋唯讀工具）→ Join 29 → 這裡。AI 可能出錯，數字以工具資料為準。</p>
            </div>
          </div>
        </div>
      </section>
    </TabPanel>
  );
}
