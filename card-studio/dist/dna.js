'use strict';
/* DNA · REVIVAL: x-ray double helixes on black, a glowing ice-blue HUD window with red marks, the
   player in one cold colour inside it. Everything of the Default card stays — OVR, position, name,
   club, the six stats and the level — but inside the window. Five layouts of the same style:
   Original (the reference artwork itself, dna-bg.js), X-Ray, Vertical (the last name up
   the left edge), Brackets (corners only, scan lines) and Split (photo and stats in two panels). */
const DNA={ice:'#cfeeff',blue:'#5fb8ff',glow:'#3d9bff',red:'#ff2a3a',deep:'#02040a',
  chrome:['#ffffff','#d8f1ff','#5fa8e8','#eef9ff']};
const DNA_LOOKS={
  dna1:{name:'DNA · Original',win:[128,130,692,930],info:[128,1060],art:'image'},
  dna2:{name:'DNA · X-Ray',win:[96,112,708,950],info:[96,1062],art:'xray'},
  dna3:{name:'DNA · Vertical',win:[168,112,700,950],info:[168,1062],art:'xray',vertical:true},
  dna4:{name:'DNA · Brackets',win:[50,108,800,980],info:[50,1088],art:'network',brackets:true},
  dna5:{name:'DNA · Split',win:[70,108,760,742],info:[70,1180],panel:[70,872,760,308],art:'xray'},
};
for(const [key,s] of Object.entries(DNA_LOOKS)){
  collections[key]={name:s.name,fileTag:'DNA',label:'REVIVAL',issue:'DNA',eyebrow:s.name.toUpperCase()+' · REVIVAL',title:'Код игрока.',
    hint:'Рентген-спирали ДНК, ледяная HUD-рамка с красными метками, игрок в холодном цвете. Всё из Default — внутри рамки.',
    surfaceA:DNA.deep,surfaceB:DNA.deep,ink:'#ffffff',muted:'#a9bdd6',band:DNA.deep,plate:'#000',stats:DNA.deep,statInk:'#ffffff',dark:true,accentA:DNA.blue,accentB:DNA.ice,numInk:'#ffffff00'};
}
const dnaL=()=>DNA_LOOKS[state.collection]||DNA_LOOKS.dna2;
const dnaFont=size=>`900 ${size}px Termina, "Arial Black", Arial, sans-serif`;
const dnaLine=()=>({G:'GK',D:'DEF',LD:'DEF',RD:'DEF'}[state.position]||'FWD');
let dnaLevel=0;  // the level being drawn (the plate gets it, the frame draws the stats after it)
const dnaImg=new Image();dnaImg.onload=()=>{if(typeof render==='function'&&DNA_LOOKS[state.collection])render();};dnaImg.src=DNA_BG;

// Chamfered HUD outline with a notch on the lower left, like the reference frame.
function dnaWinPath(ctx,[x,y,w,h],c=30,fresh=true){
  if(fresh)ctx.beginPath();ctx.moveTo(x+c,y);ctx.lineTo(x+w*.6,y);ctx.lineTo(x+w*.6+16,y-10);ctx.lineTo(x+w-c,y-10);ctx.lineTo(x+w,y-10+c);
  ctx.lineTo(x+w,y+h-c);ctx.lineTo(x+w-c,y+h);ctx.lineTo(x+w*.45,y+h);ctx.lineTo(x+w*.45-24,y+h+24);ctx.lineTo(x+c*.6,y+h+24);ctx.lineTo(x,y+h+24-c*.6);
  ctx.lineTo(x,y+h*.52);ctx.lineTo(x-12,y+h*.52-14);ctx.lineTo(x-12,y+c+10);ctx.lineTo(x,y+c);ctx.closePath();}
function dnaChrome(ctx,text,x,y,size,maxWidth,align='left'){
  ctx.font=dnaFont(size);while(ctx.measureText(text).width>maxWidth&&size>16){size-=2;ctx.font=dnaFont(size);}
  const g=ctx.createLinearGradient(0,y-size,0,y);DNA.chrome.forEach((c,i)=>g.addColorStop(i/(DNA.chrome.length-1),c));
  ctx.textAlign=align;ctx.textBaseline='alphabetic';ctx.shadowColor=DNA.glow;ctx.shadowBlur=20;ctx.fillStyle=g;ctx.fillText(text,x,y);
  ctx.shadowColor='transparent';ctx.lineWidth=1.5;ctx.strokeStyle='#ffffffaa';ctx.strokeText(text,x,y);ctx.textAlign='left';}
/* An x-ray helix: two thick glassy tubes with a light edge, tube rungs, a cold glow. */
function dnaTube(ctx,x0,y0,x1,y1,amp,turns,width,alpha){
  const len=Math.hypot(x1-x0,y1-y0),k=turns*Math.PI*2/len;ctx.save();ctx.translate(x0,y0);ctx.rotate(Math.atan2(y1-y0,x1-x0));ctx.globalAlpha=alpha;ctx.lineCap='round';
  for(let t=0;t<len;t+=len/(turns*11)){const a=Math.sin(t*k)*amp;ctx.strokeStyle='#6f8fa866';ctx.lineWidth=width*.55;ctx.beginPath();ctx.moveTo(t,a);ctx.lineTo(t,-a);ctx.stroke();ctx.strokeStyle='#e6f6ff55';ctx.lineWidth=width*.15;ctx.stroke();}
  for(const side of [1,-1])for(let t=0;t<len;t+=4){const front=Math.cos(t*k)*side>0,yA=Math.sin(t*k)*amp*side,yB=Math.sin((t+4)*k)*amp*side;
    ctx.shadowColor=DNA.glow;ctx.shadowBlur=front?16:0;ctx.strokeStyle=front?'#a9c6dccc':'#4d667a99';ctx.lineWidth=width;ctx.beginPath();ctx.moveTo(t,yA);ctx.lineTo(t+4,yB);ctx.stroke();
    ctx.shadowBlur=0;ctx.strokeStyle=front?'#f4fbff':'#8fa9bd88';ctx.lineWidth=width*.22;ctx.beginPath();ctx.moveTo(t,yA-width*.22);ctx.lineTo(t+4,yB-width*.22);ctx.stroke();}
  ctx.restore();}
function dnaNetwork(ctx,seed,n,alpha){
  const r=sRand(seed),pts=[];for(let i=0;i<n;i++)pts.push([r()*900,r()*1260]);ctx.save();ctx.lineWidth=1;
  for(let i=0;i<n;i++)for(let j=i+1;j<n;j++){const d=Math.hypot(pts[i][0]-pts[j][0],pts[i][1]-pts[j][1]);if(d<150){ctx.globalAlpha=alpha*(1-d/150);ctx.strokeStyle=DNA.ice;ctx.beginPath();ctx.moveTo(...pts[i]);ctx.lineTo(...pts[j]);ctx.stroke();}}
  ctx.fillStyle=DNA.ice;for(const [x,y] of pts){ctx.globalAlpha=alpha*1.6;ctx.beginPath();ctx.arc(x,y,1.5+r()*3,0,Math.PI*2);ctx.fill();}ctx.restore();}
// The whole background of the card (drawn in two parts: behind the photo, and under the stats).
function dnaBack(ctx){
  const L=dnaL();ctx.fillStyle=DNA.deep;ctx.fillRect(0,0,900,1260);
  if(L.art==='image'&&dnaImg.complete&&dnaImg.naturalWidth){ctx.drawImage(dnaImg,0,0,900,1260);return;}
  const r=sRand(13);
  for(let i=0;i<9;i++){const x=r()*900,y=r()*1260,rad=140+r()*260,g=ctx.createRadialGradient(x,y,0,x,y,rad);g.addColorStop(0,'#1d3550'+(i%2?'88':'55'));g.addColorStop(1,'#1d355000');ctx.fillStyle=g;ctx.fillRect(0,0,900,1260);}
  dnaNetwork(ctx,5,60,.22);
  if(L.art==='network'){dnaTube(ctx,450,-40,450,1300,190,3.2,26,.32);for(let y=0;y<1260;y+=4){ctx.fillStyle='#00000030';ctx.fillRect(0,y,900,2);}}
  else{dnaTube(ctx,-120,560,420,-60,120,2.2,30,.85);dnaTube(ctx,460,1320,1020,640,110,2,28,.8);if(L.panel)dnaTube(ctx,880,60,880,1260,60,5,16,.55);}
  const red=ctx.createRadialGradient(80,1220,0,80,1220,320);red.addColorStop(0,'#ff2a3a55');red.addColorStop(1,'#ff2a3a00');ctx.fillStyle=red;ctx.fillRect(0,900,600,360);
}
// The window outline and its marks; the level ticks sit at the top right like on the reference.
function dnaOutline(ctx,level){
  const L=dnaL(),[x,y,w,h]=L.win;ctx.save();
  if(L.art!=='image'){
    if(L.brackets){ctx.strokeStyle=DNA.ice;ctx.lineWidth=5;ctx.shadowColor=DNA.glow;ctx.shadowBlur=18;const c=70,y2=y+h;
      for(const [px,py,dx,dy] of [[x,y,1,1],[x+w,y,-1,1],[x,y2,1,-1],[x+w,y2,-1,-1]]){ctx.beginPath();ctx.moveTo(px,py+dy*c);ctx.lineTo(px,py);ctx.lineTo(px+dx*c,py);ctx.stroke();}}
    else for(const rect of [L.win,L.panel].filter(Boolean)){ctx.shadowColor=DNA.glow;ctx.shadowBlur=22;ctx.strokeStyle=DNA.ice;ctx.lineWidth=4;dnaWinPath(ctx,rect);ctx.stroke();
      ctx.shadowBlur=0;ctx.strokeStyle='#5fb8ff66';ctx.lineWidth=1.5;dnaWinPath(ctx,[rect[0]+12,rect[1]+12,rect[2]-24,rect[3]-24],22);ctx.stroke();}
    ctx.shadowBlur=0;ctx.fillStyle=DNA.red;ctx.shadowColor=DNA.red;ctx.shadowBlur=14;
    for(let i=0;i<4;i++){ctx.save();ctx.translate(x+150+i*16,y+22);ctx.transform(1,0,-.7,1,0,0);ctx.fillRect(0,-5,8,10);ctx.restore();}
    ctx.fillRect(x+220,y+20,200,2);ctx.fillRect(x-6,y+h*.6,5,h*.22);ctx.fillRect(x+w-2,y+h*.55,5,h*.16);
    ctx.shadowBlur=0;
  }
  for(let i=0;i<5;i++){ctx.save();ctx.translate(x+w-30,y+50+i*26);ctx.transform(1,-.5,0,1,0,0);ctx.fillStyle=i<level?DNA.ice:'#ffffff38';ctx.shadowColor=i<level?DNA.glow:'transparent';ctx.shadowBlur=12;ctx.fillRect(-10,-5,20,10);ctx.restore();}
  ctx.restore();
}

function drawDnaMotif(ctx){ctx.save();ctx.beginPath();ctx.rect(0,0,900,1260);ctx.clip();dnaBack(ctx);ctx.restore();}
// The mark is drawn last (dnaMark from the frame): the background outside the window is painted
// again over the photo.
function drawDnaHeader(){}
function dnaMark(ctx){
  const [x,y]=dnaL().win;ctx.save();ctx.font=dnaFont(18);ctx.fillStyle='#ffffff';ctx.shadowColor=DNA.glow;ctx.shadowBlur=12;ctx.fillText('DNA · REVIVAL',x+30,Math.max(36,y-30));ctx.restore();
}
// Over the photo: one cold colour, then the background again outside the window, so the player
// stays inside it; the outline goes on top.
function drawDnaFront(ctx){
  const L=dnaL(),[x,y,w,h]=L.win;ctx.save();ctx.beginPath();ctx.rect(0,0,900,865);ctx.clip();
  ctx.globalCompositeOperation='saturation';ctx.fillStyle='#808080';dnaWinPath(ctx,L.win);ctx.fill();
  ctx.globalCompositeOperation='color';ctx.globalAlpha=.38;ctx.fillStyle='#9fd0ff';dnaWinPath(ctx,L.win);ctx.fill();
  ctx.globalCompositeOperation='source-over';ctx.globalAlpha=1;
  ctx.beginPath();ctx.rect(0,0,900,1260);dnaWinPath(ctx,L.win,30,false);ctx.clip('evenodd');dnaBack(ctx);ctx.restore();
}
function drawDnaPlate(ctx,theme,level){
  dnaLevel=level;const [x,y]=dnaL().win,px=x+34,py=y+40;ctx.save();
  dnaChrome(ctx,String(state.baseOvr+level),px,py+128,140,230);
  drawText(ctx,'OVR',px+4,py+168,22,DNA.blue,90);
  ctx.strokeStyle=DNA.ice;ctx.lineWidth=3;ctx.shadowColor=DNA.glow;ctx.shadowBlur=10;ctx.beginPath();ctx.moveTo(px+92,py+142);ctx.lineTo(px+186,py+142);ctx.lineTo(px+200,py+156);ctx.lineTo(px+200,py+184);ctx.lineTo(px+106,py+184);ctx.lineTo(px+92,py+170);ctx.closePath();ctx.stroke();ctx.shadowBlur=0;
  drawText(ctx,state.position,px+146,py+172,22,'#ffffff',90,'Termina','center');
  drawText(ctx,dnaLine(),px+4,py+212,18,DNA.red,120);
  ctx.restore();
}
// Under the photo the Default band and stats are drawn over by the DNA ones, inside the window.
function drawDnaFrame(ctx){
  const L=dnaL(),level=dnaLevel,[ix,iy]=L.info,iw=(L.panel||L.win)[2];ctx.save();
  ctx.beginPath();ctx.rect(0,850,900,410);ctx.clip();dnaBack(ctx);
  ctx.fillStyle='#000000d0';dnaWinPath(ctx,L.panel||L.win);ctx.fill();ctx.restore();
  ctx.save();ctx.beginPath();ctx.rect(0,0,900,1260);ctx.clip();
  const fade=ctx.createLinearGradient(0,720,0,846);fade.addColorStop(0,'#00000000');fade.addColorStop(1,'#000000f4');  // hides where the photo ends (835)
  if(!L.panel){ctx.save();dnaWinPath(ctx,L.win);ctx.clip();ctx.fillStyle=fade;ctx.fillRect(0,720,900,130);ctx.restore();}
  const tx=ix+36,mw=iw-72;
  drawText(ctx,state.firstName.toUpperCase(),tx,iy-236,24,DNA.blue,mw);
  dnaChrome(ctx,state.lastName.toUpperCase(),tx-2,iy-170,62,mw);
  drawText(ctx,state.club.toUpperCase(),tx,iy-136,18,'#a9bdd6',mw,'Arial');
  ctx.fillStyle='#5fb8ff55';ctx.fillRect(tx,iy-116,mw,1.5);
  const codes=state.statCodes||(state.position==='G'?goalieCodes:skaterCodes),col=mw/6;
  activeStats().forEach((v,i)=>{const sx=tx+i*col;drawText(ctx,codes[i],sx,iy-84,15,DNA.blue,col-12);drawText(ctx,String(Math.min(99,v+level)),sx,iy-44,32,'#ffffff',col-12);
    if(i<5){ctx.fillStyle='#5fb8ff40';ctx.fillRect(sx+col-10,iy-100,1,64);}});
  drawText(ctx,level===0?'BASE CARD':`UPGRADE +${level}`,tx,iy-12,13,'#ffffffaa',200);
  ctx.restore();
  dnaOutline(ctx,level);
  dnaMark(ctx);
  if(L.vertical){const [,y,,h]=L.win;ctx.save();ctx.translate(124,y+h-40);ctx.rotate(-Math.PI/2);dnaChrome(ctx,state.lastName.toUpperCase(),0,0,96,h-120);ctx.restore();}
  ctx.save();ctx.strokeStyle='#5fb8ff55';ctx.lineWidth=3;sRound(ctx,4,4,892,1252,24);ctx.stroke();ctx.restore();
}
