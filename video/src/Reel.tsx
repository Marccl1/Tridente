import React from 'react';
import {AbsoluteFill, Audio, interpolate, Sequence, staticFile, useVideoConfig} from 'remotion';
import {Background} from './components/Background';
import {DemoMark, Subtitles, TopBar, Wipe} from './components/Overlay';
import {HookScene, IntroScene} from './scenes/HookIntro';
import {OutroScene} from './scenes/OutroScene';
import {PickScene} from './scenes/PickScene';
import {ReelProps} from './types';

const src = (s: string) => (/^(https?:|file:|data:)/.test(s) ? s : staticFile(s));

export const Reel: React.FC<ReelProps> = (props) => {
  const {fps, durationInFrames} = useVideoConfig();
  const {accent, segments, words, picks} = props;
  const toF = (s: number) => Math.round(s * fps);
  const total = picks.length;

  return (
    <AbsoluteFill style={{backgroundColor: '#07090F'}}>
      <Background accent={accent} pattern={props.pattern} glowX={0.25 + ((props.seed % 50) / 100)} />

      {segments.map((seg, i) => {
        const from = toF(seg.start);
        const dur = Math.max(1, toF(seg.end) - from);
        let content: React.ReactNode = null;
        if (seg.type === 'hook') {
          content = (
            <HookScene words={words.filter((w) => w.seg === 'hook')} offset={seg.start} accent={accent} count={total} />
          );
        } else if (seg.type === 'intro') {
          content = (
            <IntroScene dateLabel={props.dateLabel} competitions={props.competitions} summary={props.summary} accent={accent} />
          );
        } else if (seg.type === 'pick' && seg.index != null && picks[seg.index]) {
          content = (
            <PickScene p={picks[seg.index]} index={seg.index} total={total} accent={accent} durationS={seg.end - seg.start} />
          );
        } else if (seg.type === 'outro') {
          content = <OutroScene picks={picks} accent={accent} brand={props.brand.name} disclaimer={props.disclaimer} />;
        }
        return (
          <Sequence key={i} from={from} durationInFrames={dur} name={`${seg.type}${seg.index ?? ''}`}>
            {content}
          </Sequence>
        );
      })}

      <TopBar
        segments={segments}
        accent={accent}
        handle={props.brand.handle}
        dateLabel={props.dateLabel}
        disclaimer={props.disclaimer}
      />
      <Subtitles words={words} accent={accent} y={1310} />
      {segments.slice(1).map((s, i) => (
        <Wipe key={i} at={s.start} accent={accent} />
      ))}
      {props.demo && <DemoMark />}

      {props.audio && <Audio src={src(props.audio)} />}
      {props.music && (
        <Audio
          src={src(props.music)}
          loop
          volume={(f) =>
            interpolate(
              f,
              [0, 10, toF(segments[segments.length - 1]?.start ?? 50), durationInFrames - 20, durationInFrames],
              [0, props.musicVolume, props.musicVolume, props.musicVolume * 1.8, 0],
              {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'},
            )
          }
        />
      )}
      {props.sfx.whoosh &&
        segments.slice(1).map((s, i) => (
          <Sequence key={`w${i}`} from={Math.max(0, toF(s.start) - 8)} durationInFrames={30}>
            <Audio src={src(props.sfx.whoosh!)} volume={0.35} />
          </Sequence>
        ))}
      {props.sfx.tick &&
        segments
          .filter((s) => s.type === 'pick')
          .flatMap((s) => [0.12, 0.5, 0.78].map((k) => s.start + (s.end - s.start) * k))
          .map((t, i) => (
            <Sequence key={`t${i}`} from={toF(t)} durationInFrames={20}>
              <Audio src={src(props.sfx.tick!)} volume={0.25} />
            </Sequence>
          ))}
    </AbsoluteFill>
  );
};
