'use strict';
/* VALHALLA: FACEOFF Pass season 2. Nordic players on a Viking night: runes drawn as strokes (no
   font needed; only plain letters of the old alphabet: no Othala, Sowilo, Algiz, Tiwaz, Hagalaz, no valknut),
   northern lights, axes, a round shield, Odin's ravens. Three looks: the season collection
   (frost runes), the Pass+ exclusives (gold aurora), the legend of the Forge (Odin's throne). */
const VAL_STYLES={
  val1:{name:'Valhalla · Frost Runes',deep:'#04121f',mid:'#0b2b45',a:'#7fd4ff',b:'#5cf2b0',ink:'#04121f',tag:'VALHALLA',issue:'S2',title:'Руны на льду.',hint:'Ледяная ночь, северное сияние и рунный круг за игроком. Коллекция сезона «Вальхалла».'},
  val2:{name:'Valhalla · Gold Aurora',deep:'#0c0718',mid:'#26164a',a:'#f2c14e',b:'#b48cff',ink:'#0c0718',tag:'PASS+ EXCLUSIVE',issue:'S2',title:'Золото Асгарда.',hint:'Тёмное золото, скрещённые топоры и щит, фиолетовое сияние. Эксклюзивы FACEOFF Pass+.'},
  val3:{name:'Valhalla · Odin Throne',deep:'#070505',mid:'#2a0d0a',a:'#f5c451',b:'#ff5a3c',ink:'#070505',tag:'LEGEND',issue:'LEGEND',title:'Трон Одина.',hint:'Чёрное с золотом, вороны Одина и солнечный диск. Легенда Кузни, одна на игрока.'},
};
for(const [key,s] of Object.entries(VAL_STYLES)){
  collections[key]={name:s.name,fileTag:'Valhalla',label:'VALHALLA',issue:s.issue,eyebrow:s.name.toUpperCase(),title:s.title,
    hint:s.hint,surfaceA:s.mid,surfaceB:s.deep,ink:'#ffffff',muted:'#b9c4d6',band:s.deep,plate:'#000',stats:s.deep,statInk:'#ffffff',dark:true,accentA:s.a,accentB:s.b,numInk:'#ffffff0d'};
}
const valS=()=>VAL_STYLES[state.collection]||VAL_STYLES.val1;
function valGlow(ctx,x,y,r,color){const g=ctx.createRadialGradient(x,y,0,x,y,r);g.addColorStop(0,color);g.addColorStop(1,color.slice(0,7)+'00');ctx.fillStyle=g;ctx.fillRect(x-r,y-r,r*2,r*2);}
// Runes of the elder alphabet as strokes in a 0..1 box (x, y pairs per stroke).
const VAL_RUNES=[
  [[.3,0,.3,1],[.3,.15,.75,0],[.3,.42,.75,.27]],            // fehu
  [[.25,1,.25,0],[.25,0,.75,.3],[.75,.3,.75,1]],             // uruz
  [[.3,0,.3,1],[.3,.25,.72,.5],[.72,.5,.3,.75]],             // thurisaz
  [[.3,0,.3,1],[.3,.12,.72,.32],[.3,.4,.72,.6]],             // ansuz
  [[.3,0,.3,1],[.3,0,.72,.25],[.72,.25,.3,.5],[.3,.5,.75,1]],// raidho
  [[.7,0,.3,.5],[.3,.5,.7,1]],                               // kaunan
  [[.2,0,.8,1],[.8,0,.2,1]],                                 // gebo
  [[.3,0,.3,1],[.3,0,.72,.22],[.72,.22,.3,.44]],             // wunjo
  [[.5,0,.5,1],[.3,.35,.7,.6]],                              // naudiz
  [[.5,0,.5,1]],                                             // isaz
  [[.5,0,.5,1],[.5,.1,.8,.32],[.5,.9,.2,.68]],               // eihwaz
  [[.3,0,.3,1],[.3,0,.72,.25],[.72,.25,.3,.5],[.3,.5,.72,.75],[.72,.75,.3,1]], // berkanan
  [[.25,1,.25,0],[.25,0,.5,.3],[.5,.3,.75,0],[.75,0,.75,1]], // ehwaz
  [[.3,0,.3,1],[.3,0,.75,.3]],                               // laguz
  [[.2,0,.2,1],[.8,0,.8,1],[.2,0,.8,1],[.8,0,.2,1]],         // dagaz
];
function valRune(ctx,i,x,y,h,color,w){const r=VAL_RUNES[i%VAL_RUNES.length];ctx.save();ctx.strokeStyle=color;ctx.lineWidth=w||Math.max(2,h*.09);ctx.lineCap='round';ctx.lineJoin='round';
  ctx.beginPath();for(const s of r)for(let k=0;k<s.length;k+=4){ctx.moveTo(x+s[k]*h*.6,y+s[k+1]*h);ctx.lineTo(x+s[k+2]*h*.6,y+s[k+3]*h);}ctx.stroke();ctx.restore();}
function valRuneRing(ctx,cx,cy,r,h,color,seed){ctx.save();ctx.strokeStyle=color;ctx.globalAlpha=.55;ctx.lineWidth=3;ctx.beginPath();ctx.arc(cx,cy,r+h*.75,0,Math.PI*2);ctx.stroke();ctx.beginPath();ctx.arc(cx,cy,r-h*.45,0,Math.PI*2);ctx.stroke();ctx.globalAlpha=.85;
  const n=Math.floor(2*Math.PI*r/(h*.95));for(let i=0;i<n;i++){const a=i/n*Math.PI*2-Math.PI/2;ctx.save();ctx.translate(cx+Math.cos(a)*r,cy+Math.sin(a)*r);ctx.rotate(a+Math.PI/2);valRune(ctx,i*7+seed,-h*.3,-h/2,h,color);ctx.restore();}ctx.restore();}
function valAurora(ctx,bands){for(const [y,amp,col,w,ph] of bands){ctx.save();ctx.globalAlpha=.55;ctx.strokeStyle=col;ctx.lineWidth=w;ctx.filter='blur(16px)';ctx.beginPath();
  for(let x=0;x<=900;x+=18){const yy=y+Math.sin(x/130+ph)*amp+Math.sin(x/55+ph*2)*amp*.25;x?ctx.lineTo(x,yy):ctx.moveTo(x,yy);}ctx.stroke();ctx.restore();}}
function valStars(ctx,seed,n,y1){const r=sRand(seed);ctx.fillStyle='#ffffff';for(let i=0;i<n;i++){ctx.globalAlpha=.25+r()*.7;ctx.beginPath();ctx.arc(r()*900,100+r()*(y1-100),.7+r()*1.6,0,Math.PI*2);ctx.fill();}ctx.globalAlpha=1;}
// A bearded axe: the haft and a crescent head, at (x, y) turned by a.
function valAxe(ctx,x,y,len,a,metal,wood){ctx.save();ctx.translate(x,y);ctx.rotate(a);ctx.fillStyle=wood;roundRect(ctx,-9,-len/2,18,len,8,wood);
  ctx.fillStyle='#00000040';ctx.fillRect(2,-len/2,6,len);ctx.fillStyle=metal;ctx.beginPath();const t=-len/2+30;
  ctx.moveTo(6,t);ctx.lineTo(70,t-40);ctx.quadraticCurveTo(110,t+40,70,t+130);ctx.lineTo(6,t+70);ctx.closePath();ctx.fill();
  ctx.strokeStyle='#ffffff55';ctx.lineWidth=4;ctx.beginPath();ctx.moveTo(72,t-34);ctx.quadraticCurveTo(106,t+40,72,t+122);ctx.stroke();ctx.restore();}
function valShield(ctx,cx,cy,r,face,rim,boss){ctx.save();ctx.fillStyle=rim;ctx.beginPath();ctx.arc(cx,cy,r,0,Math.PI*2);ctx.fill();ctx.fillStyle=face;ctx.beginPath();ctx.arc(cx,cy,r*.9,0,Math.PI*2);ctx.fill();
  ctx.strokeStyle='#00000055';ctx.lineWidth=r*.05;for(let i=0;i<8;i++){const a=i/8*Math.PI*2;ctx.beginPath();ctx.moveTo(cx,cy);ctx.lineTo(cx+Math.cos(a)*r*.9,cy+Math.sin(a)*r*.9);ctx.stroke();}
  ctx.fillStyle=rim;for(let i=0;i<16;i++){const a=i/16*Math.PI*2;ctx.beginPath();ctx.arc(cx+Math.cos(a)*r*.95,cy+Math.sin(a)*r*.95,r*.035,0,Math.PI*2);ctx.fill();}
  const g=ctx.createRadialGradient(cx-r*.06,cy-r*.06,2,cx,cy,r*.2);g.addColorStop(0,'#ffffff');g.addColorStop(.3,boss);g.addColorStop(1,'#00000099');ctx.fillStyle=g;ctx.beginPath();ctx.arc(cx,cy,r*.2,0,Math.PI*2);ctx.fill();ctx.restore();}
function valRaven(ctx,x,y,s,flip,color){ctx.save();ctx.translate(x,y);ctx.scale(flip?-s:s,s);ctx.fillStyle=color;ctx.beginPath();
  ctx.moveTo(0,0);ctx.quadraticCurveTo(40,-30,95,-20);ctx.lineTo(120,-28);ctx.lineTo(104,-12);ctx.quadraticCurveTo(130,10,90,22);ctx.quadraticCurveTo(70,70,20,90);ctx.lineTo(38,50);ctx.quadraticCurveTo(-20,60,-70,40);ctx.quadraticCurveTo(-30,30,-40,10);ctx.quadraticCurveTo(-90,-10,-140,-60);ctx.quadraticCurveTo(-60,-40,0,0);ctx.closePath();ctx.fill();
  ctx.fillStyle='#ffd27a';ctx.beginPath();ctx.arc(98,-14,3.5,0,Math.PI*2);ctx.fill();ctx.restore();}

function drawValMotif(ctx){
  const s=valS(),c=state.collection;ctx.save();ctx.beginPath();ctx.rect(0,95,900,770);ctx.clip();
  const sky=ctx.createLinearGradient(0,95,0,865);sky.addColorStop(0,s.deep);sky.addColorStop(1,s.mid);ctx.fillStyle=sky;ctx.fillRect(0,95,900,770);
  if(c==='val1'){
    valStars(ctx,51,80,520);valAurora(ctx,[[230,55,'#5cf2b0',110,1],[300,60,'#3fb7ff',80,2.2],[190,40,'#9be7ff',40,.4]]);
    valGlow(ctx,640,420,360,'#7fd4ff33');valRuneRing(ctx,640,420,265,46,'#bfeaff',3);valRuneRing(ctx,640,420,185,30,'#7fd4ff',11);
    ctx.fillStyle='#dff4ff';ctx.beginPath();ctx.moveTo(0,760);for(let x=0;x<=900;x+=60)ctx.lineTo(x,730+((x*37)%50));ctx.lineTo(900,865);ctx.lineTo(0,865);ctx.closePath();ctx.globalAlpha=.18;ctx.fill();ctx.globalAlpha=1;
  }else if(c==='val2'){
    valStars(ctx,52,60,500);valAurora(ctx,[[200,50,'#b48cff',110,.7],[280,55,'#5cf2b0',70,2]]);
    valGlow(ctx,620,420,420,'#f2c14e44');valShield(ctx,620,410,250,'#3a1f63','#c8962e','#f2c14e');
    valRuneRing(ctx,620,410,300,38,'#f2c14e',5);valAxe(ctx,470,470,520,-.55,'#d9dde6','#5a3a1e');valAxe(ctx,770,470,520,.55,'#d9dde6','#5a3a1e');
  }else{
    valGlow(ctx,620,330,420,'#ff5a3c55');const sun=ctx.createRadialGradient(620,320,10,620,320,230);sun.addColorStop(0,'#ffe6a3');sun.addColorStop(.5,'#f5c451');sun.addColorStop(1,'#f5c45100');ctx.fillStyle=sun;ctx.beginPath();ctx.arc(620,320,230,0,Math.PI*2);ctx.fill();
    valRuneRing(ctx,620,320,290,44,'#f5c451',2);valStars(ctx,53,40,420);
    valRaven(ctx,400,250,1.1,false,'#000000');valRaven(ctx,840,230,1.0,true,'#000000');
    ctx.fillStyle='#000000';ctx.beginPath();ctx.moveTo(380,865);ctx.lineTo(380,520);ctx.lineTo(440,470);ctx.lineTo(500,520);ctx.lineTo(560,420);ctx.lineTo(620,380);ctx.lineTo(680,420);ctx.lineTo(740,520);ctx.lineTo(800,470);ctx.lineTo(860,520);ctx.lineTo(860,865);ctx.closePath();ctx.globalAlpha=.75;ctx.fill();ctx.globalAlpha=1;
  }
  ctx.restore();
}
function drawValHeader(ctx){
  const s=valS();ctx.fillStyle='#000000aa';ctx.fillRect(0,12,900,83);
  for(let i=0;i<3;i++)valRune(ctx,[3,6,0][i],44+i*26,36,30,s.a,3);
  drawText(ctx,'VALHALLA',140,65,28,'#ffffff',360);
  const w=state.collection==='val3'?170:110;roundRect(ctx,850-w,30,w,40,20,s.a);drawText(ctx,s.issue,850-w/2,59,20,s.ink,w-20,'Termina','center');
  const g=ctx.createLinearGradient(0,0,900,0);g.addColorStop(0,s.a);g.addColorStop(1,s.b);ctx.fillStyle=g;ctx.fillRect(48,90,804,3);
}
function drawValPlate(ctx,theme,level){
  const s=valS(),x=35,y=112,w=270,h=250;ctx.save();ctx.shadowColor=s.a+'77';ctx.shadowBlur=26;roundRect(ctx,x,y,w,h,20,'#000000d9');ctx.shadowColor='transparent';
  ctx.strokeStyle=s.a;ctx.lineWidth=4;sRound(ctx,x,y,w,h,20);ctx.stroke();ctx.strokeStyle=s.a+'66';ctx.lineWidth=1.5;sRound(ctx,x+9,y+9,w-18,h-18,14);ctx.stroke();
  valRune(ctx,0,x+w-46,y+22,40,s.b,3.5);
  drawText(ctx,String(state.baseOvr+level),x+24,y+152,140,s.a,225);drawText(ctx,'OVR',x+30,y+206,20,s.b,90);
  roundRect(ctx,x+w-118,y+178,94,46,23,s.a);drawText(ctx,state.position,x+w-71,y+210,23,s.ink,80,'Termina','center');ctx.restore();
}
function drawValFront(ctx){
  const s=valS(),y=718,h=74;ctx.save();ctx.shadowColor='#000000aa';ctx.shadowBlur=20;ctx.shadowOffsetY=8;
  const g=ctx.createLinearGradient(0,y,0,y+h);g.addColorStop(0,s.b);g.addColorStop(1,s.a);ctx.fillStyle=g;
  const x0=state.collection==='val1'?470:150,x1=state.collection==='val1'?860:780;
  ctx.beginPath();ctx.moveTo(x0+26,y);ctx.lineTo(x1-26,y);ctx.lineTo(x1,y+h/2);ctx.lineTo(x1-26,y+h);ctx.lineTo(x0+26,y+h);ctx.lineTo(x0,y+h/2);ctx.closePath();ctx.fill();ctx.shadowColor='transparent';
  valRune(ctx,0,x0+30,y+16,42,s.ink,4);drawText(ctx,s.tag,(x0+x1)/2+18,y+h/2+11,state.collection==='val1'?28:30,s.ink,x1-x0-110,'Termina','center');ctx.restore();
}
function drawValFrame(ctx){
  const s=valS();ctx.save();const g=ctx.createLinearGradient(0,0,900,1260);g.addColorStop(0,s.b);g.addColorStop(.5,s.a);g.addColorStop(1,s.b);
  ctx.shadowColor=s.a;ctx.shadowBlur=14;ctx.strokeStyle=g;ctx.lineWidth=9;sRound(ctx,5,5,890,1250,24);ctx.stroke();ctx.shadowColor='transparent';
  ctx.fillStyle=s.a;for(const [x,y] of [[24,24],[876,24],[24,1236],[876,1236]]){ctx.save();ctx.translate(x,y);ctx.rotate(Math.PI/4);ctx.fillRect(-9,-9,18,18);ctx.restore();}
  ctx.restore();
}
