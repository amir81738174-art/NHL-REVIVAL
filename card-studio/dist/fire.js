'use strict';
/* EXCLUSIVE: fire overlay for any collection, as on the bundle exclusives (Marchand, Mamin).
   Flames rise behind the name band, low on the left and tall on the right; orange frame and pill. */
function fireHeight(x,seed,scale){const r=sRand(seed);const peaks=[];for(let px=-20;px<=920;px+=26+r()*34)peaks.push([px,(28+Math.pow(Math.max(0,px)/900,1.5)*150)*scale*(.55+r()*.6)]);
  return peaks;}
function fireLayer(ctx,base,seed,scale,color){const peaks=fireHeight(0,seed,scale);ctx.fillStyle=color;ctx.beginPath();ctx.moveTo(-20,base);
  peaks.forEach(([x,h],i)=>{const next=peaks[i+1];ctx.lineTo(x,base-h);if(next)ctx.lineTo((x+next[0])/2,base-Math.min(h,next[1])*.45);});
  ctx.lineTo(920,base);ctx.closePath();ctx.fill();}
function drawExclusiveBand(ctx,theme){
  const top=850,base=1065;ctx.save();ctx.beginPath();ctx.rect(0,top,900,base-top);ctx.clip();
  const wash=ctx.createLinearGradient(0,0,900,0);wash.addColorStop(0,'#ff6a1a00');wash.addColorStop(.45,'#ff6a1a33');wash.addColorStop(1,'#ff7a1aaa');ctx.fillStyle=wash;ctx.fillRect(0,top,900,base-top);
  fireLayer(ctx,base,11,1.05,'#7a1608');fireLayer(ctx,base,23,.85,'#d8341a');fireLayer(ctx,base,37,.62,'#ff7a1a');fireLayer(ctx,base,51,.36,'#ffc23a');
  const r=sRand(77);for(let i=0;i<46;i++){const x=430+r()*450,y=top+12+r()*150;ctx.globalAlpha=.45+r()*.5;ctx.fillStyle=r()<.5?'#ffb03a':'#ff7a1a';ctx.beginPath();ctx.arc(x,y,1.5+r()*2.5,0,Math.PI*2);ctx.fill();}
  ctx.restore();
}
function drawExclusiveFrame(ctx,theme){
  ctx.save();roundRect(ctx,636,872,216,48,24,'#ff8c1a');drawText(ctx,'EXCLUSIVE',744,906,23,'#101010',190,'Termina','center');
  const g=ctx.createLinearGradient(0,0,900,1260);g.addColorStop(0,'#ffb03a');g.addColorStop(.5,'#ff7a1a');g.addColorStop(1,'#ff5a1a');ctx.strokeStyle=g;ctx.lineWidth=10;sRound(ctx,5,5,890,1250,24);ctx.stroke();
  ctx.restore();
}
