// IoTtalk: the real project wiring (devices, joins) drawn from classgui data,
// live Monitor values (what IoTtalk actually delivered), the colour the Bulb
// receives, and the scripted Simulation demo. Polled only while the tab is open.
import {$, esc, toast} from '../core.js';

let busy = false, last = null;

async function poll() {
  if ($('iot').hidden || document.hidden || busy) return;
  busy = true;
  try {
    const r = await fetch('/api/iottalk');
    const d = await r.json();
    if (!r.ok) throw new Error(d.error || r.status);
    draw(d);
  } catch (e) {
    $('iotstate').innerHTML = `<span class="chip c-bad">IoTtalk 連線失敗：${esc(e.message)}</span>`;
  } finally { busy = false; }
}

const val = row => row ? row.slice(1).join(', ') : '—';
const rgb = row => row && row.length >= 4 ? row.slice(1, 4).map(v => Math.max(0, Math.min(255, Math.round(+v)))) : null;

function draw(d) {
  // status chips
  $('iotstate').innerHTML =
    `<span class="chip ${d.project_on ? 'c-ok' : 'c-bad'}">專案 ${d.project_on ? '執行中' : '停止'}</span>` +
    `<span class="chip ${d.simulation ? 'c-warn' : ''}">Simulation ${d.simulation ? '開啟' : '關閉'}</span>` +
    `<span class="chip">${d.devices.filter(x => x.bound).length}/${d.devices.length} 個方塊已綁定</span>` +
    `<span class="chip">${d.joins.length} 條 Join</span>`;

  // the colour IoTtalk really sends to Bulb Color-O (newest of Join 2 / Join 32)
  const L = d.live || {}, j2 = (L['Join 2'] || {}).out, j32 = (L['Join 32'] || {}).out;
  const src = j32 && (!j2 || j32[0] > j2[0]) ? ['Join 32（SimPanel 模擬）', j32] : ['Join 2（DiscordBridge）', j2];
  const c = rgb(src[1]);
  if (c) {
    $('iotbulb').style.background = `rgb(${c})`;
    $('iotbulb').style.setProperty('--glow', `rgba(${c},.55)`);
  }
  $('iotbulbtxt').innerHTML = c ? `Color-O <b class="num">${c.join(', ')}</b><br><span class="muted">${esc(src[0])}　${esc(src[1][0])}</span>` : '等待 Monitor…';

  // live join table
  $('iotlive').innerHTML = Object.entries(L).map(([name, v]) =>
    `<tr><th>${esc(name)}</th><td class="num">${esc((v.in || []).map(val).join(' ｜ '))}</td>` +
    `<td class="num">${esc(val(v.join || v.out))}</td><td class="muted">${esc((v.out || [])[0] || '')}</td></tr>`).join('');

  // demo log
  const dm = d.demo || {};
  $('simbtn').disabled = !!dm.running;
  $('simbtn').textContent = dm.running ? 'Simulation 示範進行中…' : '開始 Simulation 示範';
  $('simlog').innerHTML = (dm.log || []).map(([t, x]) => `<li><span class="tag">${esc(t)}</span>${esc(x)}</li>`).join('') ||
    '<li class="empty">尚未執行</li>';

  // wiring diagram (rebuilt only when the topology changes)
  const key = JSON.stringify([d.devices.map(x => [x.name, x.bound]), d.joins.map(j => [j.name, j.idf, j.odf])]);
  if (key !== last) { last = key; $('iotmap').innerHTML = wiring(d); }
  const live = new Set(Object.entries(L).filter(([, v]) => v.out).map(([k]) => k));
  $('iotmap').querySelectorAll('[data-join]').forEach(g => g.classList.toggle('live', live.has(g.dataset.join)));
}

function wiring(d) {
  const W = 1000, RH = 22, PAD = 30;
  const rows = side => d.devices.filter(x => x.side === side).flatMap(dev =>
    dev.features.map((f, i) => ({dev, f: f[0], id: f[1], first: i === 0})));
  const ins = rows('in'), outs = rows('out');
  const y = {}; ins.forEach((r, i) => y['i' + r.id] = PAD + i * RH); outs.forEach((r, i) => y['o' + r.id] = PAD + i * RH);
  const jx = W / 2;
  // each join sits at the mean height of its features, then joins are spread
  // top-down so circles never overlap
  const joins = d.joins.map(j => {
    const ys = [...j.idf.map(i => y['i' + i]), ...j.odf.map(o => y['o' + o])].filter(v => v != null);
    return {...j, jy: ys.length ? ys.reduce((a, b) => a + b) / ys.length : PAD};
  }).sort((a, b) => a.jy - b.jy);
  joins.forEach((j, i) => { if (i) j.jy = Math.max(j.jy, joins[i - 1].jy + 24); });
  const H = Math.max(PAD * 2 + Math.max(ins.length, outs.length) * RH, (joins.at(-1)?.jy || 0) + PAD);
  const label = (r, x, anchor) => `<text x="${x}" y="${y[(anchor === 'end' ? 'i' : 'o') + r.id] + 4}" text-anchor="${anchor}" class="${r.dev.bound ? '' : 'unbound'}">` +
    `${r.first ? `<tspan class="dev">${esc(r.dev.name)}</tspan> ` : ''}${esc(r.f.replace(/_314833008$/, ''))}</text>`;
  const curve = (x1, y1, x2, y2) => `M${x1},${y1} C${(x1 + x2) / 2},${y1} ${(x1 + x2) / 2},${y2} ${x2},${y2}`;
  return `<svg viewBox="0 0 ${W} ${H}" class="wires" role="img" aria-label="IoTtalk 專案接線圖">` +
    joins.map(j => `<g data-join="${esc(j.name)}">` +
      j.idf.filter(i => y['i' + i] != null).map(i => `<path d="${curve(300, y['i' + i], jx - 14, j.jy)}"/>`).join('') +
      j.odf.filter(o => y['o' + o] != null).map(o => `<path d="${curve(jx + 14, j.jy, 700, y['o' + o])}"/>`).join('') +
      `<circle cx="${jx}" cy="${j.jy}" r="11"/><text x="${jx}" y="${j.jy + 4}" text-anchor="middle" class="jn">${esc(j.name.replace('Join ', ''))}</text></g>`).join('') +
    ins.map(r => label(r, 292, 'end')).join('') + outs.map(r => label(r, 708, 'start')).join('') +
    `<text x="292" y="14" text-anchor="end" class="hd">IDF（輸入）</text><text x="${jx}" y="14" text-anchor="middle" class="hd">Join</text>` +
    `<text x="708" y="14" class="hd">ODF（輸出）</text></svg>`;
}

export function init() {
  $('simbtn').onclick = async () => {
    const r = await fetch('/api/iottalk/sim', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'});
    toast(r.ok && (await r.json()).started ? 'Simulation 示範開始（約 40 秒）' : '示範已在進行中');
    poll();
  };
  // virtual remote (Join 39): send on release, show what IoTtalk delivered
  const send = async body => {
    const r = await fetch('/api/remote', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    toast(r.ok ? '已送出：遙控器 → IoTtalk Join 39' : '遙控器送出失敗');
  };
  $('rc_b').onchange = e => send({brightness: +e.target.value});
  $('rc_v').onchange = e => send({volume: +e.target.value});
  $('rc_on').onchange = e => send({light: e.target.checked ? 1 : 0});
  $('rc_b').oninput = e => { $('rc_bv').textContent = e.target.value + '%'; };
  $('rc_v').oninput = e => { $('rc_vv').textContent = e.target.value + '%'; };
  const remotePoll = async () => {
    if (document.hidden) return;
    try {
      const d = await (await fetch('/api/remote')).json();
      const s = d.state || {}, a = d.applied || {};
      if (document.activeElement !== $('rc_b') && s.knob1 != null) { $('rc_b').value = Math.round(s.knob1 * 100); $('rc_bv').textContent = $('rc_b').value + '%'; }
      if (document.activeElement !== $('rc_v') && s.knob2 != null) { $('rc_v').value = Math.round(s.knob2 * 100); $('rc_vv').textContent = $('rc_v').value + '%'; }
      if (s.switch1 != null) $('rc_on').checked = !!s.switch1;
      $('rc_done').textContent = a.t ? `IoTtalk 送達 ${new Date(a.t * 1000).toLocaleTimeString()}：${JSON.stringify(a.cmd)}` : '尚未收到 IoTtalk 回傳';
    } catch (e) { /* dashboard restarting */ }
  };
  remotePoll();
  setInterval(remotePoll, 3000);
  setInterval(poll, 3000);
  document.addEventListener('visibilitychange', poll);
  document.addEventListener('tab', poll);
}

export function render() { /* this tab has its own poll (IoTtalk calls are slower) */ }
