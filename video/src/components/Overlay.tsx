import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {C, condensed, mono, SAFE} from '../theme';
import {Segment, Word} from '../types';
import {Mark} from './Logo';

// ---------------------------------------------------------------- Subtítulos
// Grupos de hasta 4 palabras; la palabra activa se resalta y "salta".
type Group = {words: Word[]; s: number; e: number};

export const groupWords = (words: Word[], max = 4): Group[] => {
  const out: Group[] = [];
  let cur: Word[] = [];
  words.forEach((w, i) => {
    cur.push(w);
    const punct = /[.,;:!?]$/.test(w.t);
    const next = words[i + 1];
    const gap = next ? next.s - w.e > 0.35 : true;
    if (cur.length >= max || punct || gap || (next && next.seg !== w.seg)) {
      out.push({words: cur, s: cur[0].s, e: cur[cur.length - 1].e});
      cur = [];
    }
  });
  if (cur.length) out.push({words: cur, s: cur[0].s, e: cur[cur.length - 1].e});
  return out;
};

const isKey = (t: string) => /\d/.test(t) || /^(tres|dos|titular|rival|últimos)/i.test(t);

export const Subtitles: React.FC<{words: Word[]; accent: string; hideSegs?: string[]; y?: number}> = ({
  words,
  accent,
  hideSegs = ['hook'],
  y = 1290,
}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = f / fps;
  const groups = React.useMemo(() => groupWords(words.filter((w) => !hideSegs.includes(w.seg))), [words, hideSegs]);
  const g = groups.find((gr, i) => t >= gr.s - 0.05 && t < (groups[i + 1]?.s ?? gr.e + 0.6));
  if (!g) return null;
  const enter = spring({frame: f - Math.round(g.s * fps), fps, config: {damping: 14, stiffness: 220}});
  return (
    <AbsoluteFill style={{pointerEvents: 'none'}}>
      <div
        style={{
          position: 'absolute',
          top: y,
          left: SAFE.left,
          right: SAFE.right - 40,
          display: 'flex',
          flexWrap: 'wrap',
          justifyContent: 'center',
          gap: '0 22px',
          transform: `translateY(${(1 - enter) * 24}px)`,
          opacity: enter,
        }}
      >
        {g.words.map((w, i) => {
          const active = t >= w.s && t < w.e + 0.08;
          const pop = active ? spring({frame: f - Math.round(w.s * fps), fps, config: {damping: 10, stiffness: 300}}) : 0;
          const color = active ? accent : isKey(w.t) ? C.white : C.white;
          return (
            <span
              key={i}
              style={{
                ...condensed(900, 70),
                fontSize: 88,
                color,
                transform: `scale(${1 + pop * 0.08})`,
                display: 'inline-block',
                textShadow: '0 6px 0 rgba(0,0,0,0.55), 0 0 28px rgba(0,0,0,0.6)',
                WebkitTextStroke: '2px rgba(0,0,0,0.35)',
              }}
            >
              {w.t.replace(/[,;:]$/, '')}
            </span>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- Barra superior
export const TopBar: React.FC<{
  segments: Segment[];
  accent: string;
  handle: string;
  dateLabel: string;
  disclaimer: string;
}> = ({segments, accent, handle, dateLabel}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = f / fps;
  const picks = segments.filter((s) => s.type === 'pick');
  const intro = spring({frame: f - 4, fps, config: {damping: 20}});
  return (
    <AbsoluteFill style={{pointerEvents: 'none'}}>
      <div
        style={{
          position: 'absolute',
          top: 92,
          left: SAFE.left,
          right: SAFE.left,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          opacity: intro,
        }}
      >
        <div style={{display: 'flex', alignItems: 'center', gap: 14}}>
          <Mark size={46} accent={accent} />
          <span style={{...mono(700), fontSize: 26, color: C.white}}>{handle}</span>
        </div>
        <div style={{display: 'flex', gap: 10}}>
          <span
            style={{...mono(800), fontSize: 22, color: C.ink, background: C.white, padding: '6px 12px', borderRadius: 8}}
          >
            +18
          </span>
          <span
            style={{
              ...mono(700),
              fontSize: 22,
              color: C.white,
              border: `2px solid ${C.line}`,
              padding: '6px 12px',
              borderRadius: 8,
            }}
          >
            {dateLabel}
          </span>
        </div>
      </div>
      {/* progreso por selección */}
      <div style={{position: 'absolute', top: 166, left: SAFE.left, right: SAFE.left, display: 'flex', gap: 10}}>
        {picks.map((s, i) => {
          const p = interpolate(t, [s.start, s.end], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
          return (
            <div key={i} style={{flex: 1, height: 8, borderRadius: 4, background: C.line, overflow: 'hidden'}}>
              <div style={{width: `${p * 100}%`, height: '100%', background: accent}} />
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- Cortinilla
export const Wipe: React.FC<{at: number; accent: string}> = ({at, accent}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const start = Math.round(at * fps) - 6;
  const p = interpolate(f, [start, start + 12], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  if (p <= 0 || p >= 1) return null;
  const x = interpolate(p, [0, 1], [-1400, 1600]);
  return (
    <AbsoluteFill style={{pointerEvents: 'none', overflow: 'hidden'}}>
      <div
        style={{
          position: 'absolute',
          top: -400,
          left: x,
          width: 420,
          height: 2800,
          background: accent,
          transform: 'rotate(18deg)',
          boxShadow: `0 0 80px ${accent}`,
        }}
      />
      <div
        style={{
          position: 'absolute',
          top: -400,
          left: x - 160,
          width: 90,
          height: 2800,
          background: C.white,
          transform: 'rotate(18deg)',
          opacity: 0.85,
        }}
      />
    </AbsoluteFill>
  );
};

export const DemoMark: React.FC = () => (
  <AbsoluteFill style={{pointerEvents: 'none', alignItems: 'center', justifyContent: 'center'}}>
    <div
      style={{
        ...mono(800),
        position: 'absolute',
        top: 1560,
        left: SAFE.left,
        fontSize: 22,
        color: C.ink,
        background: '#FFD23D',
        padding: '6px 12px',
        borderRadius: 6,
      }}
    >
      DEMO · DATOS FICTICIOS · NO PUBLICAR
    </div>
  </AbsoluteFill>
);
