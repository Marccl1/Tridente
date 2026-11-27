import React from 'react';
import {C, condensed} from '../theme';

// Marca: tres barras ascendentes rematadas en punta (tridente + gráfico de datos)
export const Mark: React.FC<{size?: number; accent: string; progress?: number}> = ({
  size = 64,
  accent,
  progress = 1,
}) => {
  const bars = [
    {x: 4, h: 34},
    {x: 26, h: 52},
    {x: 48, h: 40},
  ];
  return (
    <svg width={size} height={size} viewBox="0 0 68 64">
      {bars.map((b, i) => {
        const p = Math.max(0, Math.min(1, progress * 3 - i));
        const h = b.h * p;
        const y = 62 - h;
        return (
          <path
            key={i}
            d={`M${b.x} ${62} L${b.x} ${y + 8} L${b.x + 8} ${y} L${b.x + 16} ${y + 8} L${b.x + 16} ${62} Z`}
            fill={i === 1 ? accent : C.white}
            opacity={p > 0 ? 1 : 0}
          />
        );
      })}
    </svg>
  );
};

export const Wordmark: React.FC<{accent: string; size?: number; name?: string}> = ({
  accent,
  size = 44,
  name = 'TRIDENTE',
}) => (
  <div style={{display: 'flex', alignItems: 'center', gap: size * 0.3}}>
    <Mark size={size * 1.2} accent={accent} />
    <div style={{...condensed(900, 75), fontSize: size, color: C.white, letterSpacing: '0.04em'}}>
      {name}
    </div>
  </div>
);
