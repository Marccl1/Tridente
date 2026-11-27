import React from 'react';
import {AbsoluteFill} from 'remotion';
import {Background} from './components/Background';
import {PropLogo} from './components/Logo';
import {C, condensed, mono} from './theme';
import {ReelProps} from './types';

// Portada 1080x1920. El contenido clave queda en el recorte central 4:5 (1080x1350)
// que Instagram muestra en la cuadrícula del perfil.
export const Cover: React.FC<ReelProps> = (props) => {
  const {accent, picks} = props;
  return (
    <AbsoluteFill>
      <Background accent={accent} pattern={props.pattern} />
      <div style={{position: 'absolute', top: 330, left: 70, right: 70}}>
        <div style={{display: 'flex', alignItems: 'center', gap: 18}}>
          <PropLogo size={110} />
          <span style={{...mono(800), fontSize: 30, color: C.white}}>{props.dateLabel}</span>
        </div>
        <div style={{...condensed(900, 62), fontSize: 250, color: C.white, marginTop: 30}}>
          {picks.length} <span style={{color: accent}}>PROPS</span>
        </div>
        <div style={{...condensed(900, 70), fontSize: 90, color: C.white, marginTop: -6}}>DEL DÍA · CON DATOS</div>
        <div style={{marginTop: 50}}>
          {picks.map((p, i) => (
            <div
              key={i}
              style={{
                display: 'flex',
                alignItems: 'baseline',
                gap: 20,
                borderTop: `3px solid ${C.line}`,
                padding: '18px 0',
              }}
            >
              <span style={{...condensed(900, 66), fontSize: 70, color: accent}}>{i + 1}</span>
              <span style={{...condensed(900, 70), fontSize: 70, color: C.white, whiteSpace: 'nowrap'}}>
                {p.player.split(' ').slice(-1)[0]}
              </span>
              <span style={{...condensed(700, 85), fontSize: 36, color: C.muted, whiteSpace: 'nowrap', overflow: 'hidden'}}>
                {p.marketLabel}
              </span>
            </div>
          ))}
        </div>
      </div>
      {props.demo && (
        <div style={{position: 'absolute', top: 260, left: 70, ...mono(800), fontSize: 24, background: '#FFD23D', color: C.ink, padding: '6px 12px'}}>
          DEMO · DATOS FICTICIOS
        </div>
      )}
      <div style={{position: 'absolute', bottom: 300, left: 70, ...mono(700), fontSize: 24, color: C.muted}}>
        +18 · Juega con responsabilidad
      </div>
    </AbsoluteFill>
  );
};
