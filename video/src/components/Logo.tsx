import React from 'react';
import {C, condensed} from '../theme';

// Logotipo PROP DEL DÍA: círculo lima con degradado, "PROP" en negro y píldora "DEL DÍA".
export const LIME_A = '#B8F53D';
export const LIME_B = '#6EE04A';
const INK = '#071007';

export const PropLogo: React.FC<{size?: number; ring?: boolean}> = ({size = 64, ring = false}) => {
  const id = React.useId().replace(/:/g, '');
  return (
    <svg width={size} height={size} viewBox="0 0 200 200">
      <defs>
        <linearGradient id={`g${id}`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor={LIME_A} />
          <stop offset="1" stopColor={LIME_B} />
        </linearGradient>
      </defs>
      <circle cx="100" cy="100" r={ring ? 96 : 100} fill={`url(#g${id})`} stroke={ring ? INK : 'none'} strokeWidth={ring ? 4 : 0} />
      <text
        x="100"
        y="112"
        textAnchor="middle"
        style={{fontFamily: "'Archivo Variable', sans-serif", fontWeight: 900, fontStretch: '112%'}}
        fontSize="58"
        fill={INK}
        letterSpacing="-1"
      >
        PROP
      </text>
      <rect x="46" y="122" width="108" height="22" rx="11" fill={INK} />
      <text
        x="100"
        y="139"
        textAnchor="middle"
        style={{fontFamily: "'Archivo Variable', sans-serif", fontWeight: 900, fontStretch: '100%'}}
        fontSize="17"
        fill={LIME_A}
        letterSpacing="-0.3"
      >
        DEL DÍA
      </text>
    </svg>
  );
};

// Compatibilidad con el resto de la plantilla
export const Mark: React.FC<{size?: number; accent?: string; progress?: number}> = ({size = 64}) => (
  <PropLogo size={size} />
);

export const Wordmark: React.FC<{accent: string; size?: number; name?: string}> = ({size = 44, name = 'PROP DEL DÍA'}) => (
  <div style={{display: 'flex', alignItems: 'center', gap: size * 0.35}}>
    <PropLogo size={size * 1.6} />
    <div style={{...condensed(900, 80), fontSize: size, color: C.white, letterSpacing: '0.02em'}}>{name}</div>
  </div>
);
