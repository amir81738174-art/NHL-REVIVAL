'use strict';
/* KING OF HALLOWEEN: the one prize card of «Trick or Treating» (31.10), the top of the day's
   candy race. A crown over a Halloween night, three looks: a jack-o'-lantern with a gold crown,
   a haunted throne under the moon, and the Kings' black and silver with cobwebs and candles.
   Uses the Halloween shapes of hw.js (bats, pumpkin, web, spider). */
const KING_STYLES={
  king1:{name:'King · Pumpkin Crown',deep:'#120602',a:'#ff8c1a',b:'#ffd23f',ink:'#120602',title:'Тыквенная корона.',hint:'Огромная тыква с золотой короной за игроком, оранжевое свечение, летучие мыши.'},
  king2:{name:'King · Haunted Throne',deep:'#0d0620',a:'#b28cff',b:'#e9e4ff',ink:'#0d0620',title:'Трон с привидениями.',hint:'Ночь, полная луна, готический трон за игроком, серебряная корона.'},
  king3:{name:'King · Kings Night',deep:'#050506',a:'#c9ccd3',b:'#ff8c1a',ink:'#050506',title:'Ночь королей.',hint:'Чёрное с серебром, как у «Кингз»: корона-эмблема, паутина по углам, свечи.'},
};
for(const [key,s] of Object.entries(KING_STYLES)){
  collections[key]={name:s.name,fileTag:'KingOfHalloween',label:'KING OF HALLOWEEN',issue:'31.10',eyebrow:s.name.toUpperCase(),title:s.title,
    hint:s.hint+' Одна карта на весь сервер — королю Trick or Treating.',surfaceA:s.deep,surfaceB:s.deep,ink:'#ffffff',muted:'#c9c2d6',band:s.deep,plate:'#000',stats:s.deep,statInk:'#ffffff',dark:true,accentA:s.a,accentB:s.b,numInk:'#ffffff0c'};
}
const kingS=()=>KING_STYLES[state.collection]||KING_STYLES.king1;
// A five-point crown with gems, centred on (cx, cy), w wide.
function kCrown(ctx,cx,cy,w,fill,line,gem){
  const h=w*.62,x=cx-w/2,y=cy-h/2;ctx.save();ctx.lineJoin='round';
  ctx.beginPath();ctx.moveTo(x,y+h);ctx.lineTo(x,y+h*.25);ctx.lineTo(x+w*.25,y+h*.55);ctx.lineTo(x+w*.5,y);ctx.lineTo(x+w*.75,y+h*.55);ctx.lineTo(x+w,y+h*.25);ctx.lineTo(x+w,y+h);ctx.closePath();
  ctx.fillStyle=fill;ctx.fill();if(line){ctx.strokeStyle=line;ctx.lineWidth=Math.max(2,w*.03);ctx.stroke();}
  ctx.fillStyle=gem;for(const [gx,gy] of [[x,y+h*.25],[x+w*.5,y],[x+w,y+h*.25]]){ctx.beginPath();ctx.arc(gx,gy,w*.06,0,Math.PI*2);ctx.fill();}
  ctx.fillRect(x+w*.08,y+h*.78,w*.84,h*.08);ctx.restore();
}
function kGlow(ctx,x,y,r,color){const g=ctx.createRadialGradient(x,y,0,x,y,r);g.addColorStop(0,color);g.addColorStop(1,color.slice(0,7)+'00');ctx.fillStyle=g;ctx.fillRect(x-r,y-r,r*2,r*2);}
function kCandle(ctx,x,y,h,wax,flame){roundRect(ctx,x-12,y-h,24,h,5,wax);ctx.fillStyle='#00000040';ctx.fillRect(x+4,y-h,6,h);
  kGlow(ctx,x,y-h-16,60,'#ff8c1a55');ctx.fillStyle=flame;ctx.beginPath();ctx.moveTo(x,y-h-34);ctx.quadraticCurveTo(x+12,y-h-12,x,y-h-2);ctx.quadraticCurveTo(x-12,y-h-12,x,y-h-34);ctx.fill();}

function drawKingMotif(ctx){
  const s=kingS(),r=sRand(31);ctx.save();ctx.beginPath();ctx.rect(0,95,900,770);ctx.clip();ctx.fillStyle=s.deep;ctx.fillRect(0,95,900,770);
  if(state.collection==='king1'){
    kGlow(ctx,600,470,460,'#ff6a00aa');hwPumpkin(ctx,600,500,250,'#e8650c','#120602',0,'#ffd23f');
    kCrown(ctx,600,205,230,s.b,'#7a3d00','#ff2a1a');
    ctx.fillStyle='#000000';for(const [x,y,z] of [[200,190,1.1],[310,140,.7],[820,170,.9],[760,300,.6],[260,330,.55]])hwBat(ctx,x,y,z);
  }else if(state.collection==='king2'){
    kGlow(ctx,640,300,380,'#b28cff55');ctx.fillStyle='#f2eeff';ctx.beginPath();ctx.arc(640,300,170,0,Math.PI*2);ctx.fill();ctx.fillStyle='#d9d2f0';for(const [x,y,rr] of [[590,260,26],[680,350,18],[700,250,12]]){ctx.beginPath();ctx.arc(x,y,rr,0,Math.PI*2);ctx.fill();}
    // the throne: a tall back with three spires, arms and a seat
    ctx.fillStyle='#05020d';ctx.beginPath();ctx.moveTo(440,865);ctx.lineTo(440,420);ctx.lineTo(470,300);ctx.lineTo(500,420);ctx.lineTo(540,250);ctx.lineTo(620,140);ctx.lineTo(700,250);ctx.lineTo(740,420);ctx.lineTo(770,300);ctx.lineTo(800,420);ctx.lineTo(800,865);ctx.closePath();ctx.fill();
    ctx.strokeStyle=s.a;ctx.lineWidth=3;ctx.globalAlpha=.6;ctx.stroke();ctx.globalAlpha=1;
    kCrown(ctx,620,120+60,120,'#e9e4ff','#6a5a9a','#b28cff');
    ctx.fillStyle='#000';for(let i=0;i<9;i++)hwBat(ctx,560+r()*220,180+r()*220,.35+r()*.35);
    ctx.fillStyle='#ffffff';for(let i=0;i<40;i++){ctx.globalAlpha=.3+r()*.6;ctx.beginPath();ctx.arc(r()*900,100+r()*500,1+r()*1.6,0,Math.PI*2);ctx.fill();}ctx.globalAlpha=1;
  }else{
    kGlow(ctx,600,420,420,'#c9ccd333');ctx.globalAlpha=.22;kCrown(ctx,600,400,520,'#c9ccd3',null,'#c9ccd3');ctx.globalAlpha=1;
    ctx.strokeStyle='#c9ccd3';ctx.lineWidth=5;ctx.globalAlpha=.6;kCrownOutline(ctx,600,400,520);ctx.globalAlpha=1;
    hwWeb(ctx,900,95,330,Math.PI/2,Math.PI,'#c9ccd388',2);hwWeb(ctx,0,95,240,0,Math.PI/2,'#c9ccd366',2);hwSpider(ctx,820,330,1,'#c9ccd3',95);
    for(const [x,h] of [[380,150],[440,210],[790,180],[850,120]])kCandle(ctx,x,860,h,'#e9e6dc','#ff8c1a');
  }
  ctx.restore();
}
function kCrownOutline(ctx,cx,cy,w){const h=w*.62,x=cx-w/2,y=cy-h/2;ctx.beginPath();ctx.moveTo(x,y+h);ctx.lineTo(x,y+h*.25);ctx.lineTo(x+w*.25,y+h*.55);ctx.lineTo(x+w*.5,y);ctx.lineTo(x+w*.75,y+h*.55);ctx.lineTo(x+w,y+h*.25);ctx.lineTo(x+w,y+h);ctx.closePath();ctx.stroke();}
function drawKingHeader(ctx){
  const s=kingS();ctx.fillStyle='#000000';ctx.fillRect(0,0,900,95);kCrown(ctx,66,48,54,s.a,null,s.b);
  drawText(ctx,'KING OF HALLOWEEN',108,64,30,'#ffffff',520);
  roundRect(ctx,720,27,140,42,21,s.a);drawText(ctx,'31.10',790,57,20,s.ink,120,'Termina','center');
  const g=ctx.createLinearGradient(0,0,900,0);g.addColorStop(0,s.a);g.addColorStop(1,s.b);ctx.fillStyle=g;ctx.fillRect(0,91,900,4);
}
function drawKingPlate(ctx,theme,level){
  const s=kingS(),x=35,y=112,w=270,h=250;ctx.save();ctx.shadowColor=s.a+'88';ctx.shadowBlur=28;roundRect(ctx,x,y,w,h,24,'#000000e6');ctx.shadowColor='transparent';
  ctx.strokeStyle=s.a;ctx.lineWidth=5;sRound(ctx,x,y,w,h,24);ctx.stroke();kCrown(ctx,x+w-52,y+44,52,s.b,null,s.a);
  drawText(ctx,String(state.baseOvr+level),x+26,y+160,148,s.a,225);drawText(ctx,'OVR',x+30,y+214,22,s.b,90);
  roundRect(ctx,x+w-120,y+182,96,46,23,s.a);drawText(ctx,state.position,x+w-72,y+214,23,s.ink,80,'Termina','center');ctx.restore();
}
// In front of the player: a banner «KING OF HALLOWEEN» across the art.
function drawKingFront(ctx){
  const s=kingS(),y=716,h=80;ctx.save();ctx.shadowColor='#00000099';ctx.shadowBlur=22;ctx.shadowOffsetY=8;
  const g=ctx.createLinearGradient(0,y,0,y+h);g.addColorStop(0,s.b);g.addColorStop(1,s.a);ctx.fillStyle=g;
  ctx.beginPath();ctx.moveTo(120,y);ctx.lineTo(780,y);ctx.lineTo(750,y+h/2);ctx.lineTo(780,y+h);ctx.lineTo(120,y+h);ctx.lineTo(150,y+h/2);ctx.closePath();ctx.fill();ctx.shadowColor='transparent';
  kCrown(ctx,196,y+h/2,46,s.ink,null,s.ink);drawText(ctx,'KING OF HALLOWEEN',470,y+h/2+12,32,s.ink,500,'Termina','center');ctx.restore();
}
function drawKingFrame(ctx){
  const s=kingS();ctx.save();const g=ctx.createLinearGradient(0,0,900,1260);g.addColorStop(0,s.b);g.addColorStop(.5,s.a);g.addColorStop(1,s.b);
  ctx.shadowColor=s.a;ctx.shadowBlur=18;ctx.strokeStyle=g;ctx.lineWidth=10;sRound(ctx,5,5,890,1250,24);ctx.stroke();ctx.restore();
}
