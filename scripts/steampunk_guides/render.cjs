// Render the Steampunk guide videos: scene.html frame by frame (Playwright) into ffmpeg, with the
// background track cut so that its first hit lands on the title.
//   python scripts/steampunk_guides/assets.py <assets dir>
//   node scripts/steampunk_guides/render.cjs <assets dir> <track.mp3> [early|guide ...]
// Output: data/announce/sp_early_guide.mp4 and data/announce/sp_guide.mp4 (720x1280, 30 fps).
const path = require('node:path');
const {spawn} = require('node:child_process');
const {chromium} = require('playwright');

const FPS = 30;
// the first hit of the track (seconds) used by each video; scene.html puts it at DROP = 1.0 s
const VIDEOS = {
  early: {hit: 27.245, out: 'sp_early_guide.mp4'},
  guide: {hit: 99.7, out: 'sp_guide.mp4'},
};
const DROP = 1.0;

const [assets, track, ...names] = process.argv.slice(2);
const root = path.resolve(__dirname, '../..');

async function render(page, name) {
  const v = VIDEOS[name];
  const url = 'file://' + path.join(__dirname, 'scene.html') + `?v=${name}&a=${encodeURIComponent(path.resolve(assets))}`;
  await page.goto(url);
  const duration = await page.evaluate(() => window.ready);
  const frames = Math.round(duration * FPS);
  const out = path.join(root, 'data/announce', v.out);
  const fade = (duration - 1.2).toFixed(2);
  const ff = spawn('ffmpeg', [
    '-v', 'error', '-y',
    '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-',
    '-ss', String(v.hit - DROP), '-t', duration.toFixed(3), '-i', path.resolve(track),
    '-map', '0:v', '-map', '1:a',
    '-af', `afade=t=in:d=0.08,afade=t=out:st=${fade}:d=1.2,volume=0.75`,
    '-c:v', 'libx264', '-preset', 'slow', '-crf', '24', '-pix_fmt', 'yuv420p', '-r', String(FPS),
    '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', '-shortest', out,
  ], {stdio: ['pipe', 'inherit', 'inherit']});
  const done = new Promise((ok, fail) => ff.on('close', c => (c === 0 ? ok() : fail(new Error('ffmpeg ' + c)))));
  for (let i = 0; i < frames; i++) {
    await page.evaluate(t => window.renderAt(t), i / FPS);
    const jpg = await page.screenshot({type: 'jpeg', quality: 92});
    if (!ff.stdin.write(jpg)) await new Promise(r => ff.stdin.once('drain', r));
  }
  ff.stdin.end();
  await done;
  console.log(`${v.out}: ${frames} frames, ${duration.toFixed(2)} s`);
}

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({viewport: {width: 720, height: 1280}});
  for (const name of names.length ? names : Object.keys(VIDEOS)) await render(page, name);
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
