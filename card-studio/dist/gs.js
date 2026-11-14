'use strict';
/* GLOBAL SERIES: the NHL games abroad. A city at night as the art (gs_art.js), «GLOBAL SERIES» in
   the header (white and ice cyan), the country and year on a pill, a frosted-glass OVR plate and an
   ice ribbon «CITY • COUNTRY» on the edge of the name band. The «Лента» field (editionLabel) is the
   ribbon. Adapted from a generated template to the Default layout. */
const GS_STYLES={
  gs1:{name:'Global Series · Finland',art:()=>GS_ART_FINLAND,pill:'FINLAND 2026',ribbon:'HELSINKI • FINLAND',
    deep:'#04142b',band:'#051833',a:'#2fd8ff',b:'#bff4ff',hint:'Хельсинки над замёрзшим заливом под северным сиянием, морозные углы, ледяная лента с городом.'},
};
for(const [key,s] of Object.entries(GS_STYLES)){
  collections[key]={name:s.name,fileTag:'GlobalSeries',label:'GLOBAL SERIES',issue:s.pill,eyebrow:s.name.toUpperCase(),title:'Матчи НХЛ за океаном.',
    hint:s.hint+' Поле «Лента» — город и страна на ленте.',surfaceA:s.deep,surfaceB:s.deep,ink:'#ffffff',muted:'#8fd8ff',band:s.band,plate:'#000',stats:s.band,statInk:'#ffffff',dark:true,accentA:s.a,accentB:s.b,numInk:'#ffffff14'};
}
const gsS=()=>GS_STYLES[state.collection]||GS_STYLES.gs1;
// the art is decoded once at load (gs_art.js comes first), the card draws it when ready
const gsImages=Object.fromEntries(Object.entries(GS_STYLES).map(([key,s])=>{const im=new Image();im.src=s.art();return [key,im];}));
const gsArt=()=>gsImages[state.collection]||gsImages.gs1;
const gsFont=size=>`900 ${size}px Termina, "Arial Black", Arial, sans-serif`;
function gsGlow(ctx,color,blur,draw){ctx.save();ctx.shadowColor=color;ctx.shadowBlur=blur;draw();ctx.restore();}

function drawGsMotif(ctx){
  const s=gsS(),im=gsArt();ctx.save();ctx.beginPath();ctx.rect(0,95,900,770);ctx.clip();
  ctx.fillStyle=s.deep;ctx.fillRect(0,95,900,770);
  if(im.complete&&im.naturalWidth)ctx.drawImage(im,0,95,900,770);
  // a little darker at the top: the header and the OVR plate read on the sky
  const g=ctx.createLinearGradient(0,95,0,360);g.addColorStop(0,'#04142bcc');g.addColorStop(1,'#04142b00');ctx.fillStyle=g;ctx.fillRect(0,95,900,265);
  ctx.restore();
}
function drawGsHeader(ctx){
  const s=gsS();ctx.fillStyle=s.deep;ctx.fillRect(0,0,900,95);
  ctx.font=gsFont(46);ctx.textAlign='left';ctx.textBaseline='alphabetic';
  ctx.fillStyle='#eef9ff';ctx.fillText('GLOBAL',40,68);const w=ctx.measureText('GLOBAL ').width;
  gsGlow(ctx,s.a,14,()=>{ctx.fillStyle=s.a;ctx.fillText('SERIES',40+w,68);});
  const pill=(collections[state.collection]||collections.gs1).issue;
  ctx.font=gsFont(22);const pw=Math.min(300,ctx.measureText(pill).width+56),px=860-pw;
  gsGlow(ctx,s.a,10,()=>{ctx.strokeStyle=s.a;ctx.lineWidth=3;sRound(ctx,px,26,pw,46,23);ctx.stroke();});
  drawText(ctx,pill,px+pw/2,58,22,'#eef9ff',pw-30,'Termina','center');
  gsGlow(ctx,s.a,12,()=>{ctx.fillStyle=s.a;ctx.fillRect(0,91,900,4);});
}
function drawGsPlate(ctx,theme,level){
  const s=gsS(),x=35,y=112,w=270,h=250;ctx.save();
  gsGlow(ctx,s.a,22,()=>{roundRect(ctx,x,y,w,h,26,'#04142bd9');});
  ctx.strokeStyle=s.b;ctx.lineWidth=3;sRound(ctx,x,y,w,h,26);ctx.stroke();
  drawText(ctx,String(state.baseOvr+level),x+26,y+160,148,'#ffffff',225);
  drawText(ctx,'OVR',x+30,y+214,22,s.b,90);
  roundRect(ctx,x+w-120,y+182,96,46,23,'#04142b');ctx.strokeStyle=s.a;ctx.lineWidth=3;sRound(ctx,x+w-120,y+182,96,46,23);ctx.stroke();
  drawText(ctx,state.position,x+w-72,y+214,23,s.b,80,'Termina','center');
  ctx.restore();
}
// Nothing over the player: the ribbon goes on top of the name band, with the frame (last layer).
function drawGsFront(ctx){}
// The ice ribbon on the edge of the art and the name band: «CITY • COUNTRY».
function drawGsRibbon(ctx){
  const s=gsS(),text=(state.editionLabel.trim()||s.ribbon).toUpperCase(),y=810,h=56;ctx.save();
  // thin glowing wings from the ribbon's ends to the card edges
  for(const dir of [-1,1]){gsGlow(ctx,s.a,10,()=>{ctx.strokeStyle=s.a;ctx.lineWidth=3;ctx.beginPath();
    ctx.moveTo(450+dir*265,y+h/2);ctx.lineTo(450+dir*330,y+h/2);ctx.lineTo(450+dir*360,y+h/2-14);ctx.lineTo(450+dir*440,y+h/2-14);ctx.stroke();});}
  const g=ctx.createLinearGradient(0,y,0,y+h);g.addColorStop(0,'#e9fbff');g.addColorStop(1,s.b);
  gsGlow(ctx,s.a,18,()=>{ctx.fillStyle=g;ctx.beginPath();ctx.moveTo(170,y);ctx.lineTo(730,y);ctx.lineTo(700,y+h);ctx.lineTo(200,y+h);ctx.closePath();ctx.fill();});
  drawText(ctx,text,450,y+h/2+12,32,'#061f3f',500,'Termina','center');
  ctx.restore();
}
function drawGsFrame(ctx){
  drawGsRibbon(ctx);
  const s=gsS();ctx.save();const g=ctx.createLinearGradient(0,0,900,1260);g.addColorStop(0,s.b);g.addColorStop(.5,s.a);g.addColorStop(1,'#1aa7ff');
  ctx.shadowColor=s.a;ctx.shadowBlur=20;ctx.strokeStyle=g;ctx.lineWidth=10;sRound(ctx,5,5,890,1250,24);ctx.stroke();ctx.restore();
}
