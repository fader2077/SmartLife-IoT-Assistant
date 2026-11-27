// AutoEngine: rules decided by the IoTtalk Join 34 function, the context
// snapshot it judged, and multi-step flows with live step progress.
// Rule edits go to /api/auto/rule (validated server side); running a flow
// goes through /api/action -> bot -> IoTtalk like every other command.
import {$, esc, act, toast, time} from '../core.js';

let meta = null, busy = false, flowsKey = '';
const MARK = {ok: '✓', skip: '⏭', fail: '✗', timeout: '⌛', stop: '■', wait: '·', run: '…'};
const WORD = {running: '執行中', done: '完成', partial: '部分失敗', stopped: '已停止', error: '出錯', interrupted: '中斷'};
const SEL = {mode: [['study', '讀書'], ['break', '休息'], ['idle', '沒在計時']],
             weekday: [1, 2, 3, 4, 5, 6, 7].map(d => [d, '週' + '一二三四五六日'[d - 1]])};

const hhmm = v => String(v).padStart(4, '0').replace(/(\d\d)(\d\d)/, '$1:$2');
const show = (k, v) => k === 'hhmm' ? hhmm(v) : SEL[k] ? (SEL[k].find(x => String(x[0]) === String(v)) || [0, v])[1] : v;
const cond = ([k, op, v]) => `${meta.ctx[k]?.[0] || k} ${op} ${show(k, v)}`;

async function poll(force) {
  if ((!force && $('auto').hidden) || document.hidden || busy) return;
  busy = true;
  try { draw(await (await fetch('/api/auto')).json()); }
  catch (e) { $('autostate').innerHTML = '<span class="chip c-bad">讀取失敗</span>'; }
  finally { busy = false; }
}

function draw(d) {
  const first = !meta;
  meta = d;
  if (first) { fillForm(); addCond(['co2', '>', 1000]); }
  const s = d.state || {}, age = s.t ? Math.round(d.now - s.t) : null, hold = new Set(s.true || []);
  $('autostate').innerHTML =
    `<span class="chip ${age != null && age < 45 ? 'c-ok' : 'c-bad'}">IoTtalk 判斷 ${age == null ? '尚未收到' : age + ' 秒前'}</span>` +
    `<span class="chip">${d.rules.filter(r => r.enabled).length}/${d.rules.length} 條啟用</span>` +
    `<span class="chip ${hold.size ? 'c-warn' : ''}">${hold.size} 條成立中</span>`;
  $('rulelist').innerHTML = d.rules.map(r => `<li class="rule ${r.enabled ? '' : 'off'} ${hold.has(r.id) ? 'hold' : ''}">
      <span class="dot" title="${hold.has(r.id) ? 'IoTtalk：成立' : 'IoTtalk：不成立'}"></span>
      <div><b>${esc(r.name)}</b><div class="muted small">${r.conds.map(c => esc(cond(c))).join(' 且 ')}
        → ${esc(d.flows[r.flow]?.[0] || r.flow)}${r.last_fired ? '　上次 ' + time(r.last_fired) : ''}</div></div>
      <button data-rule="${r.id}" data-en="${r.enabled ? 0 : 1}">${r.enabled ? '停用' : '啟用'}</button>
      <button data-rule="${r.id}" data-del="1" aria-label="刪除規則 ${esc(r.name)}">刪除</button></li>`).join('') ||
    '<li class="empty">沒有規則</li>';
  $('ctxtab').innerHTML = Object.entries(d.ctx).map(([k, [label, unit]]) => {
    const v = (s.ctx || {})[k];
    return `<tr><th>${esc(label)}</th><td class="num">${v == null ? '<span class="muted">—</span>' : esc(show(k, v))}</td><td class="muted">${esc(unit)}</td></tr>`;
  }).join('');
  const key = JSON.stringify(d.flows);
  if (key !== flowsKey) { flowsKey = key; fillFlows(); }
  plan();
  $('runs').innerHTML = d.runs.map(r => `<div class="run ${r.status}">
      <div class="runhd"><b>${esc(d.flows[r.flow]?.[0] || r.flow)}</b><span class="chip ${r.status === 'running' ? 'c-warn' : r.status === 'done' ? 'c-ok' : 'c-bad'}">${WORD[r.status] || esc(r.status)}</span>
        <span class="muted small">${esc(r.source)}　${time(r.started)}</span></div>
      <ol class="steps">${r.steps.map(([t, st, note]) => `<li class="st-${st}"><span class="mk">${MARK[st] || '?'}</span>${esc(t)}${note ? `<span class="muted small">　${esc(note)}</span>` : ''}</li>`).join('')}</ol></div>`).join('') ||
    '<p class="muted small">還沒有執行紀錄</p>';
}

function fillForm() {
  $('rflow').innerHTML = Object.entries(meta.flows).map(([k, [label]]) => `<option value="${k}">${esc(label)}</option>`).join('');
}

function fillFlows() {
  const cur = $('fsel').value;
  $('fsel').innerHTML = Object.entries(meta.flows).map(([k, [label, steps]]) =>
    `<option value="${k}">${esc(label)}（${steps.length} 步）</option>`).join('');
  if (cur) $('fsel').value = cur;
}

function plan() {
  const f = meta.flows[$('fsel').value];
  $('fplan').innerHTML = f ? f[1].map(t => `<li>${esc(t)}</li>`).join('') : '';
}

// one condition row: context key, operator, a value input that fits the key
function addCond(c = ['co2', '>', '']) {
  if ($('rconds').children.length >= 5) return toast('最多 5 個條件');
  const row = document.createElement('div');
  row.className = 'row cond';
  row.innerHTML = `<select class="ck" aria-label="情境">${Object.entries(meta.ctx).map(([k, [l]]) => `<option value="${k}">${esc(l)}</option>`).join('')}</select>
    <select class="co" aria-label="比較">${meta.ops.map(o => `<option>${esc(o)}</option>`).join('')}</select>
    <span class="cv"></span><button class="cx" aria-label="移除條件">✕</button>`;
  $('rconds').append(row);
  const ck = row.querySelector('.ck');
  ck.value = c[0]; row.querySelector('.co').value = c[1];
  ck.onchange = () => valueInput(row, ck.value, '');
  row.querySelector('.cx').onclick = () => row.remove();
  valueInput(row, c[0], c[2]);
}

function valueInput(row, k, v) {
  const unit = meta.ctx[k][1];
  row.querySelector('.cv').innerHTML = SEL[k]
    ? `<select aria-label="值">${SEL[k].map(([x, l]) => `<option value="${x}">${l}</option>`).join('')}</select>`
    : k === 'hhmm' ? '<input type="time" aria-label="時間" value="07:30">'
    : k === 'app' ? '<input placeholder="例：Code.exe" maxlength="30" aria-label="程式">'
    : `<input type="number" step="any" aria-label="數值" placeholder="${esc(unit)}">`;
  const el = row.querySelector('.cv > *');
  if (v !== '' && v != null) el.value = k === 'hhmm' ? hhmm(v) : v;
}

function readRule() {
  const conds = [...$('rconds').children].map(r => {
    const k = r.querySelector('.ck').value, el = r.querySelector('.cv > *');
    return [k, r.querySelector('.co').value, k === 'hhmm' ? el.value.replace(':', '').replace(/^0+(?=\d)/, '') : el.value];
  });
  return {name: $('rname').value.trim(), conds, flow: $('rflow').value, cooldown: +$('rcool').value};
}

async function post(body) {
  const r = await fetch('/api/auto/rule', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  return r.ok;
}

export function init() {
  $('raddc').onclick = () => meta && addCond();
  $('rsave').onclick = async () => {
    const r = readRule();
    if (!r.name || r.conds.some(c => c[2] === '')) return toast('請填規則名稱與每個條件的值');
    if (await post(r)) { toast('規則已儲存，下一次 IoTtalk 判斷就生效'); $('rname').value = ''; poll(true); }
    else toast('規則格式不正確');
  };
  $('rulelist').addEventListener('click', async e => {
    const b = e.target.closest('[data-rule]');
    if (!b) return;
    if (b.dataset.del && !confirm('刪除這條規則？')) return;
    await post({id: +b.dataset.rule, enabled: b.dataset.en === '1', delete: !!b.dataset.del});
    poll(true);
  });
  $('fsel').onchange = plan;
  $('frun').onclick = () => act({intent: 'auto', action: 'flow', value: $('fsel').value});
  $('fdry').onclick = () => act({intent: 'auto', action: 'flow', value: $('fsel').value + ':dry'});
  $('fstop').onclick = () => act({intent: 'auto', action: 'stop', value: ''});
  setInterval(poll, 2000);
  document.addEventListener('visibilitychange', () => poll());
  document.addEventListener('tab', e => e.detail === 'auto' && poll(true));
}

export function render() { /* own poll */ }
