// Renderiza el Reel (MP4 H.264 + AAC, 1080x1920, 30 fps) y la portada (PNG).
// Uso: node render.mjs --props ruta/props.json --out out/reel.mp4 --cover out/cover.png
import {bundle} from '@remotion/bundler';
import {renderMedia, renderStill, selectComposition} from '@remotion/renderer';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const arg = (k, d) => {
  const i = process.argv.indexOf(`--${k}`);
  return i > -1 ? process.argv[i + 1] : d;
};

const propsPath = arg('props', path.join(__dirname, 'src/sample-props.json'));
const out = arg('out', path.join(__dirname, 'out/reel.mp4'));
const cover = arg('cover', path.join(__dirname, 'out/cover.png'));
const browserExecutable = process.env.REMOTION_BROWSER || null;
const inputProps = JSON.parse(fs.readFileSync(propsPath, 'utf8'));
fs.mkdirSync(path.dirname(out), {recursive: true});

const t0 = Date.now();
const serveUrl = await bundle({entryPoint: path.join(__dirname, 'src/index.ts'), publicDir: path.join(__dirname, 'public')});

const comp = await selectComposition({serveUrl, id: 'Reel', inputProps, browserExecutable});
let last = -1;
await renderMedia({
  composition: comp,
  serveUrl,
  codec: 'h264',
  crf: 20,
  pixelFormat: 'yuv420p',
  audioCodec: 'aac',
  audioBitrate: '192k',
  outputLocation: out,
  inputProps,
  browserExecutable,
  concurrency: Math.max(1, Math.min(os.cpus().length, 4)),
  chromiumOptions: {gl: 'swangle'},
  onProgress: ({progress}) => {
    const p = Math.floor(progress * 10);
    if (p !== last) {
      last = p;
      console.log(`render ${p * 10}%`);
    }
  },
});

const still = await selectComposition({serveUrl, id: 'Cover', inputProps, browserExecutable});
await renderStill({composition: still, serveUrl, output: cover, inputProps, browserExecutable, imageFormat: 'png'});
console.log(JSON.stringify({ok: true, out, cover, seconds: (Date.now() - t0) / 1000, frames: comp.durationInFrames}));
