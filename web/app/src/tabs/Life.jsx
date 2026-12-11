// 生活: Bulb, M2 + 24 h history, SmartTimer, SmartScene, MusicPlayer, todos / agenda.
import {useEffect, useRef, useState} from 'react';
import {TabPanel} from '../App.jsx';
import {Card, Row, Grp, Btn, Num, Typed, List, act, fmt, post} from '../lib.jsx';

const COLORS = {red: '#ff0000', orange: '#ffa500', yellow: '#ffff00', green: '#00ff00',
                cyan: '#00ffff', blue: '#0000ff', purple: '#8000ff', white: '#ffffff'};
const SCENES = [['study', '讀書'], ['lab', '實驗'], ['meeting', '會議'], ['game', '遊戲'], ['rest', '休息'], ['sleep', '睡前']];
const WXH = [['temperature', '溫度', '°C', 1], ['humidity', '濕度', '%', 1], ['co2', 'CO₂', 'ppm', 0]];

const SERIES = ['var(--signal)', '#3b82f6', '#16a34a', '#a855f7'];

// Outdoor CWA stations: county -> township -> station, main + up to 3 compared,
// all through IoTtalk (choice: Join 46; values: Joins 43-45, 48, 50; jumps: Join 49)
function Outdoor({d, now}) {
  const [g, setG] = useState({}), [cty, setCty] = useState(''), [town, setTown] = useState(''), [sid, setSid] = useState('');
  const [msg, setMsg] = useState('');
  useEffect(() => { fetch('/api/stations').then(r => r.json()).then(setG).catch(() => {}); }, []);
  const c = d?.hsinchu?.compare, list = c && now - c.timestamp < 1800 ? c.value.s : [];
  const towns = g[cty] || {}, sts = towns[town] || [];
  const send = (body, text) => post('/api/station', body)
    .then(() => setMsg(text + ' → IoTtalk Join 46，約 10 秒後更新')).catch(() => setMsg('送出失敗'));
  const others = list.slice(1).map(x => x.id);
  const jump = d?.temp_jump;
  const pts = list.filter(x => x.series.length > 1);
  const all = pts.flatMap(x => x.series.map(p => p[1])).filter(v => v != null);
  const lo = Math.min(...all), hi = Math.max(...all), span = hi - lo || 1, W = 600, H = 120;
  return <>
    <Row className="flex-wrap">
      <select id="stcounty" value={cty} onChange={e => { setCty(e.target.value); setTown(''); setSid(''); }} aria-label="縣市">
        <option value="">縣市</option>{Object.keys(g).map(x => <option key={x}>{x}</option>)}</select>
      <select id="sttown" value={town} onChange={e => { setTown(e.target.value); setSid(''); }} aria-label="鄉鎮" disabled={!cty}>
        <option value="">鄉鎮市區</option>{Object.entries(towns).map(([t, v]) => <option key={t} value={t}>{t}（{v.length}）</option>)}</select>
      <select id="ststation" value={sid} onChange={e => setSid(e.target.value)} aria-label="測站" disabled={!town}>
        <option value="">測站</option>{sts.map(([id, n]) => <option key={id} value={id}>{n}</option>)}</select>
      <Btn primary disabled={!sid} onClick={() => send({name: sid}, '設為主站')}>設為主站</Btn>
      <Btn disabled={!sid || others.length >= 3 || others.includes(sid)}
           onClick={() => send({compare: [...others, sid]}, '加入比較')}>加入比較</Btn>
      <Btn disabled={!others.length} onClick={() => send({compare: []}, '清除比較')}>清除比較</Btn>
    </Row>
    <div className="muted small mt-1">{msg || `共 ${Object.values(g).reduce((n, t) => n + Object.values(t).reduce((m, v) => m + v.length, 0), 0)} 站（氣象署開放資料），比較最多 3 站`}</div>
    {list.length ? <table id="stcompare" className="mt-2 w-full text-left">
      <thead><tr><th>測站</th><th>地點</th><th>溫度</th><th>濕度</th><th>天氣</th><th>今日低／高</th><th>觀測</th></tr></thead>
      <tbody>{list.map((x, i) => <tr key={x.id}>
        <td><span style={{color: SERIES[i]}}>●</span> {x.name}{i === 0 ? '（主站）' : ''}</td><td>{x.county}{x.town}</td>
        <td className="num">{x.temp ?? '—'}°C</td><td className="num">{x.hum ?? '—'}%</td><td>{x.weather || '—'}</td>
        <td className="num">{x.low ?? '—'}／{x.high ?? '—'}</td><td className="num">{x.time}</td></tr>)}</tbody></table>
      : <div className="muted mt-2">等待 Join 50（每 10 分鐘，或切換後約 10 秒）</div>}
    {pts.length ? <div className="spark mt-2"><div className="muted small">溫度 24 小時（每小時一點，{lo}–{hi} °C）</div>
      <svg id="stchart" viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label="測站溫度比較">
        <line x1="0" y1={H - 1} x2={W} y2={H - 1} stroke="var(--hair)" />
        {list.map((x, i) => x.series.length > 1 && <polyline key={x.id} className="draw" pathLength="1" fill="none" stroke={SERIES[i]}
          strokeWidth="2" vectorEffect="non-scaling-stroke" strokeLinejoin="round"
          points={x.series.filter(p => p[1] != null).map((p, k, a) => `${(k / Math.max(a.length - 1, 1) * W).toFixed(1)},${(H - 6 - (p[1] - lo) / span * (H - 12)).toFixed(1)}`).join(' ')} />)}
      </svg></div>
      : list.length ? <div className="muted small mt-2">24 小時走勢：歷史資料累積中（每 10 分鐘一筆）</div> : null}
    {jump && now - jump.timestamp < 3600 && <div className={jump.ignored ? 'muted small mt-1' : 'warn mt-1'}>
      🌡️ Join 49（variant）10 分鐘內 {jump.value > 0 ? '+' : ''}{jump.value}°C{jump.ignored ? '（剛切換測站，不算天氣變化）' : '：天氣突然改變'}</div>}
  </>;
}

// values computed inside IoTtalk (Join functions), stale after 5 min
function Derived({d, now}) {
  const fresh = x => x && now - x.timestamp < 300;
  const r = d?.rain, t = d?.temp_diff, cf = d?.comfort, win = d?.window;
  const hc = Object.fromEntries(Object.entries(d?.hsinchu || {}).filter(([, v]) => now - v.timestamp < 1800).map(([k, v]) => [k, v.value]));
  const winFresh = win && now - win.timestamp < 1800;
  return (
    <div id="iotfx" className="derived">
      {fresh(r) ? <span className={r.alert ? 'warn' : ''}>{r.sim ? '🧪 模擬 ' : ''}☔ {r.place} 降雨 <b className="num">{r.value}%</b>
          {r.alert ? '（≥60%：Join 30 判定要帶傘）' : '（<60%）'}</span>
        : <span className="muted">☔ 降雨機率：等待 InfoHub（每分鐘）</span>}
      {fresh(t) ? <span>🌡️ M2 − 氣象署 溫差 <b className="num">{t.value > 0 ? '+' : ''}{t.value}°C</b>（Join 31）</span>
        : <span className="muted">🌡️ 溫差：等待 M2 與 InfoHub 都有新值</span>}
      {fresh(cf) ? <span className={cf.value < 60 ? 'warn' : ''}>😌 舒適度 <b className="num">{cf.value}</b>／100（Join 37：M2 溫度＋濕度＋CO₂）</span>
        : <span className="muted">😌 舒適度：等待 Join 37</span>}
      {hc.temp != null ? <span id="hsinchu">🏫 {hc.station || '戶外測站'} <b className="num">{hc.temp.toFixed(1)}°C</b>{hc.hum != null && <> 濕度 <b className="num">{hc.hum.toFixed(0)}%</b></>} {hc.weather || ''}（Join 43–45）</span>
        : <span className="muted">🏫 戶外氣象站：等待下一次讀取（每 10 分鐘）</span>}
      {winFresh ? <span className={win.value === 1 ? 'warn' : ''}>🪟 開窗建議 <b>{win.value === 1 ? '建議開窗' : '不需要'}</b>（Join 42：M2 CO₂＋戶外測站）</span>
        : <span className="muted">🪟 開窗建議：等待 Join 42</span>}
    </div>
  );
}

// M2 24 h history: small multiples, lines draw in, crosshair readout
function History() {
  const [h, setH] = useState(null), [tip, setTip] = useState(''), [cross, setCross] = useState({});
  useEffect(() => {
    const load = () => fetch('/api/weather_history').then(r => r.json()).then(setH).catch(() => {});
    load(); const t = setInterval(load, 60000); return () => clearInterval(t);
  }, []);
  if (!h) return <div id="wxh" className="mt-3" />;
  const W = 300, H = 56, t0 = h.now - 86400;
  return <>
    <div id="wxh" className="mt-3">
      {WXH.map(([k, name, unit, dp]) => {
        const pts = h.series[k];
        if (!pts.length) return <div key={k} className="empty">{name}：尚無歷史資料</div>;
        const vs = pts.map(p => p[1]), lo = Math.min(...vs), hi = Math.max(...vs), span = hi - lo || 1;
        const xy = pts.map(([t, v]) => [(t - t0) / 86400 * W, H - 4 - (v - lo) / span * (H - 8)]);
        const move = e => {
          const r = e.currentTarget.getBoundingClientRect(), t = t0 + (e.clientX - r.left) / r.width * 86400;
          const p = pts.reduce((a, b) => Math.abs(b[0] - t) < Math.abs(a[0] - t) ? b : a);
          setCross({[k]: (p[0] - t0) / 86400 * W});
          setTip(`${new Date(p[0] * 1000).toLocaleTimeString('zh-TW', {hour12: false, hour: '2-digit', minute: '2-digit'})}　${name} ${p[1].toFixed(dp)} ${unit}`);
        };
        return <div className="spark" key={k}><div className="muted small">{name} 24 小時（{lo}–{hi} {unit}）</div>
          <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label={`${name} 24 小時趨勢`}
               onMouseMove={move} onMouseLeave={() => { setCross({}); setTip(''); }}>
            <line x1="0" y1={H - 1} x2={W} y2={H - 1} stroke="var(--hair)" />
            <polyline className="draw" pathLength="1" fill="none" stroke="var(--signal)" strokeWidth="2" strokeLinejoin="round"
                      vectorEffect="non-scaling-stroke" points={xy.map(p => p.map(n => n.toFixed(1)).join(',')).join(' ')} />
            {cross[k] != null && <line x1={cross[k]} x2={cross[k]} y1="0" y2={H} stroke="var(--ink)" strokeWidth="1" />}
          </svg></div>;
      })}
    </div>
    <div id="wxtip" className="tag mt-1 min-h-[1.4em]">{tip}</div>
  </>;
}

export default function Life({s, from}) {
  const [bri, setBri] = useState(100), [min, setMin] = useState(25), [vol, setVol] = useState(50);
  const [dry, setDry] = useState(false), [todo, setTodo] = useState('');
  const peak = useRef({mode: '', s: 0});
  if (!s) return <TabPanel id="life" from={from}><Card idx="10" title="生活"><div className="loading">載入中…</div></Card></TabPanel>;

  const b = s.bulb, c = b.color || [255, 255, 255], lv = b.brightness ?? 1;
  const rgb = `rgb(${c.map(v => Math.round(v * lv)).join(',')})`;
  const w = s.weather, fresh = k => w[k] && w[k].age <= 30, tm = s.timer;
  const key = tm ? tm.mode : '';
  if (key !== peak.current.mode || !tm || tm.remaining > peak.current.s) peak.current = {mode: key, s: tm ? tm.remaining : 0};
  const left = tm && peak.current.s ? tm.remaining / peak.current.s : 0;
  const scene = k => act({intent: 'scene', action: 'scene', value: k + (dry ? ':dry' : '')});
  const ws = k => act({intent: 'scene', action: 'workspace', value: k + (dry ? ':dry' : '')});

  return (
    <TabPanel id="life" from={from} className="desk:grid-cols-3 desk:grid-rows-[1fr_1fr_auto]">
      <Card idx="10" title="燈泡 IoTtalk Bulb" note="與 Bulb 網頁同步">
        <div className="bulbwrap"><div className="bulb" id="bulb" role="img" aria-label="Bulb 顏色"
             style={{background: rgb, '--glow': lv > 0 ? rgb.replace('rgb', 'rgba').replace(')', ',.55)') : 'transparent'}} />
          <div><Num className="read" id="bulbText" value={`${Math.round(lv * 100)}%`} numeric /></div></div>
        <Row id="swatches">
          {Object.entries(COLORS).map(([name, hex]) =>
            <button key={name} className="swatch" style={{background: hex}} title={name} aria-label={'燈光 ' + name}
                    onClick={() => act({intent: 'light', color: name})} />)}
        </Row>
        <Row>
          <Btn intent={{intent: 'light_on'}}>開燈</Btn>
          <Btn intent={{intent: 'light_off'}}>關燈</Btn>
          <input id="bri" type="range" min="0" max="100" value={bri} onChange={e => setBri(e.target.value)} aria-label="亮度" />
          <button onClick={() => act({intent: 'brightness', value: String(bri)})}>設定亮度</button>
        </Row>
      </Card>
      <Card idx="11" title="M2 氣象站" note="遠端量測，非本房間">
        <div><Num className="read" id="temp" value={fresh('temperature') ? w.temperature.value.toFixed(1) : '過期'} numeric /><span className="unit">°C</span></div>
        <div id="wx" className="muted mt-3">{`濕度 ${fresh('humidity') ? w.humidity.value.toFixed(1) + '%' : '過期'}　CO₂ ${fresh('co2') ? w.co2.value.toFixed(0) + ' ppm' : '過期'}　（超過 30 秒未更新即標示過期）`}</div>
        <History />
        <Grp>IoTtalk 端運算（Join 30 IDF 函式、Join 31／37 多輸入 Join 函式）</Grp>
        <Derived d={s.derived} now={s.now} />
      </Card>
      <Card idx="12" title="專注計時器 SmartTimer" className={tm && !tm.paused ? 'running' : ''} style={{'--left': left}}>
        <div className="read" id="timer">{tm ? `${s.pomodoro ? `🍅 ${s.pomodoro.k}/${s.pomodoro.n} ` : ''}${tm.mode === 'study' ? '專注' : '休息'} ${fmt(tm.remaining)}${tm.paused ? '（暫停）' : ''}` : '未計時'}</div>
        <div className="drain" aria-hidden="true"><span /></div>
        <Row>
          <input id="min" type="number" min="1" max="180" value={min} onChange={e => setMin(e.target.value)} aria-label="分鐘" list="dl-min" className="w-[6.4rem]" />
          <List id="dl-min" values={['15', '25', '30', '45', '50', '60', '90']} />
          <button className="primary" onClick={() => act({intent: 'timer', action: 'study', minutes: String(min)})}>讀書模式</button>
          <Btn intent={{intent: 'timer', action: 'break', minutes: 5}}>休息 5 分</Btn>
          <Btn intent={{intent: 'timer', action: 'pause'}}>暫停</Btn>
          <Btn intent={{intent: 'timer', action: 'resume'}}>繼續</Btn>
          <Btn intent={{intent: 'timer', action: 'stop'}}>停止</Btn>
        </Row>
        <Row><Btn intent={{intent: 'sleep'}}>睡前模式</Btn></Row>
      </Card>
      <Card idx="13" title="生活情境 SmartScene" note="SceneController 經 IoTtalk">
        <Typed id="scenetext" text={s.scene_text || '選一個情境：一次控制計時、Bulb、音量、視窗、音樂與通知'} />
        <Row id="scenes">{SCENES.map(([k, l]) => <button key={k} className={k === 'study' ? 'primary' : ''} onClick={() => scene(k)}>{l}</button>)}</Row>
        <Row><label className="muted flex items-center gap-2"><input type="checkbox" id="scenedry" checked={dry} onChange={e => setDry(e.target.checked)} /> 只預覽（不執行）</label></Row>
        <Grp>工作區（開啟並排列視窗，不關閉任何東西）</Grp>
        <Row className="!mt-1"><button onClick={() => ws('coding')}>寫程式</button><button onClick={() => ws('research')}>查資料</button></Row>
      </Card>
      <Card idx="14" title="本機音樂 MusicPlayer">
        <Typed id="music" text={s.music || '尚無播放器回報'} />
        <Row>
          <Btn intent={{intent: 'music', action: 'previous'}} aria-label="上一首">⏮</Btn>
          <Btn intent={{intent: 'music', action: 'play'}} aria-label="播放">▶</Btn>
          <Btn intent={{intent: 'music', action: 'pause'}} aria-label="暫停播放">⏸</Btn>
          <Btn intent={{intent: 'music', action: 'resume'}} aria-label="繼續播放">⏯</Btn>
          <Btn intent={{intent: 'music', action: 'stop'}} aria-label="停止播放">⏹</Btn>
          <Btn intent={{intent: 'music', action: 'next'}} aria-label="下一首">⏭</Btn>
          <Btn intent={{intent: 'music', action: 'status'}}>狀態</Btn>
        </Row>
        <Row><input id="vol" type="range" min="0" max="100" value={vol} onChange={e => setVol(e.target.value)} aria-label="音量" />
          <button onClick={() => act({intent: 'music', action: 'volume', value: String(vol)})}>設定音量</button></Row>
      </Card>
      <Card idx="15" title="待辦與行程">
        <ul className="plain" id="todos">
          {s.todos.length ? s.todos.map(t => <li key={t.id}><span className="tag">#{t.id}</span>{t.title}</li>) : <li className="empty">沒有待辦</li>}
        </ul>
        <Grp>今明兩天行程（Google 日曆 .ics）</Grp>
        <ul className="plain" id="agenda">
          {s.agenda == null ? <li className="empty">未設定行事曆（.env 的 CALENDAR_ICS）</li>
            : s.agenda.length ? s.agenda.map(([d, t, x], i) => <li key={i}><span className="tag">{d} {t}</span>{x}</li>)
            : <li className="empty">今明兩天沒有行程</li>}
        </ul>
        <Row><input id="todo" placeholder="新增待辦…" maxLength={100} aria-label="新增待辦" value={todo} onChange={e => setTodo(e.target.value)}
                    onKeyDown={e => e.key === 'Enter' && e.currentTarget.nextSibling.click()} />
          <button onClick={() => { if (todo.trim()) { act({intent: 'todo_add', title: todo.trim()}); setTodo(''); } }}>新增</button></Row>
      </Card>
      <Card idx="16" title="戶外氣象站" note="氣象署全部測站，經 IoTtalk Join 46–50" className="desk:col-span-3">
        <Outdoor d={s.derived} now={s.now} />
      </Card>
    </TabPanel>
  );
}
