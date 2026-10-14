'use strict';
/* PROMO: bright partner cards for bloggers. Five looks: Holo, Sunset, Electric, Candy, Burst.
   The «Блогер» field (editionLabel) is the blogger's handle, shown on a pill over the photo. */
Object.assign(collections,{
  promo1:{name:'Promo · Holo',fileTag:'PromoHolo',label:'PROMO',issue:'HOLO EDITION',eyebrow:'PROMO · HOLO',title:'Переливается.',hint:'Голографическая фольга всех цветов, блики и искры, стеклянная плашка. Поле «Блогер» — ник.',surfaceA:'#ff9be4',surfaceB:'#8fe9ff',ink:'#2a1650',muted:'#6b4fa0',band:'#2a1650',plate:'#fff',stats:'#f6f0ff',statInk:'#2a1650',dark:false,accentA:'#ff5fd2',accentB:'#5ce1ff',numInk:'#2a165014'},
  promo2:{name:'Promo · Sunset',fileTag:'PromoSunset',label:'PROMO',issue:'SUNSET DRIVE',eyebrow:'PROMO · SUNSET',title:'Закат на льду.',hint:'Синтвейв: розово-оранжевое небо, полосатое солнце за игроком, неоновая сетка. Поле «Блогер» — ник.',surfaceA:'#ff2bd6',surfaceB:'#ffb13d',ink:'#ffffff',muted:'#ffb3ec',band:'#2b0b5e',plate:'#000',stats:'#3b1280',statInk:'#ffffff',dark:true,accentA:'#ff2bd6',accentB:'#ffd23f',numInk:'#ffffff14'},
  promo3:{name:'Promo · Electric',fileTag:'PromoElectric',label:'PROMO',issue:'HIGH VOLTAGE',eyebrow:'PROMO · ELECTRIC',title:'Под напряжением.',hint:'Электрический синий, кислотные молнии, огромное PROMO за игроком. Поле «Блогер» — ник.',surfaceA:'#1f3bff',surfaceB:'#00c2ff',ink:'#ffffff',muted:'#3f4a00',band:'#0b1a99',plate:'#d4ff00',stats:'#d4ff00',statInk:'#0b0b0b',dark:false,accentA:'#d4ff00',accentB:'#ffffff',numInk:'#ffffff18'},
  promo4:{name:'Promo · Candy',fileTag:'PromoCandy',label:'PROMO',issue:'CANDY POP',eyebrow:'PROMO · CANDY',title:'Сладкий код.',hint:'Персиковый, розовый, фиолетовый и бирюзовый градиент, глянцевые пузыри, стекло. Поле «Блогер» — ник.',surfaceA:'#ffb36b',surfaceB:'#8b5cff',ink:'#ffffff',muted:'#9a6fd6',band:'#6a2cff',plate:'#fff',stats:'#ffffff',statInk:'#3a1a7a',dark:false,accentA:'#ff5fa2',accentB:'#5ce1ff',numInk:'#ffffff20'},
  promo5:{name:'Promo · Burst',fileTag:'PromoBurst',label:'PROMO',issue:'MEGA DROP',eyebrow:'PROMO · BURST',title:'Бум!',hint:'Комикс: жёлто-оранжевые лучи, взрыв «PROMO!», красная лента с ником. Поле «Блогер» — ник.',surfaceA:'#ffcf00',surfaceB:'#ff8a00',ink:'#2a0a00',muted:'#9a4a00',band:'#c4161c',plate:'#ff2e2e',stats:'#ffcf00',statInk:'#2a0a00',dark:false,accentA:'#ff2e2e',accentB:'#ffcf00',numInk:'#2a0a0014'},
});
const prHandle=()=>{const h=(state.editionLabel.trim()||'@BLOGGER').toUpperCase();return h.startsWith('@')?h:'@'+h;};
const ART=[0,95,900,765];  // x, y, w, h of the art area under the header
function prFont(size){return `900 ${size}px Termina, "Arial Black", Arial, sans-serif`;}
// Four-point sparkle.
function prSpark(ctx,x,y,r,color){ctx.save();ctx.fillStyle=color;ctx.beginPath();ctx.moveTo(x,y-r);ctx.quadraticCurveTo(x,y,x+r,y);ctx.quadraticCurveTo(x,y,x,y+r);ctx.quadraticCurveTo(x,y,x-r,y);ctx.quadraticCurveTo(x,y,x,y-r);ctx.fill();ctx.restore();}
function prStar(ctx,x,y,r1,r2,n,fill,stroke,lw=6){ctx.save();ctx.beginPath();for(let i=0;i<n*2;i++){const r=i%2?r2:r1,a=i/(n*2)*Math.PI*2-Math.PI/2;ctx.lineTo(x+Math.cos(a)*r,y+Math.sin(a)*r);}ctx.closePath();ctx.fillStyle=fill;ctx.fill();if(stroke){ctx.lineWidth=lw;ctx.lineJoin='round';ctx.strokeStyle=stroke;ctx.stroke();}ctx.restore();}
// The handle on a pill: fill, text colour, optional outline and glow; centred on x.
function prPill(ctx,cx,cy,fill,ink,outline,glow,angle=0){
  ctx.save();ctx.translate(cx,cy);ctx.rotate(angle);ctx.font=prFont(38);let size=38;const text=prHandle();
  while(ctx.measureText(text).width>600&&size>18){size-=2;ctx.font=prFont(size);}
  const w=ctx.measureText(text).width+90,h=78;
  if(glow){ctx.shadowColor=glow;ctx.shadowBlur=30;}ctx.beginPath();ctx.roundRect(-w/2,-h/2,w,h,h/2);ctx.fillStyle=fill;ctx.fill();ctx.shadowColor='transparent';
  if(outline){ctx.lineWidth=5;ctx.strokeStyle=outline;ctx.stroke();}
  ctx.fillStyle=ink;ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(text,0,3);ctx.restore();}
function prPlate(ctx,level,o){
  const x=35,y=112,w=270,h=250;ctx.save();
  if(o.glow){ctx.shadowColor=o.glow;ctx.shadowBlur=30;}ctx.beginPath();ctx.roundRect(x,y,w,h,24);ctx.fillStyle=o.fill;ctx.fill();ctx.shadowColor='transparent';
  if(o.border){ctx.lineWidth=o.lw||5;ctx.strokeStyle=o.border;ctx.stroke();}
  ctx.font=prFont(148);ctx.fillStyle=o.num;ctx.textBaseline='alphabetic';ctx.fillText(String(state.baseOvr+level),x+26,y+160);
  drawText(ctx,'OVR',x+30,y+214,22,o.ovr,90);
  roundRect(ctx,x+w-122,y+182,98,46,23,o.posFill);drawText(ctx,state.position,x+w-73,y+214,23,o.posInk,80,'Termina','center');
  ctx.restore();}
function prFrame(ctx,stroke,lw=6){ctx.save();ctx.strokeStyle=stroke;ctx.lineWidth=lw;sRound(ctx,5,5,890,1250,24);ctx.stroke();ctx.restore();}
function holo(ctx,x,y,a=0){const g=ctx.createConicGradient(a,x,y);['#ff7ad9','#ffb36b','#fff27a','#7affc1','#7af0ff','#b18cff','#ff7ad9'].forEach((c,i,arr)=>g.addColorStop(i/(arr.length-1),c));return g;}

/* ---------- 1: holo ---------- */
function drawPromo1Motif(ctx){
  ctx.save();ctx.fillStyle=holo(ctx,620,420,.6);ctx.fillRect(...ART);
  const soft=ctx.createLinearGradient(0,95,0,860);soft.addColorStop(0,'#ffffff55');soft.addColorStop(.5,'#ffffff00');soft.addColorStop(1,'#ffffff44');ctx.fillStyle=soft;ctx.fillRect(...ART);
  // diagonal shine bands
  ctx.globalCompositeOperation='screen';
  for(const [x,w,a] of [[120,90,.45],[300,30,.6],[560,140,.35],[760,40,.55]]){ctx.globalAlpha=a;ctx.fillStyle='#ffffff';ctx.beginPath();ctx.moveTo(x,95);ctx.lineTo(x+w,95);ctx.lineTo(x+w-380,860);ctx.lineTo(x-380,860);ctx.closePath();ctx.fill();}
  ctx.globalCompositeOperation='source-over';ctx.globalAlpha=1;
  const r=sRand(7);for(let i=0;i<26;i++)prSpark(ctx,330+r()*560,120+r()*560,6+r()*16,'#ffffff');
  ctx.restore();}
function drawPromo1Header(ctx){
  ctx.fillStyle=holo(ctx,450,-200,1.2);ctx.fillRect(0,0,900,95);ctx.fillStyle='#ffffff66';ctx.fillRect(0,0,900,95);
  drawText(ctx,'PROMO',40,66,48,'#2a1650',300);roundRect(ctx,620,26,240,44,22,'#2a1650');drawText(ctx,'HOLO EDITION',740,56,18,'#ffffff',210,'Termina','center');}
function drawPromo1Plate(ctx,theme,level){prPlate(ctx,level,{fill:'#ffffffb3',border:'#ffffff',num:'#2a1650',ovr:'#c2188f',posFill:'#2a1650',posInk:'#ffffff',glow:'#ffffff'});}
function drawPromo1Front(ctx){prPill(ctx,450,752,'#2a1650','#ffffff',holo(ctx,450,752,0),'#ff5fd2aa');}
function drawPromo1Frame(ctx){prFrame(ctx,holo(ctx,450,630,0),8);}

/* ---------- 2: sunset ---------- */
function drawPromo2Motif(ctx){
  ctx.save();const sky=ctx.createLinearGradient(0,95,0,640);sky.addColorStop(0,'#5a1bd6');sky.addColorStop(.45,'#ff2bd6');sky.addColorStop(.8,'#ff7a3d');sky.addColorStop(1,'#ffd23f');ctx.fillStyle=sky;ctx.fillRect(0,95,900,545);
  // the striped sun behind the player
  ctx.save();ctx.beginPath();ctx.rect(0,95,900,545);ctx.clip();const sun=ctx.createLinearGradient(0,250,0,640);sun.addColorStop(0,'#fff27a');sun.addColorStop(1,'#ff3d9a');ctx.fillStyle=sun;ctx.shadowColor='#ffd23f';ctx.shadowBlur=60;ctx.beginPath();ctx.arc(590,560,280,0,Math.PI*2);ctx.fill();ctx.shadowColor='transparent';
  for(let i=0;i<7;i++){const y=470+i*26,hgt=4+i*3;ctx.fillStyle=sky;ctx.fillRect(300,y,600,hgt);}ctx.restore();
  // neon grid floor
  const floor=ctx.createLinearGradient(0,640,0,860);floor.addColorStop(0,'#2b0b5e');floor.addColorStop(1,'#14052e');ctx.fillStyle=floor;ctx.fillRect(0,640,900,220);
  ctx.strokeStyle='#ff2bd6';ctx.lineWidth=3;ctx.shadowColor='#ff2bd6';ctx.shadowBlur=12;
  for(let i=0;i<9;i++){const y=640+Math.pow(i/8,2)*220;ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(900,y);ctx.stroke();}
  for(let i=-10;i<=10;i++){ctx.beginPath();ctx.moveTo(450+i*30,640);ctx.lineTo(450+i*170,860);ctx.stroke();}
  ctx.shadowColor='transparent';ctx.fillStyle='#ffd23f';ctx.fillRect(0,638,900,4);
  const r=sRand(3);ctx.fillStyle='#ffffff';for(let i=0;i<40;i++){ctx.globalAlpha=.4+r()*.6;ctx.beginPath();ctx.arc(r()*900,100+r()*260,1+r()*2,0,Math.PI*2);ctx.fill();}
  ctx.restore();}
function drawPromo2Header(ctx){
  ctx.fillStyle='#14052e';ctx.fillRect(0,0,900,95);const g=ctx.createLinearGradient(40,0,320,0);g.addColorStop(0,'#ffd23f');g.addColorStop(1,'#ff2bd6');
  ctx.font=prFont(50);ctx.fillStyle=g;ctx.shadowColor='#ff2bd6';ctx.shadowBlur=18;ctx.fillText('PROMO',40,68);ctx.shadowColor='transparent';
  roundRect(ctx,610,26,250,44,22,'#ff2bd6');drawText(ctx,'SUNSET DRIVE',735,56,18,'#ffffff',220,'Termina','center');}
function drawPromo2Plate(ctx,theme,level){prPlate(ctx,level,{fill:'#14052ee0',border:'#ff2bd6',num:'#ffd23f',ovr:'#ff7af0',posFill:'#ff2bd6',posInk:'#ffffff',glow:'#ff2bd6'});}
function drawPromo2Front(ctx){const g=ctx.createLinearGradient(160,0,740,0);g.addColorStop(0,'#ff2bd6');g.addColorStop(1,'#ff8a3d');prPill(ctx,450,752,g,'#ffffff','#ffd23f','#ff2bd6');}
function drawPromo2Frame(ctx){const g=ctx.createLinearGradient(0,0,0,1260);g.addColorStop(0,'#ffd23f');g.addColorStop(.5,'#ff2bd6');g.addColorStop(1,'#5a1bd6');prFrame(ctx,g,8);}

/* ---------- 3: electric ---------- */
function prBolt(ctx,x,y,s,angle,fill){ctx.save();ctx.translate(x,y);ctx.rotate(angle);ctx.scale(s,s);ctx.beginPath();
  ctx.moveTo(20,-120);ctx.lineTo(-40,10);ctx.lineTo(0,10);ctx.lineTo(-24,120);ctx.lineTo(48,-20);ctx.lineTo(8,-20);ctx.lineTo(40,-120);ctx.closePath();
  ctx.fillStyle=fill;ctx.shadowColor=fill;ctx.shadowBlur=26;ctx.fill();ctx.shadowColor='transparent';ctx.lineWidth=6/s;ctx.strokeStyle='#0b0b0b';ctx.stroke();ctx.restore();}
function drawPromo3Motif(ctx){
  ctx.save();const g=ctx.createLinearGradient(0,95,900,860);g.addColorStop(0,'#1f3bff');g.addColorStop(.6,'#2f7bff');g.addColorStop(1,'#00e0ff');ctx.fillStyle=g;ctx.fillRect(...ART);
  // giant PROMO rows behind the player
  ctx.save();ctx.translate(450,480);ctx.rotate(-.18);ctx.font=prFont(170);ctx.textAlign='center';
  for(let i=-3;i<=3;i++){ctx.lineWidth=4;ctx.strokeStyle=i===0?'#ffffffaa':'#ffffff33';ctx.strokeText('PROMO',(i%2)*120,i*160);}ctx.restore();
  ctx.fillStyle='#ffffff';for(let y=110;y<850;y+=20)for(let x=10;x<330;x+=20){const r=Math.max(0,3.4-(x/330)*3.4);if(r>.3){ctx.globalAlpha=.5;ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fill();}}ctx.globalAlpha=1;
  prBolt(ctx,800,230,1,.25,'#d4ff00');prBolt(ctx,380,640,.7,-.35,'#d4ff00');prBolt(ctx,860,620,.5,.1,'#ffffff');
  ctx.restore();}
function drawPromo3Header(ctx){
  ctx.fillStyle='#d4ff00';ctx.fillRect(0,0,900,95);ctx.fillStyle='#0b0b0b';ctx.fillRect(0,88,900,7);
  drawText(ctx,'PROMO',40,66,50,'#0b0b0b',300);roundRect(ctx,614,26,246,44,22,'#0b0b0b');drawText(ctx,'HIGH VOLTAGE',737,56,18,'#d4ff00',220,'Termina','center');}
function drawPromo3Plate(ctx,theme,level){prPlate(ctx,level,{fill:'#d4ff00',border:'#0b0b0b',lw:7,num:'#0b0b0b',ovr:'#1f3bff',posFill:'#0b0b0b',posInk:'#d4ff00',glow:'#d4ff00'});}
function drawPromo3Front(ctx){prPill(ctx,450,752,'#0b0b0b','#d4ff00','#d4ff00','#d4ff00',-.04);}
function drawPromo3Frame(ctx){prFrame(ctx,'#d4ff00',9);}

/* ---------- 4: candy ---------- */
function prBubble(ctx,x,y,r,tint){ctx.save();const g=ctx.createRadialGradient(x-r*.35,y-r*.4,r*.05,x,y,r);g.addColorStop(0,'#ffffff');g.addColorStop(.25,tint+'cc');g.addColorStop(1,tint+'33');ctx.fillStyle=g;ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fill();
  ctx.strokeStyle='#ffffff99';ctx.lineWidth=3;ctx.stroke();ctx.restore();}
function drawPromo4Motif(ctx){
  ctx.save();ctx.fillStyle='#ff8fb8';ctx.fillRect(...ART);
  for(const [x,y,r,c] of [[120,160,520,'#ffb36b'],[820,180,520,'#8b5cff'],[700,820,560,'#5ce1ff'],[80,820,480,'#ff5fa2']]){const g=ctx.createRadialGradient(x,y,0,x,y,r);g.addColorStop(0,c);g.addColorStop(1,c+'00');ctx.fillStyle=g;ctx.fillRect(...ART);}
  for(const [x,y,r,c] of [[810,250,70,'#ff5fa2'],[380,600,46,'#5ce1ff'],[860,520,34,'#ffb36b'],[420,180,28,'#8b5cff'],[740,700,56,'#8b5cff'],[340,360,20,'#ff5fa2']])prBubble(ctx,x,y,r,c);
  const r=sRand(11);for(let i=0;i<16;i++)prSpark(ctx,330+r()*560,120+r()*600,5+r()*10,'#ffffff');
  ctx.restore();}
function drawPromo4Header(ctx){
  const g=ctx.createLinearGradient(0,0,900,0);g.addColorStop(0,'#ff5fa2');g.addColorStop(.5,'#b06bff');g.addColorStop(1,'#5ce1ff');ctx.fillStyle=g;ctx.fillRect(0,0,900,95);
  drawText(ctx,'PROMO',40,66,50,'#ffffff',300);roundRect(ctx,640,26,220,44,22,'#ffffff');drawText(ctx,'CANDY POP',750,56,18,'#ff3d8f',200,'Termina','center');}
function drawPromo4Plate(ctx,theme,level){const g=ctx.createLinearGradient(35,112,305,362);g.addColorStop(0,'#ff5fa2');g.addColorStop(1,'#8b5cff');prPlate(ctx,level,{fill:g,border:'#ffffff',num:'#ffffff',ovr:'#ffe0f0',posFill:'#ffffff',posInk:'#ff3d8f',glow:'#ff5fa2'});}
function drawPromo4Front(ctx){prPill(ctx,450,752,'#ffffff','#ff3d8f','#ff9cc8','#ff5fa2');}
function drawPromo4Frame(ctx){const g=ctx.createLinearGradient(0,0,900,1260);g.addColorStop(0,'#ffb36b');g.addColorStop(.35,'#ff5fa2');g.addColorStop(.7,'#8b5cff');g.addColorStop(1,'#5ce1ff');prFrame(ctx,g,9);}

/* ---------- 5: burst ---------- */
function drawPromo5Motif(ctx){
  ctx.save();ctx.fillStyle='#ffcf00';ctx.fillRect(...ART);
  const cx=590,cy=440;ctx.save();ctx.beginPath();ctx.rect(...ART);ctx.clip();
  for(let i=0;i<28;i++){const a0=i/28*Math.PI*2,a1=(i+.5)/28*Math.PI*2;ctx.fillStyle='#ff8a00';ctx.beginPath();ctx.moveTo(cx,cy);ctx.lineTo(cx+Math.cos(a0)*1400,cy+Math.sin(a0)*1400);ctx.lineTo(cx+Math.cos(a1)*1400,cy+Math.sin(a1)*1400);ctx.closePath();ctx.fill();}
  const glow=ctx.createRadialGradient(cx,cy,0,cx,cy,360);glow.addColorStop(0,'#fff6c0');glow.addColorStop(1,'#fff6c000');ctx.fillStyle=glow;ctx.fillRect(...ART);
  // speed lines near the edges
  ctx.strokeStyle='#ffffff';ctx.lineCap='round';const r=sRand(5);for(let i=0;i<14;i++){const a=r()*Math.PI*2,d0=380+r()*60;ctx.lineWidth=3+r()*4;ctx.globalAlpha=.7;ctx.beginPath();ctx.moveTo(cx+Math.cos(a)*d0,cy+Math.sin(a)*d0);ctx.lineTo(cx+Math.cos(a)*(d0+90),cy+Math.sin(a)*(d0+90));ctx.stroke();}
  ctx.restore();ctx.restore();}
function drawPromo5Header(ctx){
  ctx.fillStyle='#ff2e2e';ctx.fillRect(0,0,900,95);ctx.fillStyle='#2a0a00';ctx.fillRect(0,88,900,7);
  ctx.font=prFont(50);ctx.lineWidth=8;ctx.strokeStyle='#2a0a00';ctx.lineJoin='round';ctx.strokeText('PROMO',40,66);ctx.fillStyle='#ffcf00';ctx.fillText('PROMO',40,66);
  roundRect(ctx,640,26,220,44,22,'#ffcf00');drawText(ctx,'MEGA DROP',750,56,18,'#2a0a00',200,'Termina','center');}
function drawPromo5Plate(ctx,theme,level){prPlate(ctx,level,{fill:'#ff2e2e',border:'#2a0a00',lw:8,num:'#ffcf00',ovr:'#ffffff',posFill:'#2a0a00',posInk:'#ffcf00'});}
function drawPromo5Front(ctx){
  ctx.save();prStar(ctx,770,250,110,78,16,'#ff2e2e','#2a0a00',7);ctx.translate(770,250);ctx.rotate(-.16);ctx.font=prFont(36);ctx.textAlign='center';ctx.lineWidth=7;ctx.strokeStyle='#2a0a00';ctx.strokeText('PROMO!',0,13);ctx.fillStyle='#ffcf00';ctx.fillText('PROMO!',0,13);ctx.restore();
  // red ribbon with notched ends
  ctx.save();ctx.translate(450,752);ctx.rotate(-.03);const w=760,h=84;ctx.fillStyle='#8f0d12';
  for(const k of [-1,1]){ctx.beginPath();ctx.moveTo(k*(w/2-20),-h/2+14);ctx.lineTo(k*(w/2+44),-h/2+14);ctx.lineTo(k*(w/2+20),14);ctx.lineTo(k*(w/2+44),h/2+14);ctx.lineTo(k*(w/2-20),h/2+14);ctx.closePath();ctx.fill();}
  ctx.fillStyle='#ff2e2e';ctx.fillRect(-w/2,-h/2,w,h);ctx.lineWidth=6;ctx.strokeStyle='#2a0a00';ctx.strokeRect(-w/2,-h/2,w,h);
  let size=40;ctx.font=prFont(size);while(ctx.measureText(prHandle()).width>w-80&&size>18){size-=2;ctx.font=prFont(size);}
  ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillStyle='#ffffff';ctx.fillText(prHandle(),0,3);ctx.restore();}
function drawPromo5Frame(ctx){prFrame(ctx,'#2a0a00',10);}

const PROMO_KITS={
  promo1:{motif:drawPromo1Motif,header:drawPromo1Header,front:drawPromo1Front,plate:drawPromo1Plate,frame:drawPromo1Frame},
  promo2:{motif:drawPromo2Motif,header:drawPromo2Header,front:drawPromo2Front,plate:drawPromo2Plate,frame:drawPromo2Frame},
  promo3:{motif:drawPromo3Motif,header:drawPromo3Header,front:drawPromo3Front,plate:drawPromo3Plate,frame:drawPromo3Frame},
  promo4:{motif:drawPromo4Motif,header:drawPromo4Header,front:drawPromo4Front,plate:drawPromo4Plate,frame:drawPromo4Frame},
  promo5:{motif:drawPromo5Motif,header:drawPromo5Header,front:drawPromo5Front,plate:drawPromo5Plate,frame:drawPromo5Frame},
};
