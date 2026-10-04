// Render the season collection «Первый лёд» with the Hockey Card Studio renderer.
//   node scripts/render_season_cards.cjs <studio dist dir> <photo dir> [<photo dir> ...] <out dir>
// Reads data/catalog.json (collection first_ice), draws a rainbow "holo ice" theme and writes
// 6 PNGs per card named <template id>__L<level>.png. scripts/build_season_cards.py --from-png
// converts them into data/season_cards.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {createCanvas, loadImage, GlobalFonts} = require('@napi-rs/canvas');

const [studio, ...rest] = process.argv.slice(2);
const out = rest.pop();
const photoDirs = rest;
const root = path.resolve(__dirname, '..');
GlobalFonts.registerFromPath(path.join(studio, 'assets/Termina-Black.otf'), 'Termina');
GlobalFonts.registerFromPath(path.join(root, 'src/hockey_bot/bot/assets/InterDisplay-Bold.ttf'), 'Arial');

const source = fs.readFileSync(path.join(studio, 'app.js'), 'utf8');
const renderer = source.slice(0, source.indexOf('\nfunction render(){'));
const ctx = vm.createContext({console});
vm.runInContext(renderer + '\nthis.drawCard=drawCard;this.state=state;this.collections=collections;', ctx);
vm.runInContext(`
collections.firstice={name:'First Ice',fileTag:'FirstIce',label:'FIRST ICE',issue:'SEASON 01',
  eyebrow:'FIRST ICE · SEASON 01',surfaceA:'#ffffff',surfaceB:'#ffffff',ink:'#0b0b0c',muted:'#2b2b33',
  band:'#0b0b0c',plate:'rgba(255,255,255,0.72)',stats:'#0b0b0c',statInk:'#ffffff',dark:false,
  accentA:'#ff3d7f',accentB:'#3d8bff'};
const baseMotif = drawCollectionMotif;
drawCollectionMotif = function(c, theme){
  if(state.collection!=='firstice') return baseMotif(c, theme);
  c.save();
  // vivid rainbow "holo ice": diagonal spectrum, soft white sheen bands, faceoff rings
  const g=c.createLinearGradient(0,0,900,1060);
  [['#ff3d7f',0],['#ff8a3d',.17],['#ffd23d',.33],['#3dde8c',.5],['#3dd0ff',.67],['#5b6bff',.83],['#b64dff',1]]
    .forEach(([col,at])=>g.addColorStop(at,col));
  c.fillStyle=g;c.fillRect(0,0,900,1260);
  const glow=c.createRadialGradient(560,420,40,560,420,520);glow.addColorStop(0,'rgba(255,255,255,0.55)');glow.addColorStop(1,'rgba(255,255,255,0)');
  c.fillStyle=glow;c.fillRect(0,0,900,1260);
  c.globalAlpha=.18;c.fillStyle='#ffffff';
  for(let i=-2;i<9;i++){c.beginPath();c.moveTo(i*140,0);c.lineTo(i*140+70,0);c.lineTo(i*140-330,1060);c.lineTo(i*140-400,1060);c.closePath();c.fill();}
  c.globalAlpha=.55;c.strokeStyle='#ffffff';c.lineWidth=3;
  c.beginPath();c.arc(660,400,300,0,Math.PI*2);c.stroke();c.beginPath();c.arc(660,400,200,0,Math.PI*2);c.stroke();
  c.restore();
};
this.drawCard=drawCard;`, ctx);

function findPhoto(key) {
  for (const dir of photoDirs) {
    const file = path.join(dir, key + '.png');
    if (fs.existsSync(file)) return file;
  }
  return null;
}

(async () => {
  const catalog = JSON.parse(fs.readFileSync(path.join(root, 'data/catalog.json'), 'utf8'));
  const cards = catalog.cards.filter(c => c.collection === 'first_ice');
  fs.mkdirSync(out, {recursive: true});
  for (const card of cards) {
    const key = card.id.split(':')[1];
    const photo = findPhoto(key);
    if (!photo) throw new Error('photo not found for ' + key);
    const codes = ['SKT', 'SHT', 'PAS', 'HND', 'DEF', 'PHY'];
    const stats = codes.map(k => card.stats[k]);
    Object.assign(ctx.state, {
      collection: 'firstice', firstName: card.first_name, lastName: card.last_name,
      league: card.league, position: card.position, number: card.number, club: card.club.replaceAll('_', ' '),
      baseOvr: card.base_ovr, stats: [...stats], goalieStats: [...stats], accent: '#0b0b0c',
      zoom: 100, offsetX: 0, offsetY: 0, level: 0, photo: await loadImage(photo), statCodes: codes,
    });
    for (let level = 0; level <= 5; level++) {
      const canvas = createCanvas(900, 1260);
      ctx.drawCard(canvas, level);
      fs.writeFileSync(path.join(out, `${card.id.replace(':', '__')}__L${level}.png`), await canvas.encode('png'));
    }
    console.log('rendered', card.id);
  }
})().catch(e => { console.error(e); process.exitCode = 1; });
