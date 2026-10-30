'use strict';
/* STAFF: the card of the FACEOFF team (head admin, moderators, events, recruiter, tester).
   Seraph: night indigo and gold, sacred geometry behind the player (circles, a six-pointed
   star, the flower of life), stars and rays; the role on a gold scroll in front. The
   «Должность» field (editionLabel) is the role. */
const STAFF={deep:'#120d2e',gold:'#f5c542',pale:'#fff3c4',dim:'#9c7a1c',sky:['#2a1f66','#16104a','#0b0826']};
Object.assign(collections,{
  staff1:{name:'Staff · Seraph',fileTag:'Staff',label:'STAFF',issue:'FACEOFF TEAM',eyebrow:'STAFF · SERAPH',title:'Шесть крыл.',hint:'Ночное индиго и золото: священная геометрия, круги и звёзды за игроком, должность на золотом свитке. Поле «Должность» — роль в команде.',surfaceA:STAFF.deep,surfaceB:STAFF.deep,ink:'#ffffff',muted:'#c9ced9',band:STAFF.deep,plate:'#000',stats:STAFF.deep,statInk:'#ffffff',dark:true,accentA:STAFF.gold,accentB:'#8a7bff',numInk:'#ffffff10'},
});
const staffRole=()=>(state.editionLabel.trim()||'HEAD ADMIN').toUpperCase();
const stFont=size=>`900 ${size}px Termina, "Arial Black", Arial, sans-serif`;
// Fit the role into maxWidth starting from size; returns the size used.
function stFit(ctx,text,size,maxWidth){ctx.font=stFont(size);while(ctx.measureText(text).width>maxWidth&&size>16){size-=2;ctx.font=stFont(size);}return size;}
// A soft cloud: overlapping circles.
function stCloud(ctx,x,y,sc,color){ctx.save();ctx.fillStyle=color;for(const [dx,dy,r] of [[0,0,60],[55,-25,52],[110,0,58],[-55,10,44],[160,15,40],[50,20,60]]){ctx.beginPath();ctx.arc(x+dx*sc,y+dy*sc,r*sc,0,Math.PI*2);ctx.fill();}ctx.restore();}
// Rays of light from (cx,cy).
function stRays(ctx,cx,cy,n,color,alpha){ctx.save();ctx.globalAlpha=alpha;ctx.fillStyle=color;for(let i=0;i<n;i++){const a=i/n*Math.PI*2;ctx.beginPath();ctx.moveTo(cx,cy);ctx.lineTo(cx+Math.cos(a)*1400,cy+Math.sin(a)*1400);ctx.lineTo(cx+Math.cos(a+Math.PI/n*.6)*1400,cy+Math.sin(a+Math.PI/n*.6)*1400);ctx.fill();}ctx.restore();}

function drawStaffMotif(ctx){
  const r=sRand(5),cx=580,cy=400;ctx.save();ctx.beginPath();ctx.rect(0,95,900,770);ctx.clip();
  const g=ctx.createLinearGradient(0,95,0,865);STAFF.sky.forEach((c,k)=>g.addColorStop(k/(STAFF.sky.length-1),c));ctx.fillStyle=g;ctx.fillRect(0,95,900,770);
  stRays(ctx,cx,cy,18,STAFF.gold,.08);
  ctx.strokeStyle=STAFF.gold;ctx.lineWidth=3;ctx.shadowColor=STAFF.gold;ctx.shadowBlur=16;
  for(const rr of [300,250,150]){ctx.beginPath();ctx.arc(cx,cy,rr,0,Math.PI*2);ctx.stroke();}
  // the six-pointed star: two triangles
  for(const off of [0,Math.PI/3]){ctx.beginPath();for(let k=0;k<3;k++){const a=off-Math.PI/2+k*Math.PI*2/3,px=cx+Math.cos(a)*250,py=cy+Math.sin(a)*250;k?ctx.lineTo(px,py):ctx.moveTo(px,py);}ctx.closePath();ctx.stroke();}
  // the flower of life
  ctx.globalAlpha=.35;for(let k=0;k<6;k++){const a=k*Math.PI/3;ctx.beginPath();ctx.arc(cx+Math.cos(a)*150,cy+Math.sin(a)*150,150,0,Math.PI*2);ctx.stroke();}ctx.globalAlpha=1;
  ctx.shadowColor='transparent';ctx.fillStyle='#fff6d8';for(let i=0;i<70;i++){ctx.globalAlpha=.3+r()*.7;ctx.beginPath();ctx.arc(r()*900,100+r()*760,.8+r()*2.2,0,Math.PI*2);ctx.fill();}
  ctx.globalAlpha=.25;for(const [x,y,sc] of [[-40,840,1.2],[520,850,1.2]])stCloud(ctx,x,y,sc,'#c9c0ff');
  // four-point sparkles
  ctx.fillStyle='#fff6d8';for(let i=0;i<30;i++){ctx.globalAlpha=.4+r()*.6;const x=r()*900,y=110+r()*700,z=2+r()*4;
    ctx.beginPath();ctx.moveTo(x,y-z*2);ctx.lineTo(x+z*.5,y);ctx.lineTo(x,y+z*2);ctx.lineTo(x-z*.5,y);ctx.closePath();ctx.fill();
    ctx.beginPath();ctx.moveTo(x-z*2,y);ctx.lineTo(x,y+z*.5);ctx.lineTo(x+z*2,y);ctx.lineTo(x,y-z*.5);ctx.closePath();ctx.fill();}
  ctx.restore();
}
function drawStaffHeader(ctx){
  ctx.fillStyle=STAFF.deep;ctx.fillRect(0,0,900,95);const g=ctx.createLinearGradient(40,0,260,0);g.addColorStop(0,STAFF.pale);g.addColorStop(1,STAFF.gold);
  ctx.font=stFont(44);ctx.fillStyle=g;ctx.shadowColor=STAFF.gold;ctx.shadowBlur=16;ctx.fillText('STAFF',40,68);
  // a halo over the word
  const w=Math.min(220,ctx.measureText('STAFF').width);ctx.strokeStyle=STAFF.gold;ctx.lineWidth=3;ctx.beginPath();ctx.ellipse(40+w/2,22,w*.32,7,0,0,Math.PI*2);ctx.stroke();ctx.shadowColor='transparent';
  const pg=ctx.createLinearGradient(620,0,860,0);pg.addColorStop(0,STAFF.pale);pg.addColorStop(.5,STAFF.gold);pg.addColorStop(1,STAFF.pale);
  roundRect(ctx,620,26,240,44,22,pg);drawText(ctx,'FACEOFF TEAM',740,57,18,STAFF.deep,210,'Termina','center');
  ctx.fillStyle=g;ctx.fillRect(0,91,900,4);
}
function drawStaffPlate(ctx,theme,level){
  const x=35,y=112,w=270,h=250;ctx.save();
  ctx.shadowColor=STAFF.gold+'aa';ctx.shadowBlur=30;roundRect(ctx,x,y,w,h,24,STAFF.deep);ctx.shadowColor='transparent';
  const g=ctx.createLinearGradient(x,y,x+w,y+h);g.addColorStop(0,STAFF.pale);g.addColorStop(.5,STAFF.gold);g.addColorStop(1,STAFF.dim);ctx.strokeStyle=g;ctx.lineWidth=6;sRound(ctx,x,y,w,h,24);ctx.stroke();
  drawText(ctx,String(state.baseOvr+level),x+26,y+160,148,STAFF.gold,225);drawText(ctx,'OVR',x+30,y+214,22,STAFF.pale,90);
  roundRect(ctx,x+w-120,y+182,96,46,23,g);drawText(ctx,state.position,x+w-72,y+214,23,STAFF.deep,80,'Termina','center');
  ctx.restore();
}
// The role on a gold scroll: a ribbon with curled ends.
function drawStaffFront(ctx){
  const role=staffRole(),y=716,h=84,x0=130,x1=770;ctx.save();ctx.shadowColor='#00000066';ctx.shadowBlur=24;ctx.shadowOffsetY=8;
  for(const [ex,dir] of [[x0,-1],[x1,1]]){ctx.fillStyle=STAFF.dim;ctx.beginPath();ctx.moveTo(ex,y+14);ctx.lineTo(ex+dir*70,y+14);ctx.lineTo(ex+dir*48,y+h/2+14);ctx.lineTo(ex+dir*70,y+h+14);ctx.lineTo(ex,y+h+14);ctx.closePath();ctx.fill();}
  const g=ctx.createLinearGradient(0,y,0,y+h);g.addColorStop(0,'#fff6d8');g.addColorStop(.45,STAFF.gold);g.addColorStop(1,'#b8901a');ctx.fillStyle=g;
  ctx.beginPath();ctx.moveTo(x0,y);ctx.quadraticCurveTo(450,y-18,x1,y);ctx.lineTo(x1,y+h);ctx.quadraticCurveTo(450,y+h-18,x0,y+h);ctx.closePath();ctx.fill();ctx.shadowColor='transparent';
  ctx.strokeStyle='#fff6d8';ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(x0+16,y+10);ctx.quadraticCurveTo(450,y-6,x1-16,y+10);ctx.stroke();
  const size=stFit(ctx,role,40,560);drawText(ctx,role,450,y+h/2+size*.3,size,STAFF.deep,560,'Termina','center');
  ctx.restore();
}
function drawStaffFrame(ctx){
  ctx.save();const g=ctx.createLinearGradient(0,0,900,1260);g.addColorStop(0,STAFF.pale);g.addColorStop(.3,STAFF.gold);g.addColorStop(.6,STAFF.pale);g.addColorStop(1,STAFF.dim);
  ctx.shadowColor=STAFF.gold;ctx.shadowBlur=20;ctx.strokeStyle=g;ctx.lineWidth=12;sRound(ctx,5,5,890,1250,24);ctx.stroke();ctx.shadowColor='transparent';
  ctx.strokeStyle=STAFF.pale+'88';ctx.lineWidth=2;sRound(ctx,20,20,860,1220,18);ctx.stroke();ctx.restore();
}
