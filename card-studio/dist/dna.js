'use strict';
/* DNA · REVIVAL: the Default card (header, OVR plate, band, stats, level) in the x-ray mood:
   near-black with cold fog and a node network, glassy ice-white DNA with a cold glow, red marks
   and a red haze in the lower left. The player's code is drawn behind him instead of the rings;
   no frames. Five readings of
   DNA: a helix spelled in A-T-G-C, the Default rings as circular DNA, a gel fingerprint unique to
   the player, chromosomes, and a flat twisted ribbon. */
const DNA_LOOKS={
  dna1:{name:'DNA · Sequence',issue:'SEQUENCE',motif:'sequence',hint:'Спираль, где узлы — буквы кода A-T-G-C.'},
  dna2:{name:'DNA · Rings',issue:'RINGS',motif:'rings',hint:'Кольца Default стали кольцевой ДНК из пар оснований.'},
  dna3:{name:'DNA · Fingerprint',issue:'FINGERPRINT',motif:'gel',hint:'Генетический отпечаток: полосы геля, свои у каждого игрока.'},
  dna4:{name:'DNA · Chromosome',issue:'CHROMOSOME',motif:'chromosome',hint:'Хромосомы в полоску, большая — за игроком.'},
  dna5:{name:'DNA · Ribbon',issue:'RIBBON',motif:'ribbon',hint:'Плоская лента двойной спирали через всю карту.'},
};
const DNA={blue:'#e6f4ff',ice:'#e6f4ff',pale:'#2c3a48',back:'#5d7487',glow:'#7fb8e6',red:'#ff2a3a',deep:'#03050a'};
for(const [key,s] of Object.entries(DNA_LOOKS)){
  collections[key]={name:s.name,fileTag:'DNA',label:'DNA REVIVAL',issue:s.issue,eyebrow:s.name.toUpperCase()+' · REVIVAL',title:'Код игрока.',
    hint:s.hint+' Всё остальное — как у Default, в рентгеновском чёрном с красным.',surfaceA:'#0a0e15',surfaceB:'#020305',ink:'#ffffff',muted:'#9fb0c4',band:'#020305',
    plate:'#0b0f17',stats:'#05070b',statInk:'#ffffff',dark:true,accentA:'#cfe8ff',accentB:DNA.red,numInk:'#ffffff08'};
}
// A seeded number from the player's name, so his fingerprint is always the same.
function dnaSeed(){let h=11;for(const ch of state.lastName+state.firstName+state.number)h=(h*31+ch.charCodeAt(0))%1000003;return h;}

function dnaSequence(ctx){
  const cx=650,amp=170,k=Math.PI*2/300,pairs={A:'T',T:'A',G:'C',C:'G'},r=sRand(dnaSeed());
  for(let y=110;y<850;y+=26){
    const a=Math.sin(y*k)*amp,front=Math.cos(y*k)>0,b='ATGC'[Math.floor(r()*4)];
    ctx.strokeStyle=DNA.pale;ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(cx-a,y);ctx.lineTo(cx+a,y);ctx.stroke();
    for(const [x,ch,on] of [[cx+a,b,front],[cx-a,pairs[b],!front]]){
      const hot=on&&r()<.08;ctx.globalAlpha=on?1:.5;ctx.fillStyle=hot?DNA.red:on?DNA.ice:DNA.back;ctx.shadowColor=hot?DNA.red:DNA.glow;ctx.shadowBlur=on?14:0;ctx.font=`900 ${on?30:22}px Termina, "Arial Black", Arial, sans-serif`;ctx.textAlign='center';ctx.fillText(ch,x,y+10);}
    ctx.globalAlpha=1;ctx.shadowBlur=0;}
  ctx.textAlign='left';
}
function dnaRings(ctx){
  const cx=680,cy=385;
  for(const [R,n,amp] of [[310,110,22],[210,76,18]])for(let i=0;i<n;i++){
    const a=i/n*Math.PI*2,o=Math.sin(a*n/5)*amp,front=Math.cos(a*n/5)>0;
    ctx.strokeStyle=DNA.pale;ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(cx+Math.cos(a)*(R-o),cy+Math.sin(a)*(R-o));ctx.lineTo(cx+Math.cos(a)*(R+o),cy+Math.sin(a)*(R+o));ctx.stroke();
    for(const [rr,on] of [[R+o,front],[R-o,!front]]){ctx.fillStyle=on?(R>300&&i%37<3?DNA.red:DNA.ice):DNA.back;ctx.shadowColor=DNA.glow;ctx.shadowBlur=on?10:0;ctx.beginPath();ctx.arc(cx+Math.cos(a)*rr,cy+Math.sin(a)*rr,on?5:3,0,Math.PI*2);ctx.fill();}}
}
function dnaGel(ctx){
  const r=sRand(dnaSeed()),x0=350,lanes=7,w=58,gap=16;
  for(let l=0;l<lanes;l++){const x=x0+l*(w+gap);
    ctx.fillStyle='#0c1118';ctx.strokeStyle='#ffffff14';ctx.beginPath();ctx.roundRect(x,120,w,700,10);ctx.fill();ctx.stroke();
    const ladder=l===0,count=ladder?12:5+Math.floor(r()*6);
    for(let b=0;b<count;b++){const y=ladder?150+b*56:150+r()*640,h=ladder?6:5+r()*9,bright=ladder?.5:.45+r()*.55;
      ctx.save();ctx.globalAlpha=bright;ctx.fillStyle=ladder?DNA.back:l===lanes-2?DNA.red:DNA.ice;ctx.shadowColor=l===lanes-2?DNA.red:DNA.glow;ctx.shadowBlur=16;ctx.beginPath();ctx.roundRect(x+6,y,w-12,h,3);ctx.fill();ctx.restore();}}
  ctx.fillStyle=DNA.back;ctx.font='700 14px "Courier New", monospace';for(let b=0;b<12;b+=3)ctx.fillText(String(1000-b*80),x0-46,156+b*56);
}
// One X chromosome: two crossed capsules with bands.
function dnaChromo(ctx,x,y,len,wid,rot,alpha){
  ctx.save();ctx.translate(x,y);ctx.rotate(rot);ctx.globalAlpha=alpha;
  for(const tilt of [-.32,.32]){ctx.save();ctx.rotate(tilt);
    const g=ctx.createLinearGradient(-wid,0,wid,0);g.addColorStop(0,'#33424f');g.addColorStop(.5,DNA.ice);g.addColorStop(1,'#33424f');ctx.shadowColor=DNA.glow;ctx.shadowBlur=18;ctx.fillStyle=g;
    ctx.beginPath();ctx.roundRect(-wid/2,-len/2,wid,len,wid/2);ctx.fill();
    ctx.shadowBlur=0;ctx.fillStyle='#0b1018';for(let i=-3;i<=3;i++)if(i)ctx.fillRect(-wid/2,i*len/8-3,wid,i%2?6:3);ctx.fillStyle=DNA.red;ctx.fillRect(-wid/2,len/8*2-2,wid,4);ctx.restore();}
  ctx.fillStyle='#0b1018';ctx.beginPath();ctx.ellipse(0,0,wid*.42,wid*.3,0,0,Math.PI*2);ctx.fill();ctx.restore();
}
function dnaChromosomes(ctx){
  dnaChromo(ctx,650,420,520,92,.12,.55);
  const r=sRand(dnaSeed());for(let i=0;i<7;i++)dnaChromo(ctx,360+r()*520,140+r()*640,90+r()*90,20+r()*14,r()*Math.PI,.3+r()*.4);
}
function dnaRibbon(ctx){
  const x0=200,y0=900,x1=980,y1=60,len=Math.hypot(x1-x0,y1-y0),amp=110,k=Math.PI*2*2.6/len;
  ctx.save();ctx.translate(x0,y0);ctx.rotate(Math.atan2(y1-y0,x1-x0));
  for(const side of [1,-1])for(let t=0;t<len;t+=5){const w=Math.abs(Math.cos(t*k))*34+6,y=Math.sin(t*k)*amp*side,front=Math.cos(t*k)*side>0;
    ctx.fillStyle=front?(side>0?DNA.ice:'#9fb9cf'):(side>0?'#2c3a48':'#3e5163');ctx.globalAlpha=front?.95:.6;ctx.fillRect(t,y-w/2,6,w);}
  ctx.globalAlpha=.55;ctx.lineWidth=2;for(let t=0;t<len;t+=24){ctx.strokeStyle=t%216<24?DNA.red:'#9fb9cf';const a=Math.sin(t*k)*amp;ctx.beginPath();ctx.moveTo(t,a);ctx.lineTo(t,-a);ctx.stroke();}
  ctx.restore();
}
// The x-ray mood: cold fog, a faint node network, a red haze low on the left.
function dnaAtmosphere(ctx){
  const r=sRand(17);
  for(let i=0;i<8;i++){const x=r()*900,y=95+r()*770,rad=150+r()*260,g=ctx.createRadialGradient(x,y,0,x,y,rad);g.addColorStop(0,'#2a3c50'+(i%2?'66':'40'));g.addColorStop(1,'#2a3c5000');ctx.fillStyle=g;ctx.fillRect(0,95,900,770);}
  const pts=[];for(let i=0;i<40;i++)pts.push([r()*900,95+r()*770]);ctx.lineWidth=1;
  for(let i=0;i<pts.length;i++)for(let j=i+1;j<pts.length;j++){const d=Math.hypot(pts[i][0]-pts[j][0],pts[i][1]-pts[j][1]);if(d<140){ctx.globalAlpha=.18*(1-d/140);ctx.strokeStyle='#cfe8ff';ctx.beginPath();ctx.moveTo(...pts[i]);ctx.lineTo(...pts[j]);ctx.stroke();}}
  ctx.fillStyle='#cfe8ff';for(const [x,y] of pts){ctx.globalAlpha=.25+r()*.35;ctx.beginPath();ctx.arc(x,y,1+r()*2.2,0,Math.PI*2);ctx.fill();}
  ctx.globalAlpha=1;const red=ctx.createRadialGradient(60,860,0,60,860,360);red.addColorStop(0,'#ff2a3a50');red.addColorStop(1,'#ff2a3a00');ctx.fillStyle=red;ctx.fillRect(0,95,900,770);
}
// The Default motif is swapped for the DNA one on these collections only.
(function(){
  const base=drawCollectionMotif,looks={sequence:dnaSequence,rings:dnaRings,gel:dnaGel,chromosome:dnaChromosomes,ribbon:dnaRibbon};
  drawCollectionMotif=function(ctx,theme){
    const look=DNA_LOOKS[state.collection];if(!look)return base(ctx,theme);
    ctx.save();ctx.beginPath();ctx.rect(0,95,900,770);ctx.clip();
    dnaAtmosphere(ctx);looks[look.motif](ctx);ctx.restore();
  };
})();
