'use strict';
/* DNA · REVIVAL: the player's code. Glowing double helixes and a node network behind the player,
   the photo in one colour (duotone) under a sci-fi HUD frame with chamfered corners, the last
   name standing up the left edge in chrome letters, the line (FWD / DEF / GK) on the right.
   Five looks share one layout. */
const DNA_STYLES={
  dna1:{name:'DNA · Ice',a:'#8fd8ff',b:'#ff2a3a',deep:'#03060d',glow:'#4fb8ff',tint:'#9fc9ff',chrome:['#ffffff','#bfe6ff','#4f9fe0','#e8f6ff']},
  dna2:{name:'DNA · Blood',a:'#ff4a4a',b:'#ffffff',deep:'#0a0203',glow:'#ff1e2e',tint:'#ff6a6a',chrome:['#ffffff','#ffc2c2','#d11a26','#ffe8e8']},
  dna3:{name:'DNA · Toxic',a:'#7dff6a',b:'#ff2bd6',deep:'#020a04',glow:'#39ff4a',tint:'#9dff8a',chrome:['#ffffff','#d6ffc9','#2fbf3a','#f0ffe8']},
  dna4:{name:'DNA · Gold',a:'#ffd36a',b:'#ff2a3a',deep:'#0a0702',glow:'#ffb020',tint:'#ffd890',chrome:['#fffbe8','#ffe7a3','#c98a12','#fff5d6']},
  dna5:{name:'DNA · Ultraviolet',a:'#c79bff',b:'#3df5ff',deep:'#07031a',glow:'#9b5cff',tint:'#c4a6ff',chrome:['#ffffff','#e6d6ff','#7a3cff','#d6fbff']},
};
for(const [key,s] of Object.entries(DNA_STYLES)){
  collections[key]={name:s.name,fileTag:'DNA',label:'REVIVAL',issue:'DNA',eyebrow:s.name.toUpperCase()+' · REVIVAL',title:'Код игрока.',
    hint:'Светящиеся спирали ДНК и сеть узлов за игроком, фото в одном цвете под HUD-рамкой, фамилия вертикально хромом.',
    surfaceA:s.deep,surfaceB:s.deep,ink:'#ffffff',muted:'#b9c4d6',band:s.deep,plate:'#000',stats:s.deep,statInk:'#ffffff',dark:true,accentA:s.a,accentB:s.b,numInk:'#ffffff00'};
}
const dnaS=()=>DNA_STYLES[state.collection]||DNA_STYLES.dna1;
const dnaFont=size=>`900 ${size}px Termina, "Arial Black", Arial, sans-serif`;
const dnaLine=()=>({G:'GK',D:'DEF',LD:'DEF',RD:'DEF'}[state.position]||'FWD');

/* A double helix from (x0,y0) to (x1,y1): two strands, rungs between them, glowing nodes. The
   strand in front is brighter, so it reads in depth. */
function dnaHelix(ctx,x0,y0,x1,y1,amp,turns,s,alpha,phase=0){
  const len=Math.hypot(x1-x0,y1-y0),ang=Math.atan2(y1-y0,x1-x0),steps=Math.round(len/6);
  ctx.save();ctx.translate(x0,y0);ctx.rotate(ang);ctx.globalAlpha=alpha;ctx.lineCap='round';
  const at=(t,k)=>Math.sin(t/len*turns*Math.PI*2+phase+k*Math.PI)*amp;
  for(let t=0;t<=len;t+=len/(turns*10)){
    const y1r=at(t,0),y2r=at(t,1),depth=Math.cos(t/len*turns*Math.PI*2+phase);
    ctx.strokeStyle=s.a;ctx.lineWidth=3;ctx.globalAlpha=alpha*(.35+.25*Math.abs(depth));ctx.beginPath();ctx.moveTo(t,y1r);ctx.lineTo(t,y2r);ctx.stroke();
  }
  for(const k of [0,1]){
    ctx.shadowColor=s.glow;ctx.shadowBlur=18;
    for(let i=0;i<steps;i++){
      const t=i*len/steps,t2=(i+1)*len/steps,front=Math.cos(t/len*turns*Math.PI*2+phase+k*Math.PI)>0;
      ctx.globalAlpha=alpha*(front?1:.4);ctx.strokeStyle=front?'#ffffff':s.a;ctx.lineWidth=front?7:4;
      ctx.beginPath();ctx.moveTo(t,at(t,k));ctx.lineTo(t2,at(t2,k));ctx.stroke();
    }
    for(let t=0;t<=len;t+=len/(turns*5)){const front=Math.cos(t/len*turns*Math.PI*2+phase+k*Math.PI)>0;ctx.globalAlpha=alpha*(front?1:.5);ctx.fillStyle=front?'#ffffff':s.a;ctx.beginPath();ctx.arc(t,at(t,k),front?7:4,0,Math.PI*2);ctx.fill();}
  }
  ctx.restore();
}
// The chamfered HUD outline: corners cut at 45°.
function dnaHud(ctx,x,y,w,h,c){ctx.beginPath();ctx.moveTo(x+c,y);ctx.lineTo(x+w-c,y);ctx.lineTo(x+w,y+c);ctx.lineTo(x+w,y+h-c);ctx.lineTo(x+w-c,y+h);ctx.lineTo(x+c,y+h);ctx.lineTo(x,y+h-c);ctx.lineTo(x,y+c);ctx.closePath();}
// Chrome letters: a vertical metallic gradient, a light outline and a glow.
function dnaChrome(ctx,text,x,y,size,s,maxWidth,align='left'){
  ctx.font=dnaFont(size);while(ctx.measureText(text).width>maxWidth&&size>20){size-=2;ctx.font=dnaFont(size);}
  const g=ctx.createLinearGradient(0,y-size,0,y);s.chrome.forEach((c,i)=>g.addColorStop(i/(s.chrome.length-1),c));
  ctx.textAlign=align;ctx.textBaseline='alphabetic';ctx.shadowColor=s.glow;ctx.shadowBlur=22;ctx.fillStyle=g;ctx.fillText(text,x,y);
  ctx.shadowColor='transparent';ctx.lineWidth=2;ctx.strokeStyle='#ffffffb0';ctx.strokeText(text,x,y);ctx.textAlign='left';return size;}

function drawDnaMotif(ctx){
  const s=dnaS(),r=sRand(29);ctx.save();ctx.beginPath();ctx.rect(0,95,900,770);ctx.clip();
  ctx.fillStyle=s.deep;ctx.fillRect(0,95,900,770);
  const glow=ctx.createRadialGradient(560,420,40,560,420,560);glow.addColorStop(0,s.glow+'40');glow.addColorStop(1,s.glow+'00');ctx.fillStyle=glow;ctx.fillRect(0,95,900,770);
  // node network
  const pts=[];for(let i=0;i<46;i++)pts.push([r()*900,100+r()*760]);
  ctx.strokeStyle=s.a;ctx.lineWidth=1;for(let i=0;i<pts.length;i++)for(let j=i+1;j<pts.length;j++){const d=Math.hypot(pts[i][0]-pts[j][0],pts[i][1]-pts[j][1]);if(d<130){ctx.globalAlpha=.22*(1-d/130);ctx.beginPath();ctx.moveTo(...pts[i]);ctx.lineTo(...pts[j]);ctx.stroke();}}
  ctx.fillStyle=s.a;for(const [x,y] of pts){ctx.globalAlpha=.35+r()*.4;ctx.beginPath();ctx.arc(x,y,1.5+r()*2.5,0,Math.PI*2);ctx.fill();}
  ctx.globalAlpha=1;
  dnaHelix(ctx,-60,250,620,-40,70,3.2,s,.55,0.4);
  dnaHelix(ctx,520,900,980,420,60,2.4,s,.5,1.3);
  dnaHelix(ctx,860,120,980,900,46,3,s,.28,2.1);
  ctx.restore();
}
function drawDnaHeader(ctx){
  const s=dnaS();ctx.fillStyle='#000000';ctx.fillRect(0,0,900,95);
  // a small helix as the mark
  ctx.save();ctx.strokeStyle=s.a;ctx.lineWidth=3;for(const k of [0,1]){ctx.beginPath();for(let t=0;t<=56;t+=2){const y=48+Math.sin(t/56*Math.PI*2+k*Math.PI)*14;t?ctx.lineTo(36+t,y):ctx.moveTo(36,y);}ctx.stroke();}
  ctx.lineWidth=2;for(let t=4;t<56;t+=9){ctx.beginPath();ctx.moveTo(36+t,48+Math.sin(t/56*Math.PI*2)*14);ctx.lineTo(36+t,48-Math.sin(t/56*Math.PI*2)*14);ctx.stroke();}ctx.restore();
  dnaChrome(ctx,'REVIVAL',108,66,40,s,300);
  ctx.save();ctx.strokeStyle=s.a;ctx.lineWidth=3;ctx.shadowColor=s.glow;ctx.shadowBlur=12;dnaHud(ctx,700,24,160,48,12);ctx.stroke();ctx.restore();
  drawText(ctx,'DNA',780,58,24,'#ffffff',130,'Termina','center');
  ctx.fillStyle=s.b;for(let i=0;i<4;i++)ctx.fillRect(560+i*22,44,12,6);
  const g=ctx.createLinearGradient(0,0,900,0);g.addColorStop(0,s.a);g.addColorStop(.7,s.a);g.addColorStop(1,s.b);ctx.fillStyle=g;ctx.fillRect(0,91,900,4);
}
// Over the photo: the duotone, a helix crossing in front, the HUD frame, the name and the line.
function drawDnaFront(ctx){
  const s=dnaS();ctx.save();ctx.beginPath();ctx.rect(0,95,900,770);ctx.clip();
  ctx.globalCompositeOperation='saturation';ctx.fillStyle='#808080';ctx.fillRect(0,95,900,770);
  ctx.globalCompositeOperation='color';ctx.globalAlpha=.42;ctx.fillStyle=s.tint;ctx.fillRect(0,95,900,770);
  ctx.globalCompositeOperation='source-over';ctx.globalAlpha=1;
  const shade=ctx.createLinearGradient(0,700,0,865);shade.addColorStop(0,s.deep+'00');shade.addColorStop(1,s.deep+'ee');ctx.fillStyle=shade;ctx.fillRect(0,700,900,165);
  dnaHelix(ctx,-40,880,300,560,40,1.6,s,.9,.7);
  dnaHelix(ctx,760,95,940,420,34,1.4,s,.8,2.4);
  // HUD frame around the art
  ctx.shadowColor=s.glow;ctx.shadowBlur=20;ctx.strokeStyle=s.a;ctx.lineWidth=4;dnaHud(ctx,128,124,744,712,34);ctx.stroke();
  ctx.shadowBlur=0;ctx.strokeStyle='#ffffff55';ctx.lineWidth=1.5;dnaHud(ctx,140,136,720,688,28);ctx.stroke();
  ctx.fillStyle=s.b;ctx.fillRect(420,118,110,5);for(let i=0;i<4;i++){ctx.save();ctx.translate(380+i*12,121);ctx.transform(1,0,-.6,1,0,0);ctx.fillRect(0,-4,6,8);ctx.restore();}
  ctx.fillRect(869,520,4,120);ctx.fillRect(128,780,4,40);
  ctx.fillStyle=s.a;for(let i=0;i<6;i++)ctx.fillRect(846,180+i*14,14,3);
  // the last name standing up the left edge, the line on the right edge
  ctx.save();ctx.translate(98,830);ctx.rotate(-Math.PI/2);dnaChrome(ctx,state.lastName.toUpperCase(),0,0,92,s,440);ctx.restore();
  ctx.save();ctx.translate(838,330);ctx.rotate(Math.PI/2);dnaChrome(ctx,dnaLine(),0,0,64,s,260);ctx.restore();
  ctx.restore();
}
function drawDnaPlate(ctx,theme,level){
  const s=dnaS(),x=35,y=112,w=270,h=250;ctx.save();
  ctx.fillStyle='#000000d9';dnaHud(ctx,x,y,w,h,26);ctx.fill();
  ctx.shadowColor=s.glow;ctx.shadowBlur=18;ctx.strokeStyle=s.a;ctx.lineWidth=4;dnaHud(ctx,x,y,w,h,26);ctx.stroke();ctx.shadowColor='transparent';
  ctx.fillStyle=s.b;ctx.fillRect(x+26,y-3,70,6);
  dnaChrome(ctx,String(state.baseOvr+level),x+24,y+162,150,s,225);
  drawText(ctx,'OVR',x+30,y+214,22,s.a,90);
  ctx.save();ctx.strokeStyle=s.a;ctx.lineWidth=3;dnaHud(ctx,x+w-122,y+182,98,46,10);ctx.stroke();ctx.restore();
  drawText(ctx,state.position,x+w-73,y+214,23,'#ffffff',80,'Termina','center');
  ctx.restore();
}
function drawDnaFrame(ctx){
  const s=dnaS();ctx.save();const g=ctx.createLinearGradient(0,0,900,1260);g.addColorStop(0,s.a);g.addColorStop(.6,s.a);g.addColorStop(1,s.b);
  ctx.shadowColor=s.glow;ctx.shadowBlur=18;ctx.strokeStyle=g;ctx.lineWidth=8;sRound(ctx,5,5,890,1250,24);ctx.stroke();ctx.restore();
}
