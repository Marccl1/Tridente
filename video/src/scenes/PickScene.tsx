import React from 'react';
import {AbsoluteFill, Img, interpolate, Sequence, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {C, condensed, es, mono, SAFE} from '../theme';
import {Pick} from '../types';

const W = 1080 - SAFE.left * 2;

// ---------------------------------------------------------------- Cabecera
const Header: React.FC<{p: Pick; index: number; total: number; accent: string}> = ({p, index, total, accent}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const a = spring({frame: f, fps, config: {damping: 14, stiffness: 130}});
  const b = spring({frame: f - 5, fps, config: {damping: 14, stiffness: 130}});
  const parts = p.player.split(' ');
  const surname = parts.length > 1 ? parts.slice(1).join(' ') : p.player;
  const first = parts.length > 1 ? parts[0] : '';
  const nameSize = surname.length > 11 ? 104 : 130;
  return (
    <div style={{position: 'absolute', top: 228, left: SAFE.left, width: W, display: 'flex', gap: 30}}>
      <div
        style={{
          width: 230,
          height: 260,
          borderRadius: 28,
          background: `linear-gradient(160deg, ${p.teamColor}, ${C.panel})`,
          border: `3px solid ${accent}`,
          position: 'relative',
          overflow: 'hidden',
          transform: `scale(${a}) rotate(${(1 - a) * -10}deg)`,
          flexShrink: 0,
        }}
      >
        {p.photo ? (
          <Img src={p.photo} style={{width: '100%', height: '100%', objectFit: 'cover'}} />
        ) : (
          <>
            <div
              style={{
                ...condensed(900, 62),
                position: 'absolute',
                right: -10,
                bottom: -40,
                fontSize: 260,
                color: 'rgba(255,255,255,0.13)',
              }}
            >
              {p.number ?? ''}
            </div>
            <div
              style={{
                ...condensed(900, 70),
                position: 'absolute',
                left: 22,
                top: 60,
                fontSize: 128,
                color: C.white,
              }}
            >
              {p.initials}
            </div>
          </>
        )}
        <div
          style={{
            ...mono(800),
            position: 'absolute',
            left: 0,
            right: 0,
            bottom: 0,
            fontSize: 22,
            background: 'rgba(0,0,0,0.55)',
            color: C.white,
            padding: '8px 14px',
          }}
        >
          {p.teamCode}
        </div>
      </div>
      <div style={{flex: 1, minWidth: 0, opacity: b, transform: `translateX(${(1 - b) * 80}px)`}}>
        <div style={{display: 'flex', gap: 10, alignItems: 'center'}}>
          <span style={{...mono(800), fontSize: 22, background: accent, color: C.ink, padding: '6px 12px', borderRadius: 6}}>
            SELECCIÓN {index + 1}/{total}
          </span>
          <span style={{...mono(700), fontSize: 22, color: C.muted}}>
            {p.competition.toUpperCase()} · {p.kickoff}
          </span>
        </div>
        <div style={{...condensed(700, 90), fontSize: 46, color: C.muted, marginTop: 18}}>{first}</div>
        <div
          style={{
            ...condensed(900, 64),
            fontSize: nameSize,
            color: C.white,
            whiteSpace: 'nowrap',
            overflow: 'hidden',
            textOverflow: 'clip',
          }}
        >
          {surname}
        </div>
        <div style={{...condensed(700, 85), fontSize: 36, color: C.white, marginTop: 14, opacity: 0.9}}>
          {p.team} <span style={{color: C.muted}}>vs</span> {p.opponent}
        </div>
      </div>
    </div>
  );
};

const Banner: React.FC<{p: Pick; accent: string}> = ({p, accent}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const s = spring({frame: f - 10, fps, config: {damping: 15, stiffness: 160}});
  return (
    <div
      style={{
        position: 'absolute',
        top: 540,
        left: SAFE.left,
        width: W,
        height: 120,
        borderRadius: 20,
        background: accent,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        padding: '0 30px',
        clipPath: `inset(0 ${(1 - s) * 100}% 0 0 round 20px)`,
        boxShadow: `0 16px 50px ${accent}44`,
      }}
    >
      <span style={{...condensed(900, p.selection.length > 22 ? 62 : 70), fontSize: p.selection.length > 26 ? 52 : p.selection.length > 20 ? 58 : 66, color: C.ink, whiteSpace: 'nowrap'}}>{p.selection}</span>
      {p.conditional ? (
        <span style={{...mono(800), fontSize: 18, color: accent, background: C.ink, padding: '8px 10px', borderRadius: 8}}>
          SI ES TITULAR
        </span>
      ) : null}
    </div>
  );
};

// ---------------------------------------------------------------- Paneles
const PanelTitle: React.FC<{children: React.ReactNode; right?: React.ReactNode}> = ({children, right}) => (
  <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', marginBottom: 22}}>
    <span style={{...mono(700), fontSize: 24, color: C.muted}}>{children}</span>
    {right}
  </div>
);

const HitChart: React.FC<{p: Pick; accent: string}> = ({p, accent}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const vals = p.last10;
  const max = Math.max(p.line + 1.5, ...vals, 1);
  const H = 300;
  const [h, n] = p.hits10;
  const cnt = Math.round(interpolate(f, [4, 4 + vals.length * 3], [0, h], {extrapolateRight: 'clamp'}));
  return (
    <div>
      <PanelTitle
        right={
          <span style={{...condensed(900, 70), fontSize: 92, color: accent, lineHeight: 0.8}}>
            {cnt}/{n}
          </span>
        }
      >
        ÚLTIMOS {n} PARTIDOS (+45'){p.binary ? '' : ` · LÍNEA ${es(p.line)}`}
      </PanelTitle>
      <div style={{position: 'relative', height: H, marginTop: 50, display: 'flex', alignItems: 'flex-end', gap: 14}}>
        {!p.binary && (
          <div
            style={{
              position: 'absolute',
              left: 0,
              right: 0,
              bottom: ((p.line) / max) * H,
              borderTop: `4px dashed ${C.white}`,
              opacity: 0.8,
              zIndex: 2,
            }}
          >
          </div>
        )}
        {vals.map((v, i) => {
          const g = spring({frame: f - 4 - i * 3, fps, config: {damping: 13, stiffness: 140}});
          const over = v > p.line;
          const hh = p.binary ? (over ? H * 0.8 : H * 0.18) : Math.max(10, (v / max) * H);
          return (
            <div key={i} style={{flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center'}}>
              <span style={{...mono(800), fontSize: 26, color: over ? accent : C.muted, opacity: g, marginBottom: 8}}>
                {p.binary ? (over ? '✓' : '·') : v}
              </span>
              <div
                style={{
                  width: '100%',
                  height: hh * g,
                  borderRadius: '10px 10px 4px 4px',
                  background: over ? accent : C.dim,
                  boxShadow: over ? `0 0 24px ${accent}55` : 'none',
                }}
              />
            </div>
          );
        })}
      </div>
      <div style={{display: 'flex', gap: 14, marginTop: 26}}>
        {[
          ['ÚLT. 5', p.hits5],
          ['ÚLT. 20', p.hits20],
        ].map(([lab, hv]) => {
          const [a, b] = hv as [number, number];
          return (
            <span
              key={lab as string}
              style={{...mono(700), fontSize: 24, color: C.white, border: `2px solid ${C.line}`, padding: '8px 14px', borderRadius: 10}}
            >
              {lab}: <b style={{color: accent}}>{a}/{b}</b>
            </span>
          );
        })}
      </div>
    </div>
  );
};

const Bar: React.FC<{label: string; value: number; max: number; accent: string; delay: number; strong?: boolean; d?: number}> = ({
  label,
  value,
  max,
  accent,
  delay,
  strong,
  d = 2,
}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const g = spring({frame: f - delay, fps, config: {damping: 16, stiffness: 90}});
  return (
    <div style={{marginBottom: 12}}>
      <div style={{display: 'flex', justifyContent: 'space-between', marginBottom: 8}}>
        <span style={{...condensed(700, 90), fontSize: 32, color: strong ? C.white : C.muted}}>{label}</span>
        <span style={{...mono(800), fontSize: 32, color: strong ? accent : C.muted}}>{es(value * g, d)}</span>
      </div>
      <div style={{height: 22, borderRadius: 11, background: C.panel2, overflow: 'hidden'}}>
        <div
          style={{width: `${Math.min(100, (value / max) * 100) * g}%`, height: '100%', background: strong ? accent : C.dim, borderRadius: 13}}
        />
      </div>
    </div>
  );
};

const VERB: Record<string, string> = {
  shots: 'concede', shots_on_target: 'concede', saves: 'genera (a puerta)', fouls_committed: 'recibe faltas',
  fouls_drawn: 'comete faltas', tackles: 'sufre entradas', cards: 'recibe faltas', goals: 'encaja', assists: 'concede',
};

const Compare: React.FC<{p: Pick; accent: string}> = ({p, accent}) => {
  const max1 = Math.max(p.per90, p.posAvg, p.venuePer90 ?? 0) * 1.15;
  return (
    <div>
      <PanelTitle>{p.marketLabel.toUpperCase()} POR 90 MINUTOS</PanelTitle>
      <Bar label={p.player.split(' ').slice(-1)[0]} value={p.per90} max={max1} accent={accent} delay={2} strong />
      <Bar label="Media de su posición" value={p.posAvg} max={max1} accent={accent} delay={6} />
      {p.venuePer90 != null && (
        <Bar label={p.isHome ? 'Como local' : 'Como visitante'} value={p.venuePer90} max={max1} accent={accent} delay={10} strong />
      )}
      {p.oppValue != null && p.oppAvg != null && (
        <div style={{marginTop: 22}}>
          <PanelTitle>{`${p.opponent.toUpperCase()} ${VERB[p.market] ?? ''}`.slice(0, 44)} / PARTIDO</PanelTitle>
          <Bar label={p.opponent} value={p.oppValue} max={Math.max(p.oppValue, p.oppAvg) * 1.2} accent={accent} delay={14} strong d={1} />
          <Bar label="Media equipos analizados" value={p.oppAvg} max={Math.max(p.oppValue, p.oppAvg) * 1.2} accent={accent} delay={18} d={1} />
        </div>
      )}
    </div>
  );
};

const Probability: React.FC<{p: Pick; accent: string}> = ({p, accent}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const g = spring({frame: f - 2, fps, config: {damping: 20, stiffness: 60}});
  const R = 150;
  const circ = 2 * Math.PI * R;
  const pct = p.probPct * g;
  const rows: [string, string][] = [
    ['CUOTA JUSTA', es(p.fairOdds, 2)],
    [p.refOdds ? 'CUOTA DE REFERENCIA' : 'VALOR DESDE', es(p.refOdds ?? p.minValueOdds, 2)],
    ['MINUTOS ESPERADOS', p.expMin ? `${p.expMin}'` : '—'],
  ];
  return (
    <div>
      <PanelTitle>PROBABILIDAD ESTIMADA (MODELO)</PanelTitle>
      <div style={{display: 'flex', alignItems: 'center', gap: 40}}>
        <div style={{position: 'relative', width: 2 * R + 40, height: 2 * R + 40}}>
          <svg width={2 * R + 40} height={2 * R + 40} style={{transform: 'rotate(-90deg)'}}>
            <circle cx={R + 20} cy={R + 20} r={R} stroke={C.panel2} strokeWidth={30} fill="none" />
            <circle
              cx={R + 20}
              cy={R + 20}
              r={R}
              stroke={accent}
              strokeWidth={30}
              fill="none"
              strokeLinecap="round"
              strokeDasharray={`${(circ * pct) / 100} ${circ}`}
            />
          </svg>
          <div
            style={{
              position: 'absolute',
              inset: 0,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              ...condensed(900, 66),
              fontSize: 120,
              color: C.white,
            }}
          >
            {Math.round(pct)}%
          </div>
        </div>
        <div style={{flex: 1}}>
          {rows.map(([k, v], i) => {
            const s = spring({frame: f - 6 - i * 5, fps, config: {damping: 14}});
            return (
              <div key={k} style={{marginBottom: 22, opacity: s, transform: `translateX(${(1 - s) * 40}px)`}}>
                <div style={{...mono(700), fontSize: 20, color: C.muted}}>{k}</div>
                <div style={{...condensed(900, 70), fontSize: 64, color: i === 1 ? accent : C.white}}>{v}</div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};

// ---------------------------------------------------------------- Escena
export const PickScene: React.FC<{p: Pick; index: number; total: number; accent: string; durationS: number}> = ({
  p,
  index,
  total,
  accent,
  durationS,
}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const T = durationS * fps;
  const cuts = [0, Math.round(T * 0.12), Math.round(T * 0.5), Math.round(T * 0.78), T + 999];
  const panels = [null, HitChart, Compare, Probability];
  const active = cuts.findIndex((c, i) => f >= c && f < cuts[i + 1]);
  const Panel = panels[active] ?? null;
  const local = f - cuts[Math.max(0, active)];
  const enter = spring({frame: local, fps, config: {damping: 16, stiffness: 180}});
  const exitStart = cuts[active + 1] - 6;
  const exit = interpolate(f, [exitStart, exitStart + 6], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  return (
    <AbsoluteFill>
      <Header p={p} index={index} total={total} accent={accent} />
      <Banner p={p} accent={accent} />
      {Panel && (
        <div
          style={{
            position: 'absolute',
            top: 700,
            left: SAFE.left,
            width: W,
            background: `${C.panel}EE`,
            border: `2px solid ${C.line}`,
            borderRadius: 28,
            padding: '30px 34px',
            opacity: enter * (1 - exit),
            transform: `translateY(${(1 - enter) * 70 - exit * 40}px) scale(${0.96 + enter * 0.04})`,
          }}
        >
          {/* el panel se monta con su propio reloj */}
          <LocalClock offset={cuts[active]}>
            <Panel p={p} accent={accent} />
          </LocalClock>
        </div>
      )}
    </AbsoluteFill>
  );
};

const LocalClock: React.FC<{offset: number; children: React.ReactNode}> = ({offset, children}) => (
  <Sequence from={offset} layout="none">
    {children}
  </Sequence>
);
