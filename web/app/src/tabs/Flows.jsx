// 流程設計: build your own multi-step flow from the same safe step kinds the
// built-in flows use (Node-RED / Home Assistant script style), and habit
// suggestions learned from history. Saved flows can be picked by any rule and
// run through IoTtalk like the built-in ones; validation is server side
// (automation.clean_flow: fixed step kinds, DO_MENU actions only).
import {useState} from 'react';
import {TabPanel} from '../App.jsx';
import {Card, Row, toast, post, act, usePoll} from '../lib.jsx';
import {CondRow} from './Auto.jsx';

const KINDS = [['say', 'Discord 訊息'], ['notify', 'Windows 通知'], ['light', 'Bulb 燈光'], ['ramp', '亮度漸變'],
               ['wait', '等待'], ['until', '等到條件成立'], ['event', '等待裝置事件'], ['do', '裝置動作']];
const KIND = Object.fromEntries(KINDS);
const kindOf = s => KINDS.find(([k]) => k in s)?.[0];
const hex = rgb => '#' + rgb.map(v => v.toString(16).padStart(2, '0')).join('');
const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
const toTime = v => String(v).padStart(4, '0').replace(/(\d\d)(\d\d)/, '$1:$2');
// conds as the form edits them (hh:mm strings) <-> as the server stores them
const formConds = cs => cs.map(([k, op, v]) => [k, op, k === 'hhmm' ? toTime(v) : String(v)]);
const apiConds = cs => cs.map(([k, op, v]) => [k, op, k === 'hhmm' ? String(v).replace(':', '').replace(/^0+(?=\d)/, '') : v]);

function blankStep(kind, menu) {
  return {say: {say: ''}, notify: {notify: ''}, light: {light: [0, 200, 255], brightness: 1},
          ramp: {ramp: [1, 0.2], steps: 3, every: 2}, wait: {wait: 10},
          until: {until: [['co2', '<', '800']], timeout: 300},
          event: {event: Object.keys(menu.events)[0], timeout: 1800},
          do: {do: Object.keys(menu.do)[0]}}[kind];
}

function StepFields({s, set, menu, d}) {
  const k = kindOf(s), num = (key, min, max) => e => set({...s, [key]: Math.max(min, Math.min(max, +e.target.value || 0))});
  if (k === 'say' || k === 'notify')
    return <input className="grow min-w-[12rem]" maxLength={200} aria-label="文字" placeholder="要顯示的文字" value={s[k]} onChange={e => set({...s, [k]: e.target.value})} />;
  if (k === 'light') {
    const mode = typeof s.light === 'string' ? s.light : 'color';
    return <>
      <select aria-label="燈光動作" value={mode} onChange={e => set(e.target.value === 'color' ? {light: [0, 200, 255], brightness: 1} : {light: e.target.value})}>
        <option value="color">設定顏色</option><option value="save">記住目前顏色</option><option value="restore">還原記住的顏色</option></select>
      {mode === 'color' && <>
        <input type="color" className="w-[4rem] shrink-0" aria-label="顏色" value={hex(s.light)} onChange={e => set({...s, light: rgb(e.target.value)})} />
        <label className="lbl">亮度<input type="number" className="w-[4.6rem]" min="0" max="100" aria-label="亮度"
          value={Math.round((s.brightness ?? 1) * 100)} onChange={e => set({...s, brightness: Math.max(0, Math.min(100, +e.target.value)) / 100})} />%</label></>}
    </>;
  }
  if (k === 'ramp')
    return <>
      {[0, 1].map(i => <label key={i} className="lbl">{i ? '到' : '從'}<input type="number" className="w-[4.6rem]" min="0" max="100" aria-label={i ? '結束亮度' : '開始亮度'}
        value={Math.round(s.ramp[i] * 100)} onChange={e => set({...s, ramp: s.ramp.map((x, j) => j === i ? Math.max(0, Math.min(100, +e.target.value)) / 100 : x)})} />%</label>)}
      <label className="lbl">分<input type="number" className="w-[4rem]" min="1" max="10" aria-label="段數" value={s.steps} onChange={num('steps', 1, 10)} />段</label>
      <label className="lbl">每<input type="number" className="w-[4rem]" min="1" max="30" aria-label="間隔秒數" value={s.every} onChange={num('every', 1, 30)} />秒</label>
    </>;
  if (k === 'wait')
    return <label className="lbl"><input type="number" className="w-[6rem]" min="1" max="3600" aria-label="秒數" value={s.wait} onChange={num('wait', 1, 3600)} />秒</label>;
  if (k === 'until')
    return <div className="conds grow">
      <CondRow c={s.until[0]} ctx={d.ctx} ops={d.ops} set={c => set({...s, until: [c]})} remove={() => {}} />
      <label className="lbl mt-1">最多等<input type="number" className="w-[5.4rem]" min="10" max="3600" aria-label="逾時秒數" value={s.timeout} onChange={num('timeout', 10, 3600)} />秒</label>
    </div>;
  if (k === 'event')
    return <>
      <select aria-label="事件" value={s.event} onChange={e => set({...s, event: e.target.value})}>
        {Object.entries(menu.events).map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
      <label className="lbl">最多等<input type="number" className="w-[5.4rem]" min="10" max="7200" aria-label="逾時秒數" value={s.timeout} onChange={num('timeout', 10, 7200)} />秒</label>
    </>;
  return <select aria-label="裝置動作" value={s.do} onChange={e => set({...s, do: e.target.value})}>
    {Object.entries(menu.do).map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>;
}

function Editor({d, edit, setEdit}) {
  const {name, steps, id} = edit, menu = d.menu;
  const setStep = (i, s) => setEdit({...edit, steps: steps.map((x, j) => j === i ? s : x)});
  const move = (i, by) => { const t = [...steps]; [t[i], t[i + by]] = [t[i + by], t[i]]; setEdit({...edit, steps: t}); };
  const save = async () => {
    if (!name.trim()) return toast('請填流程名稱');
    const body = {id, name, steps: steps.map(s => ({...s,
      ...(s.until ? {until: apiConds(s.until)} : {}), ...(s.when ? {when: apiConds(s.when)} : {})}))};
    const r = await post('/api/auto/flow', body);
    if (!r.ok) return toast('流程格式不正確（每一步都要填完整）');
    const {id: nid} = await r.json();
    setEdit({...edit, id: nid});
    toast('流程已儲存，可在「自動化」分頁的規則中選用');
  };
  return (
    <Card idx="84" title="流程編輯器" note="最多 20 步；裝置動作只能從清單挑選" id="flowedit" className="desk:col-span-2 desk:row-span-2">
      <Row className="!mt-0">
        <input id="fname" className="grow" maxLength={30} placeholder="流程名稱，例：晚安模式" aria-label="流程名稱"
               value={name} onChange={e => setEdit({...edit, name: e.target.value})} />
        <button id="fnew" onClick={() => setEdit({id: null, name: '', steps: []})}>新流程</button>
        <button className="primary" id="fsave" onClick={save}>{id ? '儲存變更' : '儲存流程'}</button>
        {id && <button id="ftry" onClick={() => act({intent: 'auto', action: 'flow', value: 'c' + id})}>執行一次</button>}
      </Row>
      <ol id="fsteps" className="steps">
        {steps.map((s, i) => <li key={i} className="!pl-8">
          <div className="row !mt-0 items-center">
            <b className="w-[7.5rem] shrink-0">{KIND[kindOf(s)]}</b>
            <StepFields s={s} set={x => setStep(i, s.when ? {...x, when: s.when} : x)} menu={menu} d={d} />
            <span className="ml-auto flex gap-1">
              <button aria-label="上移" disabled={!i} onClick={() => move(i, -1)}>↑</button>
              <button aria-label="下移" disabled={i === steps.length - 1} onClick={() => move(i, 1)}>↓</button>
              <button aria-label={s.when ? '移除條件' : '加條件'} onClick={() => setStep(i, s.when ? (({when, ...x}) => x)(s) : {...s, when: [['rain', '>=', '60']]})}>
                {s.when ? '無條件' : '加條件'}</button>
              <button aria-label="刪除這一步" onClick={() => setEdit({...edit, steps: steps.filter((_, j) => j !== i)})}>✕</button>
            </span>
          </div>
          {s.when && <div className="conds"><span className="muted small">只在這個條件成立時執行：</span>
            <CondRow c={s.when[0]} ctx={d.ctx} ops={d.ops} set={c => setStep(i, {...s, when: [c]})} remove={() => setStep(i, (({when, ...x}) => x)(s))} /></div>}
        </li>)}
      </ol>
      {!steps.length && <p className="muted small">從下面加入第一步。每一步會經 IoTtalk 送出，裝置動作會等待裝置回應，失敗重試一次。</p>}
      <Row>
        {KINDS.map(([k, l]) => <button key={k} data-kind={k} onClick={() => steps.length < 20 ? setEdit({...edit, steps: [...steps, blankStep(k, menu)]}) : toast('最多 20 步')}>＋ {l}</button>)}
      </Row>
    </Card>
  );
}

export default function Flows({from}) {
  const [d, err, reload] = usePoll('/api/auto', 3000);
  const [edit, setEdit] = useState({id: null, name: '', steps: []});
  if (!d) return <TabPanel id="flows" from={from}><Card idx="84" title="流程編輯器"><div className="chips">
    <span className={`chip ${err ? 'c-bad' : ''}`}>{err ? '讀取失敗' : '載入中…'}</span></div></Card></TabPanel>;

  const open = f => setEdit({id: f.id, name: f.name, steps: f.steps.map(s => ({...s,
    ...(s.until ? {until: formConds(s.until)} : {}), ...(s.when ? {when: formConds(s.when)} : {})}))});
  const remove = async f => {
    if (!confirm(`刪除流程「${f.name}」？使用它的規則會被停用。`)) return;
    await post('/api/auto/flow', {id: f.id, delete: true});
    if (edit.id === f.id) setEdit({id: null, name: '', steps: []});
    reload();
  };
  const habit = async (h, dismiss) => {
    const r = await post('/api/auto/habit', {key: h.key, dismiss});
    toast(dismiss ? '已忽略這個建議' : r.ok ? '已加入規則，下一次 IoTtalk 判斷就生效' : '建議已不存在');
    reload();
  };

  return (
    <TabPanel id="flows" from={from} className="desk:grid-cols-[1.1fr_1.1fr_1fr] desk:grid-rows-[1fr_1fr]">
      <Editor d={d} edit={edit} setEdit={setEdit} />
      <Card idx="85" title="我的流程" note="可在規則中選用，也能手動執行" id="myflows">
        <ul className="plain">
          {d.custom.length ? d.custom.map(f => <li key={f.id} className="row !mt-0 items-center">
            <div className="grow"><b>{f.name}</b><div className="muted small">{f.key}・{f.steps.length} 步</div></div>
            <button onClick={() => open(f)}>編輯</button>
            <button onClick={() => act({intent: 'auto', action: 'flow', value: f.key})}>執行</button>
            <button onClick={() => remove(f)} aria-label={'刪除流程 ' + f.name}>刪除</button>
          </li>) : <li className="empty">還沒有自訂流程</li>}
        </ul>
      </Card>
      <Card idx="86" title="習慣建議" note={'從近 28 天的紀錄學到的規則'} id="habits">
        <ul className="plain">
          {d.habits.length ? d.habits.map(h => <li key={h.key}>
            <b>{h.title}</b><div className="muted small">{h.why}</div>
            <div className="muted small">{h.rule.conds.map(([k, op, v]) => `${d.ctx[k]?.[0] || k} ${op} ${k === 'hhmm' ? toTime(v) : v}`).join(' 且 ')}
              {' → '}{d.flows[h.rule.flow]?.[0] || h.rule.flow}</div>
            <Row className="!mt-1"><button className="primary" onClick={() => habit(h, false)}>採用</button>
              <button onClick={() => habit(h, true)}>忽略</button></Row>
          </li>) : <li className="empty">資料還不夠：同一個時段要在 3 天以上重複出現才會建議（讀書 ≥ 5 分鐘、M2 超標時段）</li>}
        </ul>
      </Card>
    </TabPanel>
  );
}
