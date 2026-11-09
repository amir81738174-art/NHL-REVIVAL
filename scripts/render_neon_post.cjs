// The poster of «Neon Coast: Большой куш» → data/announce/neon.jpg (1080×1350).
//   node scripts/render_neon_post.cjs   (the card pictures come from data/season_cards)
const {chromium} = require('playwright');
const fs = require('node:fs');
const path = require('node:path');
const {execFileSync} = require('node:child_process');

const root = path.resolve(__dirname, '..');
const ids = ['neon_crown:NHL_VEGAS_9_EICHEL', 'neon_wanted:NHL_FLORIDA_19_TKACHUK', 'neon_wanted:NHL_FLORIDA_8_TKACHUK'];
const names = JSON.parse(execFileSync('python', ['-c',
  'import json,sys; sys.path.insert(0,"src"); from hockey_bot.bot.rendering import asset_name; ' +
  `print(json.dumps([asset_name(i, 0) for i in ${JSON.stringify(ids)}]))`], {cwd: root}).toString());

(async () => {
  const srcs = names.map(n => 'data:image/jpeg;base64,' + fs.readFileSync(path.join(root, 'data/season_cards', n)).toString('base64'));
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.goto('file://' + path.join(__dirname, 'neon_post.html'));
  const data = await page.evaluate(s => window.renderPoster(s), srcs);
  const out = path.join(root, 'data/announce/neon.jpg');
  fs.writeFileSync(out, Buffer.from(data.split(',')[1], 'base64'));
  console.log('wrote', path.relative(root, out));
  await browser.close();
})().catch(e => { console.error(e); process.exitCode = 1; });
