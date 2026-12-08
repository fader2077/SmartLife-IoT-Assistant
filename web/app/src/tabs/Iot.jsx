// IoTtalk: the real project wiring (devices, joins) drawn from classgui data,
// live Monitor values (what IoTtalk actually delivered), the colour the Bulb
// receives, and the scripted Simulation demo. Polled only while this tab is open.
import {useMemo, useState} from 'react';
import {TabPanel} from '../App.jsx';
import {Card, Row, toast, post, usePoll, time} from '../lib.jsx';

const val = row => row ? row.slice(1).join(', ') : '—';
const rgbOf = row => row && row.length >= 4 ? row.slice(1, 4).map(v => Math.max(0, Math.min(255, Math.round(+v)))) : null;

function Wiring({d, live}) {
  const W = 1000, RH = 22, PAD = 30;
  const g = useMemo(() => {
    const rows = side => d.devices.filter(x => x.side === side).flatMap(dev =>
      dev.features.map((f, i) => ({dev, f: f[0], id: f[1], first: i === 0})));
    const ins = rows('in'), outs = rows('out'), y = {};
    ins.forEach((r, i) => y['i' + r.id] = PAD + i * RH); outs.forEach((r, i) => y['o' + r.id] = PAD + i * RH);
    // each join sits at the mean height of its features, spread so circles never overlap
    const joins = d.joins.map(j => {
      const ys = [...j.idf.map(i => y['i' + i]), ...j.odf.map(o => y['o' + o])].filter(v => v != null);
      return {...j, jy: ys.length ? ys.reduce((a, b) => a + b) / ys.length : PAD};
    }).sort((a, b) => a.jy - b.jy);
    joins.forEach((j, i) => { if (i) j.jy = Math.max(j.jy, joins[i - 1].jy + 24); });
    const H = Math.max(PAD * 2 + Math.max(ins.length, outs.length) * RH, (joins.at(-1)?.jy || 0) + PAD);
    return {ins, outs, y, joins, H};
  }, [JSON.stringify([d.devices, d.joins])]);
  const {ins, outs, y, joins, H} = g, jx = W / 2;
  const curve = (x1, y1, x2, y2) => `M${x1},${y1} C${(x1 + x2) / 2},${y1} ${(x1 + x2) / 2},${y2} ${x2},${y2}`;
  const label = (r, x, anchor) =>
    <text key={anchor + r.id} x={x} y={y[(anchor === 'end' ? 'i' : 'o') + r.id] + 4} textAnchor={anchor} className={r.dev.bound ? '' : 'unbound'}>
      {r.first && <tspan className="dev">{r.dev.name} </tspan>}{r.f.replace(/_314833008$/, '')}</text>;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="wires" role="img" aria-label="IoTtalk 專案接線圖">
      {joins.map(j => <g key={j.name} data-join={j.name} className={live.has(j.name) ? 'live' : ''}>
        {j.idf.filter(i => y['i' + i] != null).map(i => <path key={'i' + i} d={curve(300, y['i' + i], jx - 14, j.jy)} />)}
        {j.odf.filter(o => y['o' + o] != null).map(o => <path key={'o' + o} d={curve(jx + 14, j.jy, 700, y['o' + o])} />)}
        <circle cx={jx} cy={j.jy} r="11" /><text x={jx} y={j.jy + 4} textAnchor="middle" className="jn">{j.name.replace('Join ', '')}</text></g>)}
      {ins.map(r => label(r, 292, 'end'))}{outs.map(r => label(r, 708, 'start'))}
      <text x="292" y="14" textAnchor="end" className="hd">IDF（輸入）</text>
      <text x={jx} y="14" textAnchor="middle" className="hd">Join</text>
      <text x="708" y="14" className="hd">ODF（輸出）</text>
    </svg>
  );
}

function Drift() {
  const [d, , reload] = usePoll('/api/iottalk/drift', 4000);
  const run = async () => { await post('/api/iottalk/drift', {}); toast('開始比對（約 1 分鐘）'); reload(); };
  const ok = d && d.t && !d.changes?.length;
  return (
    <Card idx="74" title="設定快照與差異" note="IoTtalk 專案 vs Git 裡的基準（每天 05:20 自動比對）">
      <div className="chips">
        {!d ? <span className="chip">載入中…</span> : !d.has_baseline ? <span className="chip c-bad">尚未建立基準</span> : <>
          <span className={`chip ${d.busy ? 'c-warn' : ok ? 'c-ok' : d.t ? 'c-bad' : ''}`}>
            {d.busy ? '比對中…' : !d.t ? '尚未比對' : ok ? '與基準相同' : `${d.changes.length} 項不同`}</span>
          {d.t && <span className="chip">比對 {time(d.t)}（{d.joins} 條 Join）</span>}
          {d.baseline && <span className="chip">基準 {new Date(d.baseline * 1000).toLocaleDateString('zh-TW')}</span>}</>}
      </div>
      {d?.changes?.length > 0 && <ul className="plain">{d.changes.map((c, i) => <li key={i}>{c}</li>)}</ul>}
      <Row className="!mt-1"><button id="driftbtn" disabled={d?.busy} onClick={run}>立即比對</button></Row>
      <p className="muted small">比對裝置方塊、每條 Join 的輸入／輸出、IDF 與 Join 函式原始碼（雜湊）、參數順序；Bulb 綁定名稱每天會變，不列入。</p>
    </Card>
  );
}

// Virtual remote: official Remote_control IDFs Knob1 / Knob2 / Switch1 -> one
// Join (39) whose join function packs them -> WeatherReceiver applies them.
function Remote() {
  const [d] = usePoll('/api/remote', 3000);
  const [drag, setDrag] = useState({});
  const s = d?.state || {}, a = d?.applied || {};
  const send = async body => {
    const r = await post('/api/remote', body);
    toast(r.ok ? '已送出：遙控器 → IoTtalk Join 39' : '遙控器送出失敗');
  };
  const pct = (k, f) => drag[k] ?? (s[f] != null ? Math.round(s[f] * 100) : 50);
  const knob = (k, f, label) => (
    <label className="row items-center gap-3">{label}
      <input type="range" id={'rc_' + k} min="0" max="100" step="5" value={pct(k, f)}
             onChange={e => setDrag({...drag, [k]: +e.target.value})}
             onPointerUp={e => { send({[k]: +e.target.value}); setDrag({...drag, [k]: undefined}); }}
             onKeyUp={e => send({[k]: +e.target.value})} />
      <span className="num">{pct(k, f)}%</span></label>);
  return (
    <Card idx="74" title="虛擬遙控器" note="IoTtalk 官方 Remote_control 裝置 → Join 39">
      <p className="muted small">Knob1 燈泡亮度、Knob2 電腦音量、Switch1 開關燈。三個 IDF 進同一個 Join，IoTtalk 的 join 函式把它們合成一個指令，再由 WeatherReceiver 套用。</p>
      {knob('brightness', 'knob1', 'Knob1 亮度')}
      {knob('volume', 'knob2', 'Knob2 音量')}
      <label className="row items-center gap-3"><input type="checkbox" id="rc_on" checked={!!s.switch1}
             onChange={e => send({light: e.target.checked ? 1 : 0})} /> Switch1 開燈</label>
      <div id="rc_done" className="bubble">{a.t ? `IoTtalk 送達 ${time(a.t)}：${JSON.stringify(a.cmd)}` : '尚未收到 IoTtalk 回傳'}</div>
    </Card>
  );
}

// Cross-group interface: SmartLifeLink_314833008, public DFs other groups join
// (docs/INTERFACE.md). Shows what we publish and what came in.
const FOCUS = ['0 待命', '1 讀書', '2 休息'];
function Link() {
  const [d] = usePoll('/api/peer', 3000);
  const o = d?.out || {}, m = d?.message, v = d?.value;
  const cell = (k, f = x => x) => o[k] ? <><b className="num">{f(o[k].value)}</b> <span className="muted">{time(o[k].t)}</span></> : <span className="muted">—</span>;
  return (
    <Card idx="75" title="跨組介接 SmartLifeLink" note="公開的 IDF／ODF，別組在自己的專案加 Join 就能接">
      <table className="livetab"><tbody id="peerout">
        <tr><th>FocusMode-I</th><td>{cell('FocusMode', x => FOCUS[x] || x)}</td></tr>
        <tr><th>Comfort-I</th><td>{cell('Comfort')}</td></tr>
        <tr><th>LifeEvent-I</th><td>{cell('LifeEvent')}</td></tr>
        <tr><th>PeerMessage-O</th><td id="peermsg">{m ? <>{m.text} <span className="muted">{time(m.t)}{m.loopback ? '（自我測試 Join 41）' : ''}</span></> : <span className="muted">尚未收到</span>}</td></tr>
        <tr><th>PeerValue-O</th><td id="peerval">{v ? <><b className="num">{v.value}</b> <span className="muted">{time(v.t)}</span></> : <span className="muted">尚未收到</span>}</td></tr>
      </tbody></table>
      <p className="muted small">上面三個是我們送出去的，下面兩個是別組送進來的：文字會貼到 Discord，數值可以在「自動化」用「別組數值」當條件。規格見 docs/INTERFACE.md。</p>
    </Card>
  );
}

export default function Iot({from}) {
  const [d, err, reload] = usePoll('/api/iottalk', 3000);
  const L = d?.live || {}, j2 = L['Join 2']?.out, j32 = L['Join 32']?.out;
  const src = j32 && (!j2 || j32[0] > j2[0]) ? ['Join 32（SimPanel 模擬）', j32] : ['Join 2（DiscordBridge）', j2];
  const c = rgbOf(src[1]);
  const live = new Set(Object.entries(L).filter(([, v]) => v.out).map(([k]) => k));
  const dm = d?.demo || {};
  const start = async () => {
    const r = await post('/api/iottalk/sim', {});
    toast(r.ok && (await r.json()).started ? 'Simulation 示範開始（約 40 秒）' : '示範已在進行中');
    reload();
  };
  return (
    <TabPanel id="iot" from={from} className="desk:grid-cols-[1.7fr_1fr] desk:grid-rows-[auto_1fr_auto_auto_auto]">
      <Card idx="70" title="IoTtalk 接線圖" note="SmartLife_314833008 實際設定，每 3 秒更新" id="iotwire" className="desk:row-span-5">
        <div id="iotstate" className="chips">
          {err && !d ? <span className="chip c-bad">IoTtalk 連線失敗：{err}</span> : !d ? <span className="chip">載入中…</span> : <>
            <span className={`chip ${d.project_on ? 'c-ok' : 'c-bad'}`}>專案 {d.project_on ? '執行中' : '停止'}</span>
            <span className={`chip ${d.simulation ? 'c-warn' : ''}`}>Simulation {d.simulation ? '開啟' : '關閉'}</span>
            <span className="chip">{d.devices.filter(x => x.bound).length}/{d.devices.length} 個方塊已綁定</span>
            <span className="chip">{d.joins.length} 條 Join</span></>}
        </div>
        <div id="iotmap" className="iotmap">{d && <Wiring d={d} live={live} />}</div>
      </Card>
      <Card idx="71" title="Bulb 實際收到" note="IoTtalk Monitor（Join 2 ／ 32 輸出）">
        <div className="row !mt-0 items-center gap-5">
          <div id="iotbulb" className="bulb big" aria-label="IoTtalk 送到 Bulb 的顏色"
               style={c ? {background: `rgb(${c})`, '--glow': `rgba(${c},.55)`} : undefined} />
          <div id="iotbulbtxt">{c ? <>Color-O <b className="num">{c.join(', ')}</b><br /><span className="muted">{src[0]}　{src[1][0]}</span></> : '等待 Monitor…'}</div>
        </div>
        <p className="muted small">這是 IoTtalk 伺服器真的送給 Bulb Color-O 的值，不是 Dashboard 自己記的目標狀態。</p>
      </Card>
      <Card idx="72" title="Join 即時數值" note="輸入 → 輸出（含 IoTtalk 函式運算）">
        <table className="livetab"><thead><tr><th>Join</th><th>IDF 輸入</th><th>送到 ODF</th><th>時間</th></tr></thead>
          <tbody id="iotlive">{Object.entries(L).map(([name, v]) =>
            <tr key={name}><th>{name}</th><td className="num">{(v.in || []).map(val).join(' ｜ ')}</td>
              <td className="num">{val(v.join || v.out)}</td><td className="muted">{(v.out || [])[0] || ''}</td></tr>)}</tbody></table>
      </Card>
      <Card idx="73" title="Simulation 示範" note="只驅動未綁定的 SimPanel 方塊">
        <p className="muted small">開啟 IoTtalk Simulation → SimPanel 用 Step 送 3 個隨機顏色（Join 32 → Bulb）→ 輸入降雨 80%（Join 33 函式判定要帶傘 → Discord）→ 關閉 Simulation，真實資料恢復。M2 真實數值不會被模擬值覆蓋。</p>
        <Row><button className="primary" id="simbtn" disabled={!!dm.running} onClick={start}>{dm.running ? 'Simulation 示範進行中…' : '開始 Simulation 示範'}</button></Row>
        <ul className="plain scroll" id="simlog">
          {(dm.log || []).length ? dm.log.map(([t, x], i) => <li key={i}><span className="tag">{t}</span>{x}</li>) : <li className="empty">尚未執行</li>}
        </ul>
      </Card>
      <Remote />
      <Link />
      <Drift />
    </TabPanel>
  );
}
