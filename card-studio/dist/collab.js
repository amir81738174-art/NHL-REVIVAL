'use strict';
/* COLLAB: partner cards (FPHL × FACEOFF). Hockey stick tape as in the game Puck: wraps of cloth
   tape across the art, the OVR on a torn piece of tape, the partner's handle written with a
   marker on a strip of tape. The «Партнёр» field (editionLabel) is the handle. Red and blue are
   the two sides of the FPHL league. */
Object.assign(collections,{
  col1:{name:'Collab · White Tape',fileTag:'Collab',label:'COLLAB',issue:'FPHL × FACEOFF',eyebrow:'COLLAB · WHITE TAPE',title:'Обмотка.',hint:'Белая тканевая обмотка клюшки по диагонали, OVR на куске ленты, ник партнёра маркером на ленте. Поле «Партнёр» — ник.',surfaceA:'#101a2c',surfaceB:'#070b14',ink:'#ffffff',muted:'#9fb2cf',band:'#070b14',plate:'#000',stats:'#0c1220',statInk:'#ffffff',dark:true,accentA:'#e8333c',accentB:'#2f6bff',numInk:'#ffffff10'},
  col2:{name:'Collab · Black Tape',fileTag:'Collab',label:'COLLAB',issue:'FPHL × FACEOFF',eyebrow:'COLLAB · BLACK TAPE',title:'Обмотка.',hint:'Чёрная обмотка с белым маркером на светлом льду, красная и синяя полосы. Поле «Партнёр» — ник.',surfaceA:'#e9eef5',surfaceB:'#cfd8e3',ink:'#0b0d12',muted:'#4b5566',band:'#0b0d12',plate:'#000',stats:'#0b0d12',statInk:'#ffffff',dark:true,accentA:'#e8333c',accentB:'#2f6bff',numInk:'#00000010'},
  col3:{name:'Collab · Red & Blue',fileTag:'Collab',label:'COLLAB',issue:'FPHL × FACEOFF',eyebrow:'COLLAB · RED & BLUE',title:'Обмотка.',hint:'Две обмотки, красная и синяя, крест-накрест за игроком — две стороны лиги. Поле «Партнёр» — ник.',surfaceA:'#0b0d14',surfaceB:'#05060a',ink:'#ffffff',muted:'#a7b0c2',band:'#05060a',plate:'#000',stats:'#0b0d14',statInk:'#ffffff',dark:true,accentA:'#e8333c',accentB:'#2f6bff',numInk:'#ffffff10'},
});
const COL={red:'#e8333c',blue:'#2f6bff'};
const colHandle=()=>{const h=(state.editionLabel.trim()||'@PARTNER').toUpperCase();return h.startsWith('@')?h:'@'+h;};
const colStyle=()=>({col1:{tape:'#f4f2ec',edge:'#cfcac0',weave:'#00000012',ink:'#111'},col2:{tape:'#1b1c20',edge:'#000',weave:'#ffffff10',ink:'#ffffff'},col3:{tape:COL.red,edge:'#9e1a22',weave:'#00000018',ink:'#fff'}}[state.collection]||{tape:'#f4f2ec',edge:'#cfcac0',weave:'#00000012',ink:'#111'});

/* One band of stick tape: overlapping wraps along a line from (x0,y0) to (x1,y1). */
function colTape(ctx,x0,y0,x1,y1,width,tape,edge,weave,seed){
  const len=Math.hypot(x1-x0,y1-y0),ang=Math.atan2(y1-y0,x1-x0),wrap=width*.62,r=sRand(seed);
  ctx.save();ctx.translate(x0,y0);ctx.rotate(ang);
  ctx.shadowColor='#0000008c';ctx.shadowBlur=26;ctx.shadowOffsetY=10;
  ctx.fillStyle=tape;ctx.fillRect(0,-width/2,len,width);ctx.shadowColor='transparent';
  for(let x=0;x<len;x+=wrap){
    const skew=width*.32;
    ctx.fillStyle=edge;ctx.globalAlpha=.85;ctx.beginPath();ctx.moveTo(x,-width/2);ctx.lineTo(x+4,-width/2);ctx.lineTo(x+4+skew,width/2);ctx.lineTo(x+skew,width/2);ctx.closePath();ctx.fill();
    ctx.globalAlpha=.35;ctx.fillStyle='#ffffff';ctx.fillRect(x+6,-width/2,3,width*.2);ctx.globalAlpha=1;
  }
  ctx.strokeStyle=weave;ctx.lineWidth=1;
  for(let i=0;i<len;i+=5){ctx.beginPath();ctx.moveTo(i,-width/2);ctx.lineTo(i+width*.32,width/2);ctx.stroke();}
  for(let j=-width/2+4;j<width/2;j+=6){ctx.beginPath();ctx.moveTo(0,j);ctx.lineTo(len,j+r()*1.5);ctx.stroke();}
  ctx.restore();
}
/* A torn piece of tape (rectangle with jagged short ends). */
function colPiece(ctx,x,y,w,h,fill,rot,seed){
  const r=sRand(seed);ctx.save();ctx.translate(x+w/2,y+h/2);ctx.rotate(rot);ctx.beginPath();ctx.moveTo(-w/2,-h/2);ctx.lineTo(w/2,-h/2);
  for(let t=0;t<=8;t++)ctx.lineTo(w/2+(t%2?-6:3)*r(),-h/2+h*t/8);
  ctx.lineTo(-w/2,h/2);for(let t=8;t>=0;t--)ctx.lineTo(-w/2+(t%2?6:-3)*r(),-h/2+h*t/8);
  ctx.closePath();ctx.shadowColor='#00000070';ctx.shadowBlur=18;ctx.shadowOffsetY=6;ctx.fillStyle=fill;ctx.fill();ctx.restore();
}
function drawColMotif(ctx,theme){
  const st=colStyle();ctx.save();ctx.beginPath();ctx.rect(0,95,900,770);ctx.clip();
  const bg=ctx.createLinearGradient(0,95,0,865);bg.addColorStop(0,theme.surfaceA);bg.addColorStop(1,theme.surfaceB);ctx.fillStyle=bg;ctx.fillRect(0,95,900,770);
  // a red and a blue line as on a rink
  ctx.fillStyle=COL.red;ctx.globalAlpha=.5;ctx.fillRect(0,640,900,10);ctx.fillStyle=COL.blue;ctx.fillRect(0,300,900,10);ctx.globalAlpha=1;
  if(state.collection==='col3'){
    colTape(ctx,-60,780,960,180,150,COL.red,'#9e1a22','#00000018',3);
    colTape(ctx,-60,200,960,820,150,COL.blue,'#1b3fa8','#00000018',7);
  }else{
    colTape(ctx,-80,820,980,220,170,st.tape,st.edge,st.weave,3);
    colTape(ctx,560,95,980,330,80,state.collection==='col2'?COL.red:COL.blue,'#00000055','#00000014',9);
  }
  ctx.restore();
}
function drawColHeader(ctx,theme){
  const dark=state.collection!=='col2';ctx.fillStyle=dark?'#05070c':'#0b0d12';ctx.fillRect(0,0,900,95);
  drawText(ctx,'FPHL',40,64,40,'#ffffff',150);drawText(ctx,'×',200,62,30,'#8a93a6',40);drawText(ctx,'FACEOFF',240,64,40,'#ffffff',260);
  colPiece(ctx,664,24,200,48,COL.red,-.03,5);drawText(ctx,'COLLAB',764,58,21,'#ffffff',170,'Termina','center');
  ctx.fillStyle=COL.blue;ctx.fillRect(0,91,450,4);ctx.fillStyle=COL.red;ctx.fillRect(450,91,450,4);
}
function drawColPlate(ctx,theme,level){
  const st=colStyle(),x=35,y=112,w=270,h=250;
  colPiece(ctx,x,y,w,h,state.collection==='col3'?'#f4f2ec':st.tape,-.025,11);
  const ink=state.collection==='col2'?'#ffffff':'#111';
  drawText(ctx,String(state.baseOvr+level),x+26,y+160,148,ink,225);drawText(ctx,'OVR',x+30,y+214,22,COL.red,90);
  roundRect(ctx,x+w-120,y+182,96,46,23,COL.blue);drawText(ctx,state.position,x+w-72,y+214,23,'#ffffff',80,'Termina','center');
}
function drawColFront(ctx){
  const st=colStyle(),fill=state.collection==='col3'?'#f4f2ec':st.tape,ink=state.collection==='col2'?'#ffffff':'#111';
  colPiece(ctx,150,712,600,92,fill,-.035,17);
  ctx.save();ctx.translate(450,762);ctx.rotate(-.035);let size=44;const text=colHandle();
  ctx.font=`italic 900 ${size}px "Arial Black", Arial, sans-serif`;
  while(ctx.measureText(text).width>520&&size>20){size-=2;ctx.font=`italic 900 ${size}px "Arial Black", Arial, sans-serif`;}
  ctx.fillStyle=ink;ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(text,0,4);ctx.restore();
}
function drawColFrame(ctx){
  ctx.save();const g=ctx.createLinearGradient(0,0,900,1260);g.addColorStop(0,COL.blue);g.addColorStop(1,COL.red);
  ctx.strokeStyle=g;ctx.lineWidth=8;sRound(ctx,5,5,890,1250,24);ctx.stroke();ctx.restore();
}
