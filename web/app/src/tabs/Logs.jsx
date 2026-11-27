// 紀錄: every Discord post the bot made, every device event back through IoTtalk,
// and a free-text command box. New rows slide in.
import {useEffect, useRef, useState} from 'react';
import {TabPanel} from '../App.jsx';
import {Card, Row, List, act, time, PRIVATE} from '../lib.jsx';

const SAY = ['現在溫度多少', '開始讀書 25 分鐘', '燈光變藍', '關燈', '播放音樂', '新增待辦 寫報告', '今天電腦用多久'];

// remembers the newest timestamp seen before this render, to mark new rows
function useSeen(top) {
  const seen = useRef(0), prev = seen.current;
  useEffect(() => { seen.current = top; }, [top]);
  return prev;
}

export default function Logs({s, from}) {
  const [say, setSay] = useState('');
  const dl = s?.discord_log || [], ev = s?.events || [];
  const seenTs = useSeen(dl[0]?.ts || 0), seenEv = useSeen(ev[0]?.time || 0);
  const blur = t => PRIVATE.test(t) ? {filter: 'blur(6px)'} : undefined;
  const send = () => { if (say.trim()) { act({intent: 'text', text: say.trim()}); setSay(''); } };
  return (
    <TabPanel id="logs" from={from} className="desk:grid-cols-[2fr_2fr_1fr] desk:grid-rows-1">
      <Card idx="50" title="Discord 訊息紀錄" note="bot 實際貼到 #iottalk 的訊息" className="span2">
        <ul className="plain scroll" id="dlog">
          {!s ? <li className="loading">載入中…</li> : dl.length ? dl.map(d =>
            <li key={d.ts} className={seenTs && d.ts > seenTs ? 'new' : ''} style={blur(d.text)}>
              <span className="tag">{time(d.ts)}</span> {d.text}
              {d.files && d.files.split('|').map(f => /\.png$/.test(f)
                ? <img key={f} className="thumb" alt={f} src={'/fun_out/' + encodeURIComponent(f)} /> : <span key={f} className="tag">📎 {f}</span>)}
            </li>) : <li className="empty">還沒有訊息（bot 重啟後開始記錄）</li>}
        </ul>
      </Card>
      <Card idx="51" title="系統事件紀錄" note="經 IoTtalk 回來的裝置事件" className="span2">
        <ul className="plain scroll" id="events">
          {!s ? <li className="loading">載入中…</li> : ev.length ? ev.map((e, i) =>
            <li key={e.time + ':' + i} className={seenEv && e.time > seenEv ? 'new' : ''} style={blur(e.text)}>
              <span className="tag">{time(e.time)} {e.source}</span><span>{e.text}</span></li>) : <li className="empty">沒有事件</li>}
        </ul>
      </Card>
      <Card idx="52" title="文字指令" note="規則優先，AI 選配">
        <Row className="!mt-0"><input id="say" placeholder="例如：開始讀書 25 分鐘" maxLength={100} aria-label="文字指令" list="dl-say"
                                      value={say} onChange={e => setSay(e.target.value)} onKeyDown={e => e.key === 'Enter' && send()} />
          <List id="dl-say" values={SAY} />
          <button className="primary" onClick={send}>送出</button></Row>
        <div className="muted mt-2">結果回到 Discord 與左邊紀錄</div>
      </Card>
    </TabPanel>
  );
}
