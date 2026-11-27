import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {Wordmark} from '../components/Logo';
import {C, condensed, mono, SAFE} from '../theme';
import {Pick} from '../types';

export const OutroScene: React.FC<{picks: Pick[]; accent: string; brand: string; disclaimer: string}> = ({
  picks,
  accent,
  brand,
  disclaimer,
}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = spring({frame: f, fps, config: {damping: 16}});
  const pulse = 1 + Math.sin(f / 5) * 0.04;
  return (
    <AbsoluteFill>
      <div style={{position: 'absolute', top: 240, left: SAFE.left, right: SAFE.left}}>
        <div style={{...mono(700), fontSize: 26, color: accent, opacity: t}}>RESUMEN DE LA JORNADA</div>
        <div style={{marginTop: 26}}>
          {picks.map((p, i) => {
            const s = spring({frame: f - 4 - i * 5, fps, config: {damping: 15, stiffness: 150}});
            return (
              <div
                key={i}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 22,
                  background: C.panel,
                  border: `2px solid ${C.line}`,
                  borderRadius: 22,
                  padding: '20px 24px',
                  marginBottom: 16,
                  opacity: s,
                  transform: `translateX(${(1 - s) * -100}px)`,
                }}
              >
                <span style={{...condensed(900, 66), fontSize: 80, color: accent, width: 60}}>{i + 1}</span>
                <div style={{flex: 1, minWidth: 0}}>
                  <div style={{...condensed(900, 70), fontSize: 54, color: C.white, whiteSpace: 'nowrap', overflow: 'hidden'}}>
                    {p.player}
                  </div>
                  <div style={{...condensed(700, 85), fontSize: 32, color: C.muted}}>
                    {p.selection}
                    {p.conditional ? ' · si es titular' : ''}
                  </div>
                </div>
                <span style={{...mono(800), fontSize: 34, color: C.white}}>{p.probPct}%</span>
              </div>
            );
          })}
        </div>
        <div
          style={{
            marginTop: 30,
            ...condensed(900, 66),
            fontSize: 80,
            color: C.ink,
            background: accent,
            borderRadius: 24,
            padding: '22px 28px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            transform: `scale(${interpolate(f, [18, 28], [0.6, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}) * pulse})`,
            opacity: interpolate(f, [18, 24], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}),
          }}
        >
          <span>¿CON CUÁL TE QUEDAS?</span>
          <svg width="70" height="70" viewBox="0 0 24 24" style={{marginLeft: 18}}>
            <path d="M12 3v14m0 0l-6-6m6 6l6-6" stroke={C.ink} strokeWidth={3.2} fill="none" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </div>
        <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 40, opacity: t}}>
          <Wordmark accent={accent} size={46} name={brand} />
        </div>
        <div style={{...mono(700), fontSize: 24, color: C.white, marginTop: 30, opacity: 0.9}}>{disclaimer}</div>
        <div style={{...mono(400), fontSize: 20, color: C.muted, marginTop: 8}}>
          Análisis estadístico. No garantiza resultados.
        </div>
      </div>
    </AbsoluteFill>
  );
};
