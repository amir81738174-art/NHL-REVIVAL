'use strict';
/* TRANSFERS: the card is cut diagonally. The old club (the «Прежний клуб» field) in grey with
   its name crossed out, the new club (the club field) in the club colour, a lime seam and arrow
   between them, «NEW SIGNING» in the header. */
Object.assign(collections,{
  trf1:{name:'Transfers · Window 26/27',fileTag:'Transfers',label:'TRANSFERS',issue:'WINDOW 26/27',eyebrow:'TRANSFERS · NEW SIGNING',title:'Было — стало.',hint:'Карта разрезана по диагонали: прежний клуб серым, новый — цветом клуба, неоновая стрелка между ними. Поле «Прежний клуб» — откуда перешёл игрок.',surfaceA:'#111317',surfaceB:'#050608',ink:'#ffffff',muted:'#8a909c',band:'#050608',plate:'#000',stats:'#0c0d10',statInk:'#ffffff',dark:true,accentA:'#c6ff00',accentB:'#ffffff',numInk:'#ffffff10'},
});
const trFrom=()=>(state.editionLabel.trim()||'FREE AGENT').toUpperCase();
const trTo=()=>(state.club.trim()||'NEW CLUB').toUpperCase();
const TR3={lime:'#c6ff00',grey:'#262a31'};
function trGhost(ctx,text,x,y,size,color){ctx.save();ctx.translate(x,y);ctx.rotate(-Math.PI/2);ctx.font=`900 ${size}px Termina, "Arial Black", Arial, sans-serif`;ctx.textAlign='center';ctx.lineWidth=3;ctx.strokeStyle=color;
  let t=text;while(ctx.measureText(t).width>740&&size>40){size-=6;ctx.font=`900 ${size}px Termina, "Arial Black", Arial, sans-serif`;}ctx.strokeText(t,0,0);ctx.restore();}
function drawTrfMotif(ctx,theme){
  ctx.save();ctx.beginPath();ctx.moveTo(0,95);ctx.lineTo(560,95);ctx.lineTo(340,860);ctx.lineTo(0,860);ctx.closePath();ctx.fillStyle=TR3.grey;ctx.fill();
  ctx.save();ctx.clip();trGhost(ctx,trFrom(),150,480,130,'#ffffff1c');ctx.restore();
  ctx.beginPath();ctx.moveTo(560,95);ctx.lineTo(900,95);ctx.lineTo(900,860);ctx.lineTo(340,860);ctx.closePath();
  const g=ctx.createLinearGradient(900,95,340,860);g.addColorStop(0,state.accent);g.addColorStop(1,state.accent+'55');ctx.fillStyle=g;ctx.fill();
  ctx.save();ctx.clip();trGhost(ctx,trTo(),820,480,130,'#ffffff30');ctx.restore();
  ctx.fillStyle=TR3.lime;ctx.beginPath();ctx.moveTo(548,95);ctx.lineTo(578,95);ctx.lineTo(358,860);ctx.lineTo(328,860);ctx.closePath();ctx.fill();
  ctx.fillStyle='#ffffff';ctx.beginPath();ctx.moveTo(594,95);ctx.lineTo(600,95);ctx.lineTo(380,860);ctx.lineTo(374,860);ctx.closePath();ctx.fill();
  ctx.restore();}
function drawTrfHeader(ctx,theme){
  ctx.fillStyle='#000';ctx.fillRect(0,0,900,95);drawText(ctx,'TRANSFER',40,64,42,'#ffffff',400);
  roundRect(ctx,620,28,240,44,22,TR3.lime);drawText(ctx,'NEW SIGNING',740,59,20,'#000',210,'Termina','center');}
function drawTrfPlate(ctx,theme,level){
  const x=35,y=112,w=270,h=250;ctx.save();roundRect(ctx,x,y,w,h,14,'#000000e0');ctx.fillStyle=TR3.lime;ctx.fillRect(x,y+20,8,h-40);
  drawText(ctx,String(state.baseOvr+level),x+30,y+160,148,'#ffffff',225);drawText(ctx,'OVR',x+34,y+214,22,TR3.lime,90);
  roundRect(ctx,x+w-120,y+184,96,46,23,TR3.lime);drawText(ctx,state.position,x+w-72,y+216,23,'#000',80,'Termina','center');ctx.restore();}
function drawTrfFront(ctx,theme){
  const y=712;ctx.save();ctx.shadowColor='#000000aa';ctx.shadowBlur=20;ctx.shadowOffsetY=8;
  roundRect(ctx,30,y,360,84,42,'#2d3139');roundRect(ctx,510,y,360,84,42,state.accent);ctx.shadowColor='transparent';
  drawText(ctx,trFrom(),210,y+53,26,'#9aa1ad',290,'Termina','center');ctx.fillStyle='#9aa1adcc';ctx.fillRect(66,y+42,288,4);
  ctx.strokeStyle=TR3.lime;ctx.lineWidth=4;sRound(ctx,510,y,360,84,42);ctx.stroke();drawText(ctx,trTo(),690,y+53,26,'#ffffff',300,'Termina','center');
  ctx.fillStyle=TR3.lime;ctx.beginPath();ctx.arc(450,y+42,40,0,Math.PI*2);ctx.fill();
  ctx.fillStyle='#000';ctx.beginPath();ctx.moveTo(428,y+34);ctx.lineTo(452,y+34);ctx.lineTo(452,y+22);ctx.lineTo(474,y+42);ctx.lineTo(452,y+62);ctx.lineTo(452,y+50);ctx.lineTo(428,y+50);ctx.closePath();ctx.fill();
  ctx.restore();}
function drawTrfFrame(ctx,theme){ctx.save();ctx.strokeStyle=TR3.lime;ctx.lineWidth=4;sRound(ctx,6,6,888,1248,22);ctx.stroke();ctx.restore();}
