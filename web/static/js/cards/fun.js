// 娛樂: FunHub result + image, gacha tickets, daily quiz.
import {$, img, typeText} from '../core.js';

export function render(s) {
  typeText($('funtext'), s.fun ? s.fun.text : '尚無結果，按下方任一按鈕');
  img($('funimg'), s.fun && s.fun.image);
  $('tickets').textContent = s.gacha ? `券 ${s.gacha.tickets} 張｜保底剩 ${s.gacha.pity} 抽` : '';
  typeText($('quiz'), s.quiz || '按「今日題目」');
}
