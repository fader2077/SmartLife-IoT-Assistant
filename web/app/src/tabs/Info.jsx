// 資訊: Taiwan weather / quake, TRA / THSR / bus, rates, news (InfoHub via IoTtalk).
import {useEffect, useRef, useState} from 'react';
import {TabPanel} from '../App.jsx';
import {Card, Row, Grp, Btn, List, act, post, COUNTIES, TRA, HSR} from '../lib.jsx';

const CURS = [['USD,JPY,EUR', '美元、日圓、歐元'], ['USD', '美元'], ['JPY', '日圓'], ['EUR', '歐元'], ['CNY', '人民幣'], ['KRW', '韓元'],
  ['HKD', '港幣'], ['GBP', '英鎊'], ['AUD', '澳幣'], ['SGD', '新加坡幣']];
const NEWS = [['top', '焦點'], ['finance', '財經'], ['world', '國際'], ['tech', '科技'], ['politics', '政治']];
const info = (action, value) => ({intent: 'info', action, value});

export function useDistricts(county) {
  const [list, setList] = useState([]);
  useEffect(() => {
    let live = true;
    fetch('/api/districts?county=' + encodeURIComponent(county)).then(r => r.json()).then(d => live && setList(d)).catch(() => live && setList([]));
    return () => { live = false; };
  }, [county]);
  return list;
}

const TICKETS = [['拓元售票', 'https://tixcraft.com/activity'], ['KKTIX', 'https://kktix.com/events'], ['年代售票', 'https://ticket.com.tw/'],
  ['寬宏售票', 'https://www.kham.com.tw/'], ['ibon 售票', 'https://ticket.ibon.com.tw/'], ['OPENTIX 兩廳院', 'https://www.opentix.life/']];
const ext = {target: '_blank', rel: 'noopener noreferrer'};
const safe = u => /^https:\/\//.test(u || '') ? u : null;      // only https links from the reply

// timetable / concert list InfoHub sent with its reply (event field "table")
export function ResultTable({t}) {
  return <div id="infotable">
    <b className="block">{t.title}</b>
    <div className="overflow-x-auto"><table className={`livetab results ${t.urls ? 'wide' : ''}`}><thead><tr>{t.cols.map(c => <th key={c}>{c}</th>)}</tr></thead>
      <tbody>{t.rows.map((r, i) => <tr key={i} className={/最快/.test(r.at(-1)) ? 'best' : ''}>{r.map((v, j) =>
        <td key={j} className={j < 3 ? 'num' : ''}>{j === 1 && safe(t.urls?.[i]) ? <a href={safe(t.urls[i])} {...ext}>{v}</a> : v}</td>)}</tr>)}</tbody></table></div>
    {t.note && <p className="muted small !mt-1">{t.note}</p>}
    {t.links?.length > 0 && <div className="row !mt-2">{t.links.filter(([, u]) => safe(u)).map(([n, u]) => <a key={u} className="btn" href={u} {...ext}>{n}</a>)}</div>}
  </div>;
}

// reply text with https links made clickable (React escapes the rest)
function Linked({text}) {
  return text.split(/(https:\/\/\S+)/g).map((p, i) => i % 2
    ? <a key={i} href={p} target="_blank" rel="noopener noreferrer">{p.length > 48 ? p.slice(0, 45) + '…' : p}</a> : p);
}

export default function Info({s, from, go}) {
  const [county, setCounty] = useState('臺北市'), [dist, setDist] = useState('');
  const [mode, setMode] = useState('train'), [a, setA] = useState('臺北'), [b, setB] = useState('新竹'), [t, setT] = useState(''), [dt, setDt] = useState('');
  const [bcounty, setBcounty] = useState('臺北市'), [route, setRoute] = useState('307'), [codes, setCodes] = useState('USD,JPY,EUR');
  const [kw, setKw] = useState(''), [ccounty, setCcounty] = useState('');
  const districts = useDistricts(county);
  const switchMode = m => {
    setMode(m);
    if (m === 'hsr' && !HSR.includes(a)) { setA('臺北'); setB('左營'); }
  };
  return (
    <TabPanel id="info" from={from} className="desk:grid-cols-[1fr_1fr_1.7fr] desk:grid-rows-[auto_1fr_1fr_1fr]">
      <Ask go={go} />
      <Card idx="60" title="天氣與地震" note="中央氣象署（無金鑰時 Open-Meteo）" className="desk:col-start-1 desk:row-start-2">
        <Row className="!mt-0">
          <select id="wcounty" aria-label="縣市" value={county} onChange={e => { setCounty(e.target.value); setDist(''); }}>{COUNTIES.map(c => <option key={c}>{c}</option>)}</select>
          <input id="wdist" maxLength={8} placeholder="區（可空白）" aria-label="鄉鎮市區" className="max-w-[8rem]" list="dl-dist" value={dist} onChange={e => setDist(e.target.value)} />
          <List id="dl-dist" values={districts} /></Row>
        <Row><button className="primary" onClick={() => act(info('weather', county + dist.trim()))}>查天氣</button>
          <Btn intent={info('quake', '')}>最新地震</Btn></Row>
      </Card>
      <Card idx="61" title="交通時刻" note="交通部 TDX" id="transit" className="desk:col-start-2 desk:row-start-2 desk:row-span-2">
        <Row className="!mt-0">
          <select id="tmode" aria-label="鐵路" value={mode} onChange={e => switchMode(e.target.value)}><option value="train">臺鐵</option><option value="hsr">高鐵</option></select>
          <input id="tfrom" value={a} onChange={e => setA(e.target.value)} maxLength={8} aria-label="起站" className="max-w-[6rem]" list="dl-station" />
          <input id="tto" value={b} onChange={e => setB(e.target.value)} maxLength={8} aria-label="迄站" className="max-w-[6rem]" list="dl-station" />
          <List id="dl-station" values={mode === 'hsr' ? HSR : TRA} />
          <input id="tdate" type="date" aria-label="日期（空白＝今天）" className="max-w-[10rem]" value={dt} onChange={e => setDt(e.target.value)}
                 min={new Date().toLocaleDateString('sv')} />
          <input id="ttime" type="time" aria-label="出發時間" className="max-w-[8rem]" value={t} onChange={e => setT(e.target.value)} /></Row>
        <p className="muted small !mt-1">高鐵附剩餘座位等級（有位／少量／售完，官方不公開張數）；臺鐵不公開座位。</p>
        <Row><button className="primary" onClick={() => act(info(mode, [a, b, dt, t].map(x => x.trim()).filter(Boolean).join(' ')))}>查班次</button></Row>
        <Grp>公車預估到站（各縣市）</Grp>
        <Row className="!mt-0">
          <select id="bcounty" aria-label="公車縣市" value={bcounty} onChange={e => setBcounty(e.target.value)}>{COUNTIES.map(c => <option key={c}>{c}</option>)}</select>
          <input id="broute" value={route} onChange={e => setRoute(e.target.value)} maxLength={10} aria-label="路線" className="max-w-[6rem]" />
          <button onClick={() => act(info('bus', bcounty + ' ' + route.trim()))}>查公車</button></Row>
        <Grp>訂票（官方網站，自己訂；系統不代訂）</Grp>
        <Row className="!mt-0">
          <a className="btn" href="https://www.railway.gov.tw/tra-tip-web/tip/tip001/tip121/query" target="_blank" rel="noopener noreferrer">臺鐵訂票</a>
          <a className="btn" href="https://irs.thsrc.com.tw/IMINT/" target="_blank" rel="noopener noreferrer">高鐵訂票</a></Row>
      </Card>
      <Card idx="62" title="匯率與新聞" note="每日中間價｜Google 新聞、中央社" className="desk:col-start-1 desk:row-start-3 desk:row-span-2">
        <Row className="!mt-0"><input id="rcodes" value={codes} onChange={e => setCodes(e.target.value)} maxLength={30} aria-label="幣別" className="max-w-[10rem]" list="dl-cur" />
          <List id="dl-cur" values={CURS} />
          <button className="primary" onClick={() => act(info('rate', codes.trim()))}>查匯率</button></Row>
        <Row>{NEWS.map(([k, l]) => <Btn key={k} intent={info('news', k)}>{l}</Btn>)}</Row>
      </Card>
      <Card idx="64" title="演唱會與售票" note="文化部藝文開放資料＋KKTIX；系統不代購" id="concert" className="desk:col-start-2 desk:row-start-4">
        <Row className="!mt-0">
          <input id="ckw" value={kw} onChange={e => setKw(e.target.value)} maxLength={20} placeholder="歌手／團名（可空白）" aria-label="演唱會關鍵字"
                 className="max-w-[11rem]" list="dl-ckw" onKeyDown={e => e.key === 'Enter' && act(info('concert', [kw.trim(), ccounty].filter(Boolean).join(' ')))} />
          <List id="dl-ckw" values={['演唱會', '音樂節', '見面會', '巡迴', 'LIVE']} />
          <select id="ccounty" aria-label="演唱會縣市" value={ccounty} onChange={e => setCcounty(e.target.value)}>
            <option value="">全台</option>{COUNTIES.map(c => <option key={c}>{c}</option>)}</select>
          <button className="primary" id="cbtn" onClick={() => act(info('concert', [kw.trim(), ccounty].filter(Boolean).join(' ')))}>查演唱會</button></Row>
        <Row>{TICKETS.map(([n, u]) => <a key={u} className="btn" href={u} {...ext}>{n}</a>)}</Row>
      </Card>
      <Card idx="63" title="查詢結果" note="InfoHub 經 IoTtalk 回傳" id="inforesult" className="desk:col-start-3 desk:row-span-4 desk:row-start-1">
        {s?.info_table ? <ResultTable t={s.info_table} /> :
          <div id="infotext" className="bubble infotext"><Linked text={s?.info_text || '尚無查詢'} /></div>}
        {s?.info_table && <details className="mt-2"><summary className="muted small">文字版（Discord 看到的內容）</summary>
          <div className="bubble infotext"><Linked text={s.info_text} /></div></details>}
      </Card>
    </TabPanel>
  );
}

// AI 助理 shortcut: the conversation itself lives in the 「AI 助理」 tab (Chat.jsx);
// a question typed here opens a new chat there.
const EXAMPLES = ['明天臺北會下雨嗎？', '戶外測站跟室內現在幾度？', '比特幣現在多少？', '明天早上臺北到新竹的高鐵', '我電腦現在狀況如何？',
  '每3小時告訴我比特幣價格', '每天早上8點告訴我天氣'];

function Ask({go}) {
  const [q, setQ] = useState('');
  const ask = text => {
    const t = (text ?? q).trim();
    if (!t) return;
    window.__chatAsk = t.slice(0, 200);
    go('ai');
  };
  return (
    <Card idx="65" title="AI 助理" note="完整聊天在「AI 助理」分頁｜本機 LLM 查真實資料，只讀不控制" id="ask" className="desk:col-span-2 desk:row-start-1">
      <Row className="!mt-0">
        <input id="askq" className="flex-1" maxLength={200} value={q} onChange={e => setQ(e.target.value)}
               onKeyDown={e => e.key === 'Enter' && ask()} placeholder="例：明天臺北會下雨嗎？" aria-label="問題" />
        <button className="primary" id="askgo" onClick={() => ask()}>問</button>
        <button onClick={() => go('ai')}>開啟聊天 →</button></Row>
      <Row>{EXAMPLES.map(x => <button key={x} className="small" onClick={() => ask(x)}>{x}</button>)}</Row>
    </Card>
  );
}
