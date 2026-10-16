'use strict';
/* CREATORS: the exclusive card of an official FACEOFF creator. Minimal green: one flat field,
   a thin ring and the creator mark behind the player, a white OVR plate, the creator's handle
   on a white pill. The «Креатор» field (editionLabel) is the handle. */
Object.assign(collections,{
  cr1:{name:'Creators · Green',fileTag:'Creators',label:'CREATOR',issue:'OFFICIAL',eyebrow:'CREATORS · OFFICIAL',title:'Карта креатора.',hint:'Минимализм в зелёном: ровное поле, тонкое кольцо и знак креатора за игроком, белая плашка OVR. Поле «Креатор» — ник автора.',surfaceA:'#0f3d28',surfaceB:'#0a2c1d',ink:'#ffffff',muted:'#8fc2a5',band:'#06190f',plate:'#ffffff',stats:'#0a2619',statInk:'#ffffff',dark:true,accentA:'#4ade80',accentB:'#22c55e',numInk:'#ffffff0d'},
});
const CR={field:'#0f3d28',deep:'#06190f',lime:'#4ade80',ink:'#ffffff'};
const crHandle=()=>{const h=(state.editionLabel.trim()||'@CREATOR').toUpperCase();return h.startsWith('@')?h:'@'+h;};
// The creator mark: a ring (a puck seen from above) with a play triangle — «the one who shows the game».
function crMark(ctx,cx,cy,r,ring,fill,lw){
  ctx.save();ctx.lineWidth=lw||Math.max(2,r*.16);ctx.strokeStyle=ring;ctx.beginPath();ctx.arc(cx,cy,r,0,Math.PI*2);ctx.stroke();
  const t=r*.52;ctx.fillStyle=fill;ctx.beginPath();ctx.moveTo(cx-t*.62,cy-t);ctx.lineTo(cx+t*1.02,cy);ctx.lineTo(cx-t*.62,cy+t);ctx.closePath();ctx.lineJoin='round';ctx.lineWidth=r*.1;ctx.strokeStyle=fill;ctx.stroke();ctx.fill();ctx.restore();}
function drawCrMotif(ctx){
  ctx.save();ctx.fillStyle=CR.field;ctx.fillRect(0,95,900,770);
  ctx.globalAlpha=.09;crMark(ctx,620,430,300,CR.ink,CR.ink,10);ctx.globalAlpha=1;
  ctx.strokeStyle='#ffffff14';ctx.lineWidth=2;ctx.beginPath();ctx.arc(620,430,372,0,Math.PI*2);ctx.stroke();
  ctx.fillStyle=CR.lime;ctx.fillRect(0,95,900,3);ctx.restore();}
function drawCrHeader(ctx){
  ctx.fillStyle=CR.deep;ctx.fillRect(0,0,900,95);crMark(ctx,72,48,26,CR.lime,CR.lime,5);
  drawText(ctx,'CREATOR',116,66,40,CR.ink,360);
  ctx.save();ctx.strokeStyle=CR.lime;ctx.lineWidth=3;sRound(ctx,660,27,200,44,22);ctx.stroke();ctx.restore();
  drawText(ctx,'OFFICIAL',760,58,19,CR.lime,170,'Termina','center');}
function drawCrPlate(ctx,theme,level){
  const x=35,y=112,w=270,h=250;roundRect(ctx,x,y,w,h,22,'#ffffff');
  drawText(ctx,String(state.baseOvr+level),x+26,y+160,148,CR.field,225);drawText(ctx,'OVR',x+30,y+214,22,'#3f8f63',90);
  roundRect(ctx,x+w-120,y+182,96,46,23,CR.field);drawText(ctx,state.position,x+w-72,y+214,23,CR.ink,80,'Termina','center');}
function drawCrFront(ctx){
  ctx.save();ctx.font='900 36px Termina, "Arial Black", Arial, sans-serif';let size=36;const text=crHandle();
  while(ctx.measureText(text).width>560&&size>18){size-=2;ctx.font=`900 ${size}px Termina, "Arial Black", Arial, sans-serif`;}
  const w=ctx.measureText(text).width+150,h=80,x=450-w/2,y=712;
  ctx.shadowColor='#00000066';ctx.shadowBlur=24;ctx.shadowOffsetY=8;roundRect(ctx,x,y,w,h,h/2,'#ffffff');ctx.shadowColor='transparent';
  ctx.fillStyle=CR.field;ctx.beginPath();ctx.arc(x+44,y+h/2,26,0,Math.PI*2);ctx.fill();crMark(ctx,x+44,y+h/2,16,CR.lime,CR.lime,3);
  ctx.restore();drawText(ctx,text,x+84,y+53,size,CR.field,w-110);}
function drawCrFrame(ctx){ctx.save();ctx.strokeStyle=CR.lime;ctx.lineWidth=4;sRound(ctx,6,6,888,1248,22);ctx.stroke();ctx.restore();}
