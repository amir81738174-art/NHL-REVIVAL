'use strict';
/* TRANSFERS: an airport departures board. Amber split-flap letters on black tiles, the old club
   (the «Прежний клуб» field) on the left, the new club (the club field) on the right, a flight
   path from the grey past to the club colour of the new team. */
const TR={board:'#0b0d11',tile:'#1b1f27',tileD:'#11141a',amber:'#ffb81c',amberD:'#8a5f00',white:'#f4f6fa',grey:'#3a414f',green:'#22c55e'};
Object.assign(collections,{
  trf1:{name:'Transfers · Departures',fileTag:'Transfers',label:'TRANSFERS',issue:'WINDOW 26/27',eyebrow:'TRANSFERS · WINDOW 26/27',title:'Новый клуб — новая глава.',hint:'Табло вылетов: жёлтые буквы на чёрных шторках, из прежнего клуба в новый. Поле «Прежний клуб» — откуда перешёл игрок.',surfaceA:'#161b24',surfaceB:'#06080b',ink:'#ffffff',muted:'#8f98a8',band:'#07090c',plate:'#000',stats:'#0b0d11',statInk:'#ffffff',dark:true,accentA:TR.amber,accentB:'#ffffff',numInk:'#ffffff12'},
  trf2:{name:'Transfers · Contract',fileTag:'TransfersContract',label:'TRANSFERS',issue:'WINDOW 26/27',eyebrow:'TRANSFERS · CONTRACT',title:'Подпись поставлена.',hint:'Трансферный договор: бумага, строки договора, подпись синими чернилами и сургучная печать. Поле «Прежний клуб» — клуб-продавец.',surfaceA:'#f6efdf',surfaceB:'#e6d9bc',ink:'#14213d',muted:'#7a6f5a',band:'#14213d',plate:'#fbf6ea',stats:'#f3ead7',statInk:'#14213d',dark:false,accentA:'#b8892b',accentB:'#9b1c1c',numInk:'#14213d12'},
  trf3:{name:'Transfers · Split',fileTag:'TransfersSplit',label:'TRANSFERS',issue:'WINDOW 26/27',eyebrow:'TRANSFERS · NEW SIGNING',title:'Было — стало.',hint:'Карта разрезана по диагонали: прежний клуб серым, новый — цветом клуба, неоновая стрелка между ними. Поле «Прежний клуб» — откуда перешёл игрок.',surfaceA:'#111317',surfaceB:'#050608',ink:'#ffffff',muted:'#8a909c',band:'#050608',plate:'#000',stats:'#0c0d10',statInk:'#ffffff',dark:true,accentA:'#c6ff00',accentB:'#ffffff',numInk:'#ffffff10'},
  trf4:{name:'Transfers · Passport',fileTag:'TransfersPassport',label:'TRANSFERS',issue:'WINDOW 26/27',eyebrow:'TRANSFERS · PASSPORT',title:'Новая виза.',hint:'Страница паспорта: гильош, штампы «DEPARTED» и «ARRIVED» с клубами, машиночитаемая строка. Поле «Прежний клуб» — откуда перешёл игрок.',surfaceA:'#e3ece6',surfaceB:'#cddbd2',ink:'#3b1220',muted:'#6b7a72',band:'#5b1a2b',plate:'#5b1a2b',stats:'#efe9dc',statInk:'#3b1220',dark:false,accentA:'#c9a24a',accentB:'#5b1a2b',numInk:'#5b1a2b14'},
});
const trFrom=()=>(state.editionLabel.trim()||'FREE AGENT').toUpperCase();
const trTo=()=>(state.club.trim()||'NEW CLUB').toUpperCase();
/* ---------- shapes ---------- */
// One split-flap tile with a character: dark tile, lighter top half, hinge line in the middle.
function trTile(ctx,x,y,w,h,ch,color,size){
  ctx.save();roundRect(ctx,x,y,w,h,Math.min(6,w*.18),TR.tileD);
  ctx.beginPath();ctx.roundRect(x,y,w,h/2,[Math.min(6,w*.18),Math.min(6,w*.18),0,0]);ctx.fillStyle=TR.tile;ctx.fill();
  if(ch&&ch!==' '){ctx.font=`900 ${size}px Termina, "Arial Black", Arial, sans-serif`;ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillStyle=color;ctx.fillText(ch,x+w/2,y+h/2+size*.04);}
  ctx.fillStyle='#000000cc';ctx.fillRect(x,y+h/2-1,w,2);
  ctx.fillStyle='#00000066';ctx.fillRect(x+1,y+h/2-1,2,2);ctx.fillRect(x+w-3,y+h/2-1,2,2);
  ctx.restore();}
// A word on the board: tiles shrink so the whole word fits maxW.
function trFlap(ctx,text,x,y,maxW,h,color,align='left'){
  const chars=Array.from(String(text).toUpperCase());const gap=Math.max(2,Math.round(h*.06));
  const w=Math.min(h*.72,(maxW+gap)/Math.max(1,chars.length)-gap);const total=chars.length*(w+gap)-gap;
  let x0=align==='right'?x-total:align==='center'?x-total/2:x;
  chars.forEach((ch,i)=>trTile(ctx,x0+i*(w+gap),y,w,h,ch,color,Math.min(h*.62,w*1.05)));
  return total;}
// Plane silhouette, nose to the right.
function trPlane(ctx,x,y,s,angle,color){
  ctx.save();ctx.translate(x,y);ctx.rotate(angle);ctx.scale(s,s);ctx.fillStyle=color;ctx.beginPath();
  ctx.moveTo(60,0);ctx.quadraticCurveTo(56,-7,44,-7);ctx.lineTo(-40,-6);ctx.lineTo(-56,-26);ctx.lineTo(-64,-26);ctx.lineTo(-56,-5);ctx.lineTo(-60,0);
  ctx.lineTo(-56,5);ctx.lineTo(-64,26);ctx.lineTo(-56,26);ctx.lineTo(-40,6);ctx.lineTo(44,7);ctx.quadraticCurveTo(56,7,60,0);ctx.closePath();ctx.fill();
  ctx.beginPath();ctx.moveTo(10,-6);ctx.lineTo(-14,-56);ctx.lineTo(-2,-56);ctx.lineTo(30,-6);ctx.closePath();ctx.fill();
  ctx.beginPath();ctx.moveTo(10,6);ctx.lineTo(-14,56);ctx.lineTo(-2,56);ctx.lineTo(30,6);ctx.closePath();ctx.fill();
  ctx.restore();}
/* ---------- card layers ---------- */
function drawTrfMotif(ctx,theme){
  ctx.save();
  // the past (grey, left) and the new club (its colour, right), split by a slanted seam
  ctx.beginPath();ctx.moveTo(0,95);ctx.lineTo(430,95);ctx.lineTo(250,860);ctx.lineTo(0,860);ctx.closePath();
  const past=ctx.createLinearGradient(0,95,430,860);past.addColorStop(0,'#2a303c');past.addColorStop(1,'#11141a');ctx.fillStyle=past;ctx.fill();
  ctx.beginPath();ctx.moveTo(430,95);ctx.lineTo(900,95);ctx.lineTo(900,860);ctx.lineTo(250,860);ctx.closePath();
  const next=ctx.createLinearGradient(900,95,250,860);next.addColorStop(0,state.accent+'cc');next.addColorStop(.55,state.accent+'40');next.addColorStop(1,'#06080b00');ctx.fillStyle=next;ctx.fill();
  ctx.strokeStyle=TR.amber;ctx.lineWidth=4;ctx.beginPath();ctx.moveTo(430,95);ctx.lineTo(250,860);ctx.stroke();
  // board rows: faint split-flap lines over the whole art area
  ctx.fillStyle='#ffffff08';for(let y=120;y<860;y+=46)ctx.fillRect(0,y,900,1);
  // chevrons pointing to the new club
  ctx.lineWidth=26;ctx.lineJoin='miter';ctx.lineCap='butt';
  [[330,.10],[430,.16],[530,.24]].forEach(([x,a])=>{ctx.globalAlpha=a;ctx.strokeStyle=TR.amber;ctx.beginPath();ctx.moveTo(x,330);ctx.lineTo(x+120,470);ctx.lineTo(x,610);ctx.stroke();});
  ctx.globalAlpha=1;
  // dashed flight path from the bottom left to the top right, plane near the end
  ctx.strokeStyle='#ffffff55';ctx.lineWidth=4;ctx.setLineDash([18,14]);ctx.beginPath();ctx.moveTo(40,700);ctx.bezierCurveTo(260,520,540,260,860,190);ctx.stroke();ctx.setLineDash([]);
  ctx.fillStyle=TR.grey;ctx.beginPath();ctx.arc(40,700,10,0,Math.PI*2);ctx.fill();
  trPlane(ctx,800,204,.9,-.28,TR.white);
  ctx.restore();
}
function drawTrfHeader(ctx,theme){
  const lg=state.league==='KHL'?'KHL · WINDOW 26/27':'NHL · WINDOW 26/27';
  ctx.fillStyle=TR.board;ctx.fillRect(0,0,900,95);
  trFlap(ctx,'TRANSFERS',40,22,380,52,TR.amber);
  outlineText(ctx,'DEPARTURES',860,44,16,TR.amber,0,0,260,'right');outlineText(ctx,lg,860,72,18,'#ffffff',0,0,300,'right');
  ctx.fillStyle=TR.amber;ctx.fillRect(0,91,900,4);
}
function drawTrfPlate(ctx,theme,level){
  const ovr=String(state.baseOvr+level);const x=35,y=112,w=270,h=250;
  ctx.save();roundRect(ctx,x,y,w,h,14,'#07090ce6');ctx.strokeStyle=TR.amber;ctx.lineWidth=3;sRound(ctx,x,y,w,h,14);ctx.stroke();
  const tw=ovr.length>2?72:104,gap=10,total=ovr.length*(tw+gap)-gap;
  Array.from(ovr).forEach((ch,i)=>trTile(ctx,x+(w-total)/2+i*(tw+gap),y+18,tw,140,ch,TR.amber,112));
  outlineText(ctx,'OVR',x+24,y+214,24,TR.amber,0,0,90);
  trFlap(ctx,state.position,x+w-22,y+180,96,48,'#ffffff','right');
  ctx.restore();
}
// The departures strip over the photo: FROM old club → TO new club, status SIGNED.
function drawTrfFront(ctx,theme){
  const from=trFrom(),to=trTo();
  const x=30,y=686,w=840,h=114;ctx.save();
  ctx.shadowColor='#000000aa';ctx.shadowBlur=24;ctx.shadowOffsetY=10;roundRect(ctx,x,y,w,h,12,TR.board);ctx.shadowColor='transparent';
  ctx.strokeStyle='#ffffff22';ctx.lineWidth=2;sRound(ctx,x,y,w,h,12);ctx.stroke();
  outlineText(ctx,'FROM',x+20,y+30,15,TR.amber,0,0,120);outlineText(ctx,'TO',x+372,y+30,15,TR.amber,0,0,120);
  outlineText(ctx,'STATUS',x+w-20,y+30,15,TR.amber,0,0,120,'right');
  trFlap(ctx,from,x+20,y+44,300,54,'#c9ced8');
  ctx.fillStyle=TR.amber;ctx.beginPath();ctx.moveTo(x+332,y+52);ctx.lineTo(x+358,y+71);ctx.lineTo(x+332,y+90);ctx.closePath();ctx.fill();
  trFlap(ctx,to,x+372,y+44,330,54,TR.amber);
  roundRect(ctx,x+w-118,y+48,98,46,8,'#0f2a17');outlineText(ctx,'SIGNED',x+w-69,y+79,17,TR.green,0,0,84,'center');
  ctx.restore();
}
function drawTrfFrame(ctx,theme){
  ctx.save();ctx.strokeStyle=TR.amber;ctx.lineWidth=4;sRound(ctx,6,6,888,1248,22);ctx.stroke();
  // board clock in the corner the exclusive pill does not use
  if(!state.exclusive){ctx.globalAlpha=.9;outlineText(ctx,'GATE 26',852,906,16,TR.amber,0,0,140,'right');}
  ctx.restore();
}

/* ---------- 2: contract ---------- */
function trSignature(ctx,x,y,s,color){ctx.save();ctx.translate(x,y);ctx.scale(s,s);ctx.strokeStyle=color;ctx.lineWidth=4/s;ctx.lineCap='round';ctx.lineJoin='round';ctx.beginPath();
  ctx.moveTo(0,10);ctx.bezierCurveTo(10,-40,30,-40,24,6);ctx.bezierCurveTo(20,30,44,-20,56,-6);ctx.bezierCurveTo(66,6,70,14,84,-12);ctx.bezierCurveTo(92,-28,96,10,110,4);
  ctx.bezierCurveTo(124,-2,128,-30,140,-8);ctx.bezierCurveTo(150,10,170,-6,186,-2);ctx.moveTo(-6,22);ctx.bezierCurveTo(60,12,140,16,200,8);ctx.stroke();ctx.restore();}
function trSeal(ctx,x,y,r){ctx.save();ctx.translate(x,y);ctx.fillStyle='#8f1a1a';ctx.beginPath();
  for(let i=0;i<=36;i++){const a=i/36*Math.PI*2,rr=r*(1+(i%2?.06:-.02));ctx.lineTo(Math.cos(a)*rr,Math.sin(a)*rr);}ctx.closePath();ctx.fill();
  ctx.strokeStyle='#c4433a';ctx.lineWidth=3;ctx.beginPath();ctx.arc(0,0,r*.72,0,Math.PI*2);ctx.stroke();
  ctx.rotate(-.18);drawText(ctx,'SIGNED',0,8,r*.36,'#f6dcc6',r*1.3,'Termina','center');ctx.restore();}
function drawTrf2Motif(ctx,theme){
  ctx.save();const r=sRand(26);ctx.fillStyle='#14213d1f';
  for(let y=150;y<690;y+=30){let x=360;while(x<850){const len=40+r()*120;if(x+len>860)break;ctx.fillRect(x,y,len,7);x+=len+14;}}
  ctx.save();ctx.translate(470,520);ctx.rotate(-.42);ctx.globalAlpha=.06;drawText(ctx,'TRANSFER',0,40,150,'#14213d',900,'Georgia','center');ctx.restore();
  ctx.strokeStyle='#b8892b';ctx.lineWidth=2;ctx.strokeRect(20,105,860,750);ctx.strokeRect(28,113,844,734);
  ctx.restore();}
function drawTrf2Header(ctx,theme){
  ctx.fillStyle='#14213d';ctx.fillRect(0,0,900,95);ctx.fillStyle='#b8892b';ctx.fillRect(0,88,900,3);ctx.fillRect(0,93,900,1);
  drawText(ctx,'TRANSFER AGREEMENT',40,60,32,'#f6efdf',540,'Georgia');
  drawText(ctx,(state.league==='KHL'?'KHL':'NHL')+' · NO. 26/27',860,58,17,'#d9b45a',260,'Termina','right');}
function drawTrf2Plate(ctx,theme,level){
  const x=35,y=112,w=270,h=250;ctx.save();roundRect(ctx,x,y,w,h,6,'#fbf6ea');ctx.strokeStyle='#b8892b';ctx.lineWidth=3;ctx.strokeRect(x+6,y+6,w-12,h-12);ctx.lineWidth=1;ctx.strokeRect(x+12,y+12,w-24,h-24);
  drawText(ctx,String(state.baseOvr+level),x+w/2,y+158,140,'#14213d',230,'Georgia','center');
  drawText(ctx,'OVR',x+32,y+218,22,'#b8892b',90,'Termina');roundRect(ctx,x+w-122,y+186,96,44,6,'#14213d');drawText(ctx,state.position,x+w-74,y+217,23,'#fbf6ea',80,'Termina','center');ctx.restore();}
function drawTrf2Front(ctx,theme){
  const x=30,y=672,w=840,h=128;ctx.save();ctx.shadowColor='#00000040';ctx.shadowBlur=18;ctx.shadowOffsetY=8;roundRect(ctx,x,y,w,h,6,'#fbf6ea');ctx.shadowColor='transparent';
  ctx.strokeStyle='#b8892b';ctx.lineWidth=2;ctx.strokeRect(x+6,y+6,w-12,h-12);
  drawText(ctx,'SELLING CLUB',x+26,y+36,13,'#b8892b',200);drawText(ctx,trFrom(),x+26,y+66,26,'#5c6476',330);
  drawText(ctx,'BUYING CLUB',x+26,y+90,13,'#b8892b',200);drawText(ctx,trTo(),x+26,y+118,26,'#14213d',330);
  ctx.fillStyle='#14213d55';ctx.fillRect(x+400,y+104,300,2);drawText(ctx,'PLAYER SIGNATURE',x+400,y+124,12,'#7a6f5a',220);
  trSignature(ctx,x+430,y+80,1.25,'#1f3fb0');trSeal(ctx,x+w-60,y+8,58);ctx.restore();}
function drawTrf2Frame(ctx,theme){ctx.save();ctx.strokeStyle='#b8892b';ctx.lineWidth=4;sRound(ctx,6,6,888,1248,22);ctx.stroke();ctx.restore();}
/* ---------- 3: split ---------- */
const TR3={lime:'#c6ff00',grey:'#262a31'};
function trGhost(ctx,text,x,y,size,color){ctx.save();ctx.translate(x,y);ctx.rotate(-Math.PI/2);ctx.font=`900 ${size}px Termina, "Arial Black", Arial, sans-serif`;ctx.textAlign='center';ctx.lineWidth=3;ctx.strokeStyle=color;
  let t=text;while(ctx.measureText(t).width>740&&size>40){size-=6;ctx.font=`900 ${size}px Termina, "Arial Black", Arial, sans-serif`;}ctx.strokeText(t,0,0);ctx.restore();}
function drawTrf3Motif(ctx,theme){
  ctx.save();ctx.beginPath();ctx.moveTo(0,95);ctx.lineTo(560,95);ctx.lineTo(340,860);ctx.lineTo(0,860);ctx.closePath();ctx.fillStyle=TR3.grey;ctx.fill();
  ctx.save();ctx.clip();trGhost(ctx,trFrom(),150,480,130,'#ffffff1c');ctx.restore();
  ctx.beginPath();ctx.moveTo(560,95);ctx.lineTo(900,95);ctx.lineTo(900,860);ctx.lineTo(340,860);ctx.closePath();
  const g=ctx.createLinearGradient(900,95,340,860);g.addColorStop(0,state.accent);g.addColorStop(1,state.accent+'55');ctx.fillStyle=g;ctx.fill();
  ctx.save();ctx.clip();trGhost(ctx,trTo(),820,480,130,'#ffffff30');ctx.restore();
  ctx.fillStyle=TR3.lime;ctx.beginPath();ctx.moveTo(548,95);ctx.lineTo(578,95);ctx.lineTo(358,860);ctx.lineTo(328,860);ctx.closePath();ctx.fill();
  ctx.fillStyle='#ffffff';ctx.beginPath();ctx.moveTo(594,95);ctx.lineTo(600,95);ctx.lineTo(380,860);ctx.lineTo(374,860);ctx.closePath();ctx.fill();
  ctx.restore();}
function drawTrf3Header(ctx,theme){
  ctx.fillStyle='#000';ctx.fillRect(0,0,900,95);drawText(ctx,'TRANSFER',40,64,42,'#ffffff',400);
  roundRect(ctx,620,28,240,44,22,TR3.lime);drawText(ctx,'NEW SIGNING',740,59,20,'#000',210,'Termina','center');}
function drawTrf3Plate(ctx,theme,level){
  const x=35,y=112,w=270,h=250;ctx.save();roundRect(ctx,x,y,w,h,14,'#000000e0');ctx.fillStyle=TR3.lime;ctx.fillRect(x,y+20,8,h-40);
  drawText(ctx,String(state.baseOvr+level),x+30,y+160,148,'#ffffff',225);drawText(ctx,'OVR',x+34,y+214,22,TR3.lime,90);
  roundRect(ctx,x+w-120,y+184,96,46,23,TR3.lime);drawText(ctx,state.position,x+w-72,y+216,23,'#000',80,'Termina','center');ctx.restore();}
function drawTrf3Front(ctx,theme){
  const y=712;ctx.save();ctx.shadowColor='#000000aa';ctx.shadowBlur=20;ctx.shadowOffsetY=8;
  roundRect(ctx,30,y,360,84,42,'#2d3139');roundRect(ctx,510,y,360,84,42,state.accent);ctx.shadowColor='transparent';
  drawText(ctx,trFrom(),210,y+53,26,'#9aa1ad',290,'Termina','center');ctx.fillStyle='#9aa1adcc';ctx.fillRect(66,y+42,288,4);
  ctx.strokeStyle=TR3.lime;ctx.lineWidth=4;sRound(ctx,510,y,360,84,42);ctx.stroke();drawText(ctx,trTo(),690,y+53,26,'#ffffff',300,'Termina','center');
  ctx.fillStyle=TR3.lime;ctx.beginPath();ctx.arc(450,y+42,40,0,Math.PI*2);ctx.fill();
  ctx.fillStyle='#000';ctx.beginPath();ctx.moveTo(428,y+34);ctx.lineTo(452,y+34);ctx.lineTo(452,y+22);ctx.lineTo(474,y+42);ctx.lineTo(452,y+62);ctx.lineTo(452,y+50);ctx.lineTo(428,y+50);ctx.closePath();ctx.fill();
  ctx.restore();}
function drawTrf3Frame(ctx,theme){ctx.save();ctx.strokeStyle=TR3.lime;ctx.lineWidth=4;sRound(ctx,6,6,888,1248,22);ctx.stroke();ctx.restore();}
/* ---------- 4: passport ---------- */
function trStamp(ctx,x,y,angle,color,lines,round){
  ctx.save();ctx.translate(x,y);ctx.rotate(angle);ctx.strokeStyle=color;ctx.fillStyle=color;ctx.globalAlpha=.82;
  if(round){ctx.lineWidth=5;ctx.beginPath();ctx.arc(0,0,96,0,Math.PI*2);ctx.stroke();ctx.lineWidth=2;ctx.beginPath();ctx.arc(0,0,84,0,Math.PI*2);ctx.stroke();}
  else{ctx.lineWidth=5;ctx.strokeRect(-150,-62,300,124);ctx.lineWidth=2;ctx.strokeRect(-140,-52,280,104);}
  const [top,mid,bottom]=lines;drawText(ctx,top,0,-24,18,color,round?140:250,'Termina','center');drawText(ctx,mid,0,14,round?26:30,color,round?150:260,'Termina','center');drawText(ctx,bottom,0,44,14,color,round?130:240,'Termina','center');
  ctx.restore();}
function drawTrf4Motif(ctx,theme){
  ctx.save();ctx.lineWidth=1.5;
  for(let k=0;k<20;k++){ctx.strokeStyle=k%2?'#5b1a2b16':'#2f6b5a18';ctx.beginPath();for(let x=0;x<=900;x+=12)ctx.lineTo(x,130+k*37+Math.sin(x/38+k*.9)*11);ctx.stroke();}
  ctx.strokeStyle='#5b1a2b10';for(let i=0;i<14;i++){ctx.beginPath();ctx.ellipse(170,560,40+i*12,20+i*7,.3,0,Math.PI*2);ctx.stroke();}
  ctx.globalAlpha=.5;trStamp(ctx,450,190,.35,'#9b1c1c',['HOCKEY','VISA','26/27'],true);
  ctx.restore();}
function drawTrf4Header(ctx,theme){
  ctx.fillStyle='#5b1a2b';ctx.fillRect(0,0,900,95);ctx.fillStyle='#c9a24a';ctx.fillRect(0,89,900,3);
  drawText(ctx,'TRANSFER PASSPORT',40,60,32,'#e3c27a',520);drawText(ctx,(state.league==='KHL'?'KHL':'NHL')+' · 26/27',860,58,17,'#e3c27a',240,'Termina','right');
  ctx.strokeStyle='#e3c27a';ctx.lineWidth=2;ctx.beginPath();ctx.arc(620,46,22,0,Math.PI*2);ctx.stroke();ctx.beginPath();ctx.ellipse(620,46,22,8,0,0,Math.PI*2);ctx.stroke();ctx.beginPath();ctx.ellipse(620,46,8,22,0,0,Math.PI*2);ctx.stroke();}
function drawTrf4Plate(ctx,theme,level){
  const x=35,y=112,w=270,h=250;ctx.save();roundRect(ctx,x,y,w,h,12,'#5b1a2bee');ctx.strokeStyle='#c9a24a';ctx.lineWidth=3;sRound(ctx,x+8,y+8,w-16,h-16,8);ctx.stroke();
  drawText(ctx,String(state.baseOvr+level),x+w/2,y+160,146,'#e3c27a',225,'Termina','center');
  drawText(ctx,'OVR',x+32,y+218,22,'#e3c27a',90);roundRect(ctx,x+w-120,y+186,94,44,6,'#efe9dc');drawText(ctx,state.position,x+w-73,y+217,23,'#5b1a2b',80,'Termina','center');ctx.restore();}
function drawTrf4Front(ctx,theme){
  const clean=t=>t.toUpperCase().replace(/[^A-Z0-9]+/g,'<');const pad=t=>(t+'<'.repeat(44)).slice(0,44);
  const l1=pad(`P<${state.league==='KHL'?'KHL':'NHL'}${clean(state.lastName)}<<${clean(state.firstName)}`);
  const l2=pad(`${clean(trFrom())}<<${clean(trTo())}<<2627<${String(state.number).padStart(2,'0')}`);
  ctx.save();const lg=state.league==='KHL'?'KHL':'NHL';
  // stamps over the photo, like on a real passport page
  trStamp(ctx,752,236,-.2,'#1f4fa3',['DEPARTED',trFrom(),'WINDOW 26/27'],true);
  trStamp(ctx,690,590,.1,'#2f7d4f',['ARRIVED',trTo(),lg+' · ENTRY GRANTED'],false);
  roundRect(ctx,30,704,840,94,6,'#f5f0e4f2');ctx.fillStyle='#3b1220';ctx.font='700 25px "Courier New", Courier, monospace';ctx.textAlign='left';
  ctx.fillText(l1,52,744,796);ctx.fillText(l2,52,780,796);ctx.restore();}
function drawTrf4Frame(ctx,theme){ctx.save();ctx.strokeStyle='#c9a24a';ctx.lineWidth=4;sRound(ctx,6,6,888,1248,22);ctx.stroke();ctx.restore();}
const TRF_KITS={
  trf1:{motif:drawTrfMotif,header:drawTrfHeader,front:drawTrfFront,plate:drawTrfPlate,frame:drawTrfFrame},
  trf2:{motif:drawTrf2Motif,header:drawTrf2Header,front:drawTrf2Front,plate:drawTrf2Plate,frame:drawTrf2Frame},
  trf3:{motif:drawTrf3Motif,header:drawTrf3Header,front:drawTrf3Front,plate:drawTrf3Plate,frame:drawTrf3Frame},
  trf4:{motif:drawTrf4Motif,header:drawTrf4Header,front:drawTrf4Front,plate:drawTrf4Plate,frame:drawTrf4Frame},
};
