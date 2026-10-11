'use strict';
/* STARDUST: four design directions for a pastel-holo, star-sprinkled collection.
   Original artwork: palette and mood only; no characters or brand assets. */
const SP={ink:'#2b1160',violet:'#7c3aed',violet2:'#9b5cff',pink:'#ff7ac8',pinkSoft:'#ffc2e6',aqua:'#46e6d2',aquaSoft:'#a4f2ea',lilac:'#cdb8ff'};
Object.assign(collections,{
  starry3:{name:'Stardust · Sticker Pop',fileTag:'StardustSticker',label:'STARDUST',issue:'SEASON 01',eyebrow:'STARDUST · STICKER POP',title:'Взрыв звёзд.',hint:'Комикс-стикер: лучи, полутон, толстые контуры и жёлтая звезда за игроком.',surfaceA:'#f1e7ff',surfaceB:'#e3d3ff',ink:SP.ink,muted:'#7f6bb0',band:'#2b1160',plate:'#fff',stats:'#fff6d9',statInk:SP.ink,dark:false,accentA:SP.pink,accentB:'#ffd84d',numInk:'#2b116018'},
});
function sRand(seed){let s=seed>>>0;return()=>{s=(Math.imul(s,1664525)+1013904223)>>>0;return s/4294967296;};}
function starPath(ctx,x,y,r,rot=0,inner=.48){ctx.beginPath();for(let i=0;i<10;i++){const a=rot-Math.PI/2+i*Math.PI/5,rr=i%2?r*inner:r;const px=x+Math.cos(a)*rr,py=y+Math.sin(a)*rr;i?ctx.lineTo(px,py):ctx.moveTo(px,py);}ctx.closePath();}
function sparklePath(ctx,x,y,r,k=.12){ctx.beginPath();ctx.moveTo(x,y-r);ctx.quadraticCurveTo(x+r*k,y-r*k,x+r,y);ctx.quadraticCurveTo(x+r*k,y+r*k,x,y+r);ctx.quadraticCurveTo(x-r*k,y+r*k,x-r,y);ctx.quadraticCurveTo(x-r*k,y-r*k,x,y-r);ctx.closePath();}
function outlineText(ctx,text,x,y,size,fill,stroke,lw,maxW,align='left'){
  ctx.save();let a=size;const set=()=>{ctx.font=`900 ${a}px Termina, "Arial Black", Arial, sans-serif`;};set();
  while(maxW&&ctx.measureText(text).width>maxW&&a>10){a-=1;set();}
  ctx.textAlign=align;ctx.textBaseline='alphabetic';ctx.lineJoin='round';ctx.miterLimit=2;
  if(lw){ctx.lineWidth=lw;ctx.strokeStyle=stroke;ctx.strokeText(text,x,y);}
  ctx.fillStyle=fill;ctx.fillText(text,x,y);ctx.restore();
}
function sRound(ctx,x,y,w,h,r){ctx.beginPath();ctx.roundRect(x,y,w,h,r);}
function scatterStars(ctx,seed,n,box,opts){
  const rnd=sRand(seed);const [x0,y0,x1,y1]=box;
  for(let i=0;i<n;i++){
    const x=x0+rnd()*(x1-x0),y=y0+rnd()*(y1-y0),r=opts.min+rnd()*(opts.max-opts.min),pick=rnd();
    ctx.globalAlpha=opts.alpha[0]+rnd()*(opts.alpha[1]-opts.alpha[0]);
    ctx.fillStyle=opts.colors[Math.floor(rnd()*opts.colors.length)];
    if(opts.stroke){ctx.strokeStyle=opts.stroke;ctx.lineWidth=opts.lw||3;ctx.lineJoin='round';}
    if(pick<opts.starShare){starPath(ctx,x,y,r,(rnd()-.5)*.9);}else{sparklePath(ctx,x,y,r*1.15);}
    ctx.fill();if(opts.stroke)ctx.stroke();
  }
  ctx.globalAlpha=1;
}
function drawStarryMotif(ctx,theme){
  const v=state.collection;
  if(v==='starry6'){
    const g=ctx.createLinearGradient(0,100,900,900);g.addColorStop(0,'#ffc2e6');g.addColorStop(.5,'#dcc8ff');g.addColorStop(1,'#a4f2ea');ctx.fillStyle=g;ctx.fillRect(0,0,900,1260);
    const cx=590,cy=470,n=30;ctx.save();ctx.beginPath();ctx.rect(0,95,900,760);ctx.clip();for(let i=0;i<n;i+=2){const a0=i*2*Math.PI/n,a1=(i+1)*2*Math.PI/n;ctx.fillStyle='#ffffff40';ctx.beginPath();ctx.moveTo(cx,cy);ctx.arc(cx,cy,1100,a0,a1);ctx.closePath();ctx.fill();}ctx.restore();
    ctx.fillStyle=SP.pink;ctx.globalAlpha=.5;for(let y=120;y<850;y+=26){for(let x=(y/26%2)*13;x<900;x+=26){const d=Math.hypot(x-cx,y-cy);const r=Math.max(0,Math.min(6,(d-250)/50));if(r>.8&&(x<330||y>700)){ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fill();}}}ctx.globalAlpha=1;
    ctx.lineJoin='round';ctx.lineWidth=11;ctx.strokeStyle=SP.ink;ctx.fillStyle='#ffd84d';starPath(ctx,cx,cy+10,310,.12,.56);ctx.fill();ctx.stroke();
    ctx.fillStyle='#fff3a8';starPath(ctx,cx,cy+10,240,.12,.56);ctx.fill();
    scatterStars(ctx,11,26,[20,110,880,840],{min:10,max:36,alpha:[.4,.8],colors:['#ffffff','#ffe3f4','#d9fffa'],starShare:.55});
    ctx.lineWidth=8;ctx.fillStyle=SP.aqua;starPath(ctx,810,215,50,.25);ctx.fill();ctx.stroke();ctx.fillStyle=SP.pink;starPath(ctx,400,650,38,-.3);ctx.fill();ctx.stroke();ctx.fillStyle='#fff';starPath(ctx,850,690,28,.1);ctx.fill();ctx.stroke();
    return;
  }
  if(v==='starry5'){
    const g=ctx.createLinearGradient(0,95,0,900);g.addColorStop(0,'#ffc2e6');g.addColorStop(.42,'#cdb6ff');g.addColorStop(.8,'#7a4fe0');g.addColorStop(1,'#4a23a0');ctx.fillStyle=g;ctx.fillRect(0,0,900,1260);
    const cone=ctx.createLinearGradient(0,95,0,850);cone.addColorStop(0,'#ffffff55');cone.addColorStop(1,'#ffffff08');ctx.fillStyle=cone;ctx.beginPath();ctx.moveTo(560,95);ctx.lineTo(900,850);ctx.lineTo(220,850);ctx.closePath();ctx.fill();
    const glow=ctx.createRadialGradient(590,470,10,590,470,420);glow.addColorStop(0,'#ffffffdd');glow.addColorStop(.55,'#ffffff55');glow.addColorStop(1,'#ffffff00');ctx.fillStyle=glow;ctx.fillRect(0,95,900,760);
    scatterStars(ctx,11,34,[20,110,880,700],{min:10,max:40,alpha:[.4,.8],colors:['#ffffff','#ffffff','#ffe3f4','#d9fffa'],starShare:.55});
    const rnd=sRand(91);const layers=[{y:770,h:[60,160],c:'#7a4fe0',a:.75},{y:805,h:[40,120],c:'#3a1585',a:1}];
    for(const L of layers){let x=-10;while(x<910){const w=34+rnd()*54,h=L.h[0]+rnd()*(L.h[1]-L.h[0]);ctx.globalAlpha=L.a;ctx.fillStyle=L.c;ctx.fillRect(x,L.y+60-h,w,h+(860-L.y));
      ctx.globalAlpha=.9;for(let wy=L.y+60-h+10;wy<850;wy+=17){for(let wx=x+7;wx<x+w-9;wx+=15){if(rnd()<.3){ctx.fillStyle=rnd()<.5?'#7ff5e3':'#ff9bd8';ctx.fillRect(wx,wy,6,8);}}}
      x+=w+rnd()*8;}}
    ctx.globalAlpha=1;
    ctx.strokeStyle='#ffffffdd';ctx.lineWidth=7;ctx.beginPath();ctx.arc(590,470,300,0,Math.PI*2);ctx.stroke();ctx.strokeStyle='#7ff5e3';ctx.lineWidth=4;ctx.globalAlpha=.9;ctx.beginPath();ctx.arc(590,470,255,0,Math.PI*2);ctx.stroke();ctx.globalAlpha=1;
    const floor=ctx.createRadialGradient(590,846,10,590,846,340);floor.addColorStop(0,'#ffb3e6dd');floor.addColorStop(1,'#ffb3e600');ctx.save();ctx.translate(0,846);ctx.scale(1,.14);ctx.translate(0,-846);ctx.fillStyle=floor;ctx.fillRect(220,500,740,700);ctx.restore();
    return;
  }
  if(v==='starry1'){
    const g=ctx.createLinearGradient(0,100,900,900);g.addColorStop(0,'#ffc2e6');g.addColorStop(.48,'#d5c4ff');g.addColorStop(1,'#a4f2ea');ctx.fillStyle=g;ctx.fillRect(0,0,900,1260);
    const glow=ctx.createRadialGradient(590,470,10,590,470,420);glow.addColorStop(0,'#ffffffee');glow.addColorStop(.55,'#ffffff66');glow.addColorStop(1,'#ffffff00');ctx.fillStyle=glow;ctx.fillRect(0,95,900,760);
    ctx.fillStyle='#7ff5e344';ctx.beginPath();ctx.arc(590,470,255,0,Math.PI*2);ctx.fill();
    ctx.strokeStyle='#ffffffcc';ctx.lineWidth=7;ctx.beginPath();ctx.arc(590,470,300,0,Math.PI*2);ctx.stroke();ctx.lineWidth=3;ctx.globalAlpha=.7;ctx.beginPath();ctx.arc(590,470,205,0,Math.PI*2);ctx.stroke();ctx.globalAlpha=1;
    ctx.save();ctx.fillStyle='#b79cf5';ctx.globalAlpha=.22;for(let y=140,row=0;y<860;y+=74,row++){for(let x=(row%2)*37+30;x<900;x+=74){starPath(ctx,x,y,13,.2*((row+x)%3-1),.5);ctx.fill();}}ctx.restore();
    scatterStars(ctx,11,30,[20,110,880,840],{min:12,max:44,alpha:[.35,.75],colors:['#ffffff','#ffffff','#ffe3f4','#d9fffa'],starShare:.55});
    ctx.fillStyle='#ffffff88';ctx.beginPath();ctx.ellipse(580,842,300,26,0,0,Math.PI*2);ctx.fill();
  }else if(v==='starry2'){
    const g=ctx.createLinearGradient(0,0,0,900);g.addColorStop(0,'#15063a');g.addColorStop(.5,'#431a96');g.addColorStop(1,'#d96ac4');ctx.fillStyle=g;ctx.fillRect(0,0,900,1260);
    const cone=ctx.createLinearGradient(0,0,0,850);cone.addColorStop(0,'#ffffff26');cone.addColorStop(1,'#ffffff05');ctx.fillStyle=cone;ctx.beginPath();ctx.moveTo(560,-10);ctx.lineTo(880,850);ctx.lineTo(230,850);ctx.closePath();ctx.fill();
    scatterStars(ctx,23,60,[20,105,880,640],{min:2,max:6,alpha:[.4,.95],colors:['#ffffff','#bff9f1','#ffd1ee'],starShare:.3});
    scatterStars(ctx,5,9,[30,120,870,600],{min:12,max:26,alpha:[.5,.9],colors:['#ffffff','#7ff5e3','#ff9bd8'],starShare:0});
    // skyline
    const rnd=sRand(77);const layers=[{y:760,h:[60,150],c:'#35146f',a:.9},{y:800,h:[40,115],c:'#210a52',a:1}];
    for(const L of layers){let x=-10;while(x<910){const w=34+rnd()*54,h=L.h[0]+rnd()*(L.h[1]-L.h[0]);ctx.globalAlpha=L.a;ctx.fillStyle=L.c;ctx.fillRect(x,L.y+ (60-0)-h,w,h+ (850-L.y));
      ctx.globalAlpha=.85;for(let wy=L.y+60-h+10;wy<850;wy+=17){for(let wx=x+7;wx<x+w-9;wx+=15){if(rnd()<.32){ctx.fillStyle=rnd()<.5?'#7ff5e3':'#ff9bd8';ctx.fillRect(wx,wy,6,8);}}}
      x+=w+rnd()*8;}}
    ctx.globalAlpha=1;
    const halo=ctx.createRadialGradient(590,450,10,590,450,330);halo.addColorStop(0,'#7ff5e355');halo.addColorStop(.7,'#7ff5e322');halo.addColorStop(1,'#7ff5e300');ctx.fillStyle=halo;ctx.fillRect(250,110,700,700);
    ctx.strokeStyle='#7ff5e3';ctx.lineWidth=6;ctx.globalAlpha=.9;ctx.beginPath();ctx.arc(590,450,262,0,Math.PI*2);ctx.stroke();ctx.strokeStyle='#ff9bd8';ctx.lineWidth=3;ctx.globalAlpha=.7;ctx.beginPath();ctx.arc(590,450,300,0,Math.PI*2);ctx.stroke();ctx.globalAlpha=1;
    const floor=ctx.createRadialGradient(590,846,10,590,846,340);floor.addColorStop(0,'#ffb3e6cc');floor.addColorStop(1,'#ffb3e600');ctx.fillStyle=floor;ctx.save();ctx.translate(0,846);ctx.scale(1,.14);ctx.translate(0,-846);ctx.fillRect(220,500,740,700);ctx.restore();
  }else if(v==='starry3'){
    ctx.fillStyle='#f1e7ff';ctx.fillRect(0,0,900,1260);
    const cx=590,cy=470,n=30;for(let i=0;i<n;i++){const a0=i*2*Math.PI/n,a1=(i+1)*2*Math.PI/n;ctx.fillStyle=i%2?'#e1d0ff':'#f8f2ff';ctx.beginPath();ctx.moveTo(cx,cy);ctx.arc(cx,cy,1100,a0,a1);ctx.closePath();ctx.fill();}
    ctx.fillStyle=SP.pink;ctx.globalAlpha=.55;for(let y=120;y<850;y+=26){for(let x=(y/26%2)*13;x<900;x+=26){const d=Math.hypot(x-cx,y-cy);const r=Math.max(0,Math.min(7,(d-210)/45));if(r>.8&&(x<340||y<250||y>650)){ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fill();}}}ctx.globalAlpha=1;
    ctx.lineJoin='round';ctx.lineWidth=11;ctx.strokeStyle=SP.ink;ctx.fillStyle='#ffd84d';starPath(ctx,cx,cy+10,325,.12,.56);ctx.fill();ctx.stroke();
    ctx.fillStyle='#fff3a8';starPath(ctx,cx,cy+10,255,.12,.56);ctx.fill();
    ctx.lineWidth=8;ctx.fillStyle=SP.aqua;starPath(ctx,800,215,58,.25);ctx.fill();ctx.stroke();ctx.fillStyle=SP.pink;starPath(ctx,395,640,44,-.3);ctx.fill();ctx.stroke();ctx.fillStyle='#fff';starPath(ctx,845,690,32,.1);ctx.fill();ctx.stroke();
  }else if(v==='starry4'){
    ctx.fillStyle='#f2ecff';ctx.fillRect(0,0,900,1260);
    const cols=['#ffb8e1','#ffd9b8','#fff0b8','#b8ffe3','#b8f0ff','#d3b8ff'];
    ctx.save();ctx.translate(450,520);ctx.rotate(-.62);for(let i=-9;i<10;i++){ctx.fillStyle=cols[((i%6)+6)%6];ctx.globalAlpha=.85;ctx.fillRect(i*105-52,-1300,105,2600);}ctx.restore();ctx.globalAlpha=1;
    const sheen=ctx.createLinearGradient(120,110,880,850);sheen.addColorStop(0,'#ffffff00');sheen.addColorStop(.42,'#ffffff00');sheen.addColorStop(.5,'#ffffffaa');sheen.addColorStop(.58,'#ffffff00');sheen.addColorStop(1,'#ffffff00');ctx.fillStyle=sheen;ctx.fillRect(0,95,900,760);
    const frost=ctx.createRadialGradient(590,470,10,590,470,330);frost.addColorStop(0,'#ffffffcc');frost.addColorStop(1,'#ffffff00');ctx.fillStyle=frost;ctx.fillRect(0,95,900,760);
    ctx.strokeStyle='#ffffffdd';ctx.lineWidth=3;sRound(ctx,18,18,864,1224,16);ctx.stroke();ctx.lineWidth=1.5;ctx.strokeStyle='#ffffff99';sRound(ctx,30,30,840,1200,10);ctx.stroke();
    scatterStars(ctx,41,22,[40,115,860,830],{min:6,max:22,alpha:[.5,.95],colors:['#ffffff','#ffffff','#7a4cd8'],starShare:0});
  }
}
function drawStarryHeader(ctx,theme){
  const v=(state.collection==='starry5'||state.collection==='starry6'?'starry1':state.collection);
  if(v==='starry1'||v==='starry2'||v==='starry3'){
    const g=ctx.createLinearGradient(0,0,0,92);
    if(v==='starry1'){g.addColorStop(0,'#9b5cff');g.addColorStop(1,'#7131e6');}
    if(v==='starry2'){g.addColorStop(0,'#7b3df0');g.addColorStop(1,'#4d1fb8');}
    if(v==='starry3'){g.addColorStop(0,'#5df0dc');g.addColorStop(1,'#2fd0bd');}
    ctx.fillStyle=g;ctx.fillRect(0,0,900,92);ctx.fillStyle=SP.ink;ctx.fillRect(0,88,900,8);ctx.fillStyle='#ffffff40';ctx.fillRect(0,0,900,4);
    ctx.globalAlpha=.55;ctx.fillStyle='#fff';for(const [x,y,r] of [[420,24,9],[470,62,6],[705,26,7],[560,70,5]]){sparklePath(ctx,x,y,r);ctx.fill();}ctx.globalAlpha=1;
    outlineText(ctx,'STARDUST',46,66,52,'#ffffff',v==='starry2'?'#1a0a46':SP.ink,11,360);
    outlineText(ctx,state.league==='KHL'?'KHL · S01':'NHL · S01',852,62,24,'#ffffff',v==='starry2'?'#1a0a46':SP.ink,7,230,'right');
  }else{
    outlineText(ctx,'STARDUST',48,72,34,'#2a1470',0,0,360);
    ctx.fillStyle='#2a1470';ctx.fillRect(50,88,76,4);ctx.fillStyle='#b57cff';ctx.fillRect(130,88,28,4);
    outlineText(ctx,state.league==='KHL'?'KHL · PRISM FOIL':'NHL · PRISM FOIL',852,70,20,'#2a1470',0,0,300,'right');
    ctx.fillStyle='#ffffff';sparklePath(ctx,825,32,12);ctx.fill();
  }
}
function drawStarryPlate(ctx,theme,level){
  const v=state.collection==='starry6'?'starry3':(state.collection==='starry5'?'starry1':state.collection),ovr=String(state.baseOvr+level);
  const x=35,y=112,w=270,h=250;
  if(v==='starry1'||v==='starry3'){
    ctx.fillStyle=SP.ink;sRound(ctx,x+8,y+10,w,h,30);ctx.fill();
    ctx.fillStyle=v==='starry1'?'#ffffff':SP.pink;sRound(ctx,x,y,w,h,30);ctx.fill();ctx.lineWidth=8;ctx.strokeStyle=SP.ink;ctx.stroke();
    if(v==='starry3'){ctx.fillStyle='#ffffff55';sRound(ctx,x+14,y+14,w-28,70,16);ctx.fill();}
    outlineText(ctx,ovr,x+w/2,y+160,148,v==='starry1'?SP.violet:'#ffffff',SP.ink,14,235,'center');
    ctx.fillStyle=v==='starry1'?SP.aqua:'#ffd84d';sRound(ctx,x+22,y+186,96,40,12);ctx.fill();ctx.lineWidth=5;ctx.strokeStyle=SP.ink;ctx.stroke();
    outlineText(ctx,'OVR',x+70,y+216,22,SP.ink,0,0,80,'center');
    ctx.fillStyle=SP.ink;sRound(ctx,x+w-118,y+186,96,40,12);ctx.fill();outlineText(ctx,state.position,x+w-70,y+217,24,'#ffffff',0,0,80,'center');
  }else if(v==='starry2'){
    ctx.fillStyle='#ffffff1f';sRound(ctx,x,y,w,h,30);ctx.fill();ctx.lineWidth=4;ctx.strokeStyle='#ffffffcc';ctx.stroke();
    ctx.save();ctx.shadowColor='#7ff5e3';ctx.shadowBlur=28;outlineText(ctx,ovr,x+w/2,y+160,148,'#ffffff','#1a0a46',10,235,'center');ctx.restore();
    ctx.fillStyle=SP.aqua;sRound(ctx,x+22,y+186,96,40,12);ctx.fill();outlineText(ctx,'OVR',x+70,y+216,22,'#120531',0,0,80,'center');
    ctx.fillStyle=SP.pink;sRound(ctx,x+w-118,y+186,96,40,12);ctx.fill();outlineText(ctx,state.position,x+w-70,y+217,24,'#120531',0,0,80,'center');
  }else{
    ctx.fillStyle='#ffffffa6';sRound(ctx,x,y,w,h,26);ctx.fill();ctx.lineWidth=3;ctx.strokeStyle='#ffffff';ctx.stroke();
    const sh=ctx.createLinearGradient(x,y,x+w,y+h);sh.addColorStop(0,'#ffffff99');sh.addColorStop(.5,'#ffffff00');ctx.fillStyle=sh;sRound(ctx,x,y,w,h,26);ctx.fill();
    outlineText(ctx,ovr,x+w/2,y+158,148,'#2a1470',0,0,235,'center');
    outlineText(ctx,'OVR',x+28,y+218,22,'#8472b8',0,0,90);
    ctx.fillStyle='#2a1470';sRound(ctx,x+w-112,y+186,88,40,12);ctx.fill();outlineText(ctx,state.position,x+w-68,y+217,24,'#fff',0,0,70,'center');
  }
}
function drawStarryFront(ctx,theme){
  const v=(state.collection==='starry5'||state.collection==='starry6'?'starry1':state.collection);ctx.save();
  if(v==='starry1'){ctx.fillStyle='#fff';ctx.globalAlpha=.95;for(const [x,y,r] of [[835,300,22],[858,345,11],[372,520,16],[860,610,18]]){sparklePath(ctx,x,y,r);ctx.fill();}}
  if(v==='starry2'){ctx.fillStyle='#fff';ctx.globalAlpha=.95;for(const [x,y,r] of [[835,290,22],[860,335,10],[380,500,15]]){sparklePath(ctx,x,y,r);ctx.fill();}}
  ctx.restore();
}
function drawStarryFrame(ctx,theme){
  const v=(state.collection==='starry5'||state.collection==='starry6'?'starry1':state.collection);ctx.save();
  if(v==='starry1'||v==='starry3'){ctx.lineWidth=14;ctx.strokeStyle=SP.ink;sRound(ctx,0,0,900,1260,26);ctx.stroke();}
  if(v==='starry2'){ctx.lineWidth=8;ctx.strokeStyle='#ffffff55';sRound(ctx,4,4,892,1252,24);ctx.stroke();}
  // bottom stats: sprinkle of stars on the name band
  ctx.globalAlpha=.5;ctx.fillStyle=v==='starry3'?'#ffd84d':'#ffffff';for(const [x,y,r] of [[800,900,10],[840,935,6],[760,945,5]]){sparklePath(ctx,x,y,r);ctx.fill();}
  ctx.restore();
}
