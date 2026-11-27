// 行情: watch list (prices count up / down), Binance + stocks, price alerts, latest reply + chart.
import {useState} from 'react';
import {TabPanel} from '../App.jsx';
import {Card, Row, Grp, Btn, Num, Typed, Img, List, act, money} from '../lib.jsx';

const COINS = [['BTC', '比特幣'], ['ETH', '以太幣'], ['SOL', 'Solana'], ['BNB', 'BNB'], ['XRP', 'XRP'], ['DOGE', '狗狗幣'], ['ADA', 'Cardano']];
const STOCKS = [['2330', '台積電'], ['2317', '鴻海'], ['2454', '聯發科'], ['2308', '台達電'], ['2881', '富邦金'], ['2603', '長榮'], ['0050', '元大台灣50'], ['0056', '元大高股息']];
const mk = (action, value) => ({intent: 'market', action, value});

export default function Market({s, from}) {
  const [sym, setSym] = useState('BTC'), [ssym, setSsym] = useState('2330');
  const [kind, setKind] = useState('crypto'), [op, setOp] = useState('above'), [price, setPrice] = useState('');
  const mp = s?.market?.prices ? Object.entries(s.market.prices) : [];
  const alert = () => {
    if (!(Number(price) > 0)) return;
    act(mk('alert', `${kind === 'stock' ? 'stock:' + ssym.trim() : sym.trim()}:${op}:${price}`));
  };
  return (
    <TabPanel id="market" from={from} className="desk:grid-cols-[.9fr_1.2fr_1.6fr] desk:grid-rows-1">
      <Card idx="40" title="追蹤清單" note="每分鐘經 IoTtalk 更新">
        <ul className="plain" id="mprices">
          {mp.length ? <>
            {mp.map(([k, v]) => <li key={k}>{k.replace(/^S:/, '📊 ')}<Num className="read price" value={money(v)} numeric /></li>)}
            <li className="muted small">更新於 {s.market.time || ''}</li></>
            : <li className="empty">等待 MarketWatch 第一次回報（每分鐘）</li>}
        </ul>
      </Card>
      <Card idx="41" title="幣安 Binance" note="公開資料，非投資建議">
        <Row className="!mt-0"><input id="msym" value={sym} onChange={e => setSym(e.target.value)} maxLength={20} aria-label="交易對" className="max-w-[7.33rem]" list="dl-coin" />
          <List id="dl-coin" values={COINS} />
          <button className="primary" onClick={() => act(mk('price', sym.trim()))}>查價</button>
          <button onClick={() => act(mk('history', sym.trim() + ':24'))}>24 小時走勢</button>
          <button onClick={() => act(mk('watch', sym.trim()))}>加入追蹤</button>
          <Btn intent={mk('all', '')}>全市場排行</Btn></Row>
        <Grp>股市（預設台積電）</Grp>
        <Row className="!mt-1"><input id="ssym" value={ssym} onChange={e => setSsym(e.target.value)} maxLength={12} aria-label="股票代號" className="max-w-[7.33rem]" list="dl-stock" />
          <List id="dl-stock" values={STOCKS} />
          <button className="primary" onClick={() => act(mk('stock', ssym.trim()))}>股價</button>
          <button onClick={() => act(mk('stock_history', ssym.trim() + ':30'))}>30 天走勢</button>
          <button onClick={() => act(mk('stock_watch', ssym.trim()))}>追蹤股票</button></Row>
        <Grp>價格警示（觸發時 Discord＋Windows 通知）</Grp>
        <Row className="!mt-1">
          <select id="mkind" aria-label="種類" value={kind} onChange={e => setKind(e.target.value)}><option value="crypto">幣</option><option value="stock">股</option></select>
          <select id="mop" aria-label="條件" value={op} onChange={e => setOp(e.target.value)}><option value="above">漲破</option><option value="below">跌破</option></select>
          <input id="mprice" type="number" min="0" step="any" placeholder="價格" aria-label="價格" value={price} onChange={e => setPrice(e.target.value)} />
          <button onClick={alert}>設定警示</button>
          <Btn intent={mk('alerts', '')}>列出警示</Btn></Row>
      </Card>
      <Card idx="42" title="最新行情回覆" className="wide">
        <Typed id="mtext" text={s?.market_text || '尚無查詢'} />
        <Img id="mimg" className="img big" name={s?.market_image} alt="價格走勢圖" />
      </Card>
    </TabPanel>
  );
}
