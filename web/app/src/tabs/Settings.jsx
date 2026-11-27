// 設定: home township, commute, quiet hours, music (saved on this PC in
// settings.json, used by every process on its next read) and display
// preferences (this browser only).
import {useEffect, useState} from 'react';
import {TabPanel} from '../App.jsx';
import {Card, Row, toast, post, COUNTIES, TRA} from '../lib.jsx';
import {useDistricts} from './Info.jsx';

const HOURS = Array.from({length: 24}, (_, h) => h);
const splitHome = v => { const c = COUNTIES.find(x => v.startsWith(x)) || '臺北市'; return [c, v.slice(c.length)]; };

function Field({label, help, error, saved, children}) {
  return (
    <div className="field">
      <span className="flex items-center gap-2">{label}
        {saved && <span className="chip !py-0 !text-[.7rem]">已自訂</span>}
        {error && <span className="ml-auto text-down">{error}</span>}</span>
      <div className="flex flex-wrap items-center gap-2">{children}</div>
      <small className="text-[.8rem] text-gray">{help}</small>
    </div>
  );
}

function Seg({value, options, onChange, label}) {
  return <div className="seg" role="group" aria-label={label}>
    {options.map(([v, l]) => <button key={v} aria-pressed={value === v} onClick={() => onChange(v)}>{l}</button>)}</div>;
}

function useUi() {
  const [ui, setUi] = useState(() => { try { return JSON.parse(localStorage.getItem('ui') || '{}'); } catch (e) { return {}; } });
  const set = (k, v) => {
    const next = {...ui, [k]: v};
    setUi(next);
    try { localStorage.setItem('ui', JSON.stringify(next)); } catch (e) { /* private mode */ }
    const root = document.documentElement;
    if (k === 'theme') v === 'auto' ? delete root.dataset.theme : root.dataset.theme = v;
    if (k === 'motion') v === 'off' ? root.dataset.motion = 'off' : delete root.dataset.motion;
  };
  return [ui, set];
}

export default function Settings({from}) {
  const [view, setView] = useState(null), [errors, setErrors] = useState({}), [busy, setBusy] = useState(false);
  const [f, setF] = useState(null);
  const [ui, setUiPref] = useUi();
  const load = () => fetch('/api/settings').then(r => r.json()).then(d => {
    setView(d);
    const v = k => d.values[k].value || '';
    const [hc, hd] = splitHome(v('INFO_HOME'));
    const [ta, tb] = v('AUTO_TRAIN').split(' ');
    const [bc, br, bs] = v('AUTO_BUS').split(' ');
    const [q1, q2] = (v('QUIET_HOURS') || '23-7').split('-');
    setF({hc, hd, train: !!v('AUTO_TRAIN'), ta: ta || '臺北', tb: tb || '桃園',
          bus: !!v('AUTO_BUS'), bc: bc || hc, br: br || '', bs: bs || '',
          quiet: !!v('QUIET_HOURS'), q1: q1 || '23', q2: q2 || '7',
          focus: v('FOCUS_TRACK'), brk: v('BREAK_TRACK')});
  }).catch(() => toast('讀取設定失敗'));
  useEffect(() => { load(); }, []);
  const districts = useDistricts(f?.hc || '臺北市');
  if (!view || !f) return <TabPanel id="settings" from={from}><Card idx="90" title="設定"><div className="loading">載入中…</div></Card></TabPanel>;

  const set = (k, v) => setF({...f, [k]: v});
  const V = view.values, track = (name, v) => view.tracks.find(t => t === v) || view.tracks.find(t => t.toLowerCase().includes(String(v).toLowerCase())) || v;
  const save = async () => {
    setBusy(true);
    const body = {
      INFO_HOME: f.hc + f.hd,
      AUTO_TRAIN: f.train ? `${f.ta} ${f.tb}` : '',
      AUTO_BUS: f.bus ? `${f.bc} ${f.br.trim()} ${f.bs.trim()}` : '',
      QUIET_HOURS: f.quiet ? `${f.q1}-${f.q2}` : '',
      FOCUS_TRACK: f.focus, BREAK_TRACK: f.brk,
    };
    const r = await post('/api/settings', body), d = await r.json().catch(() => ({}));
    setBusy(false);
    setErrors(d.errors || {});
    if (r.ok) { toast('已儲存，下一次使用就生效（不用重啟）'); load(); } else toast('有欄位不正確');
  };

  return (
    <TabPanel id="settings" from={from} className="desk:grid-cols-[1.5fr_1fr] desk:grid-rows-[auto_1fr]">
      <Card idx="90" title="生活設定" note="存在這台電腦（settings.json），所有服務下次讀取就生效" className="desk:row-span-2">
        <Field label={V.INFO_HOME.label} help={V.INFO_HOME.help} error={errors.INFO_HOME} saved={V.INFO_HOME.saved}>
          <select id="s-county" aria-label="縣市" value={f.hc} onChange={e => setF({...f, hc: e.target.value, hd: ''})}>
            {COUNTIES.map(c => <option key={c}>{c}</option>)}</select>
          <select id="s-district" aria-label="鄉鎮市區" value={f.hd} onChange={e => set('hd', e.target.value)}>
            <option value="">選鄉鎮市區…</option>{districts.map(d => <option key={d}>{d}</option>)}</select>
        </Field>
        <Field label={V.AUTO_TRAIN.label} help={V.AUTO_TRAIN.help} error={errors.AUTO_TRAIN} saved={V.AUTO_TRAIN.saved}>
          <label className="lbl"><input type="checkbox" checked={f.train} onChange={e => set('train', e.target.checked)} /> 使用</label>
          <select aria-label="起站" disabled={!f.train} value={f.ta} onChange={e => set('ta', e.target.value)}>{TRA.map(x => <option key={x}>{x}</option>)}</select>
          <span className="text-gray">→</span>
          <select aria-label="迄站" disabled={!f.train} value={f.tb} onChange={e => set('tb', e.target.value)}>{TRA.map(x => <option key={x}>{x}</option>)}</select>
        </Field>
        <Field label={V.AUTO_BUS.label} help={V.AUTO_BUS.help} error={errors.AUTO_BUS} saved={V.AUTO_BUS.saved}>
          <label className="lbl"><input type="checkbox" checked={f.bus} onChange={e => set('bus', e.target.checked)} /> 使用</label>
          <select aria-label="公車縣市" disabled={!f.bus} value={f.bc} onChange={e => set('bc', e.target.value)}>{COUNTIES.map(c => <option key={c}>{c}</option>)}</select>
          <input aria-label="路線" placeholder="路線，例：307" maxLength={12} disabled={!f.bus} className="max-w-[8rem]" value={f.br} onChange={e => set('br', e.target.value)} />
          <input aria-label="站名" placeholder="站名，例：捷運西門站" maxLength={20} disabled={!f.bus} value={f.bs} onChange={e => set('bs', e.target.value)} />
        </Field>
        <Field label={V.QUIET_HOURS.label} help={V.QUIET_HOURS.help} error={errors.QUIET_HOURS} saved={V.QUIET_HOURS.saved}>
          <label className="lbl"><input type="checkbox" checked={f.quiet} onChange={e => set('quiet', e.target.checked)} /> 啟用</label>
          <select aria-label="開始" disabled={!f.quiet} value={f.q1} onChange={e => set('q1', e.target.value)}>{HOURS.map(h => <option key={h} value={h}>{h}:00</option>)}</select>
          <span className="text-gray">到</span>
          <select aria-label="結束" disabled={!f.quiet} value={f.q2} onChange={e => set('q2', e.target.value)}>{HOURS.map(h => <option key={h} value={h}>{h}:00</option>)}</select>
        </Field>
        {[['focus', 'FOCUS_TRACK'], ['brk', 'BREAK_TRACK']].map(([k, key]) =>
          <Field key={key} label={V[key].label} help={V[key].help} error={errors[key]} saved={V[key].saved}>
            <select aria-label={V[key].label} value={track(key, f[k])} onChange={e => set(k, e.target.value)}>
              {view.tracks.map(t => <option key={t} value={t}>{t.replace(/^\d+_/, '').replace(/_/g, ' ')}</option>)}</select>
          </Field>)}
        <Row><button className="primary" id="ssave" disabled={busy} onClick={save}>{busy ? '儲存中…' : '儲存設定'}</button>
          <button onClick={() => { setErrors({}); load(); }}>還原成目前設定</button></Row>
      </Card>
      <Card idx="91" title="顯示" note="只存在這個瀏覽器">
        <Field label="主題" help="跟隨 Windows 的淺色／深色，或固定一種">
          <Seg label="主題" value={ui.theme || 'auto'} onChange={v => setUiPref('theme', v)} options={[['auto', '跟隨系統'], ['light', '淺色'], ['dark', '深色']]} />
        </Field>
        <Field label="動態效果" help="背景資料流、卡片進場、數字跳動；關閉後畫面完全靜止">
          <Seg label="動態效果" value={ui.motion || 'on'} onChange={v => setUiPref('motion', v)} options={[['on', '開'], ['off', '關']]} />
        </Field>
      </Card>
      <Card idx="92" title="說明">
        <ul className="plain text-[.9rem]">
          <li>設定存在 <code className="font-mono">settings.json</code>（不進 Git）；沒設定的項目用 <code className="font-mono">.env</code> 或預設值。</li>
          <li>住家地區改了之後，InfoHub 下一分鐘就用新地點送 RainProb／OutdoorTemp 到 IoTtalk（Join 30、31）。</li>
          <li>金鑰、Token、專案密碼不會出現在這裡，也不能從網頁修改。</li>
          <li>舊版控制台：<a href="/classic">/classic</a></li>
        </ul>
      </Card>
    </TabPanel>
  );
}
