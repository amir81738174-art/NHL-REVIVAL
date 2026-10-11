// Render the «Башкортостан» interface theme (corner, floaters, ground strip) with the shapes of the
// Card Studio collection, so the bot screens match the cards.
//   node scripts/render_bs_theme.cjs [<out dir>]   (default: src/hockey_bot/bot/assets/bashkortostan_theme)
// Needs @napi-rs/canvas (npm i @napi-rs/canvas); the PNGs are committed, the bot does not run this.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {createCanvas} = require('@napi-rs/canvas');

const root = path.resolve(__dirname, '..');
const out = path.resolve(process.argv[2] || path.join(root, 'src/hockey_bot/bot/assets/bashkortostan_theme'));
const ctxVm = vm.createContext({collections: {}, state: {}, Math});
vm.runInContext(fs.readFileSync(path.join(root, 'card-studio/dist/bs.js'), 'utf8') + '\nthis.BS=BS;', ctxVm);
const {bsKurai, bsMonument, bsOrnament, BS} = ctxVm;

function save(canvas, name) {
  fs.mkdirSync(out, {recursive: true});
  fs.writeFileSync(path.join(out, name), canvas.toBuffer('image/png'));
}
function stripes(ctx, x0, y0, len, w, angle, alpha) {
  ctx.save(); ctx.translate(x0, y0); ctx.rotate(angle); ctx.globalAlpha = alpha;
  [BS.blue, BS.white, BS.green].forEach((c, i) => { ctx.fillStyle = c; ctx.fillRect(-len / 2, i * w, len, w); });
  ctx.restore();
}

// Corner, top right: flag ribbon across the corner and a large golden kurai.
{
  const c = createCanvas(300, 300), ctx = c.getContext('2d');
  stripes(ctx, 230, 40, 520, 22, Math.PI / 4, .55);
  const fade = ctx.createRadialGradient(300, 0, 40, 300, 0, 300);
  fade.addColorStop(0, '#00000000'); fade.addColorStop(1, '#0b0b0cff');
  ctx.globalCompositeOperation = 'destination-out'; ctx.fillStyle = fade; ctx.fillRect(0, 0, 300, 300);
  ctx.globalCompositeOperation = 'source-over';
  bsKurai(ctx, 212, 118, .62, BS.gold, '#f2c23026', 4);
  bsKurai(ctx, 68, 236, .2, '#f2c230aa', null, 2.5);
  save(c, 'bs_web.png');
}
// Floaters next to the corner: small kurai and ornament rhombs.
{
  const c = createCanvas(420, 200), ctx = c.getContext('2d');
  for (const [x, y, s, a] of [[70, 70, .16, .75], [250, 44, .12, .6], [180, 150, .1, .5]]) {
    ctx.globalAlpha = a; bsKurai(ctx, x, y, s, BS.gold, null, 2.5);
  }
  ctx.globalAlpha = 1; ctx.strokeStyle = '#f2c23099'; ctx.lineWidth = 2.5;
  for (const [x, y, r] of [[130, 40, 9], [330, 100, 11], [370, 30, 7], [40, 150, 7]]) {
    ctx.beginPath(); ctx.moveTo(x, y - r); ctx.lineTo(x + r, y); ctx.lineTo(x, y + r); ctx.lineTo(x - r, y); ctx.closePath(); ctx.stroke();
  }
  save(c, 'bs_bats.png');
}
// Ground strip: green glow, the cliff with the Salavat Yulaev monument on the right, river, ornament, flag.
{
  const W = 1080, H = 190, c = createCanvas(W, H), ctx = c.getContext('2d');
  const glow = ctx.createLinearGradient(0, 0, 0, H);
  glow.addColorStop(0, '#009a4900'); glow.addColorStop(1, '#009a4940'); ctx.fillStyle = glow; ctx.fillRect(0, 0, W, H);
  ctx.strokeStyle = '#ffffff22'; ctx.lineWidth = 2;
  for (const y of [138, 152]) { ctx.beginPath(); for (let x = 0; x <= 760; x += 20) ctx.lineTo(x, y + Math.sin((x + y) / 50) * 3); ctx.stroke(); }
  // the ornament runs up to the cliff
  ctx.save(); ctx.beginPath(); ctx.rect(0, 0, 770, H); ctx.clip(); ctx.globalAlpha = .7; bsOrnament(ctx, 166, BS.gold); ctx.restore();
  ctx.fillStyle = '#0a2a1c';
  ctx.beginPath(); ctx.moveTo(760, 178); ctx.lineTo(800, 160); ctx.lineTo(850, 152); ctx.lineTo(1080, 150); ctx.lineTo(1080, 178); ctx.closePath(); ctx.fill();
  // the whole statue fits the strip: whip tip at 144 - 326 * .41 = 10, pedestal foot on the flag stripes
  bsMonument(ctx, 950, 144, .41, BS.bronze, BS.gold);
  [BS.blue, BS.white, BS.green].forEach((col, i) => { ctx.fillStyle = col; ctx.fillRect(0, 178 + i * 4, W, 4); });
  save(c, 'bs_ground.png');
}
console.log('theme written to', out);
