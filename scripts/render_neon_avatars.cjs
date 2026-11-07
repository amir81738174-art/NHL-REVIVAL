// The bot avatars of «Neon Coast» (1024×1024, safe inside the round crop of Telegram):
// a dark and a light one, each also with the bot name.  node scripts/render_neon_avatars.cjs
// Output: brand/neon_avatar_{dark,light}[_name].png. Drawing: scripts/neon_avatars.html.
const {chromium} = require('playwright');
const fs = require('node:fs');
const path = require('node:path');

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.goto('file://' + path.resolve(__dirname, 'neon_avatars.html'));
  const out = await page.evaluate(() => window.renderAll());
  for (const [key, data] of Object.entries(out)) {
    const file = path.resolve(__dirname, '../brand', `neon_avatar_${key}.png`);
    fs.writeFileSync(file, Buffer.from(data.split(',')[1], 'base64'));
    console.log('wrote', path.relative(process.cwd(), file));
  }
  await browser.close();
})().catch(e => { console.error(e); process.exitCode = 1; });
