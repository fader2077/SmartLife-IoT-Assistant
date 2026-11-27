// ARIA tablist: arrows / Home / End, '#/id' links (never jump-scroll),
// last tab remembered. The new panel slides in from the side of the tab.
import {$} from './core.js';

const TABS = [...document.querySelectorAll('[role=tab]')];
let current = -1;

export function showTab(id, focus) {
  const idx = TABS.findIndex(t => t.getAttribute('aria-controls') === id);
  if (idx < 0) return;
  TABS.forEach((t, k) => {
    const on = k === idx, panel = $(t.getAttribute('aria-controls'));
    t.setAttribute('aria-selected', on);
    t.tabIndex = on ? 0 : -1;
    panel.hidden = !on;
    if (on) {
      panel.style.setProperty('--from', current < 0 ? '0' : idx > current ? '1' : idx < current ? '-1' : '0');
      panel.classList.remove('enter'); void panel.offsetWidth; panel.classList.add('enter');
    }
    if (on && focus) t.focus();
  });
  current = idx;
  document.dispatchEvent(new CustomEvent('tab', {detail: id}));
  const ink = document.querySelector('nav .ink'), t = TABS[idx];
  if (ink) { ink.style.width = t.offsetWidth + 'px'; ink.style.transform = `translateX(${t.offsetLeft}px)`; }
  history.replaceState(null, '', '#/' + id);
  try { localStorage.setItem('tab', id); } catch (e) { /* private mode */ }
}

export function initTabs() {
  TABS.forEach((t, k) => {
    t.onclick = () => showTab(t.getAttribute('aria-controls'));
    t.onkeydown = e => {
      const n = {ArrowRight: k + 1, ArrowLeft: k - 1, Home: 0, End: TABS.length - 1}[e.key];
      if (n == null) return;
      e.preventDefault();
      showTab(TABS[(n + TABS.length) % TABS.length].getAttribute('aria-controls'), true);
    };
  });
  let first = location.hash.replace(/^#\/?/, '');
  if (!$(first)) { try { first = localStorage.getItem('tab'); } catch (e) { first = null; } }
  showTab($(first) ? first : 'overview');
  addEventListener('resize', () => showTab(TABS[current].getAttribute('aria-controls')));
}
