'use strict';
/* PINK ELITE: the card of the community elite — the players who put the pink avatar on.
   Three looks: «Duotone» (the whole art turned pink, like the avatar itself, ELITE type
   behind), «Avatar» (a big round pink avatar behind the player, the verified tick, chat
   bubbles and hearts) and «Members Club» (black and neon pink, MEMBERS ONLY, a member pass
   with a barcode). The «Участник» field (editionLabel) is the member's nick on the pill. */
const PINK_STYLES={
  pink1:{name:'Pink Elite · Duotone',deep:'#2a0618',a:'#ff4fa3',b:'#ffd1e8',ink:'#2a0618',title:'Розовая ава.',hint:'Весь арт в розовом дуотоне, как сама ава: игрок и фон одним цветом, огромное ELITE за спиной, зерно.'},
  pink2:{name:'Pink Elite · Avatar',deep:'#3a0a24',a:'#ff5fae',b:'#ffe3f1',ink:'#3a0a24',title:'Ава в круге.',hint:'Огромная круглая розовая ава за игроком, галочка верификации, пузыри чата и сердечки; игрок выходит из круга.'},
  pink3:{name:'Pink Elite · Members Club',deep:'#08040a',a:'#ff2e93',b:'#ffb3d9',ink:'#08040a',title:'Только для своих.',hint:'Чёрное с неоновым розовым: MEMBERS ONLY, клубный пропуск со штрихкодом и номером участника, искры.'},
};
for(const [key,s] of Object.entries(PINK_STYLES)){
  collections[key]={name:s.name,fileTag:'PinkElite',label:'FACEOFF ELITE',issue:'COMMUNITY',eyebrow:s.name.toUpperCase(),title:s.title,
    hint:s.hint+' Карта элиты комьюнити — тем, кто поставил розовую аву. Поле «Участник» — ник на плашке.',surfaceA:s.deep,surfaceB:s.deep,ink:'#ffffff',muted:'#f2c6dc',band:s.deep,plate:'#000',stats:s.deep,statInk:'#ffffff',dark:true,accentA:s.a,accentB:s.b,numInk:'#ffffff10'};
}
const pinkS=()=>PINK_STYLES[state.collection]||PINK_STYLES.pink1;
const pinkMember=()=>(state.editionLabel.trim()||'COMMUNITY ELITE').toUpperCase();
const pkFont=size=>`900 ${size}px Termina, "Arial Black", Arial, sans-serif`;
function pkGlow(ctx,x,y,r,color){const g=ctx.createRadialGradient(x,y,0,x,y,r);g.addColorStop(0,color);g.addColorStop(1,color.slice(0,7)+'00');ctx.fillStyle=g;ctx.fillRect(x-r,y-r,r*2,r*2);}
function pkHeart(ctx,x,y,s,fill){ctx.save();ctx.translate(x,y);ctx.scale(s,s);ctx.fillStyle=fill;ctx.beginPath();ctx.moveTo(0,12);ctx.bezierCurveTo(-26,-6,-14,-30,0,-16);ctx.bezierCurveTo(14,-30,26,-6,0,12);ctx.fill();ctx.restore();}
// A four-point sparkle.
function pkSpark(ctx,x,y,r,fill){ctx.save();ctx.fillStyle=fill;ctx.beginPath();ctx.moveTo(x,y-r);ctx.quadraticCurveTo(x,y,x+r,y);ctx.quadraticCurveTo(x,y,x,y+r);ctx.quadraticCurveTo(x,y,x-r,y);ctx.quadraticCurveTo(x,y,x,y-r);ctx.fill();ctx.restore();}
// The verified badge: a scalloped disc with a tick.
function pkVerified(ctx,x,y,r,fill,tick){ctx.save();ctx.fillStyle=fill;ctx.beginPath();for(let k=0;k<=24;k++){const a=k/24*Math.PI*2,rr=k%2?r*.86:r;k?ctx.lineTo(x+Math.cos(a)*rr,y+Math.sin(a)*rr):ctx.moveTo(x+rr,y);}ctx.closePath();ctx.fill();
  ctx.strokeStyle=tick;ctx.lineWidth=r*.2;ctx.lineCap='round';ctx.lineJoin='round';ctx.beginPath();ctx.moveTo(x-r*.38,y+r*.02);ctx.lineTo(x-r*.1,y+r*.3);ctx.lineTo(x+r*.42,y-r*.28);ctx.stroke();ctx.restore();}
// A chat bubble with a tail and three dots or a short text.
function pkBubble(ctx,x,y,w,h,fill,ink,text){ctx.save();roundRect(ctx,x,y,w,h,h/2,fill);ctx.beginPath();ctx.moveTo(x+18,y+h-6);ctx.lineTo(x+6,y+h+14);ctx.lineTo(x+36,y+h-4);ctx.fillStyle=fill;ctx.fill();
  if(text)drawText(ctx,text,x+w/2,y+h/2+9,24,ink,w-24,'Termina','center');else{ctx.fillStyle=ink;for(let k=-1;k<=1;k++){ctx.beginPath();ctx.arc(x+w/2+k*20,y+h/2,6,0,Math.PI*2);ctx.fill();}}ctx.restore();}
function pkGrain(ctx,seed,n,color,alpha){const r=sRand(seed);ctx.save();ctx.fillStyle=color;for(let i=0;i<n;i++){ctx.globalAlpha=r()*alpha;ctx.fillRect(r()*900,95+r()*770,2,2);}ctx.restore();}

function drawPinkMotif(ctx){
  const s=pinkS(),r=sRand(77);ctx.save();ctx.beginPath();ctx.rect(0,95,900,770);ctx.clip();
  if(state.collection==='pink1'){
    const g=ctx.createLinearGradient(0,95,0,865);g.addColorStop(0,'#ff8cc4');g.addColorStop(1,'#c2186b');ctx.fillStyle=g;ctx.fillRect(0,95,900,770);
    pkGlow(ctx,600,380,420,'#ffe3f1aa');
    ctx.font=pkFont(170);ctx.textAlign='left';ctx.globalAlpha=.16;ctx.fillStyle='#ffffff';ctx.fillText('ELITE',330,300);ctx.fillText('ELITE',300,470);ctx.fillText('ELITE',330,640);ctx.globalAlpha=1;
  }else if(state.collection==='pink2'){
    const g=ctx.createLinearGradient(0,95,0,865);g.addColorStop(0,'#ffe9f4');g.addColorStop(1,'#ffc2df');ctx.fillStyle=g;ctx.fillRect(0,95,900,770);
    ctx.globalAlpha=.35;ctx.fillStyle='#ff9ccb';for(let y=120;y<865;y+=36)for(let x=(y/36%2)*18;x<900;x+=36){ctx.beginPath();ctx.arc(x,y,3,0,Math.PI*2);ctx.fill();}ctx.globalAlpha=1;
    const cx=580,cy=430,R=300;const av=ctx.createRadialGradient(cx-80,cy-100,30,cx,cy,R);av.addColorStop(0,'#ff9fd0');av.addColorStop(1,'#e0267f');
    ctx.save();ctx.shadowColor='#c2186b88';ctx.shadowBlur=40;ctx.fillStyle=av;ctx.beginPath();ctx.arc(cx,cy,R,0,Math.PI*2);ctx.fill();ctx.restore();
    ctx.strokeStyle='#ffffff';ctx.lineWidth=12;ctx.beginPath();ctx.arc(cx,cy,R+14,0,Math.PI*2);ctx.stroke();
    ctx.strokeStyle=s.a;ctx.lineWidth=6;ctx.setLineDash([2,16]);ctx.lineCap='round';ctx.beginPath();ctx.arc(cx,cy,R+38,0,Math.PI*2);ctx.stroke();ctx.setLineDash([]);
    pkBubble(ctx,360,150,150,64,'#ffffff',s.a,'+ELITE');pkBubble(ctx,720,640,120,56,'#ffffff',s.a,null);
    for(const [x,y,z] of [[400,560,1.3],[820,200,1.6],[860,520,1],[360,330,.8]])pkHeart(ctx,x,y,z,'#ff4fa3');
  }else{
    ctx.fillStyle=s.deep;ctx.fillRect(0,95,900,770);
    ctx.save();ctx.globalAlpha=.16;ctx.fillStyle=s.a;for(let k=-6;k<14;k++){ctx.beginPath();ctx.moveTo(k*90,865);ctx.lineTo(k*90+45,865);ctx.lineTo(k*90+545,95);ctx.lineTo(k*90+500,95);ctx.closePath();ctx.fill();}ctx.restore();
    pkGlow(ctx,600,420,400,'#ff2e9355');
    ctx.save();ctx.shadowColor=s.a;ctx.shadowBlur=24;ctx.strokeStyle=s.a;ctx.lineWidth=6;sRound(ctx,345,150,500,560,36);ctx.stroke();
    ctx.textAlign='left';drawText(ctx,'MEMBERS ONLY',595,212,44,s.b,440,'Termina','center');ctx.restore();
    for(let i=0;i<26;i++)pkSpark(ctx,330+r()*560,110+r()*720,3+r()*9,i%3?'#ffffff':s.a);
  }
  ctx.restore();
}
function drawPinkHeader(ctx){
  const s=pinkS();ctx.fillStyle=state.collection==='pink2'?'#ffffff':'#000000';ctx.fillRect(0,0,900,95);
  const ink=state.collection==='pink2'?s.deep:'#ffffff';pkHeart(ctx,66,52,1.5,s.a);
  drawText(ctx,'FACEOFF ELITE',108,64,32,ink,420);
  roundRect(ctx,680,27,180,42,21,s.a);drawText(ctx,'COMMUNITY',770,57,18,'#ffffff',160,'Termina','center');
  const g=ctx.createLinearGradient(0,0,900,0);g.addColorStop(0,s.a);g.addColorStop(1,s.b);ctx.fillStyle=g;ctx.fillRect(0,91,900,4);
}
function drawPinkPlate(ctx,theme,level){
  const s=pinkS(),x=35,y=112,w=270,h=250,light=state.collection==='pink2';ctx.save();ctx.shadowColor=s.a+'99';ctx.shadowBlur=28;
  roundRect(ctx,x,y,w,h,24,light?'#ffffffee':'#000000e0');ctx.shadowColor='transparent';ctx.strokeStyle=s.a;ctx.lineWidth=5;sRound(ctx,x,y,w,h,24);ctx.stroke();
  pkHeart(ctx,x+w-46,y+50,1.4,s.a);
  drawText(ctx,String(state.baseOvr+level),x+26,y+160,148,light?s.a:s.b,225);drawText(ctx,'OVR',x+30,y+214,22,light?s.deep:s.a,90);
  roundRect(ctx,x+w-120,y+182,96,46,23,s.a);drawText(ctx,state.position,x+w-72,y+214,23,'#ffffff',80,'Termina','center');ctx.restore();
}
// In front of the player: the duotone of the art (pink1), the verified tick (pink2), the pass (pink3), then the member pill.
function drawPinkFront(ctx){
  const s=pinkS();ctx.save();
  if(state.collection==='pink1'){
    ctx.save();ctx.beginPath();ctx.rect(15,95,870,770);ctx.clip();
    ctx.globalCompositeOperation='color';ctx.fillStyle='#ff3d97';ctx.fillRect(0,95,900,770);
    ctx.globalCompositeOperation='soft-light';ctx.fillStyle='#ffb3d6';ctx.fillRect(0,95,900,770);ctx.restore();
    pkGrain(ctx,9,2600,'#ffffff',.22);
  }else if(state.collection==='pink2'){
    pkVerified(ctx,815,190,46,'#2aa3ff','#ffffff');
  }else{
    ctx.save();ctx.translate(690,690);ctx.rotate(-.06);ctx.shadowColor='#000000aa';ctx.shadowBlur=20;roundRect(ctx,-170,-40,340,80,12,s.a);ctx.shadowColor='transparent';
    const n=Number(state.number)>0?String(state.number).padStart(3,'0'):'001';drawText(ctx,'MEMBER Nº '+n,-150,-6,18,'#ffffff',200);
    ctx.fillStyle='#ffffff';const rb=sRand(Number(state.number)||1);let bx=-150;while(bx<150){const bw=1+Math.floor(rb()*4);ctx.fillRect(bx,6,bw,22);bx+=bw+1+Math.floor(rb()*3);}ctx.restore();
  }
  const y=744,h=64,text=pinkMember();ctx.font=pkFont(28);const tw=Math.min(560,ctx.measureText(text).width),w=tw+120,x=450-w/2;
  ctx.shadowColor='#00000066';ctx.shadowBlur=18;ctx.shadowOffsetY=6;roundRect(ctx,x,y,w,h,h/2,state.collection==='pink3'?'#ffffff':s.a);ctx.shadowColor='transparent';
  pkHeart(ctx,x+42,y+h/2+2,1.1,state.collection==='pink3'?s.a:'#ffffff');drawText(ctx,text,x+72,y+h/2+11,28,state.collection==='pink3'?s.deep:'#ffffff',560);
  ctx.restore();
}
function drawPinkFrame(ctx){
  const s=pinkS();ctx.save();const g=ctx.createLinearGradient(0,0,900,1260);g.addColorStop(0,s.b);g.addColorStop(.5,s.a);g.addColorStop(1,s.b);
  ctx.shadowColor=s.a;ctx.shadowBlur=18;ctx.strokeStyle=g;ctx.lineWidth=10;sRound(ctx,5,5,890,1250,24);ctx.stroke();ctx.restore();
}
