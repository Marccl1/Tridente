import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {C, condensed, mono, SAFE} from '../theme';
import {Word} from '../types';

// ---------------------------------------------------------------- Gancho
// Tipografía cinética sincronizada con la voz + "3" gigante de fondo.
export const HookScene: React.FC<{words: Word[]; offset: number; accent: string; count: number}> = ({
  words,
  offset,
  accent,
  count,
}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = f / fps + offset;
  const big = spring({frame: f, fps, config: {damping: 12, stiffness: 90}});
  const lines: Word[][] = [];
  let cur: Word[] = [];
  let len = 0;
  words.forEach((w) => {
    if (len + w.t.length > 13 && cur.length) {
      lines.push(cur);
      cur = [];
      len = 0;
    }
    cur.push(w);
    len += w.t.length + 1;
  });
  if (cur.length) lines.push(cur);
  const fontSize = lines.length > 5 ? 112 : 132;
  return (
    <AbsoluteFill>
      <div
        style={{
          ...condensed(900, 62),
          position: 'absolute',
          right: -40,
          top: 260,
          fontSize: 1100,
          lineHeight: 0.8,
          color: 'transparent',
          WebkitTextStroke: `6px ${accent}`,
          opacity: 0.22 * big,
          transform: `scale(${0.85 + big * 0.15}) rotate(${(1 - big) * -8}deg)`,
        }}
      >
        {count}
      </div>
      <div style={{position: 'absolute', top: 330, left: SAFE.left, right: SAFE.right - 30}}>
        {lines.map((ln, i) => (
          <div key={i} style={{display: 'flex', flexWrap: 'wrap', gap: '0 26px', marginBottom: 6}}>
            {ln.map((w, j) => {
              const local = Math.round((w.s - offset) * fps);
              const sp = spring({frame: f - local + 2, fps, config: {damping: 13, stiffness: 240}});
              const active = t >= w.s && t <= w.e + 0.1;
              const key = /\d|tres|dos|tres\b/i.test(w.t);
              return (
                <span
                  key={j}
                  style={{
                    ...condensed(900, 64),
                    fontSize,
                    display: 'inline-block',
                    color: key || active ? accent : C.white,
                    opacity: sp,
                    transform: `translateY(${(1 - sp) * 60}px) scale(${0.9 + sp * 0.1})`,
                    textShadow: '0 8px 0 rgba(0,0,0,0.45)',
                  }}
                >
                  {w.t}
                </span>
              );
            })}
          </div>
        ))}
      </div>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- Presentación
const Counter: React.FC<{value: number; label: string; delay: number; accent: string}> = ({
  value,
  label,
  delay,
  accent,
}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const p = spring({frame: f - delay, fps, config: {damping: 18, stiffness: 70}});
  return (
    <div
      style={{
        flex: 1,
        background: C.panel,
        border: `2px solid ${C.line}`,
        borderRadius: 22,
        padding: '26px 20px',
        opacity: Math.min(1, p * 1.5),
        transform: `translateY(${(1 - p) * 40}px)`,
      }}
    >
      <div style={{...condensed(900, 70), fontSize: 110, color: accent}}>
        {Math.round(value * p).toLocaleString('es-ES')}
      </div>
      <div style={{...mono(700), fontSize: 22, color: C.muted, marginTop: 10}}>{label}</div>
    </div>
  );
};

export const IntroScene: React.FC<{
  dateLabel: string;
  competitions: string[];
  summary: {fixtures: number; players: number; lines: number};
  accent: string;
}> = ({dateLabel, competitions, summary, accent}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const title = spring({frame: f, fps, config: {damping: 16}});
  return (
    <AbsoluteFill>
      <div style={{position: 'absolute', top: 300, left: SAFE.left, right: SAFE.left}}>
        <div style={{...mono(700), fontSize: 26, color: accent, opacity: title}}>JORNADA ANALIZADA</div>
        <div
          style={{
            ...condensed(900, 64),
            fontSize: 190,
            color: C.white,
            marginTop: 12,
            transform: `translateX(${(1 - title) * -120}px)`,
            opacity: title,
          }}
        >
          {dateLabel}
        </div>
        <div style={{display: 'flex', flexWrap: 'wrap', gap: 14, marginTop: 34}}>
          {competitions.map((c, i) => {
            const p = spring({frame: f - 6 - i * 4, fps, config: {damping: 14}});
            return (
              <span
                key={c}
                style={{
                  ...condensed(800, 80),
                  fontSize: 44,
                  color: C.ink,
                  background: C.white,
                  padding: '10px 22px',
                  borderRadius: 999,
                  transform: `scale(${p})`,
                  display: 'inline-block',
                }}
              >
                {c}
              </span>
            );
          })}
        </div>
        <div style={{display: 'flex', gap: 18, marginTop: 60}}>
          <Counter value={summary.fixtures} label="PARTIDOS" delay={10} accent={accent} />
          <Counter value={summary.players} label="JUGADORES" delay={16} accent={accent} />
          <Counter value={summary.lines} label="LÍNEAS" delay={22} accent={accent} />
        </div>
      </div>
    </AbsoluteFill>
  );
};
