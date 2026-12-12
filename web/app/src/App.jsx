// SmartLife Desktop Dashboard (React + Tailwind). One poll of /api/state every
// 2 s feeds every tab; IoTtalk and 自動化 poll their own endpoints only while
// open. Every device action goes /api/action -> bot -> IoTtalk.
import {useEffect, useLayoutEffect, useRef, useState} from 'react';
import {usePoll, Toast} from './lib.jsx';
import {initFx} from './fx.js';
import Overview from './tabs/Overview.jsx';
import Life from './tabs/Life.jsx';
import Pc from './tabs/Pc.jsx';
import Fun from './tabs/Fun.jsx';
import Market from './tabs/Market.jsx';
import Info from './tabs/Info.jsx';
import Chat from './tabs/Chat.jsx';
import Iot from './tabs/Iot.jsx';
import Auto from './tabs/Auto.jsx';
import Flows from './tabs/Flows.jsx';
import Logs from './tabs/Logs.jsx';
import Settings from './tabs/Settings.jsx';

const TABS = [
  ['overview', '總覽', Overview], ['life', '生活', Life], ['pc', '電腦', Pc], ['fun', '娛樂', Fun],
  ['ai', 'AI 助理', Chat], ['market', '行情', Market], ['info', '資訊', Info], ['iot', 'IoTtalk', Iot], ['auto', '自動化', Auto], ['flows', '流程設計', Flows],
  ['logs', '紀錄', Logs], ['settings', '設定', Settings],
];
const ids = TABS.map(t => t[0]);

function firstTab() {
  const h = location.hash.replace(/^#\/?/, '');
  if (ids.includes(h)) return h;
  try { const t = localStorage.getItem('tab'); if (ids.includes(t)) return t; } catch (e) { /* private mode */ }
  return 'overview';
}

export default function App() {
  const [tab, setTab] = useState(firstTab), [from, setFrom] = useState(0);
  const [s, err] = usePoll('/api/state', 2000);
  const nav = useRef(), ink = useRef();

  useEffect(() => { initFx(); }, []);
  useEffect(() => {
    const f = () => { const h = location.hash.replace(/^#\/?/, ''); if (ids.includes(h)) go(h); };
    addEventListener('hashchange', f);
    return () => removeEventListener('hashchange', f);
  });

  function go(id, focus) {
    if (id === tab) return;
    setFrom(Math.sign(ids.indexOf(id) - ids.indexOf(tab)));
    setTab(id);
    history.replaceState(null, '', '#/' + id);
    try { localStorage.setItem('tab', id); } catch (e) { /* private mode */ }
    if (focus) setTimeout(() => document.getElementById('tab-' + id)?.focus());
  }

  // orange underline slides to the selected tab
  useLayoutEffect(() => {
    const place = () => {
      const b = document.getElementById('tab-' + tab);
      if (b && ink.current) { ink.current.style.width = b.offsetWidth + 'px'; ink.current.style.transform = `translateX(${b.offsetLeft}px)`; }
    };
    place(); addEventListener('resize', place);
    return () => removeEventListener('resize', place);
  }, [tab]);

  const keys = (e, k) => {
    const n = {ArrowRight: k + 1, ArrowLeft: k - 1, Home: 0, End: ids.length - 1}[e.key];
    if (n == null) return;
    e.preventDefault();
    go(ids[(n + ids.length) % ids.length], true);
  };

  const offline = !!err && !s || !!err;
  const alerts = s?.alerts || [];
  const Panel = TABS.find(t => t[0] === tab)[2];
  const count = s?.discord_log?.length;

  return <>
    <header className="top flex flex-none flex-wrap items-center gap-4 border-b border-hair bg-panel px-pad py-[.9rem]">
      <span className={`power ${offline ? 'off' : ''}`} id="power" title="系統運作中" />
      <h1 className="m-0 text-[1.15rem] font-medium tracking-[.02em]">SmartLife 控制台</h1>
      <span className="text-[.87rem] text-gray">SmartLife Desktop｜所有操作經 Bot 控制器 → IoTtalk 執行</span>
      <span className="num ml-auto text-[.87rem] text-gray" id="clock">{s ? new Date(s.now * 1000).toLocaleString('zh-TW') : '載入中…'}</span>
    </header>
    <nav role="tablist" aria-label="控制台分頁" ref={nav}
         className="relative flex flex-none overflow-x-auto border-b border-hair bg-panel px-pad">
      {TABS.map(([id, label], k) =>
        <button key={id} role="tab" id={'tab-' + id} aria-controls={id} aria-selected={tab === id}
                tabIndex={tab === id ? 0 : -1} onClick={() => go(id)} onKeyDown={e => keys(e, k)}>
          {label}{id === 'logs' && <span className="count" id="logcount">{count || ''}</span>}
        </button>)}
      <span className="ink" aria-hidden="true" ref={ink} />
    </nav>
    {offline && <div id="offline" role="alert" className="on flex-none bg-ink px-pad py-[.6rem] text-[.93rem] text-panel">
      Dashboard 連線中斷，資料可能不是最新（每 2 秒自動重試）</div>}
    {alerts.length > 0 && <div id="alerts" role="alert" className="on flex-none bg-signal px-pad py-[.6rem] text-[.93rem] text-white">
      {alerts.map((a, i) => <div key={i}><b className="mr-2 font-medium">資料過期</b>{a}</div>)}</div>}
    <main className="flex min-h-0 flex-1 flex-col">
      <Panel key={tab} s={s} go={go} from={from} />
    </main>
    <Toast />
  </>;
}

// a tab: grid of cards that fills the screen on desktop, one column on phones
export function TabPanel({id, from, className = '', children}) {
  return (
    <section role="tabpanel" id={id} aria-labelledby={'tab-' + id} style={{'--from': from}}
             className={`enter grid flex-1 grid-cols-1 gap-gap p-gap max-[699px]:px-4 max-[699px]:py-[.6rem] md:grid-cols-2 desk:min-h-0 ${className}`}>
      {children}
    </section>
  );
}
