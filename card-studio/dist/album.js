'use strict';
/* ALBUM: the exclusive cards of the «Альбом» (rewards for pages done). Three looks on the
   Default layout: a scrapbook page (kraft paper, the player as a taped polaroid, a COLLECTED
   stamp), a foil sticker (holographic foil, a peeling corner, the sticker number) and a leather
   album (embossed leather, gold corners and a wax seal). */
const ALB_STYLES={
  alb1:{name:'Album · Scrapbook',a:'#c0392b',b:'#2d6a4f',ink:'#3b2a1a',bg:['#d8b98a','#b8915c'],band:'#2b1d12',stats:'#f3e6cf',statInk:'#3b2a1a',muted:'#7a5c3c',dark:false,tag:'COLLECTED',title:'Страница альбома.',hint:'Крафтовая бумага, игрок — вклеенный полароид на скотче, штамп COLLECTED и пометки от руки.'},
  alb2:{name:'Album · Foil Sticker',a:'#ff5ec8',b:'#5ee7ff',ink:'#120c2a',bg:['#2a1f5c','#0d0a24'],band:'#0d0a24',stats:'#120c2a',statInk:'#ffffff',muted:'#b7b0e0',dark:true,tag:'FOIL STICKER',title:'Наклейка с фольгой.',hint:'Голографическая фольга, номер наклейки и отклеивающийся уголок.'},
  alb4:{name:'Chat Boost · Leather Book',a:'#e2b65a',b:'#fff1c4',ink:'#2a1206',bg:['#5a2a14','#2a1206'],band:'#1d0c04',stats:'#24100a',statInk:'#fff1c4',muted:'#d2a77a',dark:true,tag:'CHAT BOOST',title:'Буст чата.',hint:'Кожаный альбом в цвет ивента чата: шапка CHAT BOOST, печать «C».',head:'CHAT BOOST',sub:'· 50 000',seal:'C'},
  alb3:{name:'Album · Leather Book',a:'#e2b65a',b:'#fff1c4',ink:'#2a1206',bg:['#5a2a14','#2a1206'],band:'#1d0c04',stats:'#24100a',statInk:'#fff1c4',muted:'#d2a77a',dark:true,tag:'ALBUM LEGEND',title:'Кожаный альбом.',hint:'Тиснёная кожа, золотые уголки, сургучная печать и золотая рамка.'},
};
for(const [key,s] of Object.entries(ALB_STYLES)){
  collections[key]={name:s.name,fileTag:s.head?'ChatBoost':'Album',label:s.head||'ALBUM',issue:'FACEOFF',eyebrow:s.name.toUpperCase(),title:s.title,
    hint:s.hint+' Эксклюзив «Альбома» FACEOFF.',surfaceA:s.bg[0],surfaceB:s.bg[1],ink:s.dark?'#ffffff':s.ink,muted:s.muted,band:s.band,plate:'#000',stats:s.stats,statInk:s.statInk,dark:s.dark,accentA:s.a,accentB:s.b,numInk:s.dark?'#ffffff10':'#3b2a1a14'};
}
const albS=()=>ALB_STYLES[state.collection]||ALB_STYLES.alb1;

function albNoise(ctx,seed,n,color,a0=.04,a1=.12){const r=sRand(seed);ctx.fillStyle=color;
  for(let i=0;i<n;i++){ctx.globalAlpha=a0+r()*(a1-a0);ctx.fillRect(r()*900,95+r()*770,1+r()*3,1+r()*3);}ctx.globalAlpha=1;}
function albTape(ctx,x,y,w,h,a,color){ctx.save();ctx.translate(x,y);ctx.rotate(a);ctx.globalAlpha=.78;ctx.fillStyle=color;
  ctx.beginPath();ctx.moveTo(-w/2,-h/2);for(let i=0;i<=8;i++)ctx.lineTo(-w/2+w*i/8,-h/2+(i%2?3:0));for(let i=8;i>=0;i--)ctx.lineTo(-w/2+w*i/8,h/2-(i%2?3:0));ctx.closePath();ctx.fill();
  ctx.globalAlpha=.25;ctx.fillStyle='#ffffff';ctx.fillRect(-w/2,-h/2,w,h*.3);ctx.restore();}
function albStamp(ctx,x,y,r,a,color,text){ctx.save();ctx.translate(x,y);ctx.rotate(a);ctx.globalAlpha=.82;ctx.strokeStyle=color;
  ctx.lineWidth=6;ctx.beginPath();ctx.arc(0,0,r,0,Math.PI*2);ctx.stroke();ctx.lineWidth=2;ctx.beginPath();ctx.arc(0,0,r-12,0,Math.PI*2);ctx.stroke();
  drawText(ctx,text,0,10,Math.round(r*.28),color,r*1.6,'Termina','center');
  for(let i=0;i<10;i++){const t=i/10*Math.PI*2;ctx.fillStyle=color;ctx.beginPath();ctx.arc(Math.cos(t)*(r-6),Math.sin(t)*(r-6),2,0,Math.PI*2);ctx.fill();}ctx.restore();}
function albHolo(ctx,x,y,w,h,seed){const g=ctx.createLinearGradient(x,y,x+w,y+h);
  ['#ff5ec8','#ffd36e','#7dffb0','#5ee7ff','#a57dff','#ff5ec8'].forEach((c,i,a)=>g.addColorStop(i/(a.length-1),c));
  ctx.save();ctx.globalAlpha=.55;ctx.fillStyle=g;ctx.fillRect(x,y,w,h);ctx.globalCompositeOperation='overlay';
  const r=sRand(seed);for(let i=0;i<40;i++){ctx.globalAlpha=.25+r()*.4;ctx.fillStyle='#ffffff';ctx.beginPath();const px=x+r()*w,py=y+r()*h,s=2+r()*6;
    ctx.moveTo(px,py-s*2);ctx.lineTo(px+s*.5,py);ctx.lineTo(px,py+s*2);ctx.lineTo(px-s*.5,py);ctx.closePath();ctx.fill();}
  ctx.restore();}
function albCorner(ctx,x,y,sx,sy,color){ctx.save();ctx.translate(x,y);ctx.scale(sx,sy);const g=ctx.createLinearGradient(0,0,90,90);
  g.addColorStop(0,'#fff1c4');g.addColorStop(.5,color);g.addColorStop(1,'#8a5a1a');ctx.fillStyle=g;ctx.beginPath();ctx.moveTo(0,0);ctx.lineTo(96,0);ctx.lineTo(0,96);ctx.closePath();ctx.fill();
  ctx.strokeStyle='#5a3a10';ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(14,60);ctx.lineTo(60,14);ctx.stroke();ctx.restore();}

function drawAlbMotif(ctx){
  const s=albS(),c=state.collection;ctx.save();ctx.beginPath();ctx.rect(0,95,900,770);ctx.clip();
  if(c==='alb1'){
    albNoise(ctx,5,2600,'#5a3b1c',.05,.16);albNoise(ctx,6,900,'#fff4dc',.05,.14);
    // ruled lines and a margin like a notebook page
    ctx.strokeStyle='#8c6a4277';ctx.lineWidth=1.5;for(let y=140;y<860;y+=44){ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(900,y);ctx.stroke();}
    ctx.strokeStyle='#c0392b88';ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(330,95);ctx.lineTo(330,865);ctx.stroke();
    // the polaroid behind the player
    ctx.save();ctx.translate(615,470);ctx.rotate(.035);ctx.shadowColor='#00000066';ctx.shadowBlur=24;ctx.shadowOffsetY=10;
    ctx.fillStyle='#fbf7ee';ctx.fillRect(-270,-345,540,640);ctx.shadowColor='transparent';ctx.fillStyle='#2b2f38';ctx.fillRect(-240,-315,480,500);ctx.restore();
    // handwritten notes in the margin
    ctx.save();ctx.translate(70,560);ctx.rotate(-.06);ctx.font='italic 600 30px Georgia, serif';ctx.fillStyle='#3b2a1acc';
    ctx.fillText('мой альбом',0,0);ctx.fillText('★ собрал!',10,48);ctx.strokeStyle='#3b2a1a99';ctx.lineWidth=3;ctx.beginPath();ctx.moveTo(0,70);ctx.quadraticCurveTo(110,96,210,64);ctx.stroke();ctx.restore();
  }else if(c==='alb2'){
    const g=ctx.createRadialGradient(620,420,40,620,420,560);g.addColorStop(0,'#3a2c7a');g.addColorStop(1,'#0d0a24');ctx.fillStyle=g;ctx.fillRect(0,95,900,770);
    // the sticker sheet: a rounded card of foil behind the player
    ctx.save();ctx.shadowColor='#00000088';ctx.shadowBlur=26;ctx.shadowOffsetY=10;roundRect(ctx,330,140,540,690,30,'#1b1442');ctx.restore();
    ctx.save();ctx.beginPath();ctx.roundRect(330,140,540,690,30);ctx.clip();albHolo(ctx,330,140,540,690,9);
    ctx.globalAlpha=.18;ctx.strokeStyle='#ffffff';ctx.lineWidth=2;for(let i=-10;i<20;i++){ctx.beginPath();ctx.moveTo(330+i*40,140);ctx.lineTo(330+i*40-300,830);ctx.stroke();}ctx.restore();
    ctx.strokeStyle='#ffffffcc';ctx.lineWidth=5;ctx.setLineDash([2,10]);ctx.lineCap='round';ctx.beginPath();ctx.roundRect(344,154,512,662,24);ctx.stroke();ctx.setLineDash([]);
    // a big sticker number behind
    ctx.save();ctx.globalAlpha=.16;drawText(ctx,'№'+String(state.number||1).padStart(3,'0'),40,780,120,'#ffffff',400);ctx.restore();
  }else{
    const g=ctx.createLinearGradient(0,95,900,865);g.addColorStop(0,'#6b331a');g.addColorStop(1,'#2a1206');ctx.fillStyle=g;ctx.fillRect(0,95,900,770);
    albNoise(ctx,15,3200,'#000000',.06,.18);albNoise(ctx,16,1200,'#c98a52',.04,.1);
    // embossed double frame and a diamond pattern
    ctx.strokeStyle='#e2b65a88';ctx.lineWidth=3;ctx.strokeRect(36,130,828,700);ctx.lineWidth=1.5;ctx.strokeRect(52,146,796,668);
    ctx.save();ctx.globalAlpha=.1;ctx.strokeStyle='#000000';ctx.lineWidth=2;for(let i=-20;i<30;i++){ctx.beginPath();ctx.moveTo(i*60,95);ctx.lineTo(i*60+770,865);ctx.stroke();ctx.beginPath();ctx.moveTo(i*60,865);ctx.lineTo(i*60+770,95);ctx.stroke();}ctx.restore();
    nyGlow(ctx,620,420,420,'#e2b65a33');
    albCorner(ctx,36,130,1,1,'#e2b65a');albCorner(ctx,864,130,-1,1,'#e2b65a');albCorner(ctx,36,830,1,-1,'#e2b65a');albCorner(ctx,864,830,-1,-1,'#e2b65a');
  }
  ctx.restore();
}
function drawAlbHeader(ctx){
  const s=albS();ctx.fillStyle=s.dark?'#00000066':'#fbf3e299';ctx.fillRect(0,12,900,83);
  drawText(ctx,s.head||'ALBUM',48,65,26,s.dark?'#ffffff':s.ink,300);
  drawText(ctx,s.sub||'· EXCLUSIVE',s.head?290:190,65,18,s.dark?s.b:s.muted,300);
  roundRect(ctx,712,30,140,40,20,s.a);drawText(ctx,'FACEOFF',782,58,18,s.dark?s.ink:'#ffffff',120,'Termina','center');
  ctx.fillStyle=s.dark?s.a+'88':'#8c6a42';ctx.fillRect(48,90,804,2);
}
function drawAlbPlate(ctx,theme,level){
  const s=albS(),x=35,y=112,w=270,h=250;ctx.save();
  if(state.collection==='alb1'){ctx.translate(x+w/2,y+h/2);ctx.rotate(-.04);ctx.translate(-x-w/2,-y-h/2);
    ctx.shadowColor='#00000055';ctx.shadowBlur=14;ctx.shadowOffsetY=6;roundRect(ctx,x,y,w,h,8,'#fbf7ee');ctx.shadowColor='transparent';
    albTape(ctx,x+w/2,y-4,120,34,-.08,'#e8d59a');}
  else{ctx.shadowColor=s.a+'66';ctx.shadowBlur=24;roundRect(ctx,x,y,w,h,22,'#000000cc');ctx.shadowColor='transparent';ctx.strokeStyle=s.a;ctx.lineWidth=4;sRound(ctx,x,y,w,h,22);ctx.stroke();}
  const num=s.dark?s.a:s.ink;drawText(ctx,String(state.baseOvr+level),x+22,y+150,140,num,230);drawText(ctx,'OVR',x+28,y+205,20,s.dark?s.b:s.muted,90);
  roundRect(ctx,x+w-118,y+176,94,46,23,s.dark?s.a:s.ink);drawText(ctx,state.position,x+w-71,y+208,23,s.dark?s.ink:'#ffffff',80,'Termina','center');ctx.restore();
}
function drawAlbFront(ctx){
  const s=albS(),c=state.collection;
  if(c==='alb1'){
    // the bottom of the polaroid over the player, tape on its corners and the stamp
    ctx.save();ctx.translate(615,470);ctx.rotate(.035);ctx.fillStyle='#fbf7ee';ctx.fillRect(-270,185,540,110);
    ctx.font='italic 600 34px Georgia, serif';ctx.fillStyle='#3b2a1a';ctx.textAlign='center';ctx.fillText((state.lastName||'').toLowerCase()+' · '+(state.baseOvr+state.level),0,250);ctx.restore();
    albTape(ctx,380,140,150,40,-.6,'#e8d59a');albTape(ctx,860,150,150,40,.6,'#e8d59a');
    albStamp(ctx,770,740,92,-.22,'#c0392b','COLLECTED');
  }else if(c==='alb2'){
    // the peeling corner and the sticker number pill
    ctx.save();ctx.fillStyle='#0d0a24';ctx.beginPath();ctx.moveTo(870,760);ctx.lineTo(870,830);ctx.lineTo(800,830);ctx.closePath();ctx.fill();
    const g=ctx.createLinearGradient(800,760,870,830);g.addColorStop(0,'#ffffff');g.addColorStop(1,'#b7b0e0');ctx.fillStyle=g;ctx.shadowColor='#00000088';ctx.shadowBlur=14;
    ctx.beginPath();ctx.moveTo(870,760);ctx.lineTo(800,830);ctx.quadraticCurveTo(820,780,870,760);ctx.closePath();ctx.fill();ctx.restore();
    ctx.save();ctx.translate(470,760);ctx.rotate(-.03);roundRect(ctx,-110,-34,220,68,34,'#ffffff');drawText(ctx,'№ '+String(state.number||1).padStart(3,'0'),0,12,26,s.ink,190,'Termina','center');ctx.restore();
    ctx.save();ctx.globalCompositeOperation='overlay';albHolo(ctx,330,140,540,690,10);ctx.restore();
  }else{
    // a red wax seal with a gold «A»
    ctx.save();ctx.translate(760,730);ctx.shadowColor='#00000088';ctx.shadowBlur=16;ctx.shadowOffsetY=6;
    const r=sRand(33);ctx.fillStyle='#9e1b1b';ctx.beginPath();for(let i=0;i<=24;i++){const a=i/24*Math.PI*2,l=70+r()*10;ctx.lineTo(Math.cos(a)*l,Math.sin(a)*l);}ctx.closePath();ctx.fill();ctx.shadowColor='transparent';
    const g=ctx.createRadialGradient(-18,-18,6,0,0,60);g.addColorStop(0,'#d33a3a');g.addColorStop(1,'#7a1010');ctx.fillStyle=g;ctx.beginPath();ctx.arc(0,0,56,0,Math.PI*2);ctx.fill();
    ctx.strokeStyle='#5a0a0a';ctx.lineWidth=3;ctx.beginPath();ctx.arc(0,0,44,0,Math.PI*2);ctx.stroke();drawText(ctx,s.seal||'A',0,20,56,'#e2b65a',80,'Termina','center');ctx.restore();
  }
}
function drawAlbFrame(ctx){
  const s=albS();ctx.save();const g=ctx.createLinearGradient(0,0,900,1260);g.addColorStop(0,s.b);g.addColorStop(.5,s.a);g.addColorStop(1,s.b);
  if(s.dark){ctx.shadowColor=s.a;ctx.shadowBlur=14;}ctx.strokeStyle=g;ctx.lineWidth=s.dark?8:6;sRound(ctx,4,4,892,1252,24);ctx.stroke();ctx.restore();
}
