'use strict';
/* DNA · REVIVAL: the Default card (ice, OVR plate, navy band, light stats) in blue, with the
   player's code behind him instead of the rings. Five looks of one idea: a big helix, strands
   with a node network, the A-T-G-C sequence, a lab reticle and a circular plasmid. */
const DNA_LOOKS={
  dna1:{name:'DNA · Helix',issue:'HELIX',motif:'helix',hint:'Большая двойная спираль за игроком.'},
  dna2:{name:'DNA · Strands',issue:'STRANDS',motif:'strands',hint:'Три тонкие спирали по диагонали и сеть узлов.'},
  dna3:{name:'DNA · Code',issue:'CODE',motif:'code',hint:'Столбцы генетического кода A-T-G-C, пары оснований подсвечены синим.'},
  dna4:{name:'DNA · Lab',issue:'LAB',motif:'lab',hint:'Прицел микроскопа: кольца, шкала и спираль в центре.'},
  dna5:{name:'DNA · Plasmid',issue:'PLASMID',motif:'plasmid',hint:'Кольцевая ДНК на месте колец Default.'},
};
const DNA={blue:'#2854d8',deep:'#142035',line:'#c3d0e6',pale:'#dbe5f3'};
for(const [key,s] of Object.entries(DNA_LOOKS)){
  collections[key]={...collections.default,name:s.name,fileTag:'DNA',label:'DNA REVIVAL',issue:s.issue,eyebrow:s.name.toUpperCase()+' · REVIVAL',title:'Код игрока.',
    hint:s.hint+' Остальное — как у Default, всё в синем.',accentA:DNA.blue,accentB:'#5b8cff'};
}

/* A double helix from (x0,y0) to (x1,y1): two strands, rungs, nodes; the strand in front is
   solid blue, the one behind is pale. */
function dnaHelix(ctx,x0,y0,x1,y1,amp,turns,width,phase=0){
  const len=Math.hypot(x1-x0,y1-y0),k=turns*Math.PI*2/len,step=len/(turns*12);
  ctx.save();ctx.translate(x0,y0);ctx.rotate(Math.atan2(y1-y0,x1-x0));ctx.lineCap='round';
  for(let t=step/2;t<len;t+=step){ctx.strokeStyle=DNA.line;ctx.lineWidth=width*.5;ctx.beginPath();ctx.moveTo(t,Math.sin(t*k+phase)*amp);ctx.lineTo(t,-Math.sin(t*k+phase)*amp);ctx.stroke();}
  for(const side of [1,-1])for(let t=0;t<len;t+=3){
    const front=Math.cos(t*k+phase)*side>0;ctx.strokeStyle=front?DNA.blue:DNA.pale;ctx.lineWidth=front?width:width*.7;
    ctx.beginPath();ctx.moveTo(t,Math.sin(t*k+phase)*amp*side);ctx.lineTo(t+3,Math.sin((t+3)*k+phase)*amp*side);ctx.stroke();}
  for(let t=step/2;t<len;t+=step)for(const side of [1,-1]){const front=Math.cos(t*k+phase)*side>0;ctx.fillStyle=front?DNA.blue:DNA.line;ctx.beginPath();ctx.arc(t,Math.sin(t*k+phase)*amp*side,width*(front?1.1:.8),0,Math.PI*2);ctx.fill();}
  ctx.restore();
}
function dnaHelixMotif(ctx){ctx.globalAlpha=.85;dnaHelix(ctx,680,96,680,850,150,3,6,.6);}
function dnaStrandsMotif(ctx){
  const r=sRand(41),pts=[];for(let i=0;i<40;i++)pts.push([340+r()*560,100+r()*740]);
  ctx.strokeStyle=DNA.line;ctx.lineWidth=1.5;for(let i=0;i<pts.length;i++)for(let j=i+1;j<pts.length;j++){const d=Math.hypot(pts[i][0]-pts[j][0],pts[i][1]-pts[j][1]);if(d<120){ctx.globalAlpha=.9*(1-d/120);ctx.beginPath();ctx.moveTo(...pts[i]);ctx.lineTo(...pts[j]);ctx.stroke();}}
  ctx.globalAlpha=.8;ctx.fillStyle=DNA.blue;for(const [x,y] of pts){ctx.beginPath();ctx.arc(x,y,2+r()*2.5,0,Math.PI*2);ctx.fill();}
  ctx.globalAlpha=.75;dnaHelix(ctx,330,180,960,-20,60,2.2,3.5,.3);dnaHelix(ctx,380,820,980,330,70,2.5,3.5,1.4);ctx.globalAlpha=.45;dnaHelix(ctx,300,560,980,720,40,2,3,2.6);
}
function dnaCodeMotif(ctx){
  const r=sRand(7),pairs={A:'T',T:'A',G:'C',C:'G'},bases='ATGC';ctx.font='700 22px "Courier New", monospace';ctx.textAlign='center';
  for(let col=0;col<11;col++){const x=380+col*48;for(let row=0;row<26;row++){const y=124+row*28,b=bases[Math.floor(r()*4)],hot=r()<.12;
    ctx.globalAlpha=hot?.95:.18+(row/26)*.25;ctx.fillStyle=hot?DNA.blue:'#7f93b5';ctx.fillText(col%2?pairs[b]:b,x,y);}}
  ctx.textAlign='left';ctx.globalAlpha=.55;dnaHelix(ctx,640,96,640,850,70,4,3,1.1);
}
function dnaLabMotif(ctx){
  const cx=680,cy=385;ctx.strokeStyle=DNA.line;ctx.lineWidth=2;
  for(const rad of [310,210]){ctx.beginPath();ctx.arc(cx,cy,rad,0,Math.PI*2);ctx.stroke();}
  for(let i=0;i<72;i++){const a=i/72*Math.PI*2,l=i%6?10:22;ctx.strokeStyle=i%6?DNA.line:DNA.blue;ctx.beginPath();ctx.moveTo(cx+Math.cos(a)*310,cy+Math.sin(a)*310);ctx.lineTo(cx+Math.cos(a)*(310-l),cy+Math.sin(a)*(310-l));ctx.stroke();}
  ctx.strokeStyle=DNA.line;ctx.setLineDash([8,10]);ctx.beginPath();ctx.moveTo(cx-330,cy);ctx.lineTo(cx+330,cy);ctx.moveTo(cx,cy-330);ctx.lineTo(cx,cy+330);ctx.stroke();ctx.setLineDash([]);
  ctx.save();ctx.beginPath();ctx.arc(cx,cy,205,0,Math.PI*2);ctx.clip();ctx.globalAlpha=.85;dnaHelix(ctx,cx-240,cy+150,cx+240,cy-150,70,2,5,.9);ctx.restore();
  ctx.fillStyle=DNA.blue;ctx.font='700 16px "Courier New", monospace';ctx.fillText('×400',cx+222,cy-14);ctx.fillText('SEQ 0' + (state.number||0),cx+12,cy-320+48);
}
function dnaPlasmidMotif(ctx){
  const cx=680,cy=385,R=255,amp=42,turns=14;ctx.lineCap='round';
  ctx.strokeStyle=DNA.line;ctx.lineWidth=3;for(let i=0;i<turns*6;i++){const a=i/(turns*6)*Math.PI*2,o=Math.sin(a*turns)*amp;ctx.beginPath();ctx.moveTo(cx+Math.cos(a)*(R+o),cy+Math.sin(a)*(R+o));ctx.lineTo(cx+Math.cos(a)*(R-o),cy+Math.sin(a)*(R-o));ctx.stroke();}
  for(const side of [1,-1])for(let i=0;i<720;i++){const a=i/720*Math.PI*2,a2=(i+1)/720*Math.PI*2,front=Math.cos(a*turns)*side>0;
    ctx.strokeStyle=front?DNA.blue:DNA.pale;ctx.lineWidth=front?6:4;ctx.beginPath();ctx.moveTo(cx+Math.cos(a)*(R+Math.sin(a*turns)*amp*side),cy+Math.sin(a)*(R+Math.sin(a*turns)*amp*side));ctx.lineTo(cx+Math.cos(a2)*(R+Math.sin(a2*turns)*amp*side),cy+Math.sin(a2)*(R+Math.sin(a2*turns)*amp*side));ctx.stroke();}
  ctx.strokeStyle=DNA.line;ctx.lineWidth=2;ctx.beginPath();ctx.arc(cx,cy,R+110,0,Math.PI*2);ctx.stroke();
}
// The Default motif is swapped for the DNA one on these collections only.
(function(){
  const base=drawCollectionMotif,looks={helix:dnaHelixMotif,strands:dnaStrandsMotif,code:dnaCodeMotif,lab:dnaLabMotif,plasmid:dnaPlasmidMotif};
  drawCollectionMotif=function(ctx,theme){
    const look=DNA_LOOKS[state.collection];if(!look)return base(ctx,theme);
    ctx.save();ctx.beginPath();ctx.rect(0,95,900,770);ctx.clip();looks[look.motif](ctx);ctx.restore();
  };
})();
