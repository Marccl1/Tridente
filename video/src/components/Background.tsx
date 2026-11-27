import React from 'react';
import {AbsoluteFill, interpolate, useCurrentFrame} from 'remotion';
import {C} from '../theme';

export const Background: React.FC<{accent: string; pattern: string; glowX?: number}> = ({
  accent,
  pattern,
  glowX = 0.7,
}) => {
  const f = useCurrentFrame();
  const drift = (f * 0.6) % 80;
  const glow = interpolate(Math.sin(f / 45), [-1, 1], [0.1, 0.18]);
  let bg: React.CSSProperties;
  if (pattern === 'diagonal') {
    bg = {
      backgroundImage: `repeating-linear-gradient(135deg, ${C.line}55 0 2px, transparent 2px 40px)`,
      backgroundPosition: `${drift}px 0`,
    };
  } else if (pattern === 'dots') {
    bg = {
      backgroundImage: `radial-gradient(${C.line} 2px, transparent 2.5px)`,
      backgroundSize: '40px 40px',
      backgroundPosition: `0 ${drift}px`,
    };
  } else {
    bg = {
      backgroundImage: `linear-gradient(${C.line}66 1px, transparent 1px), linear-gradient(90deg, ${C.line}66 1px, transparent 1px)`,
      backgroundSize: '80px 80px',
      backgroundPosition: `0 ${drift}px`,
    };
  }
  return (
    <AbsoluteFill style={{backgroundColor: C.ink}}>
      <AbsoluteFill style={{...bg, opacity: 0.55}} />
      <AbsoluteFill
        style={{
          background: `radial-gradient(900px 900px at ${glowX * 100}% 18%, ${accent}${Math.round(glow * 255)
            .toString(16)
            .padStart(2, '0')}, transparent 70%)`,
        }}
      />
      <AbsoluteFill
        style={{background: `linear-gradient(180deg, transparent 55%, ${C.ink} 100%)`}}
      />
      {/* grano de película */}
      <AbsoluteFill style={{opacity: 0.07, mixBlendMode: 'overlay'}}>
        <svg width="100%" height="100%">
          <filter id="n">
            <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed={f % 6} />
          </filter>
          <rect width="100%" height="100%" filter="url(#n)" />
        </svg>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
