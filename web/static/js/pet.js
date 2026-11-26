// Pixel Weaver sprite: 8 columns x 11 rows, 192x208 cells (web/static/pet.webp).
import {$} from './core.js';

export const PET = {idle: [0, 7, '待機'], waving: [3, 4, '說話中'], waiting: [6, 6, '聆聽中'],
                    jumping: [4, 5, '情境觸發'], review: [8, 6, '處理中'], failed: [5, 8, '需要注意'],
                    hot: [6, 6, '流汗中（CPU 滿載）'], tired: [5, 8, '該休息了']};
let state = 'idle', frame = 0;

export function setPet(s) { if (s !== state) { state = s; frame = 0; } }
export const petLabel = () => (PET[state] || PET.idle)[2];

export function initPet() {
  setInterval(() => {
    const [row, n] = PET[state] || PET.idle;
    frame = (frame + 1) % n;
    $('pet').style.backgroundPosition = `${-frame * 192}px ${-row * 208}px`;
  }, 160);
}
