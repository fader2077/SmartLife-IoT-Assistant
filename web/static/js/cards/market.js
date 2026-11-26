// 行情: watch list (prices count up/down, green / red), latest MarketWatch reply + chart.
import {$, esc, money, img, setText, typeText} from '../core.js';

export function render(s) {
  const mp = s.market && s.market.prices ? Object.entries(s.market.prices) : [], ul = $('mprices');
  if (!mp.length) {
    ul.innerHTML = '<li class="empty">等待 MarketWatch 第一次回報（每分鐘）</li>';
    delete ul.dataset.keys;                       // rebuild rows when prices come back
  } else {
    const keys = mp.map(m => m[0]).join();
    if (ul.dataset.keys !== keys) {
      ul.dataset.keys = keys;
      ul.innerHTML = mp.map(([k]) => `<li>${esc(k.replace(/^S:/, '📊 '))}<span class="read price"></span></li>`).join('') +
        '<li class="muted small"></li>';
    }
    const rows = ul.children;
    mp.forEach(([, v], i) => setText(rows[i].querySelector('.read'), money(v), true));
    rows[rows.length - 1].textContent = `更新於 ${s.market.time || ''}`;
  }
  typeText($('mtext'), s.market_text || '尚無查詢');
  img($('mimg'), s.market_image);
}
