export type Word = {t: string; seg: string; s: number; e: number};

export type Segment = {
  type: 'hook' | 'intro' | 'pick' | 'outro';
  index: number | null;
  start: number;
  end: number;
};

export type Pick = {
  rank: number;
  player: string;
  initials: string;
  number: number | null;
  team: string;
  teamCode: string;
  teamColor: string;
  opponent: string;
  competition: string;
  kickoff: string;
  isHome: boolean;
  selection: string;
  market: string;
  marketLabel: string;
  line: number;
  binary: boolean;
  probPct: number;
  fairOdds: number;
  minValueOdds: number;
  refOdds: number | null;
  hits5: [number, number];
  hits10: [number, number];
  hits20: [number, number];
  last10: number[];
  last10Opp: string[];
  per90: number;
  posAvg: number;
  oppValue: number | null;
  oppAvg: number | null;
  venuePer90: number | null;
  expMin: number | null;
  conditional: boolean;
  photo: string | null;
};

export type ReelProps = {
  fps: number;
  durationInFrames: number;
  seed: number;
  accent: string;
  pattern: 'grid' | 'diagonal' | 'dots';
  brand: {name: string; handle: string};
  demo: boolean;
  dateLabel: string;
  competitions: string[];
  summary: {fixtures: number; players: number; lines: number};
  hook: string;
  segments: Segment[];
  words: Word[];
  picks: Pick[];
  audio: string | null;
  music: string | null;
  musicVolume: number;
  sfx: {whoosh?: string; tick?: string; impact?: string};
  disclaimer: string;
};
