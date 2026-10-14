'use strict';
/* PROMO: partner cards for bloggers. A coupon over the photo (notches, perforation) with the
   blogger's handle (the «Блогер» field), magenta / cyan glow with halftone dots, PROMO header. */
const PR={mag:'#ff2d87',cyan:'#2de2ff',ink:'#ffffff',deep:'#14051f',paper:'#fff3f9'};
Object.assign(collections,{
  promo1:{name:'Promo · Coupon',fileTag:'Promo',label:'PROMO',issue:'PARTNER EDITION',eyebrow:'PROMO · PARTNER EDITION',title:'Код от блогера.',hint:'Партнёрская карта: купон с ником блогера, неоновое свечение и точки. Поле «Блогер» — ник, например @hockeyblog.',surfaceA:'#2a0b3d',surfaceB:'#09030f',ink:'#ffffff',muted:'#c9a8dc',band:'#0b0412',plate:'#000',stats:'#0f0618',statInk:'#ffffff',dark:true,accentA:PR.mag,accentB:PR.cyan,numInk:'#ffffff10'},
  promo2:{name:'Promo · Live',fileTag:'PromoLive',label:'PROMO',issue:'LIVE',eyebrow:'PROMO · LIVE STREAM',title:'В эфире.',hint:'Карта как кадр стрима: красный LIVE, полоса просмотра, кнопка «Подписаться» с ником блогера. Поле «Блогер» — ник.',surfaceA:'#1a1a1d',surfaceB:'#050506',ink:'#ffffff',muted:'#a1a1aa',band:'#0a0a0b',plate:'#000',stats:'#0f0f11',statInk:'#ffffff',dark:true,accentA:'#ff1e2d',accentB:'#ffffff',numInk:'#ffffff0d'},
  promo3:{name:'Promo · Sticker',fileTag:'PromoSticker',label:'PROMO',issue:'STICKER PACK',eyebrow:'PROMO · STICKER PACK',title:'Наклей себе.',hint:'Яркий стикерпак: жёлтый фон, толстая чёрная обводка, звезда «PROMO!» и ник блогера на скотче. Поле «Блогер» — ник.',surfaceA:'#ffe600',surfaceB:'#ffc400',ink:'#111111',muted:'#3a3300',band:'#111111',plate:'#fff',stats:'#ffe600',statInk:'#111111',dark:false,accentA:'#111111',accentB:'#ff3d7f',numInk:'#11111114'},
  promo4:{name:'Promo · Golden Ticket',fileTag:'PromoTicket',label:'PROMO',issue:'GOLDEN TICKET',eyebrow:'PROMO · GOLDEN TICKET',title:'Золотой билет.',hint:'Золотой билет: фольга, гильош, серийный номер и штрихкод с ником блогера, «ADMIT ONE». Поле «Блогер» — ник.',surfaceA:'#3a2a08',surfaceB:'#120c02',ink:'#fff3c4',muted:'#c8ab62',band:'#120c02',plate:'#000',stats:'#1a1204',statInk:'#ffe9a8',dark:true,accentA:'#f5c542',accentB:'#fff3c4',numInk:'#f5c5421a'},
  promo5:{name:'Promo · Post',fileTag:'PromoPost',label:'PROMO',issue:'SPONSORED',eyebrow:'PROMO · SPONSORED POST',title:'Пост блогера.',hint:'Карта как пост в соцсети: аватар, ник с галочкой, лайки и комментарии, пометка «Партнёрский пост». Поле «Блогер» — ник.',surfaceA:'#f4f7fb',surfaceB:'#e4ebf4',ink:'#0f1419',muted:'#536471',band:'#0f1419',plate:'#ffffff',stats:'#f7f9fa',statInk:'#0f1419',dark:false,accentA:'#1d9bf0',accentB:'#f91880',numInk:'#0f141912'},
});
const prHandle=()=>{const h=(state.editionLabel.trim()||'@BLOGGER').toUpperCase();return h.startsWith('@')?h:'@'+h;};
// Halftone dots that fade from the top right corner.
function prDots(ctx,color){ctx.save();ctx.fillStyle=color;
  for(let y=110;y<850;y+=22)for(let x=10;x<900;x+=22){const d=Math.hypot(900-x,95-y)/900,r=Math.max(0,5.2*(1-d*1.25));if(r>.4){ctx.beginPath();ctx.arc(x+(y/22%2)*11,y,r,0,Math.PI*2);ctx.fill();}}
  ctx.restore();}
function drawPromoMotif(ctx,theme){
  ctx.save();
  const g1=ctx.createRadialGradient(640,420,40,640,420,520);g1.addColorStop(0,'#ff2d8766');g1.addColorStop(1,'#ff2d8700');ctx.fillStyle=g1;ctx.fillRect(0,95,900,765);
  const g2=ctx.createRadialGradient(120,760,20,120,760,460);g2.addColorStop(0,'#2de2ff40');g2.addColorStop(1,'#2de2ff00');ctx.fillStyle=g2;ctx.fillRect(0,95,900,765);
  prDots(ctx,'#ff2d8755');
  // light streaks across the art
  ctx.globalAlpha=.5;ctx.lineCap='round';
  [[ -40,640,520,120,10,PR.cyan],[60,780,700,200,4,'#ffffff'],[300,860,920,330,7,PR.mag]].forEach(([x1,y1,x2,y2,w,c])=>{ctx.strokeStyle=c;ctx.lineWidth=w;ctx.beginPath();ctx.moveTo(x1,y1);ctx.lineTo(x2,y2);ctx.stroke();});
  ctx.globalAlpha=1;
  // huge outlined PROMO down the right edge
  ctx.save();ctx.translate(842,480);ctx.rotate(Math.PI/2);ctx.font='900 132px Termina, "Arial Black", Arial, sans-serif';ctx.textAlign='center';ctx.lineWidth=3;ctx.strokeStyle='#ffffff26';ctx.strokeText('PROMO',0,0);ctx.restore();
  ctx.restore();
}
function drawPromoHeader(ctx,theme){
  const g=ctx.createLinearGradient(0,0,900,0);g.addColorStop(0,PR.mag);g.addColorStop(1,'#7b2dff');ctx.fillStyle=g;ctx.fillRect(0,0,900,95);
  ctx.fillStyle='#ffffff22';for(let x=-40;x<900;x+=34){ctx.beginPath();ctx.moveTo(x,95);ctx.lineTo(x+20,95);ctx.lineTo(x+60,0);ctx.lineTo(x+40,0);ctx.closePath();ctx.fill();}
  drawText(ctx,'PROMO',40,64,44,'#ffffff',300);
  roundRect(ctx,612,28,248,40,20,PR.deep);drawText(ctx,'PARTNER EDITION',736,56,17,PR.cyan,220,'Termina','center');
}
function drawPromoPlate(ctx,theme,level){
  const x=35,y=112,w=270,h=250;ctx.save();
  ctx.shadowColor='#ff2d8799';ctx.shadowBlur=26;roundRect(ctx,x,y,w,h,18,'#0b0412e6');ctx.shadowColor='transparent';
  const g=ctx.createLinearGradient(x,y,x+w,y+h);g.addColorStop(0,PR.mag);g.addColorStop(1,PR.cyan);ctx.strokeStyle=g;ctx.lineWidth=4;sRound(ctx,x,y,w,h,18);ctx.stroke();
  drawText(ctx,String(state.baseOvr+level),x+28,y+160,148,'#ffffff',225);
  drawText(ctx,'OVR',x+32,y+216,22,PR.cyan,90);
  roundRect(ctx,x+w-122,y+184,98,46,23,PR.mag);drawText(ctx,state.position,x+w-73,y+216,23,'#ffffff',80,'Termina','center');
  ctx.restore();
}
// The coupon: notches on both sides, perforation, PROMO stub on the left, blogger on the right.
function drawPromoFront(ctx,theme){
  const x=30,y=698,w=840,h=104,stub=230;ctx.save();
  ctx.shadowColor='#000000aa';ctx.shadowBlur=22;ctx.shadowOffsetY=10;
  ctx.beginPath();ctx.moveTo(x+14,y);ctx.lineTo(x+w-14,y);ctx.quadraticCurveTo(x+w,y,x+w,y+14);ctx.lineTo(x+w,y+h/2-14);ctx.arc(x+w,y+h/2,14,-Math.PI/2,Math.PI/2,true);
  ctx.lineTo(x+w,y+h-14);ctx.quadraticCurveTo(x+w,y+h,x+w-14,y+h);ctx.lineTo(x+14,y+h);ctx.quadraticCurveTo(x,y+h,x,y+h-14);ctx.lineTo(x,y+h/2+14);ctx.arc(x,y+h/2,14,Math.PI/2,-Math.PI/2,true);
  ctx.lineTo(x,y+14);ctx.quadraticCurveTo(x,y,x+14,y);ctx.closePath();ctx.fillStyle=PR.paper;ctx.fill();ctx.shadowColor='transparent';
  ctx.save();ctx.clip();const g=ctx.createLinearGradient(x,0,x+stub,0);g.addColorStop(0,PR.mag);g.addColorStop(1,'#c21fff');ctx.fillStyle=g;ctx.fillRect(x,y,stub,h);ctx.restore();
  ctx.strokeStyle='#14051f55';ctx.lineWidth=3;ctx.setLineDash([8,8]);ctx.beginPath();ctx.moveTo(x+stub,y+8);ctx.lineTo(x+stub,y+h-8);ctx.stroke();ctx.setLineDash([]);
  drawText(ctx,'PROMO',x+stub/2,y+50,34,'#ffffff',190,'Termina','center');drawText(ctx,'CODE INSIDE',x+stub/2,y+80,14,'#ffe1f0',190,'Termina','center');
  drawText(ctx,'PARTNER',x+stub+28,y+38,14,'#a0247a',200);
  drawText(ctx,prHandle(),x+stub+28,y+80,38,PR.deep,w-stub-60);
  ctx.restore();
}
function drawPromoFrame(ctx,theme){
  ctx.save();const g=ctx.createLinearGradient(0,0,900,1260);g.addColorStop(0,PR.mag);g.addColorStop(1,PR.cyan);ctx.strokeStyle=g;ctx.lineWidth=5;sRound(ctx,6,6,888,1248,22);ctx.stroke();ctx.restore();
}

/* ---------- 2: live stream ---------- */
function drawPromo2Motif(ctx,theme){
  ctx.save();const g=ctx.createRadialGradient(560,420,60,560,420,560);g.addColorStop(0,'#ff1e2d33');g.addColorStop(1,'#ff1e2d00');ctx.fillStyle=g;ctx.fillRect(0,95,900,765);
  ctx.strokeStyle='#ffffff10';ctx.lineWidth=1;for(let y=100;y<860;y+=4){ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(900,y);ctx.stroke();}  // scanlines
  // viewfinder corners
  ctx.strokeStyle='#ffffffaa';ctx.lineWidth=5;for(const [x,y,dx,dy] of [[340,120,1,1],[870,120,-1,1],[340,680,1,-1],[870,680,-1,-1]]){ctx.beginPath();ctx.moveTo(x,y+dy*46);ctx.lineTo(x,y);ctx.lineTo(x+dx*46,y);ctx.stroke();}
  ctx.restore();}
function drawPromo2Header(ctx,theme){
  ctx.fillStyle='#0a0a0b';ctx.fillRect(0,0,900,95);
  roundRect(ctx,40,26,132,44,8,'#ff1e2d');ctx.fillStyle='#fff';ctx.beginPath();ctx.arc(66,48,8,0,Math.PI*2);ctx.fill();drawText(ctx,'LIVE',84,60,24,'#ffffff',80);
  drawText(ctx,'PROMO',196,62,34,'#ffffff',240);
  drawText(ctx,'● 12 400 ЗРИТЕЛЕЙ',860,58,17,'#a1a1aa',300,'Arial','right');}
function drawPromo2Plate(ctx,theme,level){
  const x=35,y=112,w=270,h=250;ctx.save();roundRect(ctx,x,y,w,h,14,'#000000d0');ctx.fillStyle='#ff1e2d';ctx.fillRect(x,y+h-8,w,8);
  drawText(ctx,String(state.baseOvr+level),x+28,y+160,148,'#ffffff',225);drawText(ctx,'OVR',x+32,y+212,22,'#ff1e2d',90);
  roundRect(ctx,x+w-120,y+180,96,44,8,'#ffffff');drawText(ctx,state.position,x+w-72,y+211,23,'#0a0a0b',80,'Termina','center');ctx.restore();}
function drawPromo2Front(ctx,theme){
  const y=700;ctx.save();
  // progress bar of the video
  ctx.fillStyle='#ffffff40';ctx.fillRect(30,y,840,6);ctx.fillStyle='#ff1e2d';ctx.fillRect(30,y,560,6);ctx.beginPath();ctx.arc(590,y+3,11,0,Math.PI*2);ctx.fill();
  drawText(ctx,'14:26 / 21:40',30,y+46,18,'#ffffffcc',220,'Arial');
  // channel row: avatar, handle, subscribe
  ctx.fillStyle='#ff1e2d';ctx.beginPath();ctx.arc(64,y+96,30,0,Math.PI*2);ctx.fill();ctx.fillStyle='#fff';ctx.beginPath();ctx.moveTo(56,y+82);ctx.lineTo(80,y+96);ctx.lineTo(56,y+110);ctx.closePath();ctx.fill();
  drawText(ctx,prHandle(),108,y+106,32,'#ffffff',470);
  roundRect(ctx,640,y+70,230,52,26,'#ffffff');drawText(ctx,'ПОДПИСАТЬСЯ',755,y+104,18,'#0a0a0b',200,'Arial','center');
  ctx.restore();}
function drawPromo2Frame(ctx,theme){ctx.save();ctx.strokeStyle='#ff1e2d';ctx.lineWidth=4;sRound(ctx,6,6,888,1248,22);ctx.stroke();ctx.restore();}
/* ---------- 3: sticker pack ---------- */
function prStar(ctx,x,y,r1,r2,n,fill,stroke){ctx.save();ctx.beginPath();for(let i=0;i<n*2;i++){const r=i%2?r2:r1,a=i/(n*2)*Math.PI*2-Math.PI/2;ctx.lineTo(x+Math.cos(a)*r,y+Math.sin(a)*r);}ctx.closePath();ctx.fillStyle=fill;ctx.fill();ctx.lineWidth=6;ctx.strokeStyle=stroke;ctx.stroke();ctx.restore();}
function drawPromo3Motif(ctx,theme){
  ctx.save();ctx.fillStyle='#ff3d7f';for(let y=120;y<850;y+=40)for(let x=20+(y%80?20:0);x<900;x+=40){ctx.globalAlpha=.16;ctx.beginPath();ctx.arc(x,y,5,0,Math.PI*2);ctx.fill();}
  ctx.globalAlpha=1;
  // big white sticker blob behind the player
  ctx.fillStyle='#ffffff';ctx.strokeStyle='#111';ctx.lineWidth=8;ctx.beginPath();ctx.ellipse(590,430,300,300,0,0,Math.PI*2);ctx.fill();ctx.stroke();
  ctx.fillStyle='#5ad1ff';ctx.beginPath();ctx.ellipse(590,430,260,260,0,0,Math.PI*2);ctx.fill();
  // small stickers: puck, heart
  ctx.save();ctx.translate(810,190);ctx.rotate(.2);roundRect(ctx,-46,-20,92,40,20,'#111');ctx.restore();
  ctx.save();ctx.translate(380,640);ctx.rotate(-.3);ctx.fillStyle='#ff3d7f';ctx.strokeStyle='#111';ctx.lineWidth=6;ctx.beginPath();ctx.moveTo(0,18);ctx.bezierCurveTo(-40,-10,-26,-44,0,-24);ctx.bezierCurveTo(26,-44,40,-10,0,18);ctx.fill();ctx.stroke();ctx.restore();
  ctx.restore();}
function drawPromo3Header(ctx,theme){
  ctx.fillStyle='#111';ctx.fillRect(0,0,900,95);drawText(ctx,'PROMO',40,66,46,'#ffe600',260);
  roundRect(ctx,640,26,220,44,22,'#ff3d7f');drawText(ctx,'STICKER PACK',750,56,18,'#ffffff',200,'Termina','center');}
function drawPromo3Plate(ctx,theme,level){
  const x=35,y=112,w=270,h=250;ctx.save();ctx.translate(x+w/2,y+h/2);ctx.rotate(-.04);ctx.translate(-(x+w/2),-(y+h/2));
  roundRect(ctx,x+8,y+10,w,h,22,'#111');roundRect(ctx,x,y,w,h,22,'#ffffff');ctx.strokeStyle='#111';ctx.lineWidth=6;sRound(ctx,x,y,w,h,22);ctx.stroke();
  drawText(ctx,String(state.baseOvr+level),x+26,y+160,148,'#111',225);drawText(ctx,'OVR',x+30,y+214,22,'#ff3d7f',90);
  roundRect(ctx,x+w-120,y+182,96,46,23,'#111');drawText(ctx,state.position,x+w-72,y+214,23,'#ffe600',80,'Termina','center');ctx.restore();}
function drawPromo3Front(ctx,theme){
  ctx.save();prStar(ctx,780,640,96,66,14,'#ff3d7f','#111');ctx.translate(780,640);ctx.rotate(-.18);drawText(ctx,'PROMO!',0,12,32,'#ffffff',140,'Termina','center');ctx.restore();
  // handle on a strip of tape
  ctx.save();ctx.translate(330,760);ctx.rotate(-.05);ctx.fillStyle='#ffffffe6';ctx.beginPath();ctx.moveTo(-290,-40);for(let i=0;i<=10;i++)ctx.lineTo(-290+i*58,-40+(i%2?-5:5));ctx.lineTo(290,40);for(let i=10;i>=0;i--)ctx.lineTo(-290+i*58,40+(i%2?5:-5));ctx.closePath();ctx.fill();
  drawText(ctx,prHandle(),0,14,40,'#111',540,'Termina','center');ctx.restore();ctx.restore();}
function drawPromo3Frame(ctx,theme){ctx.save();ctx.strokeStyle='#111';ctx.lineWidth=10;sRound(ctx,6,6,888,1248,24);ctx.stroke();ctx.restore();}
/* ---------- 4: golden ticket ---------- */
function prFoil(ctx,x0,y0,x1,y1){const g=ctx.createLinearGradient(x0,y0,x1,y1);['#8a6312','#f5c542','#fff3c4','#d9a12b','#8a6312','#f5c542'].forEach((c,i)=>g.addColorStop(i/5,c));return g;}
function drawPromo4Motif(ctx,theme){
  ctx.save();ctx.strokeStyle='#f5c54224';ctx.lineWidth=1.4;
  for(let k=0;k<26;k++){ctx.beginPath();for(let x=0;x<=900;x+=10)ctx.lineTo(x,110+k*29+Math.sin(x/34+k*.7)*9);ctx.stroke();}
  for(let i=0;i<18;i++){ctx.beginPath();ctx.arc(600,440,40+i*18,0,Math.PI*2);ctx.stroke();}
  ctx.restore();}
function drawPromo4Header(ctx,theme){
  ctx.fillStyle=prFoil(ctx,0,0,900,95);ctx.fillRect(0,0,900,95);ctx.fillStyle='#120c02';ctx.fillRect(0,88,900,7);
  drawText(ctx,'GOLDEN TICKET',40,62,36,'#3a2a08',460);drawText(ctx,'№ 000 '+String((state.number||0)).padStart(3,'0'),860,60,20,'#3a2a08',220,'Termina','right');}
function drawPromo4Plate(ctx,theme,level){
  const x=35,y=112,w=270,h=250;ctx.save();roundRect(ctx,x,y,w,h,10,'#120c02e6');ctx.strokeStyle=prFoil(ctx,x,y,x+w,y+h);ctx.lineWidth=5;ctx.strokeRect(x+6,y+6,w-12,h-12);
  ctx.fillStyle=prFoil(ctx,x,y,x+w,y+h);ctx.font='900 148px Termina, "Arial Black", Arial, sans-serif';ctx.fillText(String(state.baseOvr+level),x+28,y+160);
  drawText(ctx,'OVR',x+32,y+214,22,'#f5c542',90);roundRect(ctx,x+w-120,y+182,96,44,6,'#f5c542');drawText(ctx,state.position,x+w-72,y+213,23,'#120c02',80,'Termina','center');ctx.restore();}
function drawPromo4Front(ctx,theme){
  const x=30,y=692,w=840,h=118;ctx.save();ctx.shadowColor='#000000aa';ctx.shadowBlur=20;ctx.shadowOffsetY=8;
  ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x+w,y);ctx.lineTo(x+w,y+h);ctx.lineTo(x,y+h);ctx.closePath();ctx.fillStyle=prFoil(ctx,x,y,x+w,y+h);ctx.fill();ctx.shadowColor='transparent';
  ctx.fillStyle='#120c02';for(const cx of [x,x+w])for(let cy=y+12;cy<y+h;cy+=24){ctx.beginPath();ctx.arc(cx,cy,7,0,Math.PI*2);ctx.fill();}
  drawText(ctx,'ADMIT ONE',x+36,y+44,16,'#3a2a08',200);drawText(ctx,prHandle(),x+36,y+90,38,'#120c02',470);
  // barcode
  const r=sRand(prHandle().length*97);let bx=x+w-250;ctx.fillStyle='#120c02';while(bx<x+w-36){const bw=2+Math.floor(r()*4);ctx.fillRect(bx,y+22,bw,62);bx+=bw+2+Math.floor(r()*3);}
  drawText(ctx,'PROMO · 26/27',x+w-143,y+104,12,'#3a2a08',214,'Termina','center');ctx.restore();}
function drawPromo4Frame(ctx,theme){ctx.save();ctx.strokeStyle=prFoil(ctx,0,0,900,1260);ctx.lineWidth=7;sRound(ctx,6,6,888,1248,22);ctx.stroke();ctx.restore();}
/* ---------- 5: social post ---------- */
function prVerified(ctx,x,y,r){ctx.save();prStar(ctx,x,y,r,r*.82,12,'#1d9bf0','#1d9bf0');ctx.strokeStyle='#fff';ctx.lineWidth=r*.28;ctx.lineCap='round';ctx.lineJoin='round';ctx.beginPath();ctx.moveTo(x-r*.42,y);ctx.lineTo(x-r*.1,y+r*.32);ctx.lineTo(x+r*.45,y-r*.3);ctx.stroke();ctx.restore();}
function drawPromo5Motif(ctx,theme){
  ctx.save();roundRect(ctx,20,104,860,740,26,'#ffffff');ctx.strokeStyle='#d6dfe8';ctx.lineWidth=2;sRound(ctx,20,104,860,740,26);ctx.stroke();
  // media area with a soft sky gradient behind the player
  const g=ctx.createLinearGradient(0,380,0,840);g.addColorStop(0,'#e8f4ff');g.addColorStop(1,'#cfe6fb');ctx.fillStyle=g;ctx.fillRect(330,120,540,590);
  ctx.restore();}
function drawPromo5Header(ctx,theme){
  ctx.fillStyle='#ffffff';ctx.fillRect(0,0,900,95);ctx.fillStyle='#e4ebf4';ctx.fillRect(0,93,900,2);
  drawText(ctx,'PROMO',40,62,34,'#0f1419',240);roundRect(ctx,620,28,240,40,20,'#e8f5fe');drawText(ctx,'ПАРТНЁРСКИЙ ПОСТ',740,55,15,'#1d9bf0',220,'Arial','center');}
function drawPromo5Plate(ctx,theme,level){
  const x=35,y=112,w=270,h=250;ctx.save();roundRect(ctx,x,y,w,h,22,'#0f1419');
  drawText(ctx,String(state.baseOvr+level),x+28,y+160,148,'#ffffff',225);drawText(ctx,'OVR',x+32,y+214,22,'#1d9bf0',90);
  roundRect(ctx,x+w-120,y+182,96,44,22,'#1d9bf0');drawText(ctx,state.position,x+w-72,y+213,23,'#ffffff',80,'Termina','center');ctx.restore();}
function drawPromo5Front(ctx,theme){
  const x=30,y=700,w=840,h=134;ctx.save();ctx.fillStyle='#ffffff';ctx.fillRect(x,y,w,h);ctx.fillStyle='#e4ebf4';ctx.fillRect(x,y,w,2);
  const g=ctx.createLinearGradient(x+20,y+20,x+90,y+90);g.addColorStop(0,'#f91880');g.addColorStop(1,'#ffb000');ctx.fillStyle=g;ctx.beginPath();ctx.arc(x+58,y+52,32,0,Math.PI*2);ctx.fill();
  ctx.fillStyle='#fff';ctx.beginPath();ctx.arc(x+58,y+52,26,0,Math.PI*2);ctx.fill();drawText(ctx,prHandle().slice(1,2),x+58,y+63,28,'#0f1419',40,'Termina','center');
  ctx.font='900 30px Termina, "Arial Black", Arial, sans-serif';const hw=Math.min(560,ctx.measureText(prHandle()).width);drawText(ctx,prHandle(),x+108,y+62,30,'#0f1419',560);prVerified(ctx,x+108+hw+22,y+52,15);
  // actions: heart, comment, share
  ctx.fillStyle='#f91880';ctx.beginPath();const hx=x+112,hy=y+104;ctx.moveTo(hx,hy+10);ctx.bezierCurveTo(hx-18,hy-4,hx-10,hy-18,hx,hy-8);ctx.bezierCurveTo(hx+10,hy-18,hx+18,hy-4,hx,hy+10);ctx.fill();
  drawText(ctx,'24,8 тыс.',x+134,y+112,18,'#536471',150,'Arial');
  ctx.strokeStyle='#536471';ctx.lineWidth=2.5;sRound(ctx,x+290,y+92,26,20,8);ctx.stroke();drawText(ctx,'1 312',x+326,y+112,18,'#536471',120,'Arial');
  drawText(ctx,'#FACEOFF  #промо',x+w-24,y+112,18,'#1d9bf0',300,'Arial','right');
  ctx.restore();}
function drawPromo5Frame(ctx,theme){ctx.save();ctx.strokeStyle='#1d9bf0';ctx.lineWidth=4;sRound(ctx,6,6,888,1248,22);ctx.stroke();ctx.restore();}
const PROMO_KITS={
  promo1:{motif:drawPromoMotif,header:drawPromoHeader,front:drawPromoFront,plate:drawPromoPlate,frame:drawPromoFrame},
  promo2:{motif:drawPromo2Motif,header:drawPromo2Header,front:drawPromo2Front,plate:drawPromo2Plate,frame:drawPromo2Frame},
  promo3:{motif:drawPromo3Motif,header:drawPromo3Header,front:drawPromo3Front,plate:drawPromo3Plate,frame:drawPromo3Frame},
  promo4:{motif:drawPromo4Motif,header:drawPromo4Header,front:drawPromo4Front,plate:drawPromo4Plate,frame:drawPromo4Frame},
  promo5:{motif:drawPromo5Motif,header:drawPromo5Header,front:drawPromo5Front,plate:drawPromo5Plate,frame:drawPromo5Frame},
};
