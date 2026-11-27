// Built into ../dist and served by dashboard.py (same origin, CSP script-src 'self':
// no inline scripts, no eval). `npm run dev` proxies /api to the running Flask.
import {defineConfig} from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: {outDir: '../dist', emptyOutDir: true, modulePreload: {polyfill: false}},
  server: {proxy: {'/api': 'http://127.0.0.1:5000', '/fun_out': 'http://127.0.0.1:5000', '/static': 'http://127.0.0.1:5000'}},
});
