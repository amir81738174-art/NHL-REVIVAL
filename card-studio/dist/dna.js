'use strict';
/* DNA · REVIVAL: the Default card (header, OVR plate, band with the blue edge, stats, level) in
   deep blue, the player's code drawn behind him instead of the rings. No frames. Five readings of
   DNA: a helix spelled in A-T-G-C, the Default rings as circular DNA, a gel fingerprint unique to
   the player, chromosomes, and a flat twisted ribbon. */
const DNA_LOOKS={
  dna1:{name:'DNA · Sequence',issue:'SEQUENCE',motif:'sequence',hint:'Спираль, где узлы — буквы кода A-T-G-C.'},
  dna2:{name:'DNA · Rings',issue:'RINGS',motif:'rings',hint:'Кольца Default стали кольцевой ДНК из пар оснований.'},
  dna3:{name:'DNA · Fingerprint',issue:'FINGERPRINT',motif:'gel',hint:'Генетический отпечаток: полосы геля, свои у каждого игрока.'},
  dna4:{name:'DNA · Chromosome',issue:'CHROMOSOME',motif:'chromosome',hint:'Хромосомы в полоску, большая — за игроком.'},
  dna5:{name:'DNA · Ribbon',issue:'RIBBON',motif:'ribbon',hint:'Плоская лента двойной спирали через всю карту.'},
};
const DNA={blue:'#2f6bff',ice:'#8fc4ff',pale:'#1d3f86',deep:'#06122b'};
for(const [key,s] of Object.entries(DNA_LOOKS)){
  collections[key]={name:s.name,fileTag:'DNA',label:'DNA REVIVAL',issue:s.issue,eyebrow:s.name.toUpperCase()+' · REVIVAL',title:'Код игрока.',
    hint:s.hint+' Всё остальное — как у Default, в синем.',surfaceA:'#0f2a5e',surfaceB:'#06122b',ink:'#ffffff',muted:'#9fb7e6',band:'#050d22',
    plate:'#0b1f48',stats:'#0a1838',statInk:'#ffffff',dark:true,accentA:DNA.blue,accentB:DNA.ice,numInk:'#ffffff0c'};
}
// A seeded number from the player's name, so his fingerprint is always the same.
function dnaSeed(){let h=11;for(const ch of state.lastName+state.firstName+state.number)h=(h*31+ch.charCodeAt(0))%1000003;return h;}

function dnaSequence(ctx){
  const cx=650,amp=170,k=Math.PI*2/300,pairs={A:'T',T:'A',G:'C',C:'G'},r=sRand(dnaSeed());
  for(let y=110;y<850;y+=26){
    const a=Math.sin(y*k)*amp,front=Math.cos(y*k)>0,b='ATGC'[Math.floor(r()*4)];
    ctx.strokeStyle=DNA.pale;ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(cx-a,y);ctx.lineTo(cx+a,y);ctx.stroke();
    for(const [x,ch,on] of [[cx+a,b,front],[cx-a,pairs[b],!front]]){
      ctx.globalAlpha=on?1:.45;ctx.fillStyle=on?DNA.ice:'#4f78c8';ctx.font=`900 ${on?30:22}px Termina, "Arial Black", Arial, sans-serif`;ctx.textAlign='center';ctx.fillText(ch,x,y+10);}
    ctx.globalAlpha=1;}
  ctx.textAlign='left';
}
function dnaRings(ctx){
  const cx=680,cy=385;
  for(const [R,n,amp] of [[310,110,22],[210,76,18]])for(let i=0;i<n;i++){
    const a=i/n*Math.PI*2,o=Math.sin(a*n/5)*amp,front=Math.cos(a*n/5)>0;
    ctx.strokeStyle=DNA.pale;ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(cx+Math.cos(a)*(R-o),cy+Math.sin(a)*(R-o));ctx.lineTo(cx+Math.cos(a)*(R+o),cy+Math.sin(a)*(R+o));ctx.stroke();
    for(const [rr,on] of [[R+o,front],[R-o,!front]]){ctx.fillStyle=on?DNA.ice:'#3a62b8';ctx.beginPath();ctx.arc(cx+Math.cos(a)*rr,cy+Math.sin(a)*rr,on?5:3,0,Math.PI*2);ctx.fill();}}
}
function dnaGel(ctx){
  const r=sRand(dnaSeed()),x0=350,lanes=7,w=58,gap=16;
  for(let l=0;l<lanes;l++){const x=x0+l*(w+gap);
    ctx.fillStyle='#0b2150';ctx.beginPath();ctx.roundRect(x,120,w,700,10);ctx.fill();
    const ladder=l===0,count=ladder?12:5+Math.floor(r()*6);
    for(let b=0;b<count;b++){const y=ladder?150+b*56:150+r()*640,h=ladder?6:5+r()*9,bright=ladder?.5:.45+r()*.55;
      ctx.save();ctx.globalAlpha=bright;ctx.fillStyle=ladder?'#5f86d6':DNA.ice;ctx.shadowColor=DNA.blue;ctx.shadowBlur=16;ctx.beginPath();ctx.roundRect(x+6,y,w-12,h,3);ctx.fill();ctx.restore();}}
  ctx.fillStyle='#5f86d6';ctx.font='700 14px "Courier New", monospace';for(let b=0;b<12;b+=3)ctx.fillText(String(1000-b*80),x0-46,156+b*56);
}
// One X chromosome: two crossed capsules with bands.
function dnaChromo(ctx,x,y,len,wid,rot,alpha){
  ctx.save();ctx.translate(x,y);ctx.rotate(rot);ctx.globalAlpha=alpha;
  for(const tilt of [-.32,.32]){ctx.save();ctx.rotate(tilt);
    const g=ctx.createLinearGradient(-wid,0,wid,0);g.addColorStop(0,'#1f4fbf');g.addColorStop(.5,DNA.ice);g.addColorStop(1,'#1f4fbf');ctx.fillStyle=g;
    ctx.beginPath();ctx.roundRect(-wid/2,-len/2,wid,len,wid/2);ctx.fill();
    ctx.fillStyle='#0a1d48';for(let i=-3;i<=3;i++)if(i)ctx.fillRect(-wid/2,i*len/8-3,wid,i%2?6:3);ctx.restore();}
  ctx.fillStyle='#0a1d48';ctx.beginPath();ctx.ellipse(0,0,wid*.42,wid*.3,0,0,Math.PI*2);ctx.fill();ctx.restore();
}
function dnaChromosomes(ctx){
  dnaChromo(ctx,650,420,520,92,.12,.55);
  const r=sRand(dnaSeed());for(let i=0;i<7;i++)dnaChromo(ctx,360+r()*520,140+r()*640,90+r()*90,20+r()*14,r()*Math.PI,.3+r()*.4);
}
function dnaRibbon(ctx){
  const x0=200,y0=900,x1=980,y1=60,len=Math.hypot(x1-x0,y1-y0),amp=110,k=Math.PI*2*2.6/len;
  ctx.save();ctx.translate(x0,y0);ctx.rotate(Math.atan2(y1-y0,x1-x0));
  for(const side of [1,-1])for(let t=0;t<len;t+=5){const w=Math.abs(Math.cos(t*k))*34+6,y=Math.sin(t*k)*amp*side,front=Math.cos(t*k)*side>0;
    ctx.fillStyle=front?(side>0?DNA.blue:DNA.ice):(side>0?'#173a8a':'#3d6cc0');ctx.globalAlpha=front?.95:.55;ctx.fillRect(t,y-w/2,6,w);}
  ctx.globalAlpha=.5;ctx.strokeStyle='#8fc4ff';ctx.lineWidth=2;for(let t=0;t<len;t+=24){const a=Math.sin(t*k)*amp;ctx.beginPath();ctx.moveTo(t,a);ctx.lineTo(t,-a);ctx.stroke();}
  ctx.restore();
}
// The Default motif is swapped for the DNA one on these collections only.
(function(){
  const base=drawCollectionMotif,looks={sequence:dnaSequence,rings:dnaRings,gel:dnaGel,chromosome:dnaChromosomes,ribbon:dnaRibbon};
  drawCollectionMotif=function(ctx,theme){
    const look=DNA_LOOKS[state.collection];if(!look)return base(ctx,theme);
    ctx.save();ctx.beginPath();ctx.rect(0,95,900,770);ctx.clip();
    const glow=ctx.createRadialGradient(640,400,40,640,400,520);glow.addColorStop(0,'#2f6bff38');glow.addColorStop(1,'#2f6bff00');ctx.fillStyle=glow;ctx.fillRect(0,95,900,770);
    looks[look.motif](ctx);ctx.restore();
  };
})();
