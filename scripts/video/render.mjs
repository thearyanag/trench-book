// Run one private, server-provided snapshot through resvg, Skia and H.264.
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import fs from 'node:fs';
import path from 'node:path';
import {createCanvas} from '@napi-rs/canvas';
import {buildScenes} from './scene.mjs';
import {compileScene} from './layers.mjs';
import {frameTiming} from './timing.mjs';

const [url, output] = process.argv.slice(2);
if (!/^http:\/\/127\.0\.0\.1:\d+\/render-video\.html$/.test(url) || !output) throw Error('Invalid render request');
const web = path.resolve('web');
const response = await fetch(new URL('/__render.json', url));
if (!response.ok) throw Error('Missing snapshot');
const input = await response.json();
const {plan, scenes, texts} = await buildScenes(web, input);
const {width, height, fps, frames, duration} = plan;
const {tail, count, pts} = frameTiming(scenes);
fs.writeFileSync(path.join(path.dirname(output), 'plan.json'), JSON.stringify({plan, texts}, null, 2));
const report = values => console.log(JSON.stringify(values));
report({phase:'rendering', progress:5, frames, duration});

// Match the existing renderer's color range and chroma placement on Linux.
const range = process.platform === 'linux' ? 'tv' : 'pc';
const levels = range === 'tv' ? 'limited' : 'full';
const filter = [
  'scale=in_range=full:out_range=' + levels + ':out_color_matrix=bt601:out_h_chr_pos=128:out_v_chr_pos=128',
  'format=yuv420p', 'setsar=1', 'setparams=range=' + levels + ':colorspace=bt470bg',
  "setpts='" + pts + "'"
].join(',');
const encoder = spawn('ffmpeg', [
  '-v','error','-y','-f','rawvideo','-pixel_format','rgba','-video_size',width+'x'+height,
  '-framerate',String(fps),'-i','pipe:0','-an','-vf',filter,'-fps_mode','passthrough',
  '-frames:v',String(count),'-c:v','libx264','-preset','veryfast','-crf','18',
  '-bf',input.options.motion ? '2' : '0','-pix_fmt','yuv420p','-color_range',range,
  '-colorspace','bt470bg','-x264-params','chromaloc=1','-movflags','+faststart',output
], {stdio:['pipe','ignore','inherit']});
const done = once(encoder, 'close');
done.catch(() => {});
encoder.stdin.on('error', () => {}); // send() and the exit code handle broken pipes.
async function send(canvas) {
  if (encoder.stdin.destroyed) throw Error('Encoder ended early');
  if (!encoder.stdin.write(canvas.data())) {
    await Promise.race([once(encoder.stdin, 'drain'), done.then(() => { throw Error('Encoder ended early'); })]);
  }
}
const deadline = setTimeout(() => { encoder.kill('SIGKILL'); process.exit(2); }, 600000);
let canvas = createCanvas(width, height), last = createCanvas(width, height);
try {
  for (const scene of scenes) {
    const {render} = await compileScene(scene, web);
    for (let i = 0; i < scene.samples; i++) {
      render(canvas, i * 1000 / fps, scene.chapter.index ? last : null);
      await send(canvas);
      const frame = scene.chapter.startFrame + i;
      if (i % fps === 0) report({phase:'rendering', progress:5 + Math.floor(frame / frames * 80)});
    }
    [canvas, last] = [last, canvas];
  }
  for (let i = 0; i < tail; i++) await send(last);
  encoder.stdin.end();
  const [code] = await done;
  if (code !== 0) throw Error('Video encoding failed');
  report({phase:'picture-ready', progress:86, frames, samples:count});
} finally {
  clearTimeout(deadline);
  if (encoder.exitCode === null) encoder.kill('SIGTERM');
}
