'use strict';
/* NEON COAST: a sunny-coast crime-story collection on the Default layout (header, OVR plate,
   name band, stats), in the spirit of a modern open-world game trailer. No game logos or
   names: everything is drawn here. Five looks: a striped sunset over the ocean with palms,
   a wanted poster with five stars and police lights, a loading-screen comic panel with
   halftone, a neon night drive with a skyline and a grid road, and a mission map with a
   GPS route. */
const NC_STYLES={
  nc1:{name:'Neon Coast · Sunset',a:'#ff4fa3',b:'#ffb347',ink:'#2a0a2e',bg:['#ff9a5a','#7b2a8c'],band:'#2a0a2e',stats:'#240827',statInk:'#ffe9f4',muted:'#f6b9d6',dark:true,tag:'GOLDEN HOUR',title:'Закат на побережье.',hint:'Полосатое солнце над океаном, пальмы против света, розово-оранжевое небо.'},
  nc2:{name:'Neon Coast · Wanted',a:'#ffd23f',b:'#ff3b5c',ink:'#0b0b12',bg:['#1a1a2a','#05050a'],band:'#05050a',stats:'#0b0b12',statInk:'#ffffff',muted:'#a9a9c2',dark:true,tag:'WANTED',title:'В розыске.',hint:'Пять звёзд розыска, красно-синие мигалки, полицейская лента.'},
  nc3:{name:'Neon Coast · Loading Screen',a:'#ff2e88',b:'#22d3ee',ink:'#111111',bg:['#ffd84a','#ff8a3d'],band:'#111111',stats:'#141414',statInk:'#ffffff',muted:'#c9c9c9',dark:true,tag:'LOADING',title:'Экран загрузки.',hint:'Арт заставки: наклонные панели с толстым контуром, растр точками, плоские яркие цвета.'},
  nc4:{name:'Neon Coast · Night Drive',a:'#ff3ec9',b:'#3ef0ff',ink:'#070316',bg:['#1b0b3d','#04020d'],band:'#04020d',stats:'#080420',statInk:'#ffffff',muted:'#b3a6e0',dark:true,tag:'NIGHT DRIVE',title:'Ночная трасса.',hint:'Неоновый силуэт города, сетка дороги в перспективу, розово-голубые огни.'},
  nc5:{name:'Neon Coast · Mission Map',a:'#ff4fa3',b:'#2bb6ff',ink:'#13202c',bg:['#e9f1e4','#cfdfcf'],band:'#13202c',stats:'#f4f7f2',statInk:'#13202c',muted:'#5f7383',dark:false,tag:'MISSION',title:'Карта миссии.',hint:'Карта побережья: кварталы, вода, маршрут GPS к метке и круг мини-карты.'},
};
for(const [key,s] of Object.entries(NC_STYLES)){
  collections[key]={name:s.name,fileTag:'NeonCoast',label:'NEON COAST',issue:'FACEOFF',eyebrow:s.name.toUpperCase(),title:s.title,
    hint:s.hint+' Коллекция FACEOFF в стиле открытого мира.',surfaceA:s.bg[0],surfaceB:s.bg[1],ink:s.dark?'#ffffff':s.ink,muted:s.muted,band:s.band,plate:'#000',stats:s.stats,statInk:s.statInk,dark:s.dark,accentA:s.a,accentB:s.b,numInk:s.dark?'#ffffff10':'#13202c14'};
}
const ncS=()=>NC_STYLES[state.collection]||NC_STYLES.nc1;

function ncGlow(ctx,x,y,r,color){const g=ctx.createRadialGradient(x,y,0,x,y,r);g.addColorStop(0,color);g.addColorStop(1,color.slice(0,7)+'00');ctx.fillStyle=g;ctx.fillRect(x-r,y-r,r*2,r*2);}
function ncStar(ctx,x,y,r,fill,stroke,lw=0){ctx.save();ctx.beginPath();
  for(let i=0;i<10;i++){const a=-Math.PI/2+i*Math.PI/5,l=i%2?r*.45:r;ctx.lineTo(x+Math.cos(a)*l,y+Math.sin(a)*l);}ctx.closePath();
  if(fill){ctx.fillStyle=fill;ctx.fill();}if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=lw;ctx.lineJoin='round';ctx.stroke();}ctx.restore();}
// A palm: a curved trunk and fronds as drooping leaf curves.
function ncPalm(ctx,x,y,h,lean,color){ctx.save();ctx.strokeStyle=color;ctx.fillStyle=color;ctx.lineCap='round';
  const tx=x+lean,ty=y-h;ctx.lineWidth=h*.055;ctx.beginPath();ctx.moveTo(x,y);ctx.quadraticCurveTo(x+lean*.2,y-h*.55,tx,ty);ctx.stroke();
  for(let i=0;i<8;i++){const a=-Math.PI+i/7*Math.PI+(i%2?.12:-.08),L=h*(.42+(i%3)*.06);
    const ex=tx+Math.cos(a)*L,ey=ty+Math.sin(a)*L*.55+L*.35;
    ctx.beginPath();ctx.moveTo(tx,ty);ctx.quadraticCurveTo(tx+Math.cos(a)*L*.55,ty+Math.sin(a)*L*.6-L*.18,ex,ey);
    ctx.quadraticCurveTo(tx+Math.cos(a)*L*.5,ty+Math.sin(a)*L*.55-L*.05,tx,ty);ctx.fill();}
  ctx.beginPath();ctx.arc(tx,ty,h*.035,0,Math.PI*2);ctx.fill();ctx.restore();}
function ncHalftone(ctx,x0,y0,x1,y1,step,color,grow){ctx.save();ctx.fillStyle=color;
  for(let y=y0;y<y1;y+=step)for(let x=x0+((y/step)%2?step/2:0);x<x1;x+=step){const t=grow?(x-x0)/(x1-x0):1,r=step*.42*t;if(r<.6)continue;ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fill();}
  ctx.restore();}
function ncNeonLine(ctx,pts,color,w){ctx.save();ctx.lineJoin='round';ctx.lineCap='round';ctx.strokeStyle=color;
  for(const [lw,al] of [[w*4,.18],[w*2,.4],[w,1]]){ctx.globalAlpha=al;ctx.lineWidth=lw;ctx.beginPath();pts.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.stroke();}
  ctx.strokeStyle='#ffffff';ctx.globalAlpha=.85;ctx.lineWidth=Math.max(1,w*.35);ctx.beginPath();pts.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.stroke();ctx.restore();}

function drawNcMotif(ctx){
  const s=ncS(),c=state.collection;ctx.save();ctx.beginPath();ctx.rect(0,95,900,770);ctx.clip();
  if(c==='nc1'){
    const sky=ctx.createLinearGradient(0,95,0,640);sky.addColorStop(0,'#3a1468');sky.addColorStop(.45,'#c2357d');sky.addColorStop(.8,'#ff7a4d');sky.addColorStop(1,'#ffc15a');ctx.fillStyle=sky;ctx.fillRect(0,95,900,560);
    // the sun with the cut stripes of the retro poster
    const cx=640,cy=520,R=230;ncGlow(ctx,cx,cy,R*1.9,'#ffcf6688');
    const sun=ctx.createLinearGradient(0,cy-R,0,cy+R);sun.addColorStop(0,'#fff27a');sun.addColorStop(.6,'#ff8a3d');sun.addColorStop(1,'#ff3b7a');
    ctx.save();ctx.beginPath();ctx.arc(cx,cy,R,0,Math.PI*2);ctx.clip();ctx.fillStyle=sun;ctx.fillRect(cx-R,cy-R,R*2,R*2);
    ctx.fillStyle='#c2357d';for(let i=0;i<7;i++){const y=cy-10+i*26,h=4+i*3.2;ctx.fillRect(cx-R,y,R*2,h);}ctx.restore();
    // the ocean with streaks of light
    const sea=ctx.createLinearGradient(0,640,0,865);sea.addColorStop(0,'#5a1d79');sea.addColorStop(1,'#1d0a33');ctx.fillStyle=sea;ctx.fillRect(0,640,900,225);
    const r=sRand(5);for(let i=0;i<26;i++){const y=652+i*8+r()*4,w=(40+r()*140)*(1-i/40);ctx.globalAlpha=.55-i*.015;roundRect(ctx,cx-w/2+(r()-.5)*60,y,w,3,2,'#ffb36b');}ctx.globalAlpha=1;
    ncPalm(ctx,360,860,560,70,'#1d0a26');ncPalm(ctx,880,880,640,-90,'#1d0a26');ncPalm(ctx,800,870,380,-40,'#2a0e33');
    for(const [x,y] of [[470,230],[520,210],[575,236]]){ctx.strokeStyle='#2a0e33';ctx.lineWidth=4;ctx.beginPath();ctx.moveTo(x-14,y);ctx.quadraticCurveTo(x-6,y-9,x,y);ctx.quadraticCurveTo(x+6,y-9,x+14,y);ctx.stroke();}
  }else if(c==='nc2'){
    ncGlow(ctx,330,230,520,'#ff1f4a66');ncGlow(ctx,900,260,520,'#1f6bff66');
    // a paper notice behind the player
    ctx.save();ctx.translate(660,500);ctx.rotate(-.05);roundRect(ctx,-230,-290,460,560,6,'#e9dcc0');ctx.globalAlpha=.25;ncHalftone(ctx,-230,-290,230,270,14,'#7a6440',false);ctx.globalAlpha=1;
    ctx.fillStyle='#8b1b1b';ctx.fillRect(-230,-290,460,70);drawText(ctx,'WANTED',0,-238,52,'#e9dcc0',420,'Termina','center');
    drawText(ctx,'DEAD OR ALIVE ON ICE',0,232,22,'#3b2a14',420,'Termina','center');ctx.restore();
    // five stars of the wanted level, all lit
    for(let i=0;i<5;i++){const x=460+i*84,y=150;ncGlow(ctx,x,y,52,'#ffd23f55');ncStar(ctx,x,y,28,s.a,'#000000',5);}
    // police tape across the corner
    ctx.save();ctx.translate(560,700);ctx.rotate(-.12);roundRect(ctx,-520,-30,1040,60,0,'#ffd23f');ctx.fillStyle='#0b0b12';
    for(let x=-520;x<520;x+=200)drawText(ctx,'DO NOT CROSS',x+100,12,24,'#0b0b12',190,'Termina','center');ctx.restore();
  }else if(c==='nc3'){
    // comic panels with thick black outlines, like a loading screen artwork
    const panel=(pts,fill)=>{ctx.beginPath();pts.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.closePath();ctx.fillStyle=fill;ctx.fill();ctx.strokeStyle='#111111';ctx.lineWidth=10;ctx.stroke();};
    const g=ctx.createLinearGradient(0,95,900,865);g.addColorStop(0,'#ffd84a');g.addColorStop(1,'#ff8a3d');ctx.fillStyle=g;ctx.fillRect(0,95,900,770);
    panel([[340,95],[905,95],[905,430],[300,520]],'#ff2e88');
    panel([[300,520],[905,430],[905,870],[260,870]],'#22d3ee');
    ctx.globalAlpha=.35;ncHalftone(ctx,330,100,900,500,18,'#7a0040',true);ncHalftone(ctx,270,500,900,860,18,'#05606f',true);ctx.globalAlpha=1;
    // a sun disc and palm in flat black, a speed burst behind the player
    ctx.save();ctx.globalAlpha=.9;ctx.fillStyle='#ffd84a';ctx.beginPath();ctx.arc(790,240,86,0,Math.PI*2);ctx.fill();ctx.strokeStyle='#111';ctx.lineWidth=8;ctx.stroke();ctx.restore();
    ncPalm(ctx,860,520,330,-50,'#111111');
    ctx.save();ctx.strokeStyle='#ffffff';ctx.globalAlpha=.5;for(let i=0;i<22;i++){const a=i/22*Math.PI*2;ctx.lineWidth=3+(i%3)*3;ctx.beginPath();ctx.moveTo(640+Math.cos(a)*220,470+Math.sin(a)*220);ctx.lineTo(640+Math.cos(a)*420,470+Math.sin(a)*420);ctx.stroke();}ctx.restore();
  }else if(c==='nc4'){
    const sky=ctx.createLinearGradient(0,95,0,600);sky.addColorStop(0,'#04020d');sky.addColorStop(1,'#3b0f5e');ctx.fillStyle=sky;ctx.fillRect(0,95,900,520);
    const r=sRand(23);ctx.fillStyle='#ffffff';for(let i=0;i<60;i++){ctx.globalAlpha=.3+r()*.6;ctx.beginPath();ctx.arc(r()*900,100+r()*300,.7+r()*1.5,0,Math.PI*2);ctx.fill();}ctx.globalAlpha=1;
    ncGlow(ctx,640,560,360,'#ff3ec955');
    // the skyline: blocks with neon outlines and lit windows
    const towers=[[300,140,250],[380,90,330],[440,120,210],[520,70,400],[575,110,300],[650,80,360],[715,130,250],[790,90,330],[860,110,230]];
    for(const [x,w,h] of towers){const y=600-h;ctx.fillStyle='#0d0624';ctx.fillRect(x-w/2,y,w,h);
      ctx.globalAlpha=.7;for(let wy=y+18;wy<590;wy+=22)for(let wx=x-w/2+12;wx<x+w/2-10;wx+=18)if(r()>.55){ctx.fillStyle=r()>.5?'#ffd27a':'#7ff3ff';ctx.fillRect(wx,wy,7,9);}ctx.globalAlpha=1;
      ncNeonLine(ctx,[[x-w/2,600],[x-w/2,y],[x+w/2,y],[x+w/2,600]],r()>.5?s.a:s.b,2);}
    // the road: a perspective grid to the horizon
    const ground=ctx.createLinearGradient(0,600,0,865);ground.addColorStop(0,'#1b0b3d');ground.addColorStop(1,'#04020d');ctx.fillStyle=ground;ctx.fillRect(0,600,900,265);
    ctx.save();ctx.strokeStyle=s.a;ctx.globalAlpha=.55;ctx.lineWidth=2;for(let i=-10;i<=10;i++){ctx.beginPath();ctx.moveTo(620,600);ctx.lineTo(620+i*120,865);ctx.stroke();}
    for(let k=1;k<9;k++){const y=600+Math.pow(k/8,1.8)*265;ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(900,y);ctx.stroke();}ctx.restore();
    ncNeonLine(ctx,[[0,600],[900,600]],s.b,3);
  }else{
    // the map: land, a bay, blocks, roads, the route of the mission and a marker
    ctx.fillStyle='#e3ecdd';ctx.fillRect(0,95,900,770);
    ctx.fillStyle='#9fd3ea';ctx.beginPath();ctx.moveTo(900,95);ctx.lineTo(900,865);ctx.lineTo(760,865);ctx.bezierCurveTo(700,700,830,560,740,430);ctx.bezierCurveTo(680,330,780,220,700,95);ctx.closePath();ctx.fill();
    ctx.fillStyle='#bfe3c4';ctx.beginPath();ctx.ellipse(470,300,110,70,.3,0,Math.PI*2);ctx.fill();
    ctx.fillStyle='#d4dccf';const r=sRand(31);for(let y=110;y<860;y+=58)for(let x=300;x<720;x+=74)if(r()>.18)roundRect(ctx,x,y,62,46,4,r()>.85?'#f2d9c4':'#d4dccf');
    ctx.strokeStyle='#ffffff';ctx.lineWidth=9;ctx.lineCap='round';
    for(const pts of [[[300,520],[720,470]],[[520,95],[480,865]],[[300,220],[700,260]],[[640,95],[600,865]]]){ctx.beginPath();ctx.moveTo(...pts[0]);ctx.lineTo(...pts[1]);ctx.stroke();}
    ctx.strokeStyle='#f6c25a';ctx.lineWidth=12;ctx.beginPath();ctx.moveTo(300,700);ctx.bezierCurveTo(450,660,560,760,720,690);ctx.stroke();
    // the GPS route
    const route=[[380,760],[480,700],[500,520],[610,480],[620,260],[690,210]];
    ctx.save();ctx.strokeStyle=s.a;ctx.lineWidth=12;ctx.lineJoin='round';ctx.lineCap='round';ctx.shadowColor=s.a+'99';ctx.shadowBlur=14;ctx.beginPath();route.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.stroke();ctx.restore();
    // the marker at the end, the player's arrow at the start
    ctx.save();ctx.translate(690,180);ctx.fillStyle=s.b;ctx.strokeStyle='#ffffff';ctx.lineWidth=5;ctx.beginPath();ctx.arc(0,-26,26,Math.PI,0);ctx.lineTo(0,26);ctx.closePath();ctx.fill();ctx.stroke();ctx.fillStyle='#ffffff';ctx.beginPath();ctx.arc(0,-26,9,0,Math.PI*2);ctx.fill();ctx.restore();
    ctx.save();ctx.translate(380,760);ctx.rotate(-.9);ctx.fillStyle='#ffffff';ctx.strokeStyle='#13202c';ctx.lineWidth=4;ctx.beginPath();ctx.moveTo(0,-24);ctx.lineTo(17,18);ctx.lineTo(0,8);ctx.lineTo(-17,18);ctx.closePath();ctx.fill();ctx.stroke();ctx.restore();
    // the minimap ring around the art
    ctx.save();ctx.strokeStyle='#13202c';ctx.globalAlpha=.75;ctx.lineWidth=14;ctx.beginPath();ctx.arc(640,470,330,0,Math.PI*2);ctx.stroke();ctx.globalAlpha=1;
    ctx.strokeStyle=s.b;ctx.lineWidth=6;ctx.beginPath();ctx.arc(640,470,330,-Math.PI*.95,-Math.PI*.35);ctx.stroke();
    ctx.strokeStyle='#4cd964';ctx.beginPath();ctx.arc(640,470,330,-Math.PI*.3,Math.PI*.05);ctx.stroke();ctx.restore();
    roundRect(ctx,620,118,40,40,20,'#13202c');drawText(ctx,'N',640,148,22,'#ffffff',30,'Termina','center');
  }
  ctx.restore();
}
function drawNcHeader(ctx){
  const s=ncS();ctx.fillStyle=s.dark?'#00000077':'#ffffffaa';ctx.fillRect(0,12,900,83);
  // the wordmark: a slanted two-tone title
  ctx.save();ctx.translate(48,72);ctx.transform(1,0,-.18,1,0,0);
  drawText(ctx,'NEON',0,0,34,s.a,200);drawText(ctx,'COAST',140,0,34,s.dark?'#ffffff':s.ink,220);ctx.restore();
  for(let i=0;i<5;i++)ncStar(ctx,372+i*30,52,11,i<(state.level||0)?s.a:null,s.dark?'#ffffffaa':s.muted,2);
  roundRect(ctx,712,30,140,40,20,s.a);drawText(ctx,'FACEOFF',782,58,18,s.dark?s.ink:'#ffffff',120,'Termina','center');
  ctx.fillStyle=s.dark?s.a+'88':'#b8c7b4';ctx.fillRect(48,90,804,2);
}
function drawNcPlate(ctx,theme,level){
  const s=ncS(),x=35,y=112,w=270,h=250;ctx.save();
  if(state.collection==='nc3'){roundRect(ctx,x,y,w,h,8,'#ffffff');ctx.strokeStyle='#111111';ctx.lineWidth=8;ctx.strokeRect(x,y,w,h);}
  else if(s.dark){ctx.shadowColor=s.a+'88';ctx.shadowBlur=26;roundRect(ctx,x,y,w,h,18,'#000000cc');ctx.shadowColor='transparent';ctx.strokeStyle=s.a;ctx.lineWidth=4;sRound(ctx,x,y,w,h,18);ctx.stroke();}
  else{roundRect(ctx,x,y,w,h,18,'#ffffffe6');ctx.strokeStyle=s.ink;ctx.lineWidth=3;sRound(ctx,x,y,w,h,18);ctx.stroke();}
  const comic=state.collection==='nc3',num=comic?'#111111':(s.dark?s.a:s.ink);
  drawText(ctx,String(state.baseOvr+level),x+22,y+150,140,num,230);drawText(ctx,'OVR',x+28,y+205,20,comic?'#555':(s.dark?s.b:s.muted),90);
  roundRect(ctx,x+w-118,y+176,94,46,23,comic?'#111111':(s.dark?s.a:s.ink));drawText(ctx,state.position,x+w-71,y+208,23,comic?'#ffffff':(s.dark?s.ink:'#ffffff'),80,'Termina','center');
  ncStar(ctx,x+w-38,y+40,18,s.b,comic?'#111111':null,4);ctx.restore();
}
// In front of the player: the look's tag, slanted like a game title card.
function drawNcFront(ctx){
  const s=ncS(),c=state.collection;ctx.save();ctx.translate(680,730);ctx.rotate(-.05);
  const w=Math.max(240,s.tag.length*24+90);ctx.shadowColor='#00000088';ctx.shadowBlur=18;ctx.shadowOffsetY=6;
  ctx.fillStyle=c==='nc3'?'#ffffff':s.a;ctx.beginPath();ctx.moveTo(-w/2+18,-36);ctx.lineTo(w/2+18,-36);ctx.lineTo(w/2-18,36);ctx.lineTo(-w/2-18,36);ctx.closePath();ctx.fill();ctx.shadowColor='transparent';
  if(c==='nc3'){ctx.strokeStyle='#111111';ctx.lineWidth=7;ctx.stroke();}
  const label=c==='nc3'?'LOADING...':s.tag;drawText(ctx,label,0,11,24,c==='nc3'?'#111111':s.ink,w-60,'Termina','center');
  if(c==='nc2')for(let i=0;i<5;i++)ncStar(ctx,-48+i*24,-56,9,s.a,'#000000',2);
  ctx.restore();
}
// A two-colour gradient frame: sunset pink to orange, or neon pink to cyan.
function drawNcFrame(ctx){
  const s=ncS();ctx.save();const g=ctx.createLinearGradient(0,0,900,1260);g.addColorStop(0,s.a);g.addColorStop(1,s.b);
  if(state.collection==='nc3'){ctx.strokeStyle='#111111';ctx.lineWidth=12;sRound(ctx,6,6,888,1248,20);ctx.stroke();}
  else{if(s.dark){ctx.shadowColor=s.a;ctx.shadowBlur=16;}ctx.strokeStyle=g;ctx.lineWidth=s.dark?8:6;sRound(ctx,4,4,892,1252,24);ctx.stroke();}
  ctx.restore();
}
