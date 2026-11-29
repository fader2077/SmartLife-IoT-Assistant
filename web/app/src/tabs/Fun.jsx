// 娛樂: FunHub result + image, tarot / horoscope / memes, gacha, daily quiz.
import {useState} from 'react';
import {TabPanel} from '../App.jsx';
import {Card, Row, Grp, Btn, Typed, Img, List, act} from '../lib.jsx';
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
