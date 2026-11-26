// 電腦: PC Monitor, LifeAnalytics, Desktop Controller (media), PoseMonitor.
import {$, esc, ago, kb, act, img, setText, typeText} from '../core.js';

const CAT_COLOURS = {'開發': '#286ec8', '文書': '#5aa05a', '溝通': '#e69628', '娛樂': '#c8465a', '瀏覽器': '#8264be', '其他': '#969696'};
let weekKey = '';

export function render(s) {
  const td = s.today, p = s.pc;
  setText($('tscore'), td && td.score != null ? `今日專注分數 ${td.score}` : '今日專注分數 --');
  $('tstats').textContent = td ? `專注 ${td.focus_min} 分｜分心 ${td.distract_min} 分｜離開 ${td.away} 次` : '';
  $('ttip').textContent = td ? td.tip : '';
  $('pcstat').className = 'bubble';
  $('pcstat').textContent = p ? `${p.locked ? '已鎖定' : p.idle >= 300 ? '閒置' : '使用中'}｜${(p.app || '無').replace(/\.exe$/i, '')}｜CPU ${Math.round(p.cpu)}%｜記憶體 ${Math.round(p.mem)}%` +
    (p.net_down == null ? '' : `｜網路 ↓${kb(p.net_down)} ↑${kb(p.net_up)}`) +
    (p.battery == null ? '' : `｜電池 ${p.battery}%${p.plugged ? '（充電）' : ''}`) : 'PCAgent 未回報（檢查 DA 與 IoTtalk 綁定）';
  // CPU / RAM gauges
  for (const [id, v] of [['g_cpu', p && p.cpu], ['g_mem', p && p.mem]]) {
    const g = $(id);
    g.style.setProperty('--v', v == null ? 0 : v / 100);
    g.classList.toggle('hot', v >= 85);
    setText(g.querySelector('b'), v == null ? '--' : `${Math.round(v)}%`, true);
  }
  $('pcuse').textContent = s.pc_usage || '';
  week(s.pc_week || []);
  const idle = s.pc_idle_apps || [];
  $('pcidle').innerHTML = idle.length ? idle.map(([n, mb, sec]) =>
    `<li>${esc(n.replace(/\.exe$/i, ''))}<span class="tag" style="margin-left:auto">${mb >= 1024 ? (mb / 1024).toFixed(1) + ' GB' : mb + ' MB'}・${(sec / 3600).toFixed(1)} 小時沒用</span>
     <button data-close="${esc(n)}">關閉</button></li>`).join('') : '<li class="empty">目前沒有</li>';
  $('pcidle').querySelectorAll('[data-close]').forEach(b => b.onclick = () => {
    if (confirm(`關閉 ${b.dataset.close}？程式會先詢問是否存檔，關閉前會在本機截圖`)) act({intent: 'pc', action: 'close', value: b.dataset.close});
  });
  const cats = s.life_today || {}, total = Object.values(cats).reduce((a, b) => a + b, 0);
  $('lifebars').innerHTML = total ? Object.entries(cats).sort((a, b) => b[1] - a[1]).map(([c, sec]) =>
    `<div class="bar"><span>${esc(c)}</span><div class="track"><div class="fill" style="--w:${(sec / total * 100).toFixed(1)}%;background:${CAT_COLOURS[c] || '#969696'}"></div></div><span class="n">${Math.round(sec / 60)} 分</span></div>`).join('')
    : '<span class="empty">今天還沒有紀錄</span>';
  img($('lifeimg'), s.life_image);
  typeText($('media'), s.media || '尚無回報（按「正在播放」）');
  const poseEv = s.events.find(e => e.source === 'pose');
  setText($('pose_score'), s.pose_score == null ? '分數 --' : `分數 ${s.pose_score}`);
  $('pose_trend').querySelector('polyline').setAttribute('points',
    (s.pose_trend || []).map(([t, v]) => `${(200 - (s.now - t) / 3).toFixed(1)},${(40 - v * 0.4).toFixed(1)}`).join(' '));
  $('pose').textContent = poseEv ? `${poseEv.text}（${ago(Math.round(s.now - poseEv.time))}）` : '未啟動（選配功能）';
}

// 7-day bars: rebuilt only when the data changes, so they grow in once
function week(wk) {
  if (!wk.length || JSON.stringify(wk) === weekKey) return;
  weekKey = JSON.stringify(wk);
  const W = 280, H = 70, bw = 18, gap = W / wk.length, hi = Math.max(1, ...wk.map(d => d[1]));
  $('pcweek').innerHTML = `<line x1="0" y1="${H}" x2="${W}" y2="${H}" stroke="var(--hair)"/>` +
    wk.map(([day, h], k) => {
      const bh = h / hi * (H - 12), x = k * gap + (gap - bw) / 2;
      return `<g data-k="${k}"><rect x="${k * gap}" y="0" width="${gap}" height="${H + 20}" fill="transparent"/>` +
        (h > 0 ? `<path class="grow" style="animation-delay:${k * 60}ms" d="M${x},${H} v${-Math.max(bh - 4, 0)} q0,-4 4,-4 h${bw - 8} q4,0 4,4 v${Math.max(bh - 4, 0)} z" fill="var(--signal)"/>` : '') +
        `<text x="${k * gap + gap / 2}" y="${H + 14}" text-anchor="middle" font-size="10" fill="var(--gray)">${esc(day.slice(3))}</text></g>`;
    }).join('');
  $('pcweek').querySelectorAll('g').forEach(g => {
    const [day, h, top] = wk[+g.dataset.k];
    g.onmouseenter = () => { $('pcweektip').textContent = `${day}　${h.toFixed(1)} 小時` + (top ? `　最多：${top}` : ''); };
    g.onmouseleave = () => { $('pcweektip').textContent = ''; };
  });
}
