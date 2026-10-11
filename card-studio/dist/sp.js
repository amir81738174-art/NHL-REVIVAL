'use strict';
/* STEAMPUNK: four design directions. Original generic artwork (gears, pipes, clock, airship). */
const SK={brass:'#d4a24c',brassL:'#f3d28a',brassD:'#8a5a1c',copper:'#c8663a',copperD:'#7a3418',leather:'#2a1810',ink:'#1a0f08',navy:'#0f2b4f',paper:'#e9f2ff',teal:'#3fa59a',tealD:'#15453f',sepia:'#f4dcb0'};
Object.assign(collections,{
  sp2:{name:'Steampunk · Blueprint',fileTag:'SteampunkBlueprint',label:'STEAMPUNK',issue:'SEASON 01',eyebrow:'STEAMPUNK · BLUEPRINT',title:'Чертёж изобретателя.',hint:'Синий чертёж: сетка, контурные шестерни, схема дирижабля и размерные линии.',surfaceA:'#1a4a80',surfaceB:'#0b2347',ink:'#eaf3ff',muted:'#8fb4e0',band:'#081a36',plate:'#000',stats:'#0b2244',statInk:'#eaf3ff',dark:true,accentA:'#ffffff',accentB:'#ffcf5a',numInk:'#ffffff14'},
});
/* ---------- shapes ---------- */
function skGear(ctx,x,y,r,teeth,rot,fill,stroke,lw,hole=.32,spokes=0){ctx.save();ctx.translate(x,y);ctx.rotate(rot);ctx.beginPath();const tH=r*.16,n=teeth*2;
  for(let i=0;i<n;i++){const a0=i*Math.PI*2/n,a1=(i+1)*Math.PI*2/n,rr=i%2?r-tH:r;const k=i%2?0:.18;ctx.lineTo(Math.cos(a0+(a1-a0)*k)*rr,Math.sin(a0+(a1-a0)*k)*rr);ctx.lineTo(Math.cos(a1-(a1-a0)*k)*rr,Math.sin(a1-(a1-a0)*k)*rr);}
  ctx.closePath();
  if(spokes){const ri=r*.68;ctx.moveTo(ri,0);ctx.arc(0,0,ri,0,Math.PI*2,true);}
  ctx.moveTo(r*hole,0);ctx.arc(0,0,r*hole,0,Math.PI*2,true);
  if(fill){ctx.fillStyle=fill;ctx.fill('evenodd');}if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=lw;ctx.stroke();}
  if(spokes&&fill){for(let i=0;i<spokes;i++){ctx.save();ctx.rotate(i*Math.PI*2/spokes);ctx.fillStyle=fill;ctx.fillRect(r*hole*.9,-r*.07,r*.68-r*hole*.9+2,r*.14);if(stroke){ctx.strokeRect(r*hole*.9,-r*.07,r*.68-r*hole*.9+2,r*.14);}ctx.restore();}}
  ctx.restore();}
function skMetal(ctx,x0,y0,x1,y1,c){const g=ctx.createLinearGradient(x0,y0,x1,y1);g.addColorStop(0,c[0]);g.addColorStop(.35,c[1]);g.addColorStop(.55,c[2]);g.addColorStop(1,c[3]);return g;}
const BRASS=['#f6dc9a','#d4a24c','#a8742c','#e8c071'],COPPER=['#f0a37a','#c8663a','#8a3c1c','#d9825a'];
function skRivet(ctx,x,y,r){const g=ctx.createRadialGradient(x-r*.35,y-r*.35,r*.1,x,y,r);g.addColorStop(0,'#fff2c8');g.addColorStop(.5,'#c8923c');g.addColorStop(1,'#5a3a12');ctx.fillStyle=g;ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fill();}
function skPipe(ctx,x0,y0,x1,y1,w,cols){ctx.save();const horiz=Math.abs(x1-x0)>Math.abs(y1-y0);const g=horiz?ctx.createLinearGradient(0,y0-w/2,0,y0+w/2):ctx.createLinearGradient(x0-w/2,0,x0+w/2,0);g.addColorStop(0,cols[2]);g.addColorStop(.35,cols[0]);g.addColorStop(.6,cols[1]);g.addColorStop(1,cols[2]);ctx.fillStyle=g;
  if(horiz)ctx.fillRect(Math.min(x0,x1),y0-w/2,Math.abs(x1-x0),w);else ctx.fillRect(x0-w/2,Math.min(y0,y1),w,Math.abs(y1-y0));ctx.restore();}
function skValve(ctx,x,y,r,c){ctx.save();ctx.strokeStyle=c;ctx.lineWidth=r*.22;ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.stroke();for(let i=0;i<4;i++){ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x+Math.cos(i*Math.PI/2+.4)*r,y+Math.sin(i*Math.PI/2+.4)*r);ctx.stroke();}ctx.fillStyle=c;ctx.beginPath();ctx.arc(x,y,r*.22,0,Math.PI*2);ctx.fill();ctx.restore();}
function skSteam(ctx,x,y,s,color,seed){const r=sRand(seed);ctx.save();ctx.fillStyle=color;for(let i=0;i<7;i++){const cx=x+(r()-.5)*90*s,cy=y-i*28*s-r()*10,rr=(18+i*6+r()*10)*s;ctx.globalAlpha=Math.max(0,.55-i*.07);ctx.beginPath();ctx.arc(cx,cy,rr,0,Math.PI*2);ctx.fill();}ctx.restore();}
function skCloud(ctx,x,y,s,color){ctx.save();ctx.fillStyle=color;ctx.beginPath();for(const [dx,dy,r] of [[0,0,40],[45,-15,50],[95,0,38],[50,15,40],[-35,12,28],[125,14,26]])ctx.arc(x+dx*s,y+dy*s,r*s,0,Math.PI*2);ctx.fill();ctx.restore();}
function skAirship(ctx,x,y,s,body,detail){ctx.save();ctx.translate(x,y);ctx.scale(s,s);ctx.fillStyle=body;
  ctx.beginPath();ctx.ellipse(0,0,150,46,0,0,Math.PI*2);ctx.fill();
  ctx.beginPath();ctx.moveTo(-130,-10);ctx.lineTo(-185,-48);ctx.lineTo(-175,0);ctx.lineTo(-185,48);ctx.lineTo(-130,10);ctx.closePath();ctx.fill();
  ctx.strokeStyle=detail;ctx.lineWidth=2;for(const k of [-.5,0,.5]){ctx.beginPath();ctx.ellipse(0,0,150,46*Math.abs(k)+1,0,0,Math.PI*2);ctx.stroke();}
  for(const dx of [-60,0,60]){ctx.beginPath();ctx.moveTo(dx,40);ctx.lineTo(dx*.6,72);ctx.stroke();}
  ctx.fillStyle=body;sRound(ctx,-62,70,124,26,8);ctx.fill();ctx.fillStyle=detail;for(let i=0;i<5;i++){ctx.beginPath();ctx.arc(-44+i*22,83,5,0,Math.PI*2);ctx.fill();}
  ctx.fillStyle=body;ctx.fillRect(150,-4,16,8);ctx.beginPath();ctx.ellipse(170,0,5,24,0,0,Math.PI*2);ctx.fill();ctx.restore();}
function skClock(ctx,x,y,r,face,ink,rim){ctx.save();ctx.fillStyle=rim;ctx.beginPath();ctx.arc(x,y,r*1.08,0,Math.PI*2);ctx.fill();ctx.fillStyle=face;ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fill();
  ctx.strokeStyle=ink;ctx.fillStyle=ink;for(let i=0;i<60;i++){const a=i*Math.PI/30,big=i%5===0;ctx.lineWidth=big?6:2;ctx.beginPath();ctx.moveTo(x+Math.cos(a)*r*(big?.82:.9),y+Math.sin(a)*r*(big?.82:.9));ctx.lineTo(x+Math.cos(a)*r*.96,y+Math.sin(a)*r*.96);ctx.stroke();}
  const nums=['XII','I','II','III','IIII','V','VI','VII','VIII','IX','X','XI'];ctx.font=`${Math.round(r*.11)}px Termina, Arial`;ctx.textAlign='center';ctx.textBaseline='middle';
  nums.forEach((t,i)=>{const a=i*Math.PI/6-Math.PI/2;ctx.fillText(t,x+Math.cos(a)*r*.7,y+Math.sin(a)*r*.7);});
  ctx.strokeStyle=ink;ctx.lineCap='round';ctx.lineWidth=r*.035;ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x+Math.cos(-2.2)*r*.45,y+Math.sin(-2.2)*r*.45);ctx.stroke();ctx.lineWidth=r*.022;ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x+Math.cos(-.75)*r*.66,y+Math.sin(-.75)*r*.66);ctx.stroke();ctx.restore();}
function skPlateMetal(ctx,x,y,w,h,cols,ink){ctx.save();ctx.fillStyle='#00000066';sRound(ctx,x+6,y+8,w,h,18);ctx.fill();ctx.fillStyle=skMetal(ctx,x,y,x+w,y+h,cols);sRound(ctx,x,y,w,h,18);ctx.fill();ctx.lineWidth=4;ctx.strokeStyle=ink;ctx.stroke();
  ctx.strokeStyle='#ffffff55';ctx.lineWidth=2;sRound(ctx,x+10,y+10,w-20,h-20,12);ctx.stroke();for(const [dx,dy] of [[18,18],[w-18,18],[18,h-18],[w-18,h-18]])skRivet(ctx,x+dx,y+dy,7);ctx.restore();}
/* ---------- card layers ---------- */
function drawSpMotif(ctx,theme){
  const v=state.collection,cx=590,cy=470;ctx.save();
  if(v==='sp1'){
    const g=ctx.createRadialGradient(cx,cy,40,cx,cy,620);g.addColorStop(0,'#5a3820');g.addColorStop(1,'#140b06');ctx.fillStyle=g;ctx.fillRect(0,0,900,1260);
    ctx.globalAlpha=.08;const r=sRand(4);for(let i=0;i<900;i++){ctx.fillStyle=r()<.5?'#000':'#fff';ctx.fillRect(r()*900,95+r()*760,2,2);}ctx.globalAlpha=1;
    const glow=ctx.createRadialGradient(cx,cy,10,cx,cy,340);glow.addColorStop(0,'#ffcf7a66');glow.addColorStop(1,'#ffcf7a00');ctx.fillStyle=glow;ctx.fillRect(0,95,900,760);
    skGear(ctx,cx,cy,300,24,.1,skMetal(ctx,cx-300,cy-300,cx+300,cy+300,BRASS),'#3a2410',5,.3,8);
    skGear(ctx,820,180,120,14,.3,skMetal(ctx,700,60,940,300,COPPER),'#3a1a0c',4,.3,5);
    skGear(ctx,150,640,150,16,.2,skMetal(ctx,0,490,300,790,COPPER),'#3a1a0c',4,.3,6);
    skGear(ctx,320,780,80,10,.5,skMetal(ctx,240,700,400,860,BRASS),'#3a2410',4,.35,0);
    ctx.fillStyle='#140b06aa';ctx.beginPath();ctx.arc(cx,cy,190,0,Math.PI*2);ctx.fill();
  }else if(v==='sp2'){
    const g=ctx.createLinearGradient(0,95,0,860);g.addColorStop(0,'#1d5390');g.addColorStop(1,'#0c2a55');ctx.fillStyle=g;ctx.fillRect(0,0,900,1260);
    ctx.strokeStyle='#ffffff14';ctx.lineWidth=1;for(let x=0;x<=900;x+=30){ctx.beginPath();ctx.moveTo(x,95);ctx.lineTo(x,860);ctx.stroke();}for(let y=95;y<=860;y+=30){ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(900,y);ctx.stroke();}
    ctx.strokeStyle='#ffffff26';ctx.lineWidth=2;for(let x=0;x<=900;x+=150){ctx.beginPath();ctx.moveTo(x,95);ctx.lineTo(x,860);ctx.stroke();}for(let y=95;y<=860;y+=150){ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(900,y);ctx.stroke();}
    skGear(ctx,cx,cy,290,22,.1,null,'#ffffffcc',3,.3,6);skGear(ctx,cx,cy,250,22,.1,null,'#ffffff55',1.5,.0,0);
    ctx.setLineDash([10,8]);ctx.strokeStyle='#ffffff88';ctx.lineWidth=2;ctx.beginPath();ctx.arc(cx,cy,330,0,Math.PI*2);ctx.stroke();ctx.beginPath();ctx.moveTo(cx-360,cy);ctx.lineTo(cx+360,cy);ctx.moveTo(cx,cy-360);ctx.lineTo(cx,cy+360);ctx.stroke();ctx.setLineDash([]);
    skGear(ctx,140,650,120,14,.2,null,'#ffffffcc',3,.3,5);skGear(ctx,265,760,62,10,.4,null,'#ffffffaa',3,.35,0);skGear(ctx,830,190,80,12,.1,null,'#ffffffaa',3,.3,0);
    ctx.save();ctx.globalAlpha=.9;ctx.strokeStyle='#ffffffcc';ctx.lineWidth=2;ctx.translate(165,470);ctx.scale(.55,.55);ctx.beginPath();ctx.ellipse(0,0,150,46,0,0,Math.PI*2);ctx.stroke();ctx.beginPath();ctx.ellipse(0,0,150,23,0,0,Math.PI*2);ctx.stroke();ctx.beginPath();ctx.moveTo(-130,-10);ctx.lineTo(-185,-48);ctx.lineTo(-175,0);ctx.lineTo(-185,48);ctx.lineTo(-130,10);ctx.stroke();sRound(ctx,-62,70,124,26,8);ctx.stroke();for(const dx of [-60,0,60]){ctx.beginPath();ctx.moveTo(dx,40);ctx.lineTo(dx*.6,72);ctx.stroke();}ctx.restore();
    ctx.fillStyle='#ffffffaa';ctx.font='16px Arial';ctx.fillText('FIG. 01 — AIRSHIP',90,540);ctx.fillText('Ø 580',cx+200,cy-300);
    ctx.strokeStyle='#ffcf5a';ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(60,820);ctx.lineTo(380,820);ctx.moveTo(60,810);ctx.lineTo(60,830);ctx.moveTo(380,810);ctx.lineTo(380,830);ctx.stroke();ctx.fillStyle='#ffcf5a';ctx.fillText('SCALE 1:20',170,812);
  }else if(v==='sp3'){
    const g=ctx.createLinearGradient(0,95,0,860);g.addColorStop(0,'#ffe2a8');g.addColorStop(.5,'#ffb06a');g.addColorStop(1,'#c8582e');ctx.fillStyle=g;ctx.fillRect(0,0,900,1260);
    const sun=ctx.createRadialGradient(cx,560,20,cx,560,360);sun.addColorStop(0,'#fff6d8');sun.addColorStop(.35,'#ffd890aa');sun.addColorStop(1,'#ffd89000');ctx.fillStyle=sun;ctx.fillRect(0,95,900,760);
    ctx.fillStyle='#fff3d6';ctx.beginPath();ctx.arc(cx,560,170,0,Math.PI*2);ctx.fill();
    skCloud(ctx,120,240,1,'#fff1d8cc');skCloud(ctx,700,170,.8,'#fff1d8aa');skCloud(ctx,330,420,.7,'#ffe0b8aa');
    skAirship(ctx,700,270,.85,'#5a2a14','#c8663a');skAirship(ctx,190,330,.4,'#7a3a1c','#d9825a');
    ctx.fillStyle='#4a2010';const r=sRand(12);let x=-10;while(x<910){const w=40+r()*60,h=60+r()*120;ctx.fillRect(x,860-h,w,h);if(r()<.5){ctx.fillRect(x+w*.3,860-h-70-r()*60,16,130);skSteam(ctx,x+w*.3+8,860-h-90,.6,'#fff1d8',x|0);ctx.fillStyle='#4a2010';}x+=w+4;}
    skGear(ctx,110,700,110,14,.2,skMetal(ctx,0,590,220,810,COPPER),'#3a1a0c',4,.3,5);
  }else if(v==='sp4'){
    const g=ctx.createRadialGradient(cx,cy,40,cx,cy,640);g.addColorStop(0,'#3d8f84');g.addColorStop(1,'#0c2622');ctx.fillStyle=g;ctx.fillRect(0,0,900,1260);
    skClock(ctx,cx,cy-10,300,'#e9f5ee','#14332e',skMetal(ctx,cx-320,cy-320,cx+320,cy+320,COPPER));
    skGear(ctx,cx-250,cy-250,90,12,.2,skMetal(ctx,cx-340,cy-340,cx-160,cy-160,BRASS),'#3a2410',3,.3,0);
    skGear(ctx,cx+260,cy+230,110,14,.3,skMetal(ctx,cx+150,cy+120,cx+370,cy+340,BRASS),'#3a2410',3,.3,5);
    skPipe(ctx,0,760,900,760,34,['#f0a37a','#c8663a','#6a2c12']);skPipe(ctx,90,560,90,760,30,['#f0a37a','#c8663a','#6a2c12']);skPipe(ctx,260,640,260,760,24,['#f6dc9a','#d4a24c','#7a4f18']);
    for(const x of [60,230,420,700]){ctx.fillStyle=skMetal(ctx,x,740,x+60,780,BRASS);ctx.fillRect(x,738,60,44);}
    skValve(ctx,90,560,34,'#d4a24c');skValve(ctx,260,640,26,'#f0a37a');
    skSteam(ctx,90,520,1.1,'#e9fffa',7);skSteam(ctx,830,740,1,'#e9fffa',19);
  }
  ctx.restore();
}
function drawSpHeader(ctx,theme){
  const v=state.collection;const lg=state.league==='KHL'?'KHL · S01':'NHL · S01';
  if(v==='sp1'||v==='sp3'){ctx.fillStyle=skMetal(ctx,0,0,0,92,v==='sp1'?BRASS:COPPER);ctx.fillRect(0,0,900,92);ctx.fillStyle='#2a1608';ctx.fillRect(0,88,900,6);
    for(const x of [18,882])for(const y of [20,70])skRivet(ctx,x,y,7);
    outlineText(ctx,'STEAMPUNK',46,66,46,'#2a1608',0,0,380);outlineText(ctx,lg,852,62,22,'#2a1608',0,0,230,'right');}
  else if(v==='sp2'){ctx.fillStyle='#081a36';ctx.fillRect(0,0,900,92);ctx.strokeStyle='#ffffffaa';ctx.lineWidth=2;ctx.strokeRect(14,12,872,68);
    outlineText(ctx,'STEAMPUNK',40,62,40,'#ffffff',0,0,380);outlineText(ctx,'DWG NO. 01 · '+lg,860,58,18,'#ffcf5a',0,0,320,'right');}
  else{ctx.fillStyle='#0a1f1c';ctx.fillRect(0,0,900,92);ctx.fillStyle=skMetal(ctx,0,86,0,96,COPPER);ctx.fillRect(0,86,900,8);
    outlineText(ctx,'STEAMPUNK',46,64,44,'#f0a37a',0,0,380);outlineText(ctx,lg,852,60,22,'#eafff9cc',0,0,230,'right');}
}
function drawSpPlate(ctx,theme,level){
  const v=state.collection,ovr=String(state.baseOvr+level);const x=35,y=112,w=270,h=250;
  if(v==='sp2'){ctx.fillStyle='#0b2347cc';ctx.fillRect(x,y,w,h);ctx.strokeStyle='#ffffff';ctx.lineWidth=3;ctx.strokeRect(x,y,w,h);ctx.lineWidth=1;ctx.strokeRect(x+8,y+8,w-16,h-16);
    outlineText(ctx,ovr,x+w/2,y+158,148,'#ffffff',0,0,235,'center');ctx.strokeStyle='#ffcf5a';ctx.lineWidth=2;ctx.strokeRect(x+22,y+186,96,40);outlineText(ctx,'OVR',x+70,y+215,22,'#ffcf5a',0,0,80,'center');
    ctx.fillStyle='#ffffff';ctx.fillRect(x+w-118,y+186,96,40);outlineText(ctx,state.position,x+w-70,y+216,24,'#0b2347',0,0,80,'center');return;}
  const cols=v==='sp3'?COPPER:(v==='sp4'?COPPER:BRASS),ink=v==='sp4'?'#0a1f1c':'#2a1608';
  skPlateMetal(ctx,x,y,w,h,cols,ink);
  outlineText(ctx,ovr,x+w/2+2,y+162,148,'#00000055',0,0,235,'center');outlineText(ctx,ovr,x+w/2,y+158,148,ink,0,0,235,'center');
  ctx.fillStyle=ink;sRound(ctx,x+28,y+186,90,38,10);ctx.fill();outlineText(ctx,'OVR',x+73,y+214,20,cols[0],0,0,80,'center');
  ctx.fillStyle=ink;sRound(ctx,x+w-118,y+186,90,38,10);ctx.fill();outlineText(ctx,state.position,x+w-73,y+215,22,cols[0],0,0,80,'center');
}
function drawSpFront(ctx,theme){
  const v=state.collection;ctx.save();
  if(v==='sp1'){skGear(ctx,850,800,70,10,.3,skMetal(ctx,780,730,920,870,BRASS),'#3a2410',3,.35,0);}
  if(v==='sp4'){skSteam(ctx,700,850,.9,'#e9fffa',33);}
  ctx.restore();
}
function drawSpFrame(ctx,theme){
  const v=state.collection;ctx.save();
  if(v==='sp2'){ctx.strokeStyle='#ffffffaa';ctx.lineWidth=3;sRound(ctx,6,6,888,1248,22);ctx.stroke();}
  else{const cols=v==='sp1'?BRASS:COPPER;ctx.lineWidth=12;ctx.strokeStyle=skMetal(ctx,0,0,900,1260,cols);sRound(ctx,6,6,888,1248,22);ctx.stroke();
    for(const [x,y] of [[22,22],[878,22],[22,1238],[878,1238]])skRivet(ctx,x,y,9);}
  ctx.globalAlpha=.55;skGear(ctx,815,915,26,10,.2,null,v==='sp2'?'#ffcf5a':(v==='sp4'?'#f0a37a':'#d4a24c'),3,.35,0);skGear(ctx,850,945,16,8,.5,null,v==='sp2'?'#ffcf5a':(v==='sp4'?'#f0a37a':'#d4a24c'),3,.35,0);
  ctx.restore();
}
