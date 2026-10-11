'use strict';
/* BASHKORTOSTAN: flag of the Republic (blue / white / green, golden kurai flower) and a stylised
   silhouette of the Salavat Yulaev monument on the cliff above the Belaya river in Ufa. */
const BS={blue:'#0a63b5',blueD:'#073f78',white:'#ffffff',green:'#009a49',greenD:'#006a33',gold:'#f2c230',goldD:'#a87a0c',bronze:'#0b1f38',navy:'#08264a'};
Object.assign(collections,{
  bs1:{name:'Bashkortostan · Salavat',fileTag:'BashkortostanSalavat',label:'BASHKORTOSTAN',issue:'UFA · S01',eyebrow:'BASHKORTOSTAN · SALAVAT',title:'Земля Салавата.',hint:'Флаг Башкортостана с цветком курая и силуэт памятника Салавату Юлаеву над Белой.',surfaceA:BS.blue,surfaceB:BS.green,ink:'#ffffff',muted:'#a9c8ea',band:'#071a33',plate:'#000',stats:'#0a2142',statInk:'#ffffff',dark:true,accentA:BS.green,accentB:BS.gold,numInk:'#08264a2e'},
});
/* ---------- shapes ---------- */
// Kurai flower from the flag: seven petals fanned upward over two curled leaves.
function bsKurai(ctx,x,y,s,stroke,fill,lw){
  ctx.save();ctx.translate(x,y);ctx.scale(s,s);ctx.lineJoin='round';ctx.lineCap='round';ctx.strokeStyle=stroke;ctx.lineWidth=lw/s;
  for(let i=0;i<7;i++){const a=-Math.PI/2+(i-3)*.36;ctx.save();ctx.rotate(a+Math.PI/2);ctx.beginPath();
    ctx.moveTo(0,-34);ctx.bezierCurveTo(-30,-70,-24,-128,0,-150);ctx.bezierCurveTo(24,-128,30,-70,0,-34);ctx.closePath();
    if(fill){ctx.fillStyle=fill;ctx.fill();}ctx.stroke();ctx.restore();}
  ctx.beginPath();ctx.arc(0,0,30,0,Math.PI*2);if(fill){ctx.fillStyle=fill;ctx.fill();}ctx.stroke();
  ctx.beginPath();ctx.moveTo(0,30);ctx.lineTo(0,120);ctx.stroke();
  for(const k of [-1,1]){ctx.beginPath();ctx.moveTo(0,104);ctx.bezierCurveTo(k*40,96,k*96,70,k*110,30);ctx.bezierCurveTo(k*112,10,k*92,4,k*84,20);ctx.stroke();}
  ctx.restore();}
// Equestrian monument: rearing horse, rider in a pointed cap with a raised whip, stepped pedestal.
function bsMonument(ctx,x,y,s,fill,rim){
  ctx.save();ctx.translate(x,y);ctx.scale(s,s);ctx.lineJoin='round';ctx.lineCap='round';
  const shape=part=>{ctx.beginPath();
    // horse, facing right, on the hind legs
    ctx.moveTo(-34,0);ctx.lineTo(-40,-30);ctx.lineTo(-50,-58);ctx.lineTo(-46,-72);ctx.quadraticCurveTo(-74,-90,-66,-114);ctx.quadraticCurveTo(-64,-134,-48,-140);
    ctx.quadraticCurveTo(-28,-150,-6,-150);ctx.quadraticCurveTo(12,-162,24,-184);ctx.quadraticCurveTo(34,-218,50,-238);ctx.lineTo(48,-256);ctx.lineTo(60,-242);
    ctx.quadraticCurveTo(80,-236,98,-210);ctx.lineTo(94,-200);ctx.lineTo(84,-198);ctx.quadraticCurveTo(70,-200,62,-206);ctx.quadraticCurveTo(58,-184,62,-162);ctx.lineTo(68,-144);
    ctx.lineTo(96,-152);ctx.lineTo(108,-124);ctx.lineTo(98,-118);ctx.lineTo(88,-138);ctx.lineTo(64,-128);
    ctx.lineTo(86,-112);ctx.lineTo(90,-84);ctx.lineTo(80,-82);ctx.lineTo(74,-102);ctx.lineTo(50,-112);
    ctx.quadraticCurveTo(28,-100,8,-104);ctx.lineTo(0,-82);ctx.lineTo(8,-40);ctx.lineTo(16,0);ctx.lineTo(2,0);ctx.lineTo(-6,-38);ctx.lineTo(-16,-70);ctx.lineTo(-26,-62);ctx.lineTo(-22,-30);ctx.lineTo(-20,0);ctx.closePath();
    part();ctx.beginPath();
    // flowing tail and mane
    ctx.moveTo(-62,-122);ctx.bezierCurveTo(-100,-112,-108,-60,-96,-20);ctx.lineTo(-84,-26);ctx.bezierCurveTo(-90,-66,-82,-98,-60,-104);ctx.closePath();
    ctx.moveTo(26,-186);ctx.quadraticCurveTo(14,-214,40,-246);ctx.lineTo(44,-226);ctx.closePath();
    part();ctx.beginPath();
    // rider: cloak, torso, leg, head and cap
    ctx.moveTo(-6,-204);ctx.quadraticCurveTo(-44,-188,-58,-150);ctx.lineTo(-28,-150);ctx.quadraticCurveTo(-20,-176,-2,-188);ctx.closePath();
    ctx.moveTo(-22,-150);ctx.lineTo(6,-152);ctx.lineTo(20,-206);ctx.lineTo(-4,-210);ctx.closePath();
    ctx.moveTo(-14,-150);ctx.lineTo(20,-138);ctx.lineTo(18,-104);ctx.lineTo(8,-104);ctx.lineTo(8,-128);ctx.lineTo(-16,-136);ctx.closePath();
    ctx.moveTo(20,-224);ctx.arc(8,-224,12,0,Math.PI*2);
    ctx.moveTo(-6,-230);ctx.lineTo(10,-256);ctx.lineTo(24,-230);ctx.closePath();
    part();ctx.beginPath();
    // raised right arm, left arm to the reins
    ctx.moveTo(-2,-204);ctx.lineTo(-30,-262);ctx.lineTo(-20,-268);ctx.lineTo(10,-206);ctx.closePath();
    ctx.moveTo(12,-202);ctx.lineTo(46,-178);ctx.lineTo(42,-170);ctx.lineTo(8,-190);ctx.closePath();
    part();ctx.beginPath();
    // stepped pedestal
    ctx.rect(-70,0,160,14);ctx.rect(-60,14,140,74);ctx.rect(-80,88,180,18);part();
  };
  // rim under every part first, then each part filled on its own so overlaps leave no seams
  if(rim){ctx.strokeStyle=rim;ctx.lineWidth=6/s;shape(()=>ctx.stroke());}
  ctx.fillStyle=fill;shape(()=>ctx.fill());
  ctx.strokeStyle=fill;ctx.lineWidth=4/s;ctx.beginPath();ctx.moveTo(-26,-266);ctx.quadraticCurveTo(-56,-300,-30,-326);ctx.stroke();
  ctx.lineWidth=2/s;ctx.beginPath();ctx.moveTo(44,-174);ctx.quadraticCurveTo(70,-182,90,-202);ctx.stroke();
  ctx.restore();}
// Cliff above the river under the monument, falling to the bottom-left corner.
function bsCliff(ctx,fill){ctx.save();ctx.fillStyle=fill;ctx.beginPath();ctx.moveTo(0,800);ctx.lineTo(40,796);ctx.lineTo(240,796);ctx.lineTo(300,814);ctx.lineTo(350,840);ctx.lineTo(380,860);ctx.lineTo(0,860);ctx.closePath();ctx.fill();ctx.restore();}
// Bashkir ornament: a row of rhombs with curled "horn" hooks (kuskar).
function bsOrnament(ctx,y,color){ctx.save();ctx.strokeStyle=color;ctx.lineWidth=3;ctx.lineJoin='round';ctx.lineCap='round';
  for(let x=24;x<900;x+=56){ctx.beginPath();ctx.moveTo(x,y-11);ctx.lineTo(x+11,y);ctx.lineTo(x,y+11);ctx.lineTo(x-11,y);ctx.closePath();ctx.stroke();
    ctx.beginPath();ctx.moveTo(x+11,y);ctx.lineTo(x+22,y);ctx.arc(x+28,y-6,6,Math.PI*.5,Math.PI*1.9,false);ctx.moveTo(x+22,y);ctx.arc(x+28,y+6,6,-Math.PI*.5,-Math.PI*1.9,true);ctx.stroke();}
  ctx.restore();}
/* ---------- card layers ---------- */
function drawBsMotif(ctx,theme){
  const cx=590,cy=470;ctx.save();
  // waving flag: three equal stripes over the art area
  const top=95,bottom=860,h=(bottom-top)/3,wave=x=>Math.sin(x/150)*14;
  [BS.blue,BS.white,BS.green].forEach((c,i)=>{ctx.fillStyle=c;ctx.beginPath();const y0=top+i*h,y1=y0+h;
    ctx.moveTo(0,i?y0+wave(0):0);for(let x=0;x<=900;x+=20)ctx.lineTo(x,i?y0+wave(x):0);for(let x=900;x>=0;x-=20)ctx.lineTo(x,i<2?y1+wave(x):1260);ctx.closePath();ctx.fill();});
  const shade=ctx.createLinearGradient(0,0,900,0);for(let i=0;i<=6;i++)shade.addColorStop(i/6,i%2?'#00000014':'#ffffff10');ctx.fillStyle=shade;ctx.fillRect(0,95,900,765);
  // golden kurai behind the player, as on the flag
  const glow=ctx.createRadialGradient(cx,cy,30,cx,cy,330);glow.addColorStop(0,'#f2c23066');glow.addColorStop(1,'#f2c23000');ctx.fillStyle=glow;ctx.fillRect(0,95,900,765);
  bsKurai(ctx,cx,cy+40,1.85,BS.gold,'#f2c23040',8);
  // river in the green stripe
  ctx.strokeStyle='#ffffff40';ctx.lineWidth=2;for(const y of [796,820,842]){ctx.beginPath();for(let x=380;x<=900;x+=20)ctx.lineTo(x,y+Math.sin((x+y)/60)*4);ctx.stroke();}
  bsCliff(ctx,'#0a2a1c');
  bsMonument(ctx,118,690,1.05,BS.bronze,'#f2c230');
  ctx.fillStyle=BS.gold;ctx.font='700 13px Arial';ctx.textAlign='center';ctx.fillText('САЛАВАТ ЮЛАЕВ',128,748);ctx.textAlign='left';
  ctx.restore();
}
function drawBsHeader(ctx,theme){
  const lg=state.league==='KHL'?'UFA · KHL · S01':'UFA · NHL · S01';
  ctx.fillStyle=BS.navy;ctx.fillRect(0,0,900,95);
  [BS.blue,BS.white,BS.green].forEach((c,i)=>{ctx.fillStyle=c;ctx.fillRect(0,80+i*5,900,5);});
  outlineText(ctx,'BASHKORTOSTAN',40,58,38,'#ffffff',0,0,500);outlineText(ctx,lg,860,55,18,BS.gold,0,0,260,'right');
}
function drawBsPlate(ctx,theme,level){
  const ovr=String(state.baseOvr+level);const x=35,y=112,w=270,h=250;
  ctx.fillStyle='#08264ae6';ctx.fillRect(x,y,w,h);ctx.strokeStyle=BS.gold;ctx.lineWidth=3;ctx.strokeRect(x,y,w,h);ctx.strokeStyle='#ffffff66';ctx.lineWidth=1;ctx.strokeRect(x+8,y+8,w-16,h-16);
  outlineText(ctx,ovr,x+w/2,y+158,148,'#ffffff',0,0,235,'center');
  ctx.fillStyle=BS.gold;ctx.fillRect(x+22,y+186,96,40);outlineText(ctx,'OVR',x+70,y+215,22,BS.navy,0,0,80,'center');
  ctx.fillStyle=BS.green;ctx.fillRect(x+w-118,y+186,96,40);outlineText(ctx,state.position,x+w-70,y+216,24,'#ffffff',0,0,80,'center');
}
function drawBsFront(ctx,theme){}
function drawBsFrame(ctx,theme){
  ctx.save();bsOrnament(ctx,856,BS.gold);
  ctx.strokeStyle=BS.gold;ctx.lineWidth=4;sRound(ctx,6,6,888,1248,22);ctx.stroke();
  ctx.globalAlpha=.8;bsKurai(ctx,830,950,.22,BS.gold,null,3);
  ctx.restore();
}
