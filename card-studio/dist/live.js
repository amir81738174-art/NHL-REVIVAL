'use strict';
/* LIVE: cards that follow the real player. A broadcast «LIVE» mark with a red dot, the form
   level (+N), and a ticker strip in front with the last real game (the «Форма» field =
   editionLabel, e.g. «2 ГОЛА · 24.10 vs ANA»). Five bright looks share one layout. */
const LIVE_STYLES={
  live1:{name:'Live · Neon Broadcast',a:'#00e5ff',b:'#ff2bd6',deep:'#12003a',ink:'#fff',tick:'#ff2bd6',tickInk:'#fff',motif:'rays'},
  live2:{name:'Live · Hot Streak',a:'#ff3d00',b:'#ffd23f',deep:'#3a0700',ink:'#fff',tick:'#ffd23f',tickInk:'#1a0500',motif:'flames'},
  live3:{name:'Live · Scoreboard',a:'#ffe600',b:'#ff7a00',deep:'#0b0b0c',ink:'#0b0b0c',tick:'#0b0b0c',tickInk:'#ffe600',motif:'leds'},
  live4:{name:'Live · Pulse',a:'#00ffa3',b:'#ff2d6f',deep:'#001a14',ink:'#fff',tick:'#ff2d6f',tickInk:'#fff',motif:'pulse'},
  live5:{name:'Live · Holo',a:'#7cf8ff',b:'#ff7cf0',deep:'#2b1060',ink:'#fff',tick:'#ffffff',tickInk:'#2b1060',motif:'holo'},
  // the same five motifs, all in red
  live6:{name:'Live Red · Broadcast',a:'#ff2a2a',b:'#b3001b',deep:'#2a0006',ink:'#fff',tick:'#ffffff',tickInk:'#b3001b',pill:'#ffffff',pillInk:'#d10022',motif:'rays'},
  live7:{name:'Live Red · Streak',a:'#ff5a3c',b:'#d10022',deep:'#260004',ink:'#fff',tick:'#ff1e3c',tickInk:'#fff',pill:'#ffffff',pillInk:'#d10022',motif:'flames'},
  live8:{name:'Live Red · Scoreboard',a:'#ff1e3c',b:'#a30016',deep:'#0b0b0c',ink:'#fff',tick:'#0b0b0c',tickInk:'#ff3b54',pill:'#ffffff',pillInk:'#d10022',motif:'leds'},
  live9:{name:'Live Red · Pulse',a:'#ff3355',b:'#8a0012',deep:'#1c0003',ink:'#fff',tick:'#ffffff',tickInk:'#c4001e',pill:'#ffffff',pillInk:'#d10022',motif:'pulse'},
  live10:{name:'Live Red · Gloss',a:'#ff6b6b',b:'#c8001e',deep:'#33000a',ink:'#fff',tick:'#ffffff',tickInk:'#c8001e',pill:'#ffffff',pillInk:'#d10022',motif:'holo',holo:['#ffd6d6','#ff8a8a','#ff2a40','#ffffff','#ff9e9e']},
};
for(const [key,s] of Object.entries(LIVE_STYLES)){
  collections[key]={name:s.name,fileTag:'Live',label:'LIVE',issue:'SEASON 26/27',eyebrow:s.name.toUpperCase(),title:'Растёт вместе с игроком.',
    hint:'Карта следует за реальным игроком: очки в матчах поднимают её рейтинг. Поле «Форма» — последний матч на бегущей строке.',
    surfaceA:s.deep,surfaceB:s.deep,ink:'#ffffff',muted:'#d6d9ff',band:s.deep,plate:'#000',stats:s.deep,statInk:'#ffffff',dark:true,accentA:s.a,accentB:s.b,numInk:'#ffffff10'};
}
const liveS=()=>LIVE_STYLES[state.collection]||LIVE_STYLES.live1;
const liveTicker=()=>(state.editionLabel.trim()||'2 ОЧКА · 24.10 vs ANA').toUpperCase();

function drawLiveMotif(ctx){
  const s=liveS();ctx.save();ctx.beginPath();ctx.rect(0,95,900,770);ctx.clip();
  const g=ctx.createLinearGradient(0,95,900,865);g.addColorStop(0,s.a);g.addColorStop(1,s.b);ctx.fillStyle=g;ctx.fillRect(0,95,900,770);
  if(s.motif==='rays'){ctx.globalAlpha=.18;ctx.fillStyle='#fff';for(let i=0;i<14;i++){const a=i/14*Math.PI*2;ctx.beginPath();ctx.moveTo(600,440);ctx.lineTo(600+Math.cos(a)*1400,440+Math.sin(a)*1400);ctx.lineTo(600+Math.cos(a+.12)*1400,440+Math.sin(a+.12)*1400);ctx.fill();}}
  if(s.motif==='flames'){ctx.globalAlpha=.35;for(let i=0;i<9;i++){const x=i*110-20;const gg=ctx.createLinearGradient(0,865,0,300);gg.addColorStop(0,'#ffffff');gg.addColorStop(1,'#ffffff00');ctx.fillStyle=gg;ctx.beginPath();ctx.moveTo(x,865);ctx.quadraticCurveTo(x+40,560-(i%3)*90,x+70,300+(i%2)*120);ctx.quadraticCurveTo(x+90,600,x+140,865);ctx.fill();}}
  if(s.motif==='leds'){ctx.globalAlpha=.35;ctx.fillStyle='#0b0b0c';for(let y=110;y<865;y+=22)for(let x=10;x<900;x+=22){ctx.beginPath();ctx.arc(x,y,4,0,Math.PI*2);ctx.fill();}}
  if(s.motif==='pulse'){ctx.globalAlpha=.55;ctx.strokeStyle='#ffffff';ctx.lineWidth=10;ctx.lineJoin='round';ctx.beginPath();ctx.moveTo(0,560);
    const pts=[[300,560],[350,560],[390,420],[440,700],[490,330],[540,620],[580,560],[900,560]];pts.forEach(([x,y])=>ctx.lineTo(x,y));ctx.stroke();}
  if(s.motif==='holo'){ctx.globalAlpha=.45;for(let i=0;i<6;i++){const hg=ctx.createLinearGradient(0,95+i*130,900,95+i*130+200);(s.holo||['#ff7cf0','#ffe27c','#7cffb2','#7cf8ff','#b07cff']).forEach((c,j)=>hg.addColorStop(j/4,c));ctx.fillStyle=hg;ctx.beginPath();ctx.moveTo(0,95+i*150);ctx.bezierCurveTo(300,40+i*150,600,200+i*150,900,120+i*150);ctx.lineTo(900,160+i*150);ctx.bezierCurveTo(600,240+i*150,300,80+i*150,0,135+i*150);ctx.fill();}}
  ctx.globalAlpha=1;
  // big outline «LIVE» behind the player
  ctx.font='900 300px Termina, "Arial Black", Arial, sans-serif';ctx.lineWidth=5;ctx.strokeStyle='#ffffff40';ctx.textAlign='center';ctx.strokeText('LIVE',450,700);
  ctx.restore();
}
function drawLiveHeader(ctx){
  const s=liveS();ctx.fillStyle='#07070c';ctx.fillRect(0,0,900,95);
  ctx.fillStyle='#ff1e3c';ctx.shadowColor='#ff1e3c';ctx.shadowBlur=18;ctx.beginPath();ctx.arc(58,48,15,0,Math.PI*2);ctx.fill();ctx.shadowColor='transparent';
  drawText(ctx,'LIVE',88,66,44,'#ffffff',200);
  roundRect(ctx,640,26,220,44,22,s.a);drawText(ctx,'SEASON 26/27',750,57,18,s.motif==='leds'?'#0b0b0c':'#07070c',200,'Termina','center');
  const g=ctx.createLinearGradient(0,0,900,0);g.addColorStop(0,s.a);g.addColorStop(1,s.b);ctx.fillStyle=g;ctx.fillRect(0,91,900,4);
}
function drawLivePlate(ctx,theme,level){
  const s=liveS(),x=35,y=112,w=270,h=250;
  ctx.save();ctx.shadowColor='#00000066';ctx.shadowBlur=24;roundRect(ctx,x,y,w,h,26,'#07070c');ctx.shadowColor='transparent';
  const g=ctx.createLinearGradient(x,y,x+w,y+h);g.addColorStop(0,s.a);g.addColorStop(1,s.b);ctx.strokeStyle=g;ctx.lineWidth=6;sRound(ctx,x,y,w,h,26);ctx.stroke();
  drawText(ctx,String(state.baseOvr+level),x+26,y+160,148,'#ffffff',225);drawText(ctx,'OVR',x+30,y+214,22,s.a,90);
  roundRect(ctx,x+w-120,y+182,96,46,23,s.b);drawText(ctx,state.position,x+w-72,y+214,23,'#07070c',80,'Termina','center');
  // form level badge: +N from real games
  if(level>0){roundRect(ctx,x+w-96,y+18,78,40,20,s.pill||'#ff1e3c');drawText(ctx,'+'+level,x+w-57,y+46,22,s.pillInk||'#fff',70,'Termina','center');}
  ctx.restore();
}
function drawLiveFront(ctx){
  const s=liveS(),y=716,h=80;ctx.save();ctx.shadowColor='#00000080';ctx.shadowBlur=20;ctx.shadowOffsetY=8;
  ctx.fillStyle=s.tick;ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(900,y-26);ctx.lineTo(900,y-26+h);ctx.lineTo(0,y+h);ctx.closePath();ctx.fill();ctx.shadowColor='transparent';
  ctx.translate(0,y+h/2-13);ctx.rotate(-26/900);
  roundRect(ctx,28,-24,150,48,24,s.tick==='#ffffff'||!s.pill?'#ff1e3c':s.pill);drawText(ctx,'● LIVE',103,9,20,s.tick==='#ffffff'||!s.pill?'#fff':s.pillInk,130,'Termina','center');
  let size=34;ctx.font=`900 ${size}px Termina, "Arial Black", Arial, sans-serif`;const t=liveTicker();
  while(ctx.measureText(t).width>660&&size>18){size-=2;ctx.font=`900 ${size}px Termina, "Arial Black", Arial, sans-serif`;}
  ctx.fillStyle=s.tickInk;ctx.textBaseline='middle';ctx.textAlign='left';ctx.fillText(t,200,2);ctx.restore();
}
function drawLiveFrame(ctx){
  const s=liveS();ctx.save();const g=ctx.createLinearGradient(0,0,900,1260);g.addColorStop(0,s.a);g.addColorStop(1,s.b);
  ctx.strokeStyle=g;ctx.lineWidth=10;sRound(ctx,5,5,890,1250,24);ctx.stroke();ctx.restore();
}
