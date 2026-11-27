// 娛樂: FunHub result + image, tarot / horoscope / memes, gacha, daily quiz.
import {useState} from 'react';
import {TabPanel} from '../App.jsx';
import {Card, Row, Grp, Btn, Typed, Img, List, act} from '../lib.jsx';

const SIGNS = ['牡羊', '金牛', '雙子', '巨蟹', '獅子', '處女', '天秤', '天蠍', '射手', '摩羯', '水瓶', '雙魚'];
const fun = (action, value = '') => ({intent: 'fun', action, value});

export default function Fun({s, from}) {
  const [sign, setSign] = useState('牡羊'), [top, setTop] = useState(''), [bot, setBot] = useState('');
  return (
    <TabPanel id="fun" from={from} className="desk:grid-cols-[1.3fr_1fr_1fr] desk:grid-rows-1">
      <Card idx="30" title="FunHub" note="娛樂，不代表真實預測">
        <Typed id="funtext" text={s?.fun ? s.fun.text : '尚無結果，按下方任一按鈕'} />
        <Img id="funimg" className="img big" name={s?.fun?.image} alt="FunHub 最新圖片" />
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
          <Btn primary intent={fun('gacha', '1')}>單抽</Btn><Btn intent={fun('gacha', '10')}>十連</Btn><Btn intent={fun('bag')}>收藏</Btn>
          <span id="tickets" className="tag">{s?.gacha ? `券 ${s.gacha.tickets} 張｜保底剩 ${s.gacha.pity} 抽` : ''}</span></Row>
        <Grp>每日問答（Open Trivia DB，英文題目）</Grp>
        <Typed id="quiz" text={s?.quiz || '按「今日題目」'} />
        <Row className="!mt-1"><Btn intent={fun('quiz')}>今日題目</Btn>
          {['A', 'B', 'C', 'D'].map(x => <Btn key={x} intent={fun('answer', x)}>{x}</Btn>)}</Row>
      </Card>
    </TabPanel>
  );
}
