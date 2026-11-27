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
import * as info from './cards/info.js';
import * as iottalk from './cards/iottalk.js';
import * as auto from './cards/auto.js';
import * as logs from './cards/logs.js';

const CARDS = {overview, life, pc, fun, market, info, iottalk, auto, logs};

window.act = act;                                // for tools/record_demo.py

// Buttons carry their intent as data (no inline onclick: the page's CSP
// blocks inline script). data-act = fixed JSON intent, data-from = input
// whose value is added (as data-key, default "value", plus data-suffix).
// data-do = the few buttons that need more than one input.
const v = id => $(id).value.trim();
const DO = {
  logs: () => showTab('logs'),
  workspace: b => act({intent: 'scene', action: 'workspace', value: b.dataset.value + ($('scenedry').checked ? ':dry' : '')}),
  todo: () => { if (v('todo')) { act({intent: 'todo_add', title: v('todo')}); $('todo').value = ''; } },
  cd: () => act({intent: 'pc', action: 'cd', value: v('cdpath') || '~'}),
  ls: () => act({intent: 'pc', action: 'ls', value: v('cdpath') || '.'}),
  meme: () => act({intent: 'fun', action: 'meme', value: v('mtop') + '|' + v('mbot')}),
  alert: () => {
    if (!(Number(v('mprice')) > 0)) return;
    const sym = v('mkind') === 'stock' ? 'stock:' + v('ssym') : v('msym');
    act({intent: 'market', action: 'alert', value: `${sym}:${v('mop')}:${v('mprice')}`});
  },
  weather: () => act({intent: 'info', action: 'weather', value: v('wcounty') + v('wdist')}),
  train: () => act({intent: 'info', action: v('tmode'), value: [v('tfrom'), v('tto'), v('ttime')].filter(Boolean).join(' ')}),
  bus: () => act({intent: 'info', action: 'bus', value: v('bcounty') + ' ' + v('broute')}),
  say: () => { if (v('say')) { act({intent: 'text', text: v('say')}); $('say').value = ''; } },
};
document.addEventListener('click', e => {
  const b = e.target.closest('[data-act], [data-do]');
  if (!b) return;
  if (b.dataset.do) return DO[b.dataset.do]?.(b);
  const intent = JSON.parse(b.dataset.act);
  if (b.dataset.from) intent[b.dataset.key || 'value'] = $(b.dataset.from).value + (b.dataset.suffix || '');
  act(intent);
});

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
