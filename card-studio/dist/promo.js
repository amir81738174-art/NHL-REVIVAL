'use strict';
/* PROMO: partner cards for bloggers, synthwave sunset: pink-orange sky, striped sun behind the
   player, neon grid. The «Блогер» field (editionLabel) is the blogger's handle on a pill. */
Object.assign(collections,{
  promo1:{name:'Promo · Sunset',fileTag:'Promo',label:'PROMO',issue:'SUNSET DRIVE',eyebrow:'PROMO · SUNSET',title:'Закат на льду.',hint:'Синтвейв: розово-оранжевое небо, полосатое солнце за игроком, неоновая сетка. Поле «Блогер» — ник.',surfaceA:'#ff2bd6',surfaceB:'#ffb13d',ink:'#ffffff',muted:'#ffb3ec',band:'#2b0b5e',plate:'#000',stats:'#3b1280',statInk:'#ffffff',dark:true,accentA:'#ff2bd6',accentB:'#ffd23f',numInk:'#ffffff14'},
});
const prHandle=()=>{const h=(state.editionLabel.trim()||'@BLOGGER').toUpperCase();return h.startsWith('@')?h:'@'+h;};
const ART=[0,95,900,765];  // x, y, w, h of the art area under the header
function prFont(size){return `900 ${size}px Termina, "Arial Black", Arial, sans-serif`;}
// Four-point sparkle.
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

function drawPromoMotif(ctx){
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
function drawPromoHeader(ctx){
  ctx.fillStyle='#14052e';ctx.fillRect(0,0,900,95);const g=ctx.createLinearGradient(40,0,320,0);g.addColorStop(0,'#ffd23f');g.addColorStop(1,'#ff2bd6');
  ctx.font=prFont(50);ctx.fillStyle=g;ctx.shadowColor='#ff2bd6';ctx.shadowBlur=18;ctx.fillText('PROMO',40,68);ctx.shadowColor='transparent';
  roundRect(ctx,610,26,250,44,22,'#ff2bd6');drawText(ctx,'SUNSET DRIVE',735,56,18,'#ffffff',220,'Termina','center');}
function drawPromoPlate(ctx,theme,level){prPlate(ctx,level,{fill:'#14052ee0',border:'#ff2bd6',num:'#ffd23f',ovr:'#ff7af0',posFill:'#ff2bd6',posInk:'#ffffff',glow:'#ff2bd6'});}
function drawPromoFront(ctx){const g=ctx.createLinearGradient(160,0,740,0);g.addColorStop(0,'#ff2bd6');g.addColorStop(1,'#ff8a3d');prPill(ctx,450,752,g,'#ffffff','#ffd23f','#ff2bd6');}
function drawPromoFrame(ctx){const g=ctx.createLinearGradient(0,0,0,1260);g.addColorStop(0,'#ffd23f');g.addColorStop(.5,'#ff2bd6');g.addColorStop(1,'#5a1bd6');prFrame(ctx,g,8);}

const PROMO_KITS={
  promo1:{motif:drawPromoMotif,header:drawPromoHeader,front:drawPromoFront,plate:drawPromoPlate,frame:drawPromoFrame},
};
