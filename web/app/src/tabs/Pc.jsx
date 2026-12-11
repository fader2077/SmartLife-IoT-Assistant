// 電腦: PC Monitor, LifeAnalytics, Desktop Controller, PoseMonitor.
import {useEffect, useState} from 'react';
import {TabPanel} from '../App.jsx';
import {Card, Row, Grp, Btn, Num, Typed, Img, List, act, ago, kb} from '../lib.jsx';

const CAT_COLOURS = {'開發': '#286ec8', '文書': '#5aa05a', '溝通': '#e69628', '娛樂': '#c8465a', '瀏覽器': '#8264be', '其他': '#969696'};
const APPS = ['notepad', 'calculator', 'explorer', 'vscode', 'terminal', 'edge', 'taskmgr'];
const PC_BTNS = [['status', '查詢'], ['usage', '今日使用'], ['cleanup', '可關閉程式'], ['disk', '磁碟空間'], ['net', '網路'],
  ['health', '系統體檢'], ['defender', 'Defender'], ['summary', '今日總結'], ['startup', '開機啟動'], ['screen_off', '關螢幕'], ['lock', '鎖定電腦']];
const pc = (action, value) => ({intent: 'pc', action, ...(value !== undefined ? {value} : {})});

function Week({wk}) {
  const [tip, setTip] = useState('');
  const W = 280, H = 70, bw = 18, gap = W / Math.max(1, wk.length), hi = Math.max(1, ...wk.map(d => d[1]));
  return <>
    <svg id="pcweek" viewBox="0 0 280 90" className="week" role="img" aria-label="近 7 天電腦使用時數長條圖">
      <line x1="0" y1={H} x2={W} y2={H} stroke="var(--hair)" />
      {wk.map(([day, h, top], k) => {
        const bh = h / hi * (H - 12), x = k * gap + (gap - bw) / 2;
        return <g key={day} onMouseEnter={() => setTip(`${day}　${h.toFixed(1)} 小時` + (top ? `　最多：${top}` : ''))} onMouseLeave={() => setTip('')}>
          <rect x={k * gap} y="0" width={gap} height={H + 20} fill="transparent" />
          {h > 0 && <path className="grow" style={{animationDelay: `${k * 60}ms`}} fill="var(--signal)"
                          d={`M${x},${H} v${-Math.max(bh - 4, 0)} q0,-4 4,-4 h${bw - 8} q4,0 4,4 v${Math.max(bh - 4, 0)} z`} />}
          <text x={k * gap + gap / 2} y={H + 14} textAnchor="middle" fontSize="10" fill="var(--gray)">{day.slice(3)}</text></g>;
      })}
    </svg>
    <div id="pcweektip" className="tag min-h-[1.4em]">{tip}</div>
  </>;
}

// PowerMeter (new IoTtalk device): watts every 30 s, cost per hour computed in
// IoTtalk (Join 53: watts + price -> join function), big changes (Join 54 variant)
function Power({now}) {
  const [r, setR] = useState(null), [price, setPrice] = useState(''), [limit, setLimit] = useState('');
  useEffect(() => {
    const load = () => fetch('/api/power').then(x => x.json()).then(setR).catch(() => {});
    load(); const t = setInterval(load, 15000); return () => clearInterval(t);
  }, []);
  if (!r) return <div className="loading">載入中…</div>;
  const n = r.now, m = r.model, iot = r.iottalk || {}, cost = iot.cost, jump = iot.jump;
  const parts = n ? [['顯卡（實測）', (n.gpu || 0) / m.psu, '#3b82f6'], ['CPU（估算）', n.cpu / m.psu, 'var(--signal)'],
                     ['主機板等（估算）', m.rest / m.psu, '#94a3b8']] : [];
  const h = r.hist, W = 600, H = 90, hi = Math.max(...h.map(x => x[1]), 100);
  return <>
    <div className="flex flex-wrap items-baseline gap-4">
      <Num id="pwatts" className="read" value={n ? `${Math.round(n.watts)} W` : '-- W'} />
      <span className="muted">今天 <b className="num">{r.today_kwh.toFixed(2)}</b> 度 ≈ <b className="num">{r.today_cost.toFixed(1)}</b> 元｜
        本月 <b className="num">{r.month_kwh.toFixed(r.month_kwh < 10 ? 2 : 1)}</b> 度 ≈ <b className="num">{r.month_cost.toFixed(r.month_cost < 10 ? 1 : 0)}</b> 元
        {r.projected_kwh ? <>｜整月估 <b className="num">{r.projected_kwh.toFixed(0)}</b> 度 ≈ <b className="num">{r.projected_cost}</b> 元</> : null}</span>
    </div>
    {n && <div id="pbar" className="mt-2 flex h-3 w-full overflow-hidden rounded" role="img" aria-label="耗電組成">
      {parts.map(([l, w, c]) => <div key={l} title={`${l} ${Math.round(w)} W`} style={{width: `${w / n.watts * 100}%`, background: c}} />)}</div>}
    {n && <div className="muted small mt-1">{parts.map(([l, w, c]) => <span key={l} className="mr-3"><span style={{color: c}}>●</span> {l} {Math.round(w)} W</span>)}
      （CPU 使用率 {Math.round((n.cpu - m.cpu_idle) / (m.cpu_full - m.cpu_idle) * 100)}%，電源效率 {Math.round(m.psu * 100)}%）</div>}
    <div id="piot" className="mt-2">
      {cost && now - cost.timestamp < 300 ? <span className={cost.level === 2 ? 'warn' : ''}>IoTtalk Join 53 算出：每小時 <b className="num">{cost.value.toFixed(2)}</b> 元
        （{['低', '中', '高'][cost.level]}耗電）</span> : <span className="muted">等待 Join 53（每 30 秒）</span>}
      {jump && now - jump.timestamp < 1800 && <span className="ml-3 tag">Join 54（variant）30 秒內 {jump.value > 0 ? '+' : ''}{jump.value} W</span>}
    </div>
    {r.apps?.length > 0 && <div id="papps" className="small mt-2">今天最耗電的程式（超出閒置的部分，CPU 依使用比例、顯卡依 GPU 使用率分攤）：
      {r.apps.map(([a, wh, c]) => <span key={a} className="tag ml-2">{a} {wh} Wh ≈ {c} 元</span>)}</div>}
    {h.length > 1 && <div className="spark mt-2"><div className="muted small">24 小時耗電（每 10 分鐘平均，最高 {Math.round(hi)} W；左 24 小時前、右現在）</div>
      <svg id="pchart" viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label="24 小時耗電">
        <polyline fill="none" stroke="var(--signal)" strokeWidth="2" vectorEffect="non-scaling-stroke"
          points={h.map(x => `${(x[2] / 143 * W).toFixed(1)},${(H - 4 - x[1] / hi * (H - 8)).toFixed(1)}`).join(' ')} /></svg></div>}
    <Row className="flex-wrap">
      <span className="small">電價 {r.price.toFixed(2)} 元／度（{r.fixed ? '自訂' : `台電住宅累進${r.summer ? '夏月' : '非夏月'}`}）</span>
      <input id="pprice" style={{width: '6rem', flex: 'none'}} value={price} onChange={e => setPrice(e.target.value.replace(/[^0-9.]/g, ''))} placeholder="元／度" aria-label="自訂電價" />
      <Btn onClick={() => price && act({intent: 'power', action: 'price', value: price})}>固定電價</Btn>
      <Btn intent={{intent: 'power', action: 'price', value: 'auto'}}>台電累進</Btn>
      <input id="plimit" style={{width: '6rem', flex: 'none'}} value={limit} onChange={e => setLimit(e.target.value.replace(/[^0-9]/g, ''))} placeholder={`${r.limit} W`} aria-label="耗電提醒門檻" />
      <Btn onClick={() => limit && act({intent: 'power', action: 'limit', value: limit})}>提醒門檻</Btn>
      <Btn intent={{intent: 'power', action: 'week', value: ''}}>上週週報</Btn>
      <Btn primary intent={{intent: 'power', action: 'status', value: ''}}>用電報告</Btn>
    </Row>
    <div className="muted small mt-1">只算這台電腦；家裡總用電會讓級距更高。超過門檻連續 10 分鐘才通知 Discord；每週一 9:00 自動送上週週報（經 IoTtalk）。</div>
  </>;
}

export default function Pc({s, from}) {
  const [svol, setSvol] = useState(50), [app, setApp] = useState('notepad'), [cd, setCd] = useState('');
  if (!s) return <TabPanel id="pc" from={from}><Card idx="20" title="電腦"><div className="loading">載入中…</div></Card></TabPanel>;
  const td = s.today, p = s.pc, idle = s.pc_idle_apps || [];
  const cats = s.life_today || {}, total = Object.values(cats).reduce((a, b) => a + b, 0);
  const poseEv = s.events.find(e => e.source === 'pose');
  const path = (v, d) => (v.trim() || d);

  return (
    <TabPanel id="pc" from={from} className="desk:grid-cols-[1.1fr_1fr_1.1fr_.9fr] desk:grid-rows-[1fr_auto]">
      <Card idx="20" title="這台電腦 PC Monitor" note="PCAgent 經 IoTtalk 回報">
        <div className="mb-2 flex flex-wrap items-baseline gap-4">
          <Num id="tscore" className="tag !text-[1.33rem]" value={td?.score != null ? `今日專注分數 ${td.score}` : '今日專注分數 --'} />
          <span id="tstats" className="muted">{td ? `專注 ${td.focus_min} 分｜分心 ${td.distract_min} 分｜離開 ${td.away} 次` : ''}</span>
        </div>
        <div id="ttip" className="muted mb-2 !text-[.8rem]">{td?.tip}</div>
        <div className="gauges">
          {[['g_cpu', p?.cpu, 'CPU', 'CPU 使用率'], ['g_mem', p?.mem, '記憶體', '記憶體使用率']].map(([id, v, l, aria]) =>
            <div key={id} className={`gauge ${v >= 85 ? 'hot' : ''}`} id={id} role="img" aria-label={aria} style={{'--v': v == null ? 0 : v / 100}}>
              <Num as="b" className="num" value={v == null ? '--' : `${Math.round(v)}%`} numeric /><span>{l}</span></div>)}
        </div>
        <div id="pcstat" className="bubble">{p ? `${p.locked ? '已鎖定' : p.idle >= 300 ? '閒置' : '使用中'}｜${(p.app || '無').replace(/\.exe$/i, '')}｜CPU ${Math.round(p.cpu)}%｜記憶體 ${Math.round(p.mem)}%` +
          (p.net_down == null ? '' : `｜網路 ↓${kb(p.net_down)} ↑${kb(p.net_up)}`) +
          (p.battery == null ? '' : `｜電池 ${p.battery}%${p.plugged ? '（充電）' : ''}`) : 'PCAgent 未回報（檢查 DA 與 IoTtalk 綁定）'}</div>
        <div id="pcuse" className="muted mt-2">{s.pc_usage || ''}</div>
        <Grp>很久沒用、可以關閉的程式（依記憶體排序）</Grp>
        <ul className="plain" id="pcidle">
          {idle.length ? idle.map(([n, mb, sec]) =>
            <li key={n}>{n.replace(/\.exe$/i, '')}<span className="tag ml-auto">{mb >= 1024 ? (mb / 1024).toFixed(1) + ' GB' : mb + ' MB'}・{(sec / 3600).toFixed(1)} 小時沒用</span>
              <button data-close={n} onClick={() => confirm(`關閉 ${n}？程式會先詢問是否存檔，關閉前會在本機截圖`) && act(pc('close', n))}>關閉</button></li>)
            : <li className="empty">目前沒有</li>}
        </ul>
        <Grp>近 7 天電腦使用時數</Grp>
        <Week wk={s.pc_week || []} />
        <Row>{PC_BTNS.map(([a, l]) => <Btn key={a} intent={pc(a)}>{l}</Btn>)}</Row>
      </Card>
      <Card idx="21" title="生活紀錄 LifeAnalytics" note="只存程式名稱">
        <div className="muted">今天的電腦時間（分類）</div>
        <div className="bars mt-2" id="lifebars">
          {total ? Object.entries(cats).sort((a, b) => b[1] - a[1]).map(([c, sec]) =>
            <div className="bar" key={c}><span>{c}</span><div className="track"><div className="fill"
              style={{'--w': `${(sec / total * 100).toFixed(1)}%`, background: CAT_COLOURS[c] || '#969696'}} /></div>
              <span className="n">{Math.round(sec / 60)} 分</span></div>)
            : <span className="empty">今天還沒有紀錄</span>}
        </div>
        <Img id="lifeimg" className="img big" name={s.life_image} alt="近 7 天分類長條圖" />
        <Row><Btn primary intent={pc('life')}>近 7 天分類圖</Btn></Row>
      </Card>
      <Card idx="22" title="桌面控制 Desktop Controller">
        <div className="muted grp !mt-0">背景播放（Spotify）</div>
        <Typed id="media" text={s.media || '尚無回報（按「正在播放」）'} />
        <Row>
          <Btn intent={pc('media', 'previous:spotify')} aria-label="Spotify 上一首">⏮</Btn>
          <Btn intent={pc('media', 'toggle:spotify')} aria-label="Spotify 播放或暫停">⏯</Btn>
          <Btn intent={pc('media', 'next:spotify')} aria-label="Spotify 下一首">⏭</Btn>
          <Btn intent={pc('media', 'status:spotify')}>正在播放</Btn>
          <Btn intent={pc('open', 'spotify')}>開啟 Spotify</Btn>
        </Row>
        <Grp>系統音量</Grp>
        <Row className="!mt-1"><input id="svol" type="range" min="0" max="100" value={svol} onChange={e => setSvol(e.target.value)} aria-label="系統音量" />
          <button onClick={() => act(pc('volume', String(svol)))}>設定</button>
          <Btn intent={pc('volume', 'mute')}>靜音</Btn><Btn intent={pc('volume', 'unmute')}>取消靜音</Btn></Row>
        <Grp>專注與分心</Grp>
        <Row className="!mt-1"><Btn primary intent={pc('focus', 'on')}>縮小聊天視窗</Btn><Btn intent={pc('focus', 'off')}>還原視窗</Btn><Btn intent={pc('limit')}>分心上限</Btn></Row>
        <Grp>開啟程式（允許清單）</Grp>
        <Row className="!mt-1"><select id="app" aria-label="程式" value={app} onChange={e => setApp(e.target.value)}>{APPS.map(a => <option key={a}>{a}</option>)}</select>
          <button onClick={() => act(pc('open', app))}>開啟</button></Row>
        <Grp>清理（只預覽；真的刪除請在 Discord 加 confirm）</Grp>
        <Row className="!mt-1"><Btn intent={pc('clean', 'pip')}>pip 快取</Btn><Btn intent={pc('clean', 'temp')}>Temp</Btn>
          <Btn intent={pc('clean', 'recycle')}>資源回收筒</Btn><Btn intent={pc('downloads', '')}>下載資料夾重複檔</Btn></Row>
        <Grp>資料夾（只讀）</Grp>
        <Row className="!mt-1"><input id="cdpath" placeholder="例如 Downloads 或 .." maxLength={200} aria-label="資料夾路徑" list="dl-dir" value={cd} onChange={e => setCd(e.target.value)} />
          <List id="dl-dir" values={['Downloads', 'Documents', 'Desktop', 'Pictures', 'D:\\iot\\SmartLife\\pc_test']} />
          <button onClick={() => act(pc('cd', path(cd, '~')))}>切換</button>
          <button onClick={() => act(pc('ls', path(cd, '.')))}>列出</button></Row>
      </Card>
      <Card idx="23" title="姿態監測" note="選配，本機推論；只有按「拍照」才傳 Discord、存 SQLite">
        <div className="row !mt-0 items-center gap-3">
          <Num id="pose_score" className="tag !text-[1.33rem]" value={s.pose_score == null ? '分數 --' : `分數 ${s.pose_score}`} />
          <svg id="pose_trend" viewBox="0 0 200 40" preserveAspectRatio="none" className="h-[2.67rem] flex-1" aria-label="姿勢分數 10 分鐘趨勢">
            <line x1="0" y1="20" x2="200" y2="20" stroke="var(--hair)" strokeDasharray="2 3" />
            <polyline fill="none" stroke="var(--signal)" strokeWidth="2"
                      points={(s.pose_trend || []).map(([t, v]) => `${(200 - (s.now - t) / 3).toFixed(1)},${(40 - v * 0.4).toFixed(1)}`).join(' ')} /></svg>
        </div>
        {s.pose_photo && <figure className="!m-0 !mt-2">
          <img id="pose_photo" src={`/api/pose/photo/${s.pose_photo.id}/pose`} alt="最新姿態快照（骨架圖）"
               className="w-full max-w-[22rem] rounded border border-[var(--hair)]" />
          <figcaption className="text-xs opacity-70">#{s.pose_photo.id} {s.pose_photo.status}（{s.pose_photo.source === 'demo' ? '示範影片' : s.pose_photo.source}，{ago(Math.round(s.now - s.pose_photo.created))}，SQLite）</figcaption>
        </figure>}
        <div id="pose" className="bubble">{poseEv ? `${poseEv.text}（${ago(Math.round(s.now - poseEv.time))}）` : '未啟動（選配功能）'}</div>
        <Row>
          <Btn intent={{intent: 'pose_start'}}>啟動</Btn>
          <Btn intent={{intent: 'pose_demo'}} title="開源授權人物影片，非使用者本人">示範影片</Btn>
          <Btn intent={{intent: 'pose_stop'}}>停止並釋放攝影機</Btn>
          <Btn intent={{intent: 'snapshot'}} title="原圖＋骨架圖，傳到 Discord 並存進 SQLite">拍照</Btn>
          <Btn intent={{intent: 'posture'}}>查詢</Btn>
          <Btn intent={{intent: 'pose_snooze', minutes: 30}}>提醒暫停 30 分</Btn>
        </Row>
      </Card>
      <Card idx="24" title="用電與電費 PowerMeter" note="顯卡實測＋CPU 估算｜IoTtalk Join 53 算電費、Join 54 抓暴增" id="pmeter" className="desk:col-span-4">
        <Power now={s.now} />
      </Card>
    </TabPanel>
  );
}
