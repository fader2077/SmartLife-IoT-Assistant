// 總覽: status tiles, assistant, IoTtalk flow + device last-seen, latest Discord posts.
import {useEffect, useRef} from 'react';
import {TabPanel} from '../App.jsx';
import {Card, Row, Num, Typed, ago, fmt, kb, money, time, clean, pulse, PRIVATE} from '../lib.jsx';
import Pet, {PET} from '../Pet.jsx';
import {burst} from '../fx.js';

export const DEVICES = {pc: 'PCAgent', timer: 'SmartTimer', music: 'MusicPlayer', fun: 'FunHub',
  market: 'MarketWatch', scene: 'SceneController', info: 'InfoHub', auto: 'AutoEngine', pose: 'PoseMonitor（選配）',
  m2: 'M2 / WeatherReceiver'};

function tiles(s) {
  const p = s.pc, w = s.weather, mk = s.market?.prices || {};
  const online = Object.keys(DEVICES).filter(k => s.last_seen[k] != null && s.last_seen[k] < 900).length;
  const media = s.media || '';
  return [
    ['IoTtalk 裝置', `${online}/${Object.keys(DEVICES).length}`, '15 分鐘內有回報'],
    ['計時器', s.timer ? `${s.timer.mode === 'study' ? '專注' : '休息'} ${fmt(s.timer.remaining)}` : '未計時', s.timer?.paused ? '暫停中' : ''],
    ['Bulb', `${Math.round((s.bulb.brightness ?? 1) * 100)}%`, `rgb(${(s.bulb.color || [255, 255, 255]).join(',')})`],
    ['M2 溫度', w.temperature && w.temperature.age <= 30 ? w.temperature.value.toFixed(1) + '°C' : '過期', '遠端量測'],
    ['CPU／記憶體', p ? `${Math.round(p.cpu)}%／${Math.round(p.mem)}%` : '--', p?.net_down != null ? `↓${kb(p.net_down)}` : ''],
    ['Spotify', media ? media.split('：').pop().replace(/（[^（]*）$/, '') : '--', (media.match(/（([^（]*)）$/) || [])[1] || ''],
    ['BTC', mk.BTCUSDT ? money(mk.BTCUSDT) : '--', 'USDT'],
    ['台積電', mk['S:2330.TW'] ? money(mk['S:2330.TW']) : '--', 'TWD'],
  ];
}

export default function Overview({s, go, from}) {
  const pet = useRef(), lastEvent = useRef(null), prevTop = useRef(0);
  const ev = s?.events?.[0], live = ev && s.now - ev.time < 5;
  // a fresh IoTtalk event: packets run through the flow, pet hops, background bursts
  useEffect(() => {
    if (!s) return;
    if (live && ev.time !== lastEvent.current) {
      if (lastEvent.current !== null) { pulse(pet.current, 'bounce'); burst(); }
      lastEvent.current = ev.time;
    } else if (lastEvent.current === null) lastEvent.current = ev ? ev.time : 0;
  });
  const dl = (s?.discord_log || []).slice(0, 12), top = dl[0]?.ts || 0;
  const prev = prevTop.current;
  useEffect(() => { prevTop.current = top; }, [top]);

  if (!s) return <TabPanel id="overview" from={from}><Card idx="00" title="現在狀態"><div className="loading">載入中…</div></Card></TabPanel>;
  const al = s.alerts || [];
  const say = clean(al[0]) || (s.timer ? `${s.timer.paused ? '計時暫停' : s.timer.mode === 'study' ? '專注中' : '休息中'}，剩 ${fmt(s.timer.remaining)}`
    : (ev && clean(ev.text)) || '今天想做什麼？');

  return (
    <TabPanel id="overview" from={from} className="desk:grid-cols-3 desk:grid-rows-[auto_1fr]">
      <Card idx="00" title="現在狀態" note="每 2 秒更新" className="wide col-span-full">
        <div className="tiles" id="tiles">
          {tiles(s).map(([k, v, sub]) =>
            <div className="tile" key={k}><div className="k">{k}</div>
              <Num as="div" className={'v' + (String(v).length > 12 ? ' long' : '')} value={v} numeric={/^[\d,.]+$/.test(String(v))} />
              <div className="s">{sub}</div></div>)}
        </div>
      </Card>
      <Card idx="01" title="助理 Pixel Weaver" note="桌寵同步顯示">
        <div className="assistant">
          <Pet state={s.avatar} petRef={pet} />
          <div><Typed id="say_bubble" text={say} />
            <div className="muted" id="petState">{al.length ? '需要注意' : (PET[s.avatar] || PET.idle)[2]}</div></div>
        </div>
      </Card>
      <Card idx="02" title="IoTtalk 資料流" note="命令與回報都經過 Join">
        <div className={`flow ${live ? 'live' : ''}`} aria-label="資料流">
          <div className="box">Discord／Dashboard</div><span className="arrow">→</span>
          <div className="box">IoTtalk Join<br /><code>TimerCommand-I</code></div><span className="arrow">→</span>
          <div className="box">裝置 ODF</div>
        </div>
        <div className={`flow back mt-2 ${live ? 'live' : ''}`}>
          <div className="box">Discord／通知</div><span className="arrow">←</span>
          <div className="box">IoTtalk Join<br /><code>TimerNotify-O</code></div><span className="arrow">←</span>
          <div className="box">裝置 IDF</div>
        </div>
        <div className="muted grp">裝置最近一次經 IoTtalk 回報</div>
        <ul className="plain" id="seen">
          {Object.entries(DEVICES).map(([k, n]) => {
            const a = s.last_seen[k], cls = a == null ? 'bad' : a < 120 ? 'ok' : a < 3600 ? 'warn' : 'bad';
            return <li key={k}><span className={`dot ${cls}`} />{n}<span className="tag ml-auto">{ago(a)}</span></li>;
          })}
        </ul>
      </Card>
      <Card idx="03" title="最新 Discord 訊息" note="bot 實際貼出的內容">
        <ul className="plain" id="ov_discord">
          {dl.length ? dl.map(d =>
            <li key={d.ts} className={prev && d.ts > prev ? 'new' : ''} style={PRIVATE.test(d.text) ? {filter: 'blur(6px)'} : undefined}>
              <span className="tag">{time(d.ts)}</span><span>{clean(d.text) || d.text.slice(0, 46)}</span>{d.files && <span className="tag">📎</span>}</li>)
            : <li className="empty">還沒有訊息</li>}
        </ul>
        <Row><button onClick={() => go('logs')}>看全部紀錄</button></Row>
      </Card>
    </TabPanel>
  );
}
