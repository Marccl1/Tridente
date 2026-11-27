import React from 'react';
import {Composition, Still} from 'remotion';
import './fonts';
import {Cover} from './Cover';
import {Reel} from './Reel';
import sample from './sample-props.json';
import {ReelProps} from './types';

const defaults = sample as unknown as ReelProps;

export const Root: React.FC = () => (
  <>
    <Composition
      id="Reel"
      component={Reel as unknown as React.FC<Record<string, unknown>>}
      width={1080}
      height={1920}
      fps={30}
      durationInFrames={defaults.durationInFrames}
      defaultProps={defaults as unknown as Record<string, unknown>}
      calculateMetadata={({props}) => ({
        durationInFrames: (props as unknown as ReelProps).durationInFrames,
        fps: (props as unknown as ReelProps).fps,
      })}
    />
    <Still
      id="Cover"
      component={Cover as unknown as React.FC<Record<string, unknown>>}
      width={1080}
      height={1920}
      defaultProps={defaults as unknown as Record<string, unknown>}
    />
  </>
);
