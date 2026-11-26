// SmartLife Desktop Dashboard entry. One poll of /api/state every 2 s feeds
// one render() per tab module; a module that throws never blanks the others.
// Add a tab: write cards/<name>.js exporting render(s) (and optional init()),
// then list it in CARDS.
import {$, esc, act} from './core.js';
import {showTab, initTabs} from './tabs.js';
import {initPet} from './pet.js';
import {initFx} from './fx.js';
import * as overview from './cards/overview.js';
import * as life from './cards/life.js';
import * as pc from './cards/pc.js';
import * as fun from './cards/fun.js';
import * as market from './cards/market.js';
import * as logs from './cards/logs.js';

const CARDS = {overview, life, pc, fun, market, logs};

Object.assign(window, {act, showTab});          // used by onclick="" in dashboard.html

async function refresh() {
  let s;
  try {
    s = await (await fetch('/api/state')).json();
  } catch (e) {
    $('offline').className = 'on'; $('power').className = 'power off';
    return;
  }
  $('offline').className = ''; $('power').className = 'power';
  $('clock').textContent = new Date(s.now * 1000).toLocaleString('zh-TW');
  const al = s.alerts || [];
  $('alerts').className = al.length ? 'on' : '';
  $('alerts').innerHTML = al.map(a => `<div><b>資料過期</b>${esc(a)}</div>`).join('');
  for (const [name, m] of Object.entries(CARDS)) {
    try { m.render(s); } catch (e) { console.error(name, e); }
  }
}

initTabs();
initPet();
initFx();
for (const m of Object.values(CARDS)) if (m.init) m.init();
refresh(); setInterval(refresh, 2000);
