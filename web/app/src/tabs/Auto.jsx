// 自動化: rules decided by the IoTtalk Join 34 function, the context snapshot
// it judged, and multi-step flows with live step progress. Rule edits go to
// /api/auto/rule (validated server side); flows run /api/action -> bot -> IoTtalk.
import {useState} from 'react';
import {TabPanel} from '../App.jsx';
import {Card, Row, toast, post, act, time, usePoll} from '../lib.jsx';

const MARK = {ok: '✓', skip: '⏭', fail: '✗', timeout: '⌛', stop: '■', wait: '·', run: '…'};
const WORD = {running: '執行中', done: '完成', partial: '部分失敗', stopped: '已停止', error: '出錯', interrupted: '中斷'};
const SEL = {mode: [['study', '讀書'], ['break', '休息'], ['idle', '沒在計時']],
             weekday: [1, 2, 3, 4, 5, 6, 7].map(d => [String(d), '週' + '一二三四五六日'[d - 1]])};
const COOL = [['300', '5 分'], ['1800', '30 分'], ['3600', '1 小時'], ['10800', '3 小時'], ['43200', '12 小時']];
const hhmm = v => String(v).padStart(4, '0').replace(/(\d\d)(\d\d)/, '$1:$2');
const show = (k, v) => k === 'hhmm' ? hhmm(v) : SEL[k] ? (SEL[k].find(x => x[0] === String(v)) || [0, v])[1] : v;
const blank = k => SEL[k] ? SEL[k][0][0] : k === 'hhmm' ? '07:30' : '';

export function CondRow({c, ctx, ops, set, remove}) {
  const [k, op, v] = c, unit = ctx[k][1];
  return (
    <div className="row cond">
      <select className="ck" aria-label="情境" value={k} onChange={e => set([e.target.value, op, blank(e.target.value)])}>
        {Object.entries(ctx).map(([key, [l]]) => <option key={key} value={key}>{l}</option>)}</select>
      <select className="co" aria-label="比較" value={op} onChange={e => set([k, e.target.value, v])}>{ops.map(o => <option key={o}>{o}</option>)}</select>
      <span className="cv">{SEL[k]
        ? <select aria-label="值" value={v} onChange={e => set([k, op, e.target.value])}>{SEL[k].map(([x, l]) => <option key={x} value={x}>{l}</option>)}</select>
        : k === 'hhmm' ? <input type="time" aria-label="時間" value={v} onChange={e => set([k, op, e.target.value])} />
        : k === 'app' ? <input placeholder="例：Code.exe" maxLength={30} aria-label="程式" value={v} onChange={e => set([k, op, e.target.value])} />
        : <input type="number" step="any" aria-label="數值" placeholder={unit} value={v} onChange={e => set([k, op, e.target.value])} />}</span>
      <button className="cx" aria-label="移除條件" onClick={remove}>✕</button>
    </div>
  );
}

export default function Auto({from}) {
  const [d, err, reload] = usePoll('/api/auto', 2000);
  const [name, setName] = useState(''), [conds, setConds] = useState([['co2', '>', '1000']]);
  const [flow, setFlow] = useState('demo'), [cool, setCool] = useState('1800'), [pick, setPick] = useState('demo');
  const [sentence, setSentence] = useState('');
  if (!d) return <TabPanel id="auto" from={from}><Card idx="80" title="情境規則"><div className="chips">
    <span className={`chip ${err ? 'c-bad' : ''}`}>{err ? '讀取失敗' : '載入中…'}</span></div></Card></TabPanel>;

  const st = d.state || {}, age = st.t ? Math.round(d.now - st.t) : null, hold = new Set(st.true || []);
  const cond = ([k, op, v]) => `${d.ctx[k]?.[0] || k} ${op} ${show(k, v)}`;
  const save = async () => {
    const body = {name: name.trim(), flow, cooldown: +cool,
      conds: conds.map(([k, op, v]) => [k, op, k === 'hhmm' ? String(v).replace(':', '').replace(/^0+(?=\d)/, '') : v])};
    if (!body.name || body.conds.some(c => c[2] === '')) return toast('請填規則名稱與每個條件的值');
    if (!body.conds.length) return toast('至少一個條件');
    const r = await post('/api/auto/rule', body);
    if (r.ok) { toast('規則已儲存，下一次 IoTtalk 判斷就生效'); setName(''); reload(); } else toast('規則格式不正確');
  };
  // one sentence -> filled form (review, then 儲存規則)
  const understand = async () => {
    const r = await post('/api/auto/parse', {text: document.getElementById('rsentence').value});   // DOM value: never a stale state
    const d2 = await r.json();
    if (!d2.rule) return toast(d2.notes.join('；') || '看不懂這句');
    setName(d2.rule.name); setFlow(d2.rule.flow); setCool(String(d2.rule.cooldown));
    setConds(d2.rule.conds.map(([k, op, v]) => [k, op, k === 'hhmm' ? hhmm(v) : String(v)]));
    toast('已填入下面的表單，確認後按「儲存規則」');
  };
  const change = async (r, en, del) => {
    if (del && !confirm('刪除這條規則？')) return;
    await post('/api/auto/rule', {id: r.id, enabled: en, delete: del});
    reload();
  };
  const snooze = async (r, sec) => { await post('/api/auto/rule', {id: r.id, snooze: sec}); reload(); };
  const plan = d.flows[pick];

  return (
    <TabPanel id="auto" from={from} className="desk:grid-cols-[1.2fr_1fr_1.4fr] desk:grid-rows-[1.2fr_1fr]">
      <Card idx="80" title="情境規則" note="IoTtalk Join 34 函式判斷，成立時自動執行流程" id="autorules">
        <div id="autostate" className="chips">
          <span className={`chip ${age != null && age < 45 ? 'c-ok' : 'c-bad'}`}>IoTtalk 判斷 {age == null ? '尚未收到' : age + ' 秒前'}</span>
          <span className="chip">{d.rules.filter(r => r.enabled).length}/{d.rules.length} 條啟用</span>
          <span className={`chip ${hold.size ? 'c-warn' : ''}`}>{hold.size} 條成立中</span>
        </div>
        <ul className="plain rules" id="rulelist">
          {d.rules.length ? d.rules.map(r =>
            <li key={r.id} className={`rule ${r.enabled ? '' : 'off'} ${hold.has(r.id) ? 'hold' : ''}`}>
              <span className="dot" title={hold.has(r.id) ? 'IoTtalk：成立' : 'IoTtalk：不成立'} />
              <div><b>{r.name}</b><div className="muted small">{r.conds.map(cond).join(' 且 ')} → {d.flows[r.flow]?.[0] || r.flow}
                {r.last_fired ? '　上次 ' + time(r.last_fired) : ''}
                {r.snooze_until > d.now ? <span className="chip c-warn ml-2 !py-0">暫停到 {time(r.snooze_until)}</span> : ''}</div></div>
              <button onClick={() => snooze(r, r.snooze_until > d.now ? 0 : 3600)}>{r.snooze_until > d.now ? '恢復' : '暫停 1 小時'}</button>
              <button onClick={() => change(r, !r.enabled, false)}>{r.enabled ? '停用' : '啟用'}</button>
              <button onClick={() => change(r, false, true)} aria-label={'刪除規則 ' + r.name}>刪除</button>
            </li>) : <li className="empty">沒有規則</li>}
        </ul>
      </Card>
      <Card idx="81" title="新增規則" note="條件全部成立才觸發，最多 5 個" id="autonew">
        <Row className="!mt-0">
          <input id="rsentence" placeholder="用一句話：CO2 超過 1000 而且在讀書就提醒我通風" maxLength={100} aria-label="用一句話建立規則"
                 list="dl-rules" value={sentence} onChange={e => setSentence(e.target.value)} onKeyDown={e => e.key === 'Enter' && understand()} />
          <datalist id="dl-rules">{['CO2 超過 1000 而且在讀書就提醒我通風', '早上7點到9點會下雨就提醒我帶傘', '溫度超過 30 就提醒我開冷氣',
            '30分鐘後 CO2 超過 900 就通風', '平日晚上6點以後就下班', '舒適度低於 60 就提醒我休息'].map(x => <option key={x} value={x} />)}</datalist>
          <button className="primary" id="rparse" onClick={understand}>理解</button></Row>
        <Row><input id="rname" placeholder="規則名稱，例：晚上太熱" maxLength={40} aria-label="規則名稱" value={name} onChange={e => setName(e.target.value)} /></Row>
        <div id="rconds" className="conds">
          {conds.map((c, i) => <CondRow key={i} c={c} ctx={d.ctx} ops={d.ops}
            set={nc => setConds(conds.map((x, j) => j === i ? nc : x))} remove={() => setConds(conds.filter((_, j) => j !== i))} />)}
        </div>
        <Row><button id="raddc" onClick={() => conds.length < 5 ? setConds([...conds, ['co2', '>', '']]) : toast('最多 5 個條件')}>＋ 加條件</button></Row>
        <Row>
          <label className="lbl">執行流程<select id="rflow" aria-label="執行流程" value={flow} onChange={e => setFlow(e.target.value)}>
            {Object.entries(d.flows).map(([k, [l]]) => <option key={k} value={k}>{l}</option>)}</select></label>
          <label className="lbl">冷卻<select id="rcool" aria-label="冷卻時間" value={cool} onChange={e => setCool(e.target.value)}>
            {COOL.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
          <button className="primary" id="rsave" onClick={save}>儲存規則</button>
        </Row>
      </Card>
      <Card idx="82" title="目前情境" note="每 15 秒送到 IoTtalk 的快照（Context-I）" className="desk:col-span-2">
        <table className="livetab"><tbody id="ctxtab">
          {Object.entries(d.ctx).map(([k, [label, unit]]) => {
            const v = (st.ctx || {})[k];
            return <tr key={k}><th>{label}</th><td className="num">{v == null ? <span className="muted">—</span> : show(k, v)}</td><td className="muted">{unit}</td></tr>;
          })}
        </tbody></table>
      </Card>
      <Card idx="83" title="自動化流程" note="每步經 IoTtalk 送出並等待裝置回應" id="autoflows" className="desk:col-start-3 desk:row-span-2 desk:row-start-1">
        <Row className="!mt-0">
          <select id="fsel" aria-label="流程" value={pick} onChange={e => setPick(e.target.value)}>
            {Object.entries(d.flows).map(([k, [l, steps]]) => <option key={k} value={k}>{l}（{steps.length} 步）</option>)}</select>
          <button className="primary" id="frun" onClick={() => act({intent: 'auto', action: 'flow', value: pick})}>執行</button>
          <button id="fdry" onClick={() => act({intent: 'auto', action: 'flow', value: pick + ':dry'})}>預覽到 Discord</button>
          <button id="fstop" onClick={() => act({intent: 'auto', action: 'stop', value: ''})}>停止</button>
        </Row>
        <ol id="fplan" className="steps">{plan && plan[1].map((t, i) => <li key={i}>{t}</li>)}</ol>
        <div id="runs">
          {d.runs.length ? d.runs.map(r =>
            <div key={r.id} className={`run ${r.status}`}>
              <div className="runhd"><b>{d.flows[r.flow]?.[0] || r.flow}</b>
                <span className={`chip ${r.status === 'running' ? 'c-warn' : r.status === 'done' ? 'c-ok' : 'c-bad'}`}>{WORD[r.status] || r.status}</span>
                <span className="muted small">{r.source}　{time(r.started)}</span></div>
              <ol className="steps">{r.steps.map(([t, s, note], i) =>
                <li key={i} className={'st-' + s}><span className="mk">{MARK[s] || '?'}</span>{t}{note && <span className="muted small">　{note}</span>}</li>)}</ol>
            </div>) : <p className="muted small">還沒有執行紀錄</p>}
        </div>
      </Card>
    </TabPanel>
  );
}
