import {createRoot} from 'react-dom/client';
import './index.css';
import App from './App.jsx';

// theme / motion preference (設定 tab) applied before the first paint
try {
  const p = JSON.parse(localStorage.getItem('ui') || '{}');
  if (p.theme && p.theme !== 'auto') document.documentElement.dataset.theme = p.theme;
  if (p.motion === 'off') document.documentElement.dataset.motion = 'off';
} catch (e) { /* private mode */ }

createRoot(document.getElementById('root')).render(<App />);
