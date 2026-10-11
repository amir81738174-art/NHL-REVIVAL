'use strict';
/* HALLOWEEN 2026: four design directions (2 green + 2 free). Original generic artwork only. */
const HW={ink:'#14081f',lime:'#a8ff3e',slime:'#4dff6a',moss:'#0d2a1a',orange:'#ff7a1a',pumpkin:'#ff8c1a',purple:'#7a2cff',blood:'#e0213a',bone:'#f4f1e6'};
Object.assign(collections,{
  hw2:{name:'Halloween · Graveyard Fog',fileTag:'HalloweenGraveyard',label:'HALLOWEEN',issue:'SEASON 01',eyebrow:'HALLOWEEN · GRAVEYARD FOG',title:'Туман над кладбищем.',hint:'Ночь, зелёная луна, летучие мыши, надгробия и туман.',surfaceA:'#0b2a1c',surfaceB:'#020a06',ink:'#eaffef',muted:'#7fbf95',band:'#030a06',plate:'#ffffff14',stats:'#06120b',statInk:'#eaffef',dark:true,accentA:HW.slime,accentB:'#c8ffd4',numInk:'#ffffff14'},
});
/* ---------- generic shapes ---------- */
function hwBat(ctx,x,y,s){ctx.save();ctx.translate(x,y);ctx.scale(s,s);ctx.beginPath();
  ctx.moveTo(0,-6);ctx.lineTo(-5,-14);ctx.lineTo(-7,-4);ctx.quadraticCurveTo(-30,-22,-62,-8);ctx.quadraticCurveTo(-50,-2,-48,10);ctx.quadraticCurveTo(-38,0,-30,10);ctx.quadraticCurveTo(-20,2,-12,14);ctx.quadraticCurveTo(-6,8,0,16);
  ctx.quadraticCurveTo(6,8,12,14);ctx.quadraticCurveTo(20,2,30,10);ctx.quadraticCurveTo(38,0,48,10);ctx.quadraticCurveTo(50,-2,62,-8);ctx.quadraticCurveTo(30,-22,7,-4);ctx.lineTo(5,-14);ctx.closePath();ctx.fill();ctx.restore();}
function hwPumpkin(ctx,x,y,r,body,ink,lw,glow){
  ctx.save();ctx.lineJoin='round';
  ctx.fillStyle='#3d7a2a';ctx.strokeStyle=ink;ctx.lineWidth=lw;sRound(ctx,x-r*.1,y-r*1.02,r*.2,r*.32,r*.06);ctx.fill();if(lw)ctx.stroke();
  for(const [dx,w] of [[-.5,.62],[.5,.62],[0,.66]]){ctx.fillStyle=body;ctx.beginPath();ctx.ellipse(x+dx*r,y,r*w,r*.82,0,0,Math.PI*2);ctx.fill();if(lw)ctx.stroke();}
  ctx.fillStyle=glow;ctx.beginPath();
  ctx.moveTo(x-r*.48,y-r*.12);ctx.lineTo(x-r*.18,y-r*.12);ctx.lineTo(x-r*.33,y-r*.42);ctx.closePath();
  ctx.moveTo(x+r*.48,y-r*.12);ctx.lineTo(x+r*.18,y-r*.12);ctx.lineTo(x+r*.33,y-r*.42);ctx.closePath();
  ctx.moveTo(x-r*.06,y+r*.02);ctx.lineTo(x+r*.06,y+r*.02);ctx.lineTo(x,y-r*.1);ctx.closePath();
  ctx.moveTo(x-r*.6,y+r*.2);const teeth=7;for(let i=1;i<=teeth;i++){const tx=x-r*.6+i*(1.2*r/teeth);ctx.lineTo(tx-r*.6/teeth,y+r*(i%2?.36:.26));ctx.lineTo(tx,y+r*(i%2?.26:.36));}
  ctx.quadraticCurveTo(x,y+r*.72,x-r*.6,y+r*.2);ctx.closePath();ctx.fill();
  ctx.restore();}
function hwGhost(ctx,x,y,s,fill,eye){ctx.save();ctx.translate(x,y);ctx.scale(s,s);ctx.fillStyle=fill;ctx.beginPath();ctx.moveTo(-40,10);ctx.bezierCurveTo(-40,-60,40,-60,40,10);ctx.lineTo(40,60);
  for(let i=0;i<4;i++){const x0=40-i*20;ctx.quadraticCurveTo(x0-5,48,x0-10,60);ctx.quadraticCurveTo(x0-15,72,x0-20,60);}ctx.closePath();ctx.fill();
  ctx.fillStyle=eye;ctx.beginPath();ctx.ellipse(-14,-6,6,10,0,0,Math.PI*2);ctx.ellipse(14,-6,6,10,0,0,Math.PI*2);ctx.fill();ctx.beginPath();ctx.ellipse(0,18,7,9,0,0,Math.PI*2);ctx.fill();ctx.restore();}
function hwWeb(ctx,cx,cy,r,a0,a1,color,lw,spokes=7,rings=6){ctx.save();ctx.strokeStyle=color;ctx.lineWidth=lw;const ang=[];for(let i=0;i<spokes;i++)ang.push(a0+(a1-a0)*i/(spokes-1));
  for(const a of ang){ctx.beginPath();ctx.moveTo(cx,cy);ctx.lineTo(cx+Math.cos(a)*r,cy+Math.sin(a)*r);ctx.stroke();}
  for(let k=1;k<=rings;k++){const rr=r*k/rings;ctx.beginPath();for(let i=0;i<ang.length;i++){const p=[cx+Math.cos(ang[i])*rr,cy+Math.sin(ang[i])*rr];if(!i){ctx.moveTo(...p);continue;}const m=(ang[i]+ang[i-1])/2,sag=rr*.86;ctx.quadraticCurveTo(cx+Math.cos(m)*sag,cy+Math.sin(m)*sag,...p);}ctx.stroke();}ctx.restore();}
function hwSpider(ctx,x,y,s,color,threadTop){ctx.save();ctx.strokeStyle=color;ctx.fillStyle=color;ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(x,threadTop);ctx.lineTo(x,y);ctx.stroke();
  ctx.lineWidth=3*s;for(const sd of [-1,1])for(let i=0;i<4;i++){ctx.beginPath();ctx.moveTo(x,y+4*s);ctx.quadraticCurveTo(x+sd*22*s,y-10*s+i*8*s,x+sd*30*s,y+(i*9-4)*s);ctx.stroke();}
  ctx.beginPath();ctx.ellipse(x,y+6*s,12*s,15*s,0,0,Math.PI*2);ctx.fill();ctx.beginPath();ctx.arc(x,y-10*s,8*s,0,Math.PI*2);ctx.fill();ctx.restore();}
function hwTomb(ctx,x,y,w,h,fill){ctx.fillStyle=fill;ctx.beginPath();ctx.moveTo(x,y+h);ctx.lineTo(x,y+w/2);ctx.arc(x+w/2,y+w/2,w/2,Math.PI,0);ctx.lineTo(x+w,y+h);ctx.closePath();ctx.fill();}
function hwCandyCorn(ctx,x,y,s,rot,ink){ctx.save();ctx.translate(x,y);ctx.rotate(rot);ctx.scale(s,s);const tri=()=>{ctx.beginPath();ctx.moveTo(0,-26);ctx.quadraticCurveTo(16,10,14,18);ctx.quadraticCurveTo(0,24,-14,18);ctx.quadraticCurveTo(-16,10,0,-26);ctx.closePath();};
  tri();ctx.save();ctx.clip();ctx.fillStyle='#ffe066';ctx.fillRect(-20,4,40,24);ctx.fillStyle=HW.orange;ctx.fillRect(-20,-10,40,14);ctx.fillStyle='#fff';ctx.fillRect(-20,-30,40,20);ctx.restore();tri();ctx.lineWidth=3;ctx.strokeStyle=ink;ctx.stroke();ctx.restore();}
function hwDrips(ctx,y,color,ink,seed,lw){const r=sRand(seed);ctx.save();ctx.fillStyle=color;ctx.strokeStyle=ink;ctx.lineWidth=lw;ctx.beginPath();ctx.moveTo(0,y-10);let x=0;
  while(x<900){const w=40+r()*70,dropX=x+w*(.3+r()*.4),len=r()<.55?18+r()*20:45+r()*75,dw=10+r()*10;
    ctx.lineTo(dropX-dw,y);ctx.lineTo(dropX-dw,y+len-dw);ctx.arc(dropX,y+len-dw,dw,Math.PI,0,true);ctx.lineTo(dropX+dw,y);x+=w;ctx.lineTo(Math.min(x,900),y);}
  ctx.lineTo(900,y-10);ctx.closePath();ctx.fill();if(lw)ctx.stroke();ctx.restore();}
function hwFog(ctx,y,color,seed){const r=sRand(seed);ctx.save();for(let i=0;i<9;i++){const x=r()*900,w=180+r()*260,yy=y+r()*70;const g=ctx.createRadialGradient(x,yy,5,x,yy,w);g.addColorStop(0,color);g.addColorStop(1,color.slice(0,7)+'00');ctx.fillStyle=g;ctx.save();ctx.translate(x,yy);ctx.scale(1,.22);ctx.translate(-x,-yy);ctx.fillRect(x-w,yy-w,w*2,w*2);ctx.restore();}ctx.restore();}
/* ---------- card layers ---------- */
function drawHwMotif(ctx,theme){
  const v=state.collection,cx=590,cy=470;ctx.save();
  if(v==='hw1'){
    const g=ctx.createLinearGradient(0,95,0,860);g.addColorStop(0,'#c8ff4a');g.addColorStop(1,'#1e8f34');ctx.fillStyle=g;ctx.fillRect(0,0,900,1260);
    for(let i=0;i<28;i+=2){const a0=i*Math.PI/14,a1=(i+1)*Math.PI/14;ctx.fillStyle='#0b5a2026';ctx.beginPath();ctx.moveTo(cx,cy);ctx.arc(cx,cy,1100,a0,a1);ctx.closePath();ctx.fill();}
    ctx.fillStyle=HW.ink;ctx.globalAlpha=.22;for(let y=120;y<850;y+=24){for(let x=(y/24%2)*12;x<900;x+=24){const d=Math.hypot(x-cx,y-cy),rr=Math.max(0,Math.min(5.5,(d-260)/50));if(rr>.8&&(x<330||y>690)){ctx.beginPath();ctx.arc(x,y,rr,0,Math.PI*2);ctx.fill();}}}ctx.globalAlpha=1;
    ctx.lineWidth=11;ctx.strokeStyle=HW.ink;ctx.fillStyle=HW.purple;ctx.beginPath();ctx.arc(cx,cy+20,300,0,Math.PI*2);ctx.fill();ctx.stroke();
    ctx.fillStyle='#9d5cff';ctx.beginPath();ctx.arc(cx,cy+20,240,0,Math.PI*2);ctx.fill();
    const r=sRand(7);ctx.lineWidth=6;for(let i=0;i<14;i++){const bx=360+r()*520,by=150+r()*620,br=8+r()*22;if(Math.hypot(bx-cx,by-cy)<250)continue;ctx.fillStyle=r()<.5?'#e9ffd0':HW.lime;ctx.beginPath();ctx.arc(bx,by,br,0,Math.PI*2);ctx.fill();ctx.stroke();ctx.fillStyle='#ffffffcc';ctx.beginPath();ctx.arc(bx-br*.35,by-br*.35,br*.25,0,Math.PI*2);ctx.fill();}
    for(const [bx,by,br] of [[90,470,34],[200,560,22],[120,650,46],[260,720,18],[60,780,20]]){ctx.lineWidth=6;ctx.fillStyle=br>30?HW.lime:'#e9ffd0';ctx.beginPath();ctx.arc(bx,by,br,0,Math.PI*2);ctx.fill();ctx.stroke();ctx.fillStyle='#ffffffcc';ctx.beginPath();ctx.arc(bx-br*.35,by-br*.35,br*.25,0,Math.PI*2);ctx.fill();}
    ctx.fillStyle=HW.ink;hwBat(ctx,820,215,1.05);hwBat(ctx,180,430,.8);
  }else if(v==='hw2'){
    const g=ctx.createLinearGradient(0,95,0,860);g.addColorStop(0,'#04120b');g.addColorStop(.6,'#0d3a24');g.addColorStop(1,'#1d6b40');ctx.fillStyle=g;ctx.fillRect(0,0,900,1260);
    scatterStars(ctx,31,55,[20,100,880,600],{min:2,max:5,alpha:[.3,.9],colors:['#d9ffe3','#ffffff'],starShare:0});
    const halo=ctx.createRadialGradient(cx,400,40,cx,400,420);halo.addColorStop(0,'#7dffa066');halo.addColorStop(1,'#7dffa000');ctx.fillStyle=halo;ctx.fillRect(100,0,800,860);
    const mg=ctx.createRadialGradient(cx-60,340,20,cx,400,250);mg.addColorStop(0,'#f2ffe9');mg.addColorStop(1,'#a7f5b9');ctx.fillStyle=mg;ctx.beginPath();ctx.arc(cx,400,250,0,Math.PI*2);ctx.fill();
    ctx.fillStyle='#7fd99433';for(const [x,y,r] of [[cx-90,330,40],[cx+80,450,55],[cx+20,300,22],[cx-40,500,30]]){ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fill();}
    ctx.fillStyle='#020a06';for(const [x,y,s] of [[400,230,.9],[820,170,1.1],[760,300,.6],[160,450,.8],[250,540,.5],[860,520,.7]])hwBat(ctx,x,y,s);
    ctx.fillStyle='#03100a';ctx.fillRect(0,760,900,120);
    for(const [x,w,h] of [[20,70,120],[120,58,90],[330,64,110],[700,76,135],[810,60,95]])hwTomb(ctx,x,760-h+40,w,h,'#05170e');
    ctx.strokeStyle='#05170e';ctx.lineWidth=6;ctx.beginPath();ctx.moveTo(0,735);ctx.lineTo(900,735);ctx.stroke();for(let x=10;x<900;x+=34){ctx.beginPath();ctx.moveTo(x,770);ctx.lineTo(x,700);ctx.stroke();ctx.beginPath();ctx.moveTo(x-6,706);ctx.lineTo(x,692);ctx.lineTo(x+6,706);ctx.fillStyle='#05170e';ctx.fill();}
    hwFog(ctx,740,'#9dffb855',3);hwFog(ctx,800,'#c8ffd444',9);
  }else if(v==='hw3'){
    ctx.fillStyle='#ff8a1f';ctx.fillRect(0,0,900,1260);
    for(let i=0;i<32;i+=2){const a0=i*Math.PI/16,a1=(i+1)*Math.PI/16;ctx.fillStyle='#ff6a00';ctx.beginPath();ctx.moveTo(cx,cy);ctx.arc(cx,cy,1100,a0,a1);ctx.closePath();ctx.fill();}
    const gl=ctx.createRadialGradient(cx,cy,10,cx,cy,330);gl.addColorStop(0,'#ffe9a8');gl.addColorStop(1,'#ffe9a800');ctx.fillStyle=gl;ctx.fillRect(0,95,900,760);
    ctx.fillStyle=HW.ink;ctx.globalAlpha=.2;for(let y=120;y<850;y+=24){for(let x=(y/24%2)*12;x<900;x+=24){const d=Math.hypot(x-cx,y-cy),rr=Math.max(0,Math.min(5.5,(d-280)/50));if(rr>.8&&(x<330||y>690)){ctx.beginPath();ctx.arc(x,y,rr,0,Math.PI*2);ctx.fill();}}}ctx.globalAlpha=1;
    hwWeb(ctx,900,95,330,Math.PI*.5,Math.PI,'#14081fcc',3,7,6);
    hwSpider(ctx,760,300,1.1,HW.ink,95);
    hwPumpkin(ctx,150,720,105,HW.pumpkin,HW.ink,8,'#ffe066');
    hwPumpkin(ctx,300,800,58,'#ffa53d',HW.ink,7,'#ffe066');
    hwCandyCorn(ctx,400,250,1.1,-.4,HW.ink);hwCandyCorn(ctx,850,520,1,.5,HW.ink);hwCandyCorn(ctx,80,470,.9,.3,HW.ink);hwCandyCorn(ctx,250,560,.8,-.5,HW.ink);
  }else if(v==='hw4'){
    const g=ctx.createLinearGradient(0,95,0,860);g.addColorStop(0,'#12031a');g.addColorStop(.6,'#3d0a35');g.addColorStop(1,'#7a0f2a');ctx.fillStyle=g;ctx.fillRect(0,0,900,1260);
    scatterStars(ctx,13,50,[20,100,880,640],{min:2,max:5,alpha:[.3,.9],colors:['#ffd9e2','#ffffff'],starShare:0});
    const halo=ctx.createRadialGradient(cx,420,60,cx,420,440);halo.addColorStop(0,'#ff2a4a77');halo.addColorStop(1,'#ff2a4a00');ctx.fillStyle=halo;ctx.fillRect(80,0,820,860);
    const mg=ctx.createRadialGradient(cx-70,350,20,cx,420,280);mg.addColorStop(0,'#ff8a7a');mg.addColorStop(.6,'#e0213a');mg.addColorStop(1,'#8a0b22');ctx.fillStyle=mg;ctx.beginPath();ctx.arc(cx,420,280,0,Math.PI*2);ctx.fill();
    ctx.fillStyle='#6e081c55';for(const [x,y,r] of [[cx-110,340,46],[cx+95,470,62],[cx+30,300,25],[cx-50,520,34],[cx+150,330,20]]){ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fill();}
    hwWeb(ctx,900,95,360,Math.PI*.5,Math.PI,'#ffd9e266',2.5,7,7);
    hwSpider(ctx,150,520,1.2,'#ffd9e2',95);
    ctx.globalAlpha=.55;hwGhost(ctx,840,250,.75,'#ffe9ee','#3a0b3f');ctx.globalAlpha=.35;hwGhost(ctx,140,700,.8,'#ffe9ee','#3a0b3f');ctx.globalAlpha=1;
    ctx.fillStyle='#0c0310';for(const [x,y,s] of [[800,140,.8],[690,180,.5]])hwBat(ctx,x,y,s);
    hwFog(ctx,780,'#ff9bb044',5);
  }
  ctx.restore();
}
function drawHwHeader(ctx,theme){
  const v=state.collection;const lg=state.league==='KHL'?'KHL · S01':'NHL · S01';
  if(v==='hw1'){ctx.fillStyle=HW.lime;ctx.fillRect(0,0,900,92);hwDrips(ctx,92,HW.lime,HW.ink,21,7);
    outlineText(ctx,'HALLOWEEN',46,66,50,'#ffffff',HW.ink,11,380);outlineText(ctx,lg,852,62,24,'#ffffff',HW.ink,7,230,'right');}
  else if(v==='hw3'){ctx.fillStyle=HW.ink;ctx.fillRect(0,0,900,92);ctx.fillStyle=HW.orange;ctx.fillRect(0,88,900,8);
    outlineText(ctx,'HALLOWEEN',46,66,50,HW.orange,'#000',0,380);outlineText(ctx,lg,852,62,24,'#ffd84d','#000',0,230,'right');}
  else{const dark=v==='hw2'?'#020a06':'#0c0310',acc=v==='hw2'?HW.slime:'#ff4a64';ctx.fillStyle=dark;ctx.fillRect(0,0,900,92);
    ctx.save();ctx.shadowColor=acc;ctx.shadowBlur=22;outlineText(ctx,'HALLOWEEN',46,66,46,acc,0,0,380);ctx.restore();
    outlineText(ctx,lg,852,62,22,'#ffffffcc',0,0,230,'right');ctx.fillStyle=acc;ctx.globalAlpha=.6;ctx.fillRect(0,90,900,3);ctx.globalAlpha=1;}
}
function drawHwPlate(ctx,theme,level){
  const v=state.collection,ovr=String(state.baseOvr+level);const x=35,y=112,w=270,h=250;
  if(v==='hw1'||v==='hw3'){const body=v==='hw1'?HW.purple:HW.orange,tag=v==='hw1'?HW.lime:'#ffd84d';
    ctx.fillStyle=HW.ink;sRound(ctx,x+8,y+10,w,h,30);ctx.fill();ctx.fillStyle=body;sRound(ctx,x,y,w,h,30);ctx.fill();ctx.lineWidth=8;ctx.strokeStyle=HW.ink;ctx.stroke();
    ctx.fillStyle='#ffffff40';sRound(ctx,x+14,y+14,w-28,70,16);ctx.fill();
    outlineText(ctx,ovr,x+w/2,y+160,148,'#ffffff',HW.ink,14,235,'center');
    ctx.fillStyle=tag;sRound(ctx,x+22,y+186,96,40,12);ctx.fill();ctx.lineWidth=5;ctx.strokeStyle=HW.ink;ctx.stroke();outlineText(ctx,'OVR',x+70,y+216,22,HW.ink,0,0,80,'center');
    ctx.fillStyle=HW.ink;sRound(ctx,x+w-118,y+186,96,40,12);ctx.fill();outlineText(ctx,state.position,x+w-70,y+217,24,'#ffffff',0,0,80,'center');
  }else{const acc=v==='hw2'?HW.slime:'#ff4a64',acc2=v==='hw2'?'#c8ffd4':'#ffb3c2',inkD=v==='hw2'?'#03140b':'#1a0410';
    ctx.fillStyle='#ffffff14';sRound(ctx,x,y,w,h,30);ctx.fill();ctx.lineWidth=3;ctx.strokeStyle=acc+'cc';ctx.stroke();
    ctx.save();ctx.shadowColor=acc;ctx.shadowBlur=30;outlineText(ctx,ovr,x+w/2,y+160,148,'#ffffff',inkD,8,235,'center');ctx.restore();
    ctx.fillStyle=acc;sRound(ctx,x+22,y+186,96,40,12);ctx.fill();outlineText(ctx,'OVR',x+70,y+216,22,inkD,0,0,80,'center');
    ctx.fillStyle=acc2;sRound(ctx,x+w-118,y+186,96,40,12);ctx.fill();outlineText(ctx,state.position,x+w-70,y+217,24,inkD,0,0,80,'center');}
}
function drawHwFront(ctx,theme){
  const v=state.collection;ctx.save();
  if(v==='hw1'){hwDrips(ctx,850,'#4ad04f',HW.ink,44,0);}
  if(v==='hw2'){hwFog(ctx,815,'#c8ffd455',17);}
  if(v==='hw4'){hwFog(ctx,815,'#ffb3c244',23);}
  ctx.restore();
}
function drawHwFrame(ctx,theme){
  const v=state.collection;ctx.save();
  if(v==='hw1'||v==='hw3'){ctx.lineWidth=14;ctx.strokeStyle=HW.ink;sRound(ctx,0,0,900,1260,26);ctx.stroke();}
  else{const acc=v==='hw2'?HW.slime:'#ff4a64';ctx.lineWidth=6;ctx.strokeStyle=acc+'88';ctx.shadowColor=acc;ctx.shadowBlur=16;sRound(ctx,5,5,890,1250,24);ctx.stroke();}
  ctx.globalAlpha=.6;ctx.fillStyle=v==='hw3'?HW.orange:(v==='hw4'?'#ff4a64':HW.lime);for(const [x,y,s] of [[790,905,.42],[850,945,.28]])hwBat(ctx,x,y,s);
  ctx.restore();
}
