// 娛樂: FunHub result + image, tarot / horoscope / memes, gacha, daily quiz.
import {useState} from 'react';
import {TabPanel} from '../App.jsx';
import {Card, Row, Grp, Btn, Typed, Img, List, act, post} from '../lib.jsx';
import {ResultTable} from './Info.jsx';

const SIGNS = ['牡羊', '金牛', '雙子', '巨蟹', '獅子', '處女', '天秤', '天蠍', '射手', '摩羯', '水瓶', '雙魚'];
const fun = (action, value = '') => ({intent: 'fun', action, value});

export default function Fun({s, from}) {
  const [sign, setSign] = useState('牡羊'), [top, setTop] = useState(''), [bot, setBot] = useState('');
  const [rule, setRule] = useState('hsr'), r = s?.gacha_pool?.rules?.[rule];
  return (
    <TabPanel id="fun" from={from} className="desk:grid-cols-[1.3fr_1fr_1fr] desk:grid-rows-[26rem_max-content_max-content] desk:overflow-y-auto">
      <Card idx="30" title="FunHub" note="娛樂，不代表真實預測">
        <Typed id="funtext" text={s?.fun ? s.fun.text : '尚無結果，按下方任一按鈕'} />
        <Img id="funimg" className={'img big' + (/出金/.test(s?.fun?.text || '') ? ' gold5' : '')} name={s?.fun?.image} alt="FunHub 最新圖片" />
      </Card>
      <Card idx="31" title="塔羅、星座、梗圖">
        <Row className="!mt-0">
          <Btn intent={fun('tarot', 'daily:bulb')}>每日塔羅</Btn><Btn intent={fun('tarot', 'three')}>三張牌</Btn>
          <Btn intent={fun('lucky', 'bulb')}>幸運色 → Bulb</Btn><Btn intent={fun('cat')}>貓咪</Btn></Row>
        <Row><select id="sign" aria-label="星座" value={sign} onChange={e => setSign(e.target.value)}>{SIGNS.map(x => <option key={x}>{x}</option>)}</select>
          <button onClick={() => act(fun('horoscope', sign))}>星座運勢</button></Row>
        <Row>
          <input id="mtop" placeholder="梗圖上排" maxLength={40} aria-label="梗圖上排" list="dl-memetop" value={top} onChange={e => setTop(e.target.value)} />
          <input id="mbot" placeholder="梗圖下排" maxLength={40} aria-label="梗圖下排" list="dl-memebot" value={bot} onChange={e => setBot(e.target.value)} />
          <List id="dl-memetop" values={['期末專題 Demo', 'IoTtalk 全部接好了', '我以為只是改一行', '教授問進度']} />
          <List id="dl-memebot" values={['IoTtalk 全部接好了', '結果整個 Join 都重拉', '明天一定寫完', '全部都在模擬']} />
          <button onClick={() => act(fun('meme', top.trim() + '|' + bot.trim()))}>產生梗圖</button></Row>
      </Card>
      <Card idx="32" title="學習扭蛋與每日問答">
        <Row className="!mt-0">
          <select id="grule" aria-label="抽卡規則" value={rule} onChange={e => setRule(e.target.value)}>
            <option value="hsr">星穹式（90 保底）</option><option value="wuwa">鳴潮式（80 保底）</option></select>
          <Btn primary intent={fun('gacha', rule + ':1')}>單抽</Btn><Btn intent={fun('gacha', rule + ':10')}>十連</Btn><Btn intent={fun('bag')}>收藏</Btn>
          <a href="#gachapool" className="small">看卡池 ↓</a></Row>
        <p id="tickets" className="tag !mt-1">{s?.gacha ? `券 ${s.gacha.tickets} 張` : '券 0 張'}{r ? `｜${r.name} 保底剩 ${r.left} 抽${r.guar ? '・大保底' : ''}` : ''}</p>
        <Grp>每日問答（Open Trivia DB，英文題目）</Grp>
        <Typed id="quiz" text={s?.quiz || '按「今日題目」'} />
        <Row className="!mt-1"><Btn intent={fun('quiz')}>今日題目</Btn>
          {['A', 'B', 'C', 'D'].map(x => <Btn key={x} intent={fun('answer', x)}>{x}</Btn>)}</Row>
      </Card>
      <Games s={s} />
      <GachaPool p={s?.gacha_pool} />
      <GachaAdmin p={s?.gacha_pool} />
    </TabPanel>
  );
}

const GAME = {hsr: ['崩壞：星穹鐵道', '星鐵', '星瓊', '星軌專票'], wuwa: ['鳴潮', '鳴潮', '星聲', '浮金波紋']};
const ginfo = value => ({intent: 'info', action: 'game', value});

// Star Rail / Wuthering Waves: official videos and a pull planner (InfoHub via IoTtalk)
function Games({s}) {
  const [g, setG] = useState('hsr'), [pity, setPity] = useState('0'), [cur, setCur] = useState('0'), [tk, setTk] = useState('0'), [big, setBig] = useState(false);
  const [name, word, curName, tkName] = GAME[g], num = v => String(Math.max(0, parseInt(v, 10) || 0));
  const plan = `${word} ${num(pity)} ${num(cur)} ${num(tk)}${big ? ' 大保底' : ''}`;
  const t = s?.info_table?.title?.startsWith('🎮') ? s.info_table : null;
  return (
    <Card idx="34" title="星鐵／鳴潮" note="官方 YouTube 動態＋限定角色抽卡規劃｜InfoHub 經 IoTtalk" id="games" className="desk:col-span-3 desk:min-h-max">
      <Row className="!mt-0">
        <select id="game" aria-label="遊戲" value={g} onChange={e => setG(e.target.value)}>
          {Object.entries(GAME).map(([k, [n]]) => <option key={k} value={k}>{n}</option>)}</select>
        <Btn intent={ginfo(word)}>{name} 官方最新影片</Btn></Row>
      <Row>
        <label className="small">目前保底 <input id="gpity" className="w-[4.5rem]" inputMode="numeric" value={pity} onChange={e => setPity(e.target.value)} /> 抽</label>
        <label className="small">{curName} <input id="gcur" className="w-[6rem]" inputMode="numeric" value={cur} onChange={e => setCur(e.target.value)} /></label>
        <label className="small">{tkName} <input id="gtk" className="w-[4.5rem]" inputMode="numeric" value={tk} onChange={e => setTk(e.target.value)} /> 張</label>
        <label className="small"><input id="gbig" type="checkbox" checked={big} onChange={e => setBig(e.target.checked)} /> 大保底</label>
        <button className="primary" id="gplan" onClick={() => act(ginfo(plan))}>算機率</button></Row>
      {t ? <ResultTable t={t} /> : <p className="muted small">按「官方最新影片」或「算機率」，結果會顯示在這裡。</p>}
    </Card>
  );
}

const STAR = {5: 'gold', 4: 'purple', 3: 'blue'};
const pct = v => (v * 100).toFixed(1).replace(/\.0$/, '') + '%';

// every card in the pool by rarity, what you own, and the real rates / pity
function GachaPool({p}) {
  if (!p) return null;
  const all = Object.values(p.cards).flat(), owned = all.filter(([, n]) => n).length;
  return (
    <Card idx="33" title="卡池一覽" note={`收集 ${owned}/${all.length}｜共抽 ${p.pulls} 次`} id="gachapool" className="desk:col-span-3 desk:min-h-max">
      <p className="muted small !mt-0">本週 UP：<b className="up">★★★★★ {p.up}</b>（每週一輪替）。出 5★ 時 50% 是 UP，沒中的話下一個 5★ 必定是 UP（大保底）。完成一次讀書計時得 1 張券。</p>
      <div className="rules">{Object.entries(p.rules).map(([k, r]) =>
        <p key={k} className="small"><b>{r.name}</b>：5★ {pct(r.base5)}，第 {r.soft} 抽起機率遞增，第 {r.hard5} 抽保底・4★ {pct(r.base4)}，每 {r.hard4} 抽至少一張・
          目前保底剩 <b>{r.left}</b> 抽{r.guar ? '（大保底）' : ''}</p>)}</div>
      {Object.entries(p.cards).sort((a, b) => b[0] - a[0]).map(([star, cards]) =>
        <div key={star} className="pool">
          <span className={`stars s${star}`}>{'★'.repeat(+star)}</span>
          <div className="cards">{cards.map(([n, c]) =>
            <figure key={n} className={`gart ${STAR[star]} ${c ? 'have' : 'miss'}${n === p.up ? ' isup' : ''}`} title={c ? `已有 ${c} 張` : '還沒抽到'}>
              <img src={'/fun_card?n=' + encodeURIComponent(n)} alt={n} loading="lazy" />
              {n === p.up && <b className="uptag">UP</b>}
              <figcaption>{n}{c > 0 && <b className="cnt">×{c}</b>}</figcaption></figure>)}</div>
        </div>)}
    </Card>
  );
}

// 扭蛋後台: the owner's own rules. Every change is a FunHub command through IoTtalk
// (TimerCommand-I -> Join 22 -> FunRequest-O); only the picture upload is local.
function GachaAdmin({p}) {
  const ad = p?.admin || {force: [], custom: []};
  const [r5, setR5] = useState(''), [r4, setR4] = useState(''), [up, setUp] = useState('');
  const [pick, setPick] = useState(''), [queue, setQueue] = useState([]), [n, setN] = useState('10');
  const [name, setName] = useState(''), [stars, setStars] = useState('5'), [file, setFile] = useState(null), [msg, setMsg] = useState('');
  if (!p) return null;
  const names = Object.entries(p.cards).sort((a, b) => b[0] - a[0]).flatMap(([st, cs]) => cs.map(([x]) => [st, x]));
  const rr = p.rules.hsr;
  const addCard = async () => {
    if (!file || !name.trim()) return setMsg('要有名稱和圖片');
    const data = await new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = no; r.readAsDataURL(file); });
    const res = await post('/api/gacha/upload', {data});
    if (!res.ok) return setMsg('圖片上傳失敗（要是圖片檔，8 MB 以內）');
    const {file: saved} = await res.json();
    act(fun('admin_card_add', `${stars}|${name.trim()}|${saved}`));
    setMsg(`已送出：${'★'.repeat(+stars)} ${name.trim()}（經 IoTtalk，幾秒後出現在卡池）`); setName(''); setFile(null);
  };
  return (
    <Card idx="35" title="扭蛋後台" note="自己決定機率、結果、UP、抽數與新卡｜每個操作都經 IoTtalk" id="gachaadmin" className="desk:col-span-3 desk:min-h-max">
      <Grp>機率（目前 5★ {pct(rr.base5)}、4★ {pct(rr.base4)}、UP {pct(ad.up ?? 0.5)}；保底照舊）</Grp>
      <Row className="!mt-1">
        <label className="small">5★ %<input id="ar5" className="w-20" value={r5} onChange={e => setR5(e.target.value)} placeholder={String(+(rr.base5 * 100).toFixed(2))} /></label>
        <label className="small">4★ %<input id="ar4" className="w-20" value={r4} onChange={e => setR4(e.target.value)} placeholder={String(+(rr.base4 * 100).toFixed(2))} /></label>
        <label className="small">UP %<input id="aup" className="w-20" value={up} onChange={e => setUp(e.target.value)} placeholder={String((ad.up ?? 0.5) * 100)} /></label>
        <Btn primary onClick={() => act(fun('admin_rates', [r5 || rr.base5 * 100, r4 || rr.base4 * 100, up || (ad.up ?? 0.5) * 100].join(',')))}>套用</Btn>
        <Btn intent={fun('admin_rates', 'reset')}>恢復原規則</Btn></Row>
      <Grp>指定接下來抽到什麼（依序，最多 50）{ad.force.length ? `：排隊中 ${ad.force.join('、')}` : ''}</Grp>
      <Row className="!mt-1 flex-wrap">
        <select id="aforce" value={pick} onChange={e => setPick(e.target.value)} aria-label="指定卡">
          <option value="">選一張卡</option>{names.map(([st, x]) => <option key={x} value={x}>{'★'.repeat(+st)} {x}</option>)}</select>
        <Btn disabled={!pick} onClick={() => setQueue([...queue, pick])}>加入</Btn>
        <span className="small">{queue.join(' → ') || '（尚未選）'}</span>
        <Btn primary disabled={!queue.length} onClick={() => { act(fun('admin_force', queue.join('|'))); setQueue([]); }}>送出</Btn>
        <Btn intent={fun('admin_force', 'clear')}>清空排隊</Btn></Row>
      <Grp>UP 角色（目前 {p.up}{ad.featured ? '，已固定' : '，每週輪替'}）與抽數</Grp>
      <Row className="!mt-1 flex-wrap">
        <select id="aup5" value={ad.featured || ''} onChange={e => act(fun('admin_featured', e.target.value))} aria-label="UP 角色">
          <option value="">每週輪替</option>{(p.cards['5'] || []).map(([x]) => <option key={x}>{x}</option>)}</select>
        <input id="atk" style={{width: "6rem", flex: "none"}} value={n} onChange={e => setN(e.target.value.replace(/[^0-9-]/g, ''))} aria-label="抽數" />
        <Btn primary onClick={() => act(fun('admin_tickets', n || '0'))}>加抽數</Btn>
        <Btn onClick={() => act(fun('admin_tickets', '-' + (n || '0').replace('-', '')))}>扣抽數</Btn></Row>
      <Grp>新增自己的卡（上傳角色圖，自動套用 3–5★ 卡框）</Grp>
      <Row className="!mt-1 flex-wrap">
        <input id="aname" value={name} maxLength={14} onChange={e => setName(e.target.value)} placeholder="卡片名稱（14 字內）" />
        <select id="astars" value={stars} onChange={e => setStars(e.target.value)} aria-label="星數">
          <option value="5">★★★★★</option><option value="4">★★★★</option><option value="3">★★★</option></select>
        <input id="afile" type="file" accept="image/*" onChange={e => setFile(e.target.files[0] || null)} />
        <Btn primary onClick={addCard}>加入卡池</Btn><span className="small muted">{msg}</span></Row>
      {ad.custom.length > 0 && <div className="cards mt-2">{ad.custom.map(x =>
        <figure key={x} className="gart have">
          <img src={'/fun_card?n=' + encodeURIComponent(x)} alt={x} loading="lazy" />
          <figcaption>{x} <button className="small" onClick={() => act(fun('admin_card_del', x))}>刪除</button></figcaption></figure>)}</div>}
    </Card>
  );
}
