'use strict';
/* STAFF: cards of the FACEOFF team (head admin, moderators, events, recruiter, tester). One
   layout, ten looks: referee stripes, an access pass on a lanyard, a gold crest, a control
   room terminal and the rink from above; and five divine ones in white and gold (halo, wings,
   heaven gate, seraph, stained glass). The «Должность» field (editionLabel) is the role on the
   badge in front of the player. */
const STAFF_STYLES={
  staff1:{name:'Staff · Referee',title:'Свисток у нас.',hint:'Чёрно-белые полосы судьи, оранжевая повязка с должностью — как у арбитров НХЛ.',deep:'#0c0c0e',a:'#ff6a00',b:'#ffffff',plate:'#ffffff',num:'#0c0c0e',ovr:'#ff6a00',pos:'#0c0c0e',posInk:'#ffffff',badge:'#ff6a00',badgeInk:'#0c0c0e',motif:'stripes'},
  staff2:{name:'Staff · Access Pass',title:'Проход везде.',hint:'Аккредитация на ленте: шнурок за игроком, голограмма, штрихкод на бейдже с должностью.',deep:'#0b1630',a:'#3d7bff',b:'#7cf8ff',plate:'#ffffff',num:'#0b1630',ovr:'#3d7bff',pos:'#0b1630',posInk:'#ffffff',badge:'#ffffff',badgeInk:'#0b1630',motif:'pass'},
  staff3:{name:'Staff · Gold Crest',title:'Корона команды.',hint:'Чёрное с золотом: щит с лавром за игроком, золотая лента с должностью. Под хэд админа.',deep:'#0d0b07',a:'#f5c542',b:'#9c7a1c',plate:'#0d0b07',num:'#f5c542',ovr:'#f5e3a3',pos:'#f5c542',posInk:'#0d0b07',badge:'#f5c542',badgeInk:'#0d0b07',motif:'crest'},
  staff4:{name:'Staff · Control Room',title:'Доступ разрешён.',hint:'Терминал: зелёные строки на чёрном, сетка и скан-линии, должность в командной строке.',deep:'#020a05',a:'#39ff88',b:'#0f7a3c',plate:'#020a05',num:'#39ff88',ovr:'#9dffc4',pos:'#39ff88',posInk:'#020a05',badge:'#020a05',badgeInk:'#39ff88',motif:'terminal'},
  staff5:{name:'Staff · Ice Crew',title:'Лёд в порядке.',hint:'Площадка сверху: белый лёд, красная и синие линии, круг вбрасывания за игроком.',deep:'#0b2a5c',a:'#d7263d',b:'#1f5fd1',plate:'#ffffff',num:'#0b2a5c',ovr:'#d7263d',pos:'#1f5fd1',posInk:'#ffffff',badge:'#1f5fd1',badgeInk:'#ffffff',motif:'rink'},
  // divine looks: white and gold, light from above; the role on a gold scroll
  staff6:{name:'Staff Divine · Halo',title:'Свет команды.',hint:'Белое с золотом: сияющий нимб за головой игрока, лучи сверху, облака внизу.',deep:'#2a2140',a:'#e8b923',b:'#fff3c4',sky:['#fffdf5','#fff1c9','#f6d98a'],motif:'halo',divine:true},
  staff7:{name:'Staff Divine · Wings',title:'На крыльях.',hint:'Жемчужный фон, два белых крыла с золотой кромкой за плечами игрока.',deep:'#2a2140',a:'#d9a520',b:'#ffffff',sky:['#f3eeff','#d9cff7','#b9abea'],motif:'wings',divine:true},
  staff8:{name:'Staff Divine · Heaven Gate',title:'Врата открыты.',hint:'Небесно-голубое: золотая арка врат, колонны и свет изнутри, облака у ног.',deep:'#1b2b4d',a:'#e8b923',b:'#bfe3ff',sky:['#eaf6ff','#bfe3ff','#fff6d8'],motif:'gate',divine:true},
  staff9:{name:'Staff Divine · Seraph',title:'Шесть крыл.',hint:'Ночное индиго и золото: священная геометрия, круги и звёзды за игроком.',deep:'#120d2e',a:'#f5c542',b:'#8a7bff',sky:['#2a1f66','#16104a','#0b0826'],motif:'seraph',divine:true},
  staff10:{name:'Staff Divine · Stained Glass',title:'Витраж собора.',hint:'Круглое окно-роза за игроком: цветное стекло в золотых переплётах.',deep:'#1a1030',a:'#f5c542',b:'#4f8cff',sky:['#2b1d45','#1a1030','#0e0820'],motif:'glass',divine:true},
};
for(const [key,s] of Object.entries(STAFF_STYLES)){
  collections[key]={name:s.name,fileTag:'Staff',label:'STAFF',issue:'FACEOFF TEAM',eyebrow:s.name.toUpperCase(),title:s.title,
    hint:s.hint+' Поле «Должность» — роль в команде.',
    surfaceA:s.deep,surfaceB:s.deep,ink:'#ffffff',muted:'#c9ced9',band:s.deep,plate:'#000',stats:s.deep,statInk:'#ffffff',dark:true,accentA:s.a,accentB:s.b,numInk:'#ffffff10'};
}
const staffS=()=>STAFF_STYLES[state.collection]||STAFF_STYLES.staff1;
const staffRole=()=>(state.editionLabel.trim()||'HEAD ADMIN').toUpperCase();
const stFont=size=>`900 ${size}px Termina, "Arial Black", Arial, sans-serif`;
// Fit the role into maxWidth starting from size; returns the size used.
function stFit(ctx,text,size,maxWidth){ctx.font=stFont(size);while(ctx.measureText(text).width>maxWidth&&size>16){size-=2;ctx.font=stFont(size);}return size;}
// A shield with a «F» monogram and two laurel branches.
function stCrest(ctx,cx,cy,r,color){
  ctx.save();ctx.translate(cx,cy);ctx.strokeStyle=color;ctx.fillStyle=color;ctx.lineWidth=r*.05;
  ctx.beginPath();ctx.moveTo(-r*.62,-r*.7);ctx.lineTo(r*.62,-r*.7);ctx.lineTo(r*.62,0);ctx.quadraticCurveTo(r*.62,r*.55,0,r*.85);ctx.quadraticCurveTo(-r*.62,r*.55,-r*.62,0);ctx.closePath();ctx.stroke();
  ctx.font=stFont(r*.8);ctx.textAlign='center';ctx.fillText('F',0,r*.28);
  for(const side of [-1,1])for(let i=0;i<7;i++){const a=Math.PI*(.62+i*.1),x=Math.cos(a)*r*1.02*side,y=-Math.sin(a)*r*1.02*-1;
    ctx.save();ctx.translate(x,y);ctx.rotate(side*(a-Math.PI/2));ctx.beginPath();ctx.ellipse(0,0,r*.06,r*.15,0,0,Math.PI*2);ctx.fill();ctx.restore();}
  ctx.restore();
}
// A soft cloud: overlapping circles.
function stCloud(ctx,x,y,sc,color){ctx.save();ctx.fillStyle=color;for(const [dx,dy,r] of [[0,0,60],[55,-25,52],[110,0,58],[-55,10,44],[160,15,40],[50,20,60]]){ctx.beginPath();ctx.arc(x+dx*sc,y+dy*sc,r*sc,0,Math.PI*2);ctx.fill();}ctx.restore();}
// Rays of light from (cx,cy).
function stRays(ctx,cx,cy,n,color,alpha){ctx.save();ctx.globalAlpha=alpha;ctx.fillStyle=color;for(let i=0;i<n;i++){const a=i/n*Math.PI*2;ctx.beginPath();ctx.moveTo(cx,cy);ctx.lineTo(cx+Math.cos(a)*1400,cy+Math.sin(a)*1400);ctx.lineTo(cx+Math.cos(a+Math.PI/n*.6)*1400,cy+Math.sin(a+Math.PI/n*.6)*1400);ctx.fill();}ctx.restore();}
// One wing: rows of feathers fanning out from the shoulder (x,y); side -1 left, 1 right.
function stWing(ctx,x,y,side,gold){
  ctx.save();ctx.translate(x,y);ctx.scale(side,1);
  for(let row=0;row<4;row++){const len=400-row*85,w=70-row*10;
    for(let i=0;i<9;i++){const a=.1-i*.17;ctx.save();ctx.rotate(a);
      const g=ctx.createLinearGradient(0,0,len,0);g.addColorStop(0,'#ffffff');g.addColorStop(.7,'#ffffff');g.addColorStop(1,'#e6ddff');
      ctx.fillStyle=g;ctx.strokeStyle=gold;ctx.lineWidth=2.5;ctx.shadowColor='#6d55a866';ctx.shadowBlur=14;ctx.shadowOffsetY=4;
      ctx.beginPath();ctx.moveTo(20+row*30,0);ctx.quadraticCurveTo(len*.55,-w,len-i*8,-w*.15);ctx.quadraticCurveTo(len*.55,w*.8,20+row*30,0);ctx.closePath();ctx.fill();ctx.shadowColor='transparent';ctx.stroke();ctx.restore();}}
  ctx.restore();}
function drawStaffMotif(ctx){
  const s=staffS(),r=sRand(5);ctx.save();ctx.beginPath();ctx.rect(0,95,900,770);ctx.clip();ctx.fillStyle=s.deep;ctx.fillRect(0,95,900,770);
  if(s.divine){
    const g=ctx.createLinearGradient(0,95,0,865);s.sky.forEach((c,k)=>g.addColorStop(k/(s.sky.length-1),c));ctx.fillStyle=g;ctx.fillRect(0,95,900,770);
    const dark=s.motif==='seraph'||s.motif==='glass';
    if(s.motif==='halo'){stRays(ctx,480,300,24,'#f5c542',.14);
      const glow=ctx.createRadialGradient(480,300,60,480,300,330);glow.addColorStop(0,'#ffffffff');glow.addColorStop(.5,'#fff1c980');glow.addColorStop(1,'#fff1c900');ctx.fillStyle=glow;ctx.fillRect(0,95,900,770);
      ctx.shadowColor='#f5c542';ctx.shadowBlur=40;ctx.strokeStyle=s.a;ctx.lineWidth=16;ctx.beginPath();ctx.arc(480,300,205,0,Math.PI*2);ctx.stroke();ctx.lineWidth=4;ctx.beginPath();ctx.arc(480,300,240,0,Math.PI*2);ctx.stroke();ctx.shadowColor='transparent';
      ctx.fillStyle=s.a;for(let k=0;k<24;k++){const a=k/24*Math.PI*2;ctx.beginPath();ctx.arc(480+Math.cos(a)*222,300+Math.sin(a)*222,4,0,Math.PI*2);ctx.fill();}}
    if(s.motif==='wings'){stRays(ctx,520,360,20,'#d9a520',.08);stWing(ctx,400,500,-1,s.a);stWing(ctx,560,500,1,s.a);}
    if(s.motif==='gate'){stRays(ctx,600,330,22,'#ffffff',.25);
      const light=ctx.createRadialGradient(600,420,30,600,420,360);light.addColorStop(0,'#ffffff');light.addColorStop(1,'#ffffff00');ctx.fillStyle=light;ctx.fillRect(0,95,900,770);
      ctx.strokeStyle=s.a;ctx.shadowColor='#f5c542';ctx.shadowBlur=24;ctx.lineWidth=14;ctx.beginPath();ctx.moveTo(360,865);ctx.lineTo(360,420);ctx.arc(600,420,240,Math.PI,0);ctx.lineTo(840,865);ctx.stroke();
      ctx.lineWidth=5;ctx.beginPath();ctx.moveTo(395,865);ctx.lineTo(395,420);ctx.arc(600,420,205,Math.PI,0);ctx.lineTo(805,865);ctx.stroke();ctx.shadowColor='transparent';
      ctx.lineWidth=3;ctx.globalAlpha=.6;for(let x=430;x<=770;x+=48){ctx.beginPath();const top=420-Math.sqrt(Math.max(0,205*205-(x-600)**2));ctx.moveTo(x,865);ctx.lineTo(x,top+10);ctx.stroke();ctx.beginPath();ctx.arc(x,top+4,7,0,Math.PI*2);ctx.fillStyle=s.a;ctx.fill();}ctx.globalAlpha=1;}
    if(s.motif==='seraph'){stRays(ctx,580,400,18,s.a,.08);ctx.strokeStyle=s.a;ctx.lineWidth=3;ctx.shadowColor=s.a;ctx.shadowBlur=16;
      for(const rr of [300,250,150]){ctx.beginPath();ctx.arc(580,400,rr,0,Math.PI*2);ctx.stroke();}
      for(const off of [0,Math.PI/3]){ctx.beginPath();for(let k=0;k<3;k++){const a=off-Math.PI/2+k*Math.PI*2/3;const px=580+Math.cos(a)*250,py=400+Math.sin(a)*250;k?ctx.lineTo(px,py):ctx.moveTo(px,py);}ctx.closePath();ctx.stroke();}
      for(let k=0;k<6;k++){const a=k*Math.PI/3;ctx.beginPath();ctx.arc(580+Math.cos(a)*150,400+Math.sin(a)*150,150,0,Math.PI*2);ctx.globalAlpha=.35;ctx.stroke();ctx.globalAlpha=1;}
      ctx.shadowColor='transparent';ctx.fillStyle='#fff6d8';for(let i=0;i<70;i++){ctx.globalAlpha=.3+r()*.7;ctx.beginPath();ctx.arc(r()*900,100+r()*760,.8+r()*2.2,0,Math.PI*2);ctx.fill();}ctx.globalAlpha=1;}
    if(s.motif==='glass'){const cx=600,cy=420,R=360,cols=['#2f6bff','#d7263d','#f5c542','#1fa37a','#8a4dff','#2f6bff','#ff7a3d','#1fa37a','#d7263d','#f5c542','#8a4dff','#ff7a3d'];
      for(let ring=0;ring<3;ring++){const r1=R*(1-ring*.3),r0=R*(.7-ring*.3);for(let k=0;k<12;k++){const a0=k/12*Math.PI*2+ring*.26,a1=a0+Math.PI/6;ctx.beginPath();ctx.arc(cx,cy,r1,a0,a1);ctx.arc(cx,cy,Math.max(r0,20),a1,a0,true);ctx.closePath();ctx.fillStyle=cols[(k+ring*5)%12];ctx.globalAlpha=.78;ctx.fill();ctx.globalAlpha=1;ctx.strokeStyle='#c9a23a';ctx.lineWidth=7;ctx.stroke();}}
      const light=ctx.createRadialGradient(cx,cy,10,cx,cy,R);light.addColorStop(0,'#ffffffaa');light.addColorStop(.5,'#ffffff22');light.addColorStop(1,'#ffffff00');ctx.fillStyle=light;ctx.beginPath();ctx.arc(cx,cy,R,0,Math.PI*2);ctx.fill();
      ctx.strokeStyle=s.a;ctx.lineWidth=12;ctx.beginPath();ctx.arc(cx,cy,R+8,0,Math.PI*2);ctx.stroke();}
    if(!dark){for(const [x,y,sc] of [[-40,830,1.3],[260,850,1],[560,840,1.25],[820,825,1.1]])stCloud(ctx,x,y,sc,'#ffffffee');}
    else{ctx.globalAlpha=.25;for(const [x,y,sc] of [[-40,840,1.2],[520,850,1.2]])stCloud(ctx,x,y,sc,'#c9c0ff');ctx.globalAlpha=1;}
    ctx.fillStyle='#fff6d8';for(let i=0;i<30;i++){ctx.globalAlpha=.4+r()*.6;const x=r()*900,y=110+r()*700,z=2+r()*4;ctx.beginPath();ctx.moveTo(x,y-z*2);ctx.lineTo(x+z*.5,y);ctx.lineTo(x,y+z*2);ctx.lineTo(x-z*.5,y);ctx.closePath();ctx.fill();ctx.beginPath();ctx.moveTo(x-z*2,y);ctx.lineTo(x,y+z*.5);ctx.lineTo(x+z*2,y);ctx.lineTo(x,y-z*.5);ctx.closePath();ctx.fill();}ctx.globalAlpha=1;
  }
  if(s.motif==='stripes'){
    for(let x=-200,i=0;x<1100;x+=90,i++){ctx.fillStyle=i%2?'#f2f2f2':'#0c0c0e';ctx.beginPath();ctx.moveTo(x,95);ctx.lineTo(x+90,95);ctx.lineTo(x+290,865);ctx.lineTo(x+200,865);ctx.closePath();ctx.fill();}
    const v=ctx.createLinearGradient(0,95,0,865);v.addColorStop(0,'#0c0c0e30');v.addColorStop(1,'#0c0c0ecc');ctx.fillStyle=v;ctx.fillRect(0,95,900,770);
  }
  if(s.motif==='pass'){
    const g=ctx.createLinearGradient(0,95,900,865);g.addColorStop(0,'#16306a');g.addColorStop(1,'#0b1630');ctx.fillStyle=g;ctx.fillRect(0,95,900,770);
    // the lanyard strap goes up behind the header from both sides of the player
    ctx.fillStyle=s.a;for(const [x0,x1] of [[300,560],[800,640]]){ctx.beginPath();ctx.moveTo(x0,95);ctx.lineTo(x0+60,95);ctx.lineTo(x1+30,330);ctx.lineTo(x1-30,330);ctx.closePath();ctx.fill();}
    roundRect(ctx,560,318,160,40,10,'#c9ced9');ctx.fillStyle='#8a93a6';ctx.fillRect(612,330,56,16);
    // hologram foil in the corner
    const h=ctx.createLinearGradient(640,560,900,860);['#7cf8ff','#ff7cf0','#ffe27c','#7cffb2','#7cf8ff'].forEach((c,j)=>h.addColorStop(j/4,c));ctx.globalAlpha=.35;ctx.fillStyle=h;ctx.beginPath();ctx.arc(900,865,300,0,Math.PI*2);ctx.fill();ctx.globalAlpha=1;
    ctx.strokeStyle='#ffffff14';ctx.lineWidth=2;for(let y=120;y<865;y+=34){ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(900,y-60);ctx.stroke();}
  }
  if(s.motif==='crest'){
    const g=ctx.createRadialGradient(600,420,30,600,420,520);g.addColorStop(0,'#3a2f12');g.addColorStop(1,'#0d0b07');ctx.fillStyle=g;ctx.fillRect(0,95,900,770);
    ctx.globalAlpha=.16;ctx.fillStyle=s.a;for(let i=0;i<18;i++){const a=i/18*Math.PI*2;ctx.beginPath();ctx.moveTo(600,420);ctx.lineTo(600+Math.cos(a)*1200,420+Math.sin(a)*1200);ctx.lineTo(600+Math.cos(a+.08)*1200,420+Math.sin(a+.08)*1200);ctx.fill();}
    ctx.globalAlpha=.32;stCrest(ctx,600,410,260,s.a);ctx.globalAlpha=1;
    ctx.fillStyle=s.a;for(let i=0;i<40;i++){ctx.globalAlpha=.25+r()*.6;ctx.beginPath();ctx.arc(330+r()*570,110+r()*600,1+r()*2.5,0,Math.PI*2);ctx.fill();}ctx.globalAlpha=1;
  }
  if(s.motif==='terminal'){
    ctx.strokeStyle='#39ff8818';ctx.lineWidth=1;for(let x=0;x<900;x+=30){ctx.beginPath();ctx.moveTo(x,95);ctx.lineTo(x,865);ctx.stroke();}for(let y=95;y<865;y+=30){ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(900,y);ctx.stroke();}
    const lines=['> faceoff --staff','> auth ok','> role: '+staffRole().toLowerCase().replaceAll(' ','_'),'> ban  mute  warn','> access: granted','> watching chat...','> 0 errors','> uptime 99.9%','> sync ok','> _'];
    ctx.font='700 26px "Courier New", monospace';ctx.fillStyle=s.a;lines.forEach((t,i)=>{ctx.globalAlpha=.22+(i%3)*.08;ctx.fillText(t,340,150+i*58);});
    ctx.globalAlpha=1;ctx.fillStyle='#00000040';for(let y=95;y<865;y+=4)ctx.fillRect(0,y,900,2);
    const glow=ctx.createRadialGradient(600,430,20,600,430,420);glow.addColorStop(0,'#39ff8833');glow.addColorStop(1,'#39ff8800');ctx.fillStyle=glow;ctx.fillRect(0,95,900,770);
  }
  if(s.motif==='rink'){
    const ice=ctx.createLinearGradient(0,95,0,865);ice.addColorStop(0,'#f4f8ff');ice.addColorStop(1,'#d9e5f5');ctx.fillStyle=ice;ctx.fillRect(0,95,900,770);
    ctx.strokeStyle='#ffffffcc';ctx.lineWidth=1;for(let i=0;i<30;i++){ctx.beginPath();const y=110+r()*740;ctx.moveTo(r()*900,y);ctx.quadraticCurveTo(450,y+(r()-.5)*80,r()*900,y+(r()-.5)*40);ctx.stroke();}
    ctx.fillStyle=s.b;ctx.fillRect(0,250,900,22);ctx.fillRect(0,690,900,22);
    ctx.fillStyle=s.a;ctx.fillRect(0,470,900,14);
    ctx.strokeStyle=s.a;ctx.lineWidth=6;ctx.beginPath();ctx.arc(600,477,230,0,Math.PI*2);ctx.stroke();
    ctx.fillStyle=s.a;ctx.beginPath();ctx.arc(600,477,16,0,Math.PI*2);ctx.fill();
    for(const dx of [-1,1])for(const dy of [-1,1]){ctx.fillRect(600+dx*70-(dx<0?40:0),477+dy*30-3,40,6);}
  }
  ctx.restore();
}
function drawStaffHeader(ctx){
  const s=staffS(),light=s.motif==='rink';
  if(s.divine){ctx.fillStyle=s.deep;ctx.fillRect(0,0,900,95);const g=ctx.createLinearGradient(40,0,260,0);g.addColorStop(0,'#fff3c4');g.addColorStop(1,s.a);
    ctx.font=stFont(44);ctx.fillStyle=g;ctx.shadowColor=s.a;ctx.shadowBlur=16;ctx.fillText('STAFF',40,68);
    const w=Math.min(220,ctx.measureText('STAFF').width);ctx.strokeStyle=s.a;ctx.lineWidth=3;ctx.beginPath();ctx.ellipse(40+w/2,22,w*.32,7,0,0,Math.PI*2);ctx.stroke();ctx.shadowColor='transparent';
    const pg=ctx.createLinearGradient(620,0,860,0);pg.addColorStop(0,'#fff3c4');pg.addColorStop(.5,s.a);pg.addColorStop(1,'#fff3c4');roundRect(ctx,620,26,240,44,22,pg);drawText(ctx,'FACEOFF TEAM',740,57,18,s.deep,210,'Termina','center');
    ctx.fillStyle=g;ctx.fillRect(0,91,900,4);return;}ctx.fillStyle=light?'#0b2a5c':'#050507';ctx.fillRect(0,0,900,95);
  if(s.motif==='terminal'){ctx.font='700 40px "Courier New", monospace';ctx.fillStyle=s.a;ctx.fillText('> STAFF_',40,64);}
  else{drawText(ctx,'STAFF',40,66,44,'#ffffff',220);ctx.font=stFont(44);const dx=40+Math.min(220,ctx.measureText('STAFF').width)+18;ctx.fillStyle=s.a;ctx.beginPath();ctx.arc(dx,52,8,0,Math.PI*2);ctx.fill();}
  roundRect(ctx,620,26,240,44,22,s.a);drawText(ctx,'FACEOFF TEAM',740,57,18,s.motif==='stripes'||s.motif==='crest'||s.motif==='terminal'?'#050507':'#ffffff',210,'Termina','center');
  const g=ctx.createLinearGradient(0,0,900,0);g.addColorStop(0,s.a);g.addColorStop(1,s.b);ctx.fillStyle=g;ctx.fillRect(0,91,900,4);
}
function drawStaffPlate(ctx,theme,level){
  const s=staffS(),x=35,y=112,w=270,h=250;ctx.save();
  if(s.divine){const dark=s.motif==='seraph'||s.motif==='glass';ctx.shadowColor=s.a+'aa';ctx.shadowBlur=30;roundRect(ctx,x,y,w,h,24,dark?s.deep:'#fffdf5');ctx.shadowColor='transparent';
    const g=ctx.createLinearGradient(x,y,x+w,y+h);g.addColorStop(0,'#fff3c4');g.addColorStop(.5,s.a);g.addColorStop(1,'#9c7a1c');ctx.strokeStyle=g;ctx.lineWidth=6;sRound(ctx,x,y,w,h,24);ctx.stroke();
    drawText(ctx,String(state.baseOvr+level),x+26,y+160,148,dark?s.a:s.deep,225);drawText(ctx,'OVR',x+30,y+214,22,dark?'#fff3c4':'#b8901a',90);
    roundRect(ctx,x+w-120,y+182,96,46,23,g);drawText(ctx,state.position,x+w-72,y+214,23,s.deep,80,'Termina','center');ctx.restore();return;}
  ctx.shadowColor='#00000066';ctx.shadowBlur=24;ctx.shadowOffsetY=6;roundRect(ctx,x,y,w,h,s.motif==='terminal'?6:24,s.plate);ctx.shadowColor='transparent';
  if(s.plate!=='#ffffff'){ctx.strokeStyle=s.a;ctx.lineWidth=4;sRound(ctx,x,y,w,h,s.motif==='terminal'?6:24);ctx.stroke();}
  drawText(ctx,String(state.baseOvr+level),x+26,y+160,148,s.num,225);drawText(ctx,'OVR',x+30,y+214,22,s.ovr,90);
  roundRect(ctx,x+w-120,y+182,96,46,23,s.pos);drawText(ctx,state.position,x+w-72,y+214,23,s.posInk,80,'Termina','center');
  ctx.restore();
}
// The role in front of the player: an armband, a pass, a ribbon, a prompt or a blue line plate.
function drawStaffFront(ctx){
  const s=staffS(),role=staffRole();ctx.save();
  if(s.divine){
    // a gold scroll: a ribbon with curled ends
    const y=716,h=84,x0=130,x1=770;ctx.shadowColor='#00000066';ctx.shadowBlur=24;ctx.shadowOffsetY=8;
    for(const [ex,dir] of [[x0,-1],[x1,1]]){ctx.fillStyle='#9c7a1c';ctx.beginPath();ctx.moveTo(ex,y+14);ctx.lineTo(ex+dir*70,y+14);ctx.lineTo(ex+dir*48,y+h/2+14);ctx.lineTo(ex+dir*70,y+h+14);ctx.lineTo(ex,y+h+14);ctx.closePath();ctx.fill();}
    const g=ctx.createLinearGradient(0,y,0,y+h);g.addColorStop(0,'#fff6d8');g.addColorStop(.45,s.a);g.addColorStop(1,'#b8901a');ctx.fillStyle=g;ctx.beginPath();ctx.moveTo(x0,y);ctx.quadraticCurveTo(450,y-18,x1,y);ctx.lineTo(x1,y+h);ctx.quadraticCurveTo(450,y+h-18,x0,y+h);ctx.closePath();ctx.fill();ctx.shadowColor='transparent';
    ctx.strokeStyle='#fff6d8';ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(x0+16,y+10);ctx.quadraticCurveTo(450,y-6,x1-16,y+10);ctx.stroke();
    const size=stFit(ctx,role,40,560);drawText(ctx,role,450,y+h/2+size*.3,size,s.deep,560,'Termina','center');
  }else if(s.motif==='stripes'){
    ctx.shadowColor='#00000080';ctx.shadowBlur=20;ctx.shadowOffsetY=8;ctx.fillStyle=s.badge;ctx.beginPath();ctx.moveTo(0,700);ctx.lineTo(900,676);ctx.lineTo(900,770);ctx.lineTo(0,794);ctx.closePath();ctx.fill();ctx.shadowColor='transparent';
    ctx.fillStyle='#0c0c0e';ctx.fillRect(0,700,900,6);ctx.translate(450,736);ctx.rotate(-24/900);const size=stFit(ctx,role,44,760);ctx.fillStyle=s.badgeInk;ctx.textAlign='center';ctx.textBaseline='middle';ctx.font=stFont(size);ctx.fillText(role,0,4);
  }else if(s.motif==='pass'){
    const x=170,y=690,w=560,h=120;ctx.shadowColor='#00000080';ctx.shadowBlur=24;ctx.shadowOffsetY=10;roundRect(ctx,x,y,w,h,16,s.badge);ctx.shadowColor='transparent';
    roundRect(ctx,x,y,120,h,16,s.a);ctx.fillStyle=s.a;ctx.fillRect(x+100,y,20,h);drawText(ctx,'ALL',x+60,y+56,22,'#ffffff',100,'Termina','center');drawText(ctx,'ACCESS',x+60,y+86,16,'#ffffff',100,'Termina','center');
    const size=stFit(ctx,role,36,380);drawText(ctx,role,x+145,y+58,size,s.badgeInk,380);
    const r=sRand(11);ctx.fillStyle=s.badgeInk;for(let bx=x+145;bx<x+w-30;){const bw=2+Math.floor(r()*4);ctx.fillRect(bx,y+76,bw,28);bx+=bw+2+Math.floor(r()*3);}
  }else if(s.motif==='crest'){
    const y=716,h=86;ctx.shadowColor='#00000099';ctx.shadowBlur=24;ctx.shadowOffsetY=8;
    const g=ctx.createLinearGradient(0,y,0,y+h);g.addColorStop(0,'#ffe58a');g.addColorStop(.5,s.a);g.addColorStop(1,s.b);ctx.fillStyle=g;
    ctx.beginPath();ctx.moveTo(110,y);ctx.lineTo(790,y);ctx.lineTo(760,y+h/2);ctx.lineTo(790,y+h);ctx.lineTo(110,y+h);ctx.lineTo(140,y+h/2);ctx.closePath();ctx.fill();ctx.shadowColor='transparent';
    const size=stFit(ctx,role,40,560);drawText(ctx,role,450,y+h/2+size*.36,size,s.badgeInk,560,'Termina','center');
  }else if(s.motif==='terminal'){
    const x=60,y=712,w=780,h=84;roundRect(ctx,x,y,w,h,8,'#020a05ee');ctx.strokeStyle=s.a;ctx.lineWidth=3;sRound(ctx,x,y,w,h,8);ctx.stroke();
    let size=40;const text='> '+role.replaceAll(' ','_')+'_';ctx.font=`700 ${size}px "Courier New", monospace`;while(ctx.measureText(text).width>w-60&&size>18){size-=2;ctx.font=`700 ${size}px "Courier New", monospace`;}
    ctx.fillStyle=s.badgeInk;ctx.shadowColor=s.a;ctx.shadowBlur=14;ctx.textBaseline='middle';ctx.fillText(text,x+30,y+h/2+2);
  }else{
    const size=stFit(ctx,role,40,600),w=ctx.measureText(role).width+110,h=82,x=450-w/2,y=714;
    ctx.shadowColor='#0b2a5c66';ctx.shadowBlur=22;ctx.shadowOffsetY=8;roundRect(ctx,x,y,w,h,h/2,s.badge);ctx.shadowColor='transparent';
    ctx.fillStyle=s.a;ctx.beginPath();ctx.arc(x+40,y+h/2,12,0,Math.PI*2);ctx.fill();drawText(ctx,role,x+66,y+h/2+size*.36,size,s.badgeInk,w-90);
  }
  ctx.restore();
}
function drawStaffFrame(ctx){
  const s=staffS();ctx.save();
  if(s.divine){const g=ctx.createLinearGradient(0,0,900,1260);g.addColorStop(0,'#fff3c4');g.addColorStop(.3,s.a);g.addColorStop(.6,'#fff3c4');g.addColorStop(1,'#9c7a1c');
    ctx.shadowColor=s.a;ctx.shadowBlur=20;ctx.strokeStyle=g;ctx.lineWidth=12;sRound(ctx,5,5,890,1250,24);ctx.stroke();ctx.shadowColor='transparent';ctx.strokeStyle='#fff3c488';ctx.lineWidth=2;sRound(ctx,20,20,860,1220,18);ctx.stroke();ctx.restore();return;}const g=ctx.createLinearGradient(0,0,900,1260);g.addColorStop(0,s.a);g.addColorStop(1,s.b);
  ctx.strokeStyle=g;ctx.lineWidth=s.motif==='crest'?12:8;sRound(ctx,5,5,890,1250,24);ctx.stroke();
  if(s.motif==='crest'){ctx.strokeStyle='#f5c54255';ctx.lineWidth=2;sRound(ctx,20,20,860,1220,18);ctx.stroke();}
  ctx.restore();
}
