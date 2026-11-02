'use strict';
/* TEAM OF THE MONTH and the new TEAM OF THE WEEK. Both sit on the Default layout (header, OVR
   plate, name band, stats). The field «Издание» (editionLabel) is the month («OCTOBER») or the
   week («WEEK 05»); empty uses the look's default.
   Team of the Month, five looks: a calendar of the month behind the player, brushed platinum
   with the month engraved, a trophy night under spotlights, the month built from four week
   panels, the moon phases of the month.
   Team of the Week, five looks: black and gold chevrons with the week number, holographic foil,
   a film strip of the seven days, a boxscore sheet, neon rink lines. */
const TM_STYLES={
  totm1:{name:'Team of the Month · Calendar',kind:'month',a:'#7fb4ff',b:'#e6eefc',ink:'#06122b',deep:'#06122b',mid:'#123064',tag:'TEAM OF THE MONTH',title:'Календарь месяца.',hint:'Тёмно-синий, сетка календаря месяца за игроком, игровые дни подсвечены.'},
  totm2:{name:'Team of the Month · Platinum',kind:'month',a:'#e8edf3',b:'#9aa6b4',ink:'#15181d',deep:'#15181d',mid:'#3b4250',tag:'PLATINUM',title:'Платина.',hint:'Шлифованная платина, месяц выгравирован крупно, тонкие радиальные линии.'},
  totm3:{name:'Team of the Month · Trophy Night',kind:'month',a:'#f5c451',b:'#fff1c2',ink:'#0b0904',deep:'#0b0904',mid:'#2a2110',tag:'MONTHLY AWARD',title:'Ночь наград.',hint:'Чёрное с золотом, лучи прожекторов и силуэт кубка за игроком.'},
  totm4:{name:'Team of the Month · Four Weeks',kind:'month',a:'#9b7bff',b:'#5ce1ff',ink:'#0c0820',deep:'#0c0820',mid:'#241a52',tag:'4 WEEKS · 1 TEAM',title:'Четыре недели.',hint:'Месяц из четырёх панелей W1–W4, фиолетовый и бирюзовый.'},
  totm5:{name:'Team of the Month · Moon Phases',kind:'month',a:'#f1e9d2',b:'#8fb8ff',ink:'#070b1c',deep:'#070b1c',mid:'#18224a',tag:'FULL MONTH',title:'Фазы луны.',hint:'Ночное небо, дуга из фаз луны за месяц, жемчужные акценты.'},
  tw1:{name:'Team of the Week · Black Gold',kind:'week',a:'#f3c95d',b:'#9a6e16',ink:'#0a0a0b',deep:'#0a0a0b',mid:'#1d1d21',tag:'TOTW',title:'Чёрное золото.',hint:'Матовый чёрный, золотые шевроны и огромный номер недели.'},
  tw2:{name:'Team of the Week · Holo',kind:'week',a:'#7ff0ff',b:'#ff8af0',ink:'#0b1020',deep:'#0b1020',mid:'#1c2a4a',tag:'TOTW',title:'Голограмма.',hint:'Переливающаяся фольга, косые радужные полосы и блики.'},
  tw3:{name:'Team of the Week · Highlight Reel',kind:'week',a:'#ff3b3b',b:'#ffd0d0',ink:'#120405',deep:'#120405',mid:'#3a0b0e',tag:'HIGHLIGHTS',title:'Нарезка недели.',hint:'Красная плёнка: семь кадров — семь дней недели, метки записи.'},
  tw4:{name:'Team of the Week · Boxscore',kind:'week',a:'#18a058',b:'#0d2b1c',ink:'#0d2b1c',deep:'#0d2b1c',mid:'#f4f1e8',tag:'BOXSCORE',title:'Протокол.',hint:'Светлый лист протокола: строки статистики, отметки маркером.',light:true},
  tw5:{name:'Team of the Week · Neon Rink',kind:'week',a:'#00e5ff',b:'#ff2bd6',ink:'#03060d',deep:'#03060d',mid:'#0a1730',tag:'NEON',title:'Неоновая площадка.',hint:'Разметка площадки сверху неоном: круги вбрасывания, синие линии.'},
};
for(const [key,s] of Object.entries(TM_STYLES)){
  const month=s.kind==='month';
  collections[key]={name:s.name,fileTag:month?'TOTM':'TOTW',label:month?'TEAM OF THE MONTH':'TEAM OF THE WEEK',issue:month?'OCTOBER':'WEEK 05',
    eyebrow:s.name.toUpperCase(),title:s.title,hint:s.hint,surfaceA:s.light?'#fbf9f3':s.mid,surfaceB:s.light?s.mid:s.deep,
    ink:s.light?s.ink:'#ffffff',muted:s.light?'#5d6b62':'#b9c1d0',band:s.deep,plate:'#000',stats:s.light?'#fbf9f3':s.deep,
    statInk:s.light?s.ink:'#ffffff',dark:!s.light,accentA:s.a,accentB:s.b,numInk:s.light?'#0d2b1c12':'#ffffff0d'};
}
const tmS=()=>TM_STYLES[state.collection]||TM_STYLES.totm1;
const tmIssue=()=>(state.editionLabel||'').trim().toUpperCase()||collections[state.collection].issue;
function tmGlow(ctx,x,y,r,color){const g=ctx.createRadialGradient(x,y,0,x,y,r);g.addColorStop(0,color);g.addColorStop(1,color.slice(0,7)+'00');ctx.fillStyle=g;ctx.fillRect(x-r,y-r,r*2,r*2);}
function tmStar(ctx,x,y,r,color){ctx.save();ctx.fillStyle=color;ctx.beginPath();
  for(let i=0;i<10;i++){const a=-Math.PI/2+i*Math.PI/5,l=i%2?r*.45:r;ctx.lineTo(x+Math.cos(a)*l,y+Math.sin(a)*l);}ctx.closePath();ctx.fill();ctx.restore();}
function tmCup(ctx,x,y,s,color){ctx.save();ctx.translate(x,y);ctx.scale(s,s);ctx.fillStyle=color;ctx.beginPath();
  ctx.moveTo(-120,-160);ctx.lineTo(120,-160);ctx.quadraticCurveTo(118,-20,30,20);ctx.lineTo(22,90);ctx.lineTo(70,110);ctx.lineTo(70,140);ctx.lineTo(-70,140);ctx.lineTo(-70,110);ctx.lineTo(-22,90);ctx.lineTo(-30,20);ctx.quadraticCurveTo(-118,-20,-120,-160);ctx.closePath();ctx.fill();
  ctx.lineWidth=16;ctx.strokeStyle=color;ctx.beginPath();ctx.arc(-128,-100,46,Math.PI*.5,Math.PI*1.5);ctx.stroke();ctx.beginPath();ctx.arc(128,-100,46,-Math.PI*.5,Math.PI*.5);ctx.stroke();ctx.restore();}
function tmMoon(ctx,x,y,r,phase,lit,dark){ // phase 0..1: new -> full -> new
  ctx.save();ctx.fillStyle=dark;ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fill();
  const k=Math.cos(phase*Math.PI*2),right=phase<.5;ctx.fillStyle=lit;ctx.beginPath();
  ctx.arc(x,y,r,-Math.PI/2,Math.PI/2,!right);ctx.ellipse(x,y,Math.abs(k)*r,r,0,Math.PI/2,-Math.PI/2,(k>0)===right);ctx.closePath();ctx.fill();ctx.restore();}

function drawTmMotif(ctx){
  const s=tmS(),c=state.collection;ctx.save();ctx.beginPath();ctx.rect(0,95,900,770);ctx.clip();
  if(c==='totm1'){
    tmGlow(ctx,660,380,460,'#3d7bff40');
    const x0=360,y0=150,cw=74,ch=76,start=3,days=31,played=new Set([2,4,7,9,11,14,16,18,21,23,25,28,30]);
    ctx.globalAlpha=.55;['M','T','W','T','F','S','S'].forEach((d,i)=>drawText(ctx,d,x0+i*cw+cw/2,y0-12,18,s.a,40,'Termina','center'));
    for(let d=1;d<=days;d++){const p=d-1+start,cx=x0+(p%7)*cw,cy=y0+Math.floor(p/7)*ch;ctx.globalAlpha=played.has(d)?.9:.35;
      ctx.strokeStyle=s.a;ctx.lineWidth=played.has(d)?3:1.5;ctx.strokeRect(cx+4,cy+4,cw-8,ch-8);
      if(played.has(d)){ctx.fillStyle=s.a+'33';ctx.fillRect(cx+4,cy+4,cw-8,ch-8);}
      drawText(ctx,String(d),cx+12,cy+30,17,played.has(d)?'#ffffff':s.b,50);}
    ctx.globalAlpha=1;tmStar(ctx,x0+5*cw+cw/2,y0+4*ch+ch/2,24,'#ffd166');
  }else if(c==='totm2'){
    const g=ctx.createLinearGradient(0,95,900,865);g.addColorStop(0,'#59606d');g.addColorStop(.45,'#c9d0d9');g.addColorStop(.55,'#8e97a4');g.addColorStop(1,'#2b3038');ctx.fillStyle=g;ctx.fillRect(0,95,900,770);
    const rb=sRand(9);ctx.globalAlpha=.12;ctx.strokeStyle='#ffffff';for(let y=95;y<865;y+=3){ctx.lineWidth=rb()<.5?1:.5;ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(900,y);ctx.stroke();}
    ctx.globalAlpha=.25;ctx.strokeStyle='#ffffff';ctx.lineWidth=1.5;for(let i=0;i<48;i++){const a=i/48*Math.PI*2;ctx.beginPath();ctx.moveTo(660+Math.cos(a)*120,390+Math.sin(a)*120);ctx.lineTo(660+Math.cos(a)*520,390+Math.sin(a)*520);ctx.stroke();}
    // the month engraved above the player's head: a dark cut with a light edge under it
    ctx.globalAlpha=.55;drawText(ctx,tmIssue(),603,233,96,'#ffffff',500,'Termina','center');
    ctx.globalAlpha=.5;drawText(ctx,tmIssue(),600,230,96,'#1b1f26',500,'Termina','center');ctx.globalAlpha=1;
  }else if(c==='totm3'){
    tmGlow(ctx,640,520,420,'#f5c45155');
    for(const [x,a] of [[380,.35],[900,-.4],[640,0]]){ctx.save();ctx.translate(x,95);ctx.rotate(a);const g=ctx.createLinearGradient(0,0,0,700);g.addColorStop(0,'#fff1c299');g.addColorStop(1,'#fff1c200');ctx.fillStyle=g;ctx.beginPath();ctx.moveTo(-20,0);ctx.lineTo(20,0);ctx.lineTo(160,760);ctx.lineTo(-160,760);ctx.closePath();ctx.fill();ctx.restore();}
    ctx.globalAlpha=.28;tmCup(ctx,640,420,1.25,s.a);ctx.globalAlpha=1;
    const r=sRand(33);for(let i=0;i<40;i++){ctx.globalAlpha=.4+r()*.6;tmStar(ctx,340+r()*560,110+r()*600,2+r()*6,i%3?s.a:'#ffffff');}ctx.globalAlpha=1;
  }else if(c==='totm4'){
    const cols=[s.a,'#7d8cff','#6bb6ff',s.b];
    for(let i=0;i<4;i++){const x=330+i*143;const g=ctx.createLinearGradient(x,95,x,865);g.addColorStop(0,cols[i]+'55');g.addColorStop(1,cols[i]+'08');ctx.fillStyle=g;ctx.fillRect(x,95,135,770);
      ctx.strokeStyle=cols[i];ctx.globalAlpha=.7;ctx.lineWidth=2;ctx.strokeRect(x+.5,110,134,740);ctx.globalAlpha=.9;drawText(ctx,'W'+(i+1),x+67,160,30,cols[i],120,'Termina','center');ctx.globalAlpha=1;}
    ctx.globalAlpha=.6;ctx.strokeStyle='#ffffff';ctx.lineWidth=3;ctx.setLineDash([10,10]);ctx.beginPath();ctx.moveTo(340,700);ctx.lineTo(470,610);ctx.lineTo(610,640);ctx.lineTo(750,500);ctx.lineTo(890,420);ctx.stroke();ctx.setLineDash([]);ctx.globalAlpha=1;
  }else if(c==='totm5'){
    tmGlow(ctx,650,380,470,'#8fb8ff33');
    const r=sRand(55);ctx.fillStyle='#ffffff';for(let i=0;i<120;i++){ctx.globalAlpha=.2+r()*.7;ctx.beginPath();ctx.arc(r()*900,100+r()*760,.6+r()*1.6,0,Math.PI*2);ctx.fill();}ctx.globalAlpha=1;
    for(let i=0;i<9;i++){const a=Math.PI*(1.08+i*.105),x=650+Math.cos(a)*300,y=520+Math.sin(a)*300;tmMoon(ctx,x,y,i===4?44:28,i/8,s.a,'#1d2850');}
    ctx.strokeStyle=s.a+'44';ctx.lineWidth=1.5;ctx.beginPath();ctx.arc(650,520,300,Math.PI*1.04,Math.PI*1.96);ctx.stroke();
  }else if(c==='tw1'){
    ctx.globalAlpha=.9;for(let i=0;i<5;i++){const y=160+i*120;ctx.strokeStyle=i===2?s.a:s.a+'55';ctx.lineWidth=i===2?14:6;ctx.beginPath();ctx.moveTo(340,y+120);ctx.lineTo(620,y);ctx.lineTo(900,y+120);ctx.stroke();}
    ctx.globalAlpha=.16;drawText(ctx,(tmIssue().match(/\d+/)||['05'])[0].padStart(2,'0'),900,640,420,s.a,600,'Termina','right');ctx.globalAlpha=1;
  }else if(c==='tw2'){
    const g=ctx.createLinearGradient(300,95,900,865);['#7ff0ff','#a78bff','#ff8af0','#ffe27a','#7fffb2','#7ff0ff'].forEach((col,i,a)=>g.addColorStop(i/(a.length-1),col+'66'));ctx.fillStyle=g;ctx.fillRect(0,95,900,770);
    ctx.globalAlpha=.25;ctx.fillStyle='#ffffff';for(let i=-4;i<14;i++){ctx.beginPath();ctx.moveTo(i*90,95);ctx.lineTo(i*90+40,95);ctx.lineTo(i*90+340,865);ctx.lineTo(i*90+300,865);ctx.closePath();ctx.fill();}
    ctx.globalAlpha=.35;ctx.strokeStyle='#ffffff';ctx.lineWidth=1;for(let i=0;i<10;i++){ctx.beginPath();ctx.arc(660,385,60+i*36,0,Math.PI*2);ctx.stroke();}ctx.globalAlpha=1;
    tmGlow(ctx,780,210,160,'#ffffffaa');
  }else if(c==='tw3'){
    tmGlow(ctx,640,420,460,'#ff3b3b33');
    const x=820;ctx.fillStyle='#000000cc';ctx.fillRect(x,95,80,770);ctx.fillStyle=s.mid;for(let y=105;y<865;y+=34)roundRect(ctx,x+10,y,14,20,3,'#2a0a0c'),roundRect(ctx,x+56,y,14,20,3,'#2a0a0c');
    ['MON','TUE','WED','THU','FRI','SAT','SUN'].forEach((d,i)=>{const y=120+i*104;ctx.strokeStyle=i===5?s.a:s.a+'55';ctx.lineWidth=i===5?4:2;ctx.strokeRect(x-110,y,96,86);drawText(ctx,d,x-62,y+52,16,i===5?'#ffffff':s.b,80,'Termina','center');});
    ctx.fillStyle=s.a;ctx.beginPath();ctx.arc(400,150,11,0,Math.PI*2);ctx.fill();drawText(ctx,'REC',420,159,20,'#ffffff',80);
    ctx.strokeStyle='#ffffff66';ctx.lineWidth=3;for(const [px,py,dx,dy] of [[370,130,1,1],[690,130,-1,1],[370,700,1,-1],[690,700,-1,-1]]){ctx.beginPath();ctx.moveTo(px,py+dy*40);ctx.lineTo(px,py);ctx.lineTo(px+dx*40,py);ctx.stroke();}
  }else if(c==='tw4'){
    ctx.strokeStyle='#0d2b1c22';ctx.lineWidth=1;for(let y=140;y<860;y+=38){ctx.beginPath();ctx.moveTo(330,y);ctx.lineTo(900,y);ctx.stroke();}
    const head=['G','A','PTS','+/-','SOG'];head.forEach((h,i)=>drawText(ctx,h,520+i*76,128,15,'#0d2b1c99',60,'Termina','center'));
    const r=sRand(77);ctx.globalAlpha=.35;for(let row=0;row<18;row++){for(let i=0;i<5;i++)drawText(ctx,String(Math.floor(r()*(i===4?9:4))),520+i*76,170+row*38,15,'#0d2b1c',40,'Arial','center');}ctx.globalAlpha=1;
    ctx.save();ctx.globalAlpha=.55;ctx.strokeStyle=s.a;ctx.lineWidth=26;ctx.lineCap='round';ctx.beginPath();ctx.moveTo(360,394);ctx.lineTo(880,388);ctx.stroke();ctx.restore();
    ctx.strokeStyle=s.a;ctx.lineWidth=4;ctx.beginPath();ctx.ellipse(672,391,52,26,-.1,0,Math.PI*2);ctx.stroke();
  }else{
    ctx.fillStyle='#03060d';ctx.fillRect(0,95,900,770);
    const neon=(col,w,f)=>{ctx.save();ctx.strokeStyle=col;ctx.lineWidth=w;ctx.shadowColor=col;ctx.shadowBlur=22;f();ctx.stroke();ctx.restore();};
    neon(s.b,6,()=>{ctx.beginPath();ctx.moveTo(330,480);ctx.lineTo(900,480);});
    neon(s.a,8,()=>{ctx.beginPath();ctx.moveTo(330,250);ctx.lineTo(900,250);ctx.moveTo(330,710);ctx.lineTo(900,710);});
    neon(s.a,4,()=>{ctx.beginPath();ctx.arc(640,480,120,0,Math.PI*2);});
    for(const [x,y] of [[460,150],[820,150],[460,810],[820,810]])neon(s.b,4,()=>{ctx.beginPath();ctx.arc(x,y,70,0,Math.PI*2);});
    ctx.fillStyle=s.a;ctx.beginPath();ctx.arc(640,480,9,0,Math.PI*2);ctx.fill();
  }
  ctx.restore();
}
function drawTmHeader(ctx){
  const s=tmS(),light=!!s.light,month=s.kind==='month';ctx.fillStyle=light?'#ffffffcc':'#000000aa';ctx.fillRect(0,12,900,83);
  if(month)tmStar(ctx,64,52,22,s.a);else{roundRect(ctx,44,34,40,36,6,s.a);drawText(ctx,'W',64,61,20,light?'#ffffff':s.ink,30,'Termina','center');}
  drawText(ctx,month?'TEAM OF THE MONTH':'TEAM OF THE WEEK',104,65,25,light?s.ink:'#ffffff',440);
  const t=tmIssue(),w=Math.max(120,t.length*17+44);roundRect(ctx,850-w,30,w,40,20,s.a);drawText(ctx,t,850-w/2,59,19,light?'#ffffff':s.ink,w-20,'Termina','center');
  const g=ctx.createLinearGradient(0,0,900,0);g.addColorStop(0,s.a);g.addColorStop(1,s.b);ctx.fillStyle=g;ctx.fillRect(48,90,804,3);
}
function drawTmPlate(ctx,theme,level){
  const s=tmS(),light=!!s.light,x=35,y=112,w=270,h=250;ctx.save();
  if(light){roundRect(ctx,x,y,w,h,18,'#ffffffe6');ctx.strokeStyle=s.a;ctx.lineWidth=4;sRound(ctx,x,y,w,h,18);ctx.stroke();}
  else{ctx.shadowColor=s.a+'66';ctx.shadowBlur=24;roundRect(ctx,x,y,w,h,18,'#000000cc');ctx.shadowColor='transparent';ctx.strokeStyle=s.a;ctx.lineWidth=3;sRound(ctx,x,y,w,h,18);ctx.stroke();}
  drawText(ctx,String(state.baseOvr+level),x+22,y+150,140,light?s.ink:s.a,230);drawText(ctx,'OVR',x+28,y+205,20,light?'#5d6b62':s.b,90);
  roundRect(ctx,x+w-118,y+176,94,46,23,light?s.ink:s.a);drawText(ctx,state.position,x+w-71,y+208,23,light?'#ffffff':s.ink,80,'Termina','center');ctx.restore();
}
function drawTmFront(ctx){
  if(!state.photo)return;  // the placeholder keeps its NO PHOTO line free
  const s=tmS(),light=!!s.light;ctx.save();ctx.translate(680,726);ctx.rotate(-.02);ctx.shadowColor='#00000066';ctx.shadowBlur=18;ctx.shadowOffsetY=6;
  const w=Math.max(220,s.tag.length*21+70);roundRect(ctx,-w/2,-36,w,72,36,light?s.ink:s.a);ctx.shadowColor='transparent';
  drawText(ctx,s.tag,0,10,22,light?'#ffffff':s.ink,w-50,'Termina','center');ctx.restore();
}
function drawTmFrame(ctx){
  const s=tmS(),g=ctx.createLinearGradient(0,0,900,1260);g.addColorStop(0,s.b);g.addColorStop(.5,s.a);g.addColorStop(1,s.b);
  ctx.save();if(!s.light){ctx.shadowColor=s.a;ctx.shadowBlur=14;}ctx.strokeStyle=g;ctx.lineWidth=s.kind==='month'?10:7;sRound(ctx,4,4,892,1252,24);ctx.stroke();
  if(s.kind==='month'){ctx.shadowColor='transparent';ctx.lineWidth=2;ctx.strokeStyle=s.a+'aa';sRound(ctx,18,18,864,1224,18);ctx.stroke();}ctx.restore();
}
