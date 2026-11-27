// Pixel Weaver sprite: 8 columns x 11 rows of 192x208 cells (/static/pet.webp).
import {useEffect, useRef} from 'react';

export const PET = {idle: [0, 7, '待機'], waving: [3, 4, '說話中'], waiting: [6, 6, '聆聽中'],
                    jumping: [4, 5, '情境觸發'], review: [8, 6, '處理中'], failed: [5, 8, '需要注意'],
                    hot: [6, 6, '流汗中（CPU 滿載）'], tired: [5, 8, '該休息了']};

export default function Pet({state, petRef}) {
  const st = useRef(state);
  st.current = PET[state] ? state : 'idle';
  useEffect(() => {
    let frame = 0, last = st.current;
    const t = setInterval(() => {
      if (st.current !== last) { last = st.current; frame = 0; }
      const [row, n] = PET[last];
      frame = (frame + 1) % n;
      if (petRef.current) petRef.current.style.backgroundPosition = `${-frame * 192}px ${-row * 208}px`;
    }, 160);
    return () => clearInterval(t);
  }, [petRef]);
  return <div className="pet" id="pet" aria-hidden="true" ref={petRef} />;
}
