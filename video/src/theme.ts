// Identidad visual TRIDENTE
export const C = {
  ink: '#07090F',
  panel: '#10141E',
  panel2: '#161B28',
  line: '#232B3D',
  white: '#F2F4F8',
  muted: '#8590A6',
  dim: '#4A5368',
  coral: '#FF5A5F',
};

export const F = {
  display: "'Archivo Variable', 'Arial Narrow', sans-serif",
  mono: "'JetBrains Mono', ui-monospace, monospace",
};

// Archivo con eje de anchura: 62% = extra condensada (titulares), 100% = normal
export const condensed = (weight = 900, stretch = 66): React.CSSProperties => ({
  fontFamily: F.display,
  fontWeight: weight,
  fontStretch: `${stretch}%`,
  textTransform: 'uppercase',
  letterSpacing: '-0.01em',
  lineHeight: 0.9,
});

export const mono = (weight = 700): React.CSSProperties => ({
  fontFamily: F.mono,
  fontWeight: weight,
  letterSpacing: '0.02em',
});

// Zona segura de Instagram Reels (1080x1920): evitar ~260 px abajo y ~150 px a la derecha
export const SAFE = {left: 64, right: 150, top: 150, bottom: 420};

export const es = (n: number, d = 1) =>
  (Math.round(n * 10 ** d) / 10 ** d).toString().replace('.', ',');
