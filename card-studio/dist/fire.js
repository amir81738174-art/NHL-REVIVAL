'use strict';
/* EXCLUSIVE: fire overlay for any collection, as on the bundle exclusives (Marchand, Mamin).
   Flames rise behind the name band, low on the left and tall on the right; orange frame and pill.
   «Гиперзаряд»: the same flames in violet and magenta (state.exclusiveStyle = 'hyper'). */
const EXCLUSIVE_STYLES={
  fire:{wash:'#ff7a1a',layers:['#7a1608','#d8341a','#ff7a1a','#ffc23a'],sparks:['#ffb03a','#ff7a1a'],pill:'#ff8c1a',pillInk:'#101010',frame:['#ffb03a','#ff7a1a','#ff5a1a']},
  hyper:{wash:'#c03cff',layers:['#3a0a8c','#8a1cff','#c83cff','#ff6cf2'],sparks:['#ffb3ff','#e04cff'],pill:'#c040ff',pillInk:'#ffffff',frame:['#ff6cf2','#c83cff','#7a1cff']},
};
const exStyle=()=>EXCLUSIVE_STYLES[state.exclusiveStyle]||EXCLUSIVE_STYLES.fire;
function fireHeight(x,seed,scale){const r=sRand(seed);const peaks=[];for(let px=-20;px<=920;px+=26+r()*34)peaks.push([px,(28+Math.pow(Math.max(0,px)/900,1.5)*150)*scale*(.55+r()*.6)]);
  return peaks;}
function fireLayer(ctx,base,seed,scale,color){const peaks=fireHeight(0,seed,scale);ctx.fillStyle=color;ctx.beginPath();ctx.moveTo(-20,base);
  peaks.forEach(([x,h],i)=>{const next=peaks[i+1];ctx.lineTo(x,base-h);if(next)ctx.lineTo((x+next[0])/2,base-Math.min(h,next[1])*.45);});
  ctx.lineTo(920,base);ctx.closePath();ctx.fill();}
function drawExclusiveBand(ctx,theme){
  const st=exStyle(),top=850,base=1065;ctx.save();ctx.beginPath();ctx.rect(0,top,900,base-top);ctx.clip();
  const wash=ctx.createLinearGradient(0,0,900,0);wash.addColorStop(0,st.wash+'00');wash.addColorStop(.45,st.wash+'33');wash.addColorStop(1,st.wash+'aa');ctx.fillStyle=wash;ctx.fillRect(0,top,900,base-top);
  [[11,1.05],[23,.85],[37,.62],[51,.36]].forEach(([seed,scale],i)=>fireLayer(ctx,base,seed,scale,st.layers[i]));
  const r=sRand(77);for(let i=0;i<46;i++){const x=430+r()*450,y=top+12+r()*150;ctx.globalAlpha=.45+r()*.5;ctx.fillStyle=r()<.5?st.sparks[0]:st.sparks[1];ctx.beginPath();ctx.arc(x,y,1.5+r()*2.5,0,Math.PI*2);ctx.fill();}
  ctx.restore();
}
function drawExclusiveFrame(ctx,theme){
  const st=exStyle();ctx.save();roundRect(ctx,636,872,216,48,24,st.pill);drawText(ctx,state.exclusiveLabel||'EXCLUSIVE',744,906,23,st.pillInk,190,'Termina','center');
  const g=ctx.createLinearGradient(0,0,900,1260);g.addColorStop(0,st.frame[0]);g.addColorStop(.5,st.frame[1]);g.addColorStop(1,st.frame[2]);ctx.strokeStyle=g;ctx.lineWidth=10;sRound(ctx,5,5,890,1250,24);ctx.stroke();
  ctx.restore();
}
