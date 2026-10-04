// Extra Hockey Card Studio themes. Evaluated inside the studio renderer (vm context with
// `collections`, `state`, `drawCollectionMotif`, `drawText`). Also pasted into the studio app.
collections.firstice = {name:'First Ice',fileTag:'FirstIce',label:'FIRST ICE',issue:'SEASON 01',
  eyebrow:'FIRST ICE · SEASON 01',surfaceA:'#ffffff',surfaceB:'#ffffff',ink:'#0b0b0c',muted:'#2b2b33',
  band:'#0b0b0c',plate:'rgba(255,255,255,0.72)',stats:'#0b0b0c',statInk:'#ffffff',dark:false,
  accentA:'#ff3d7f',accentB:'#3d8bff'};
collections.nhlmake = {name:'NHL Make',fileTag:'NHLMake',label:'NHL MAKE',issue:'MADE BY FUCKPHYSICS',
  eyebrow:'NHL MAKE · MADE BY FUCKPHYSICS',surfaceA:'#fbfaf5',surfaceB:'#f1efe6',ink:'#111114',muted:'#4a4a55',
  band:'#111114',plate:'rgba(255,255,255,0.85)',stats:'#fbfaf5',statInk:'#111114',dark:false,
  accentA:'#ff2d87',accentB:'#20c4ff'};
collections.caphit = {name:'Cap Hit',fileTag:'CapHit',label:'CAP HIT',issue:'TOP SALARY',
  eyebrow:'CAP HIT · TOP SALARY',surfaceA:'#0f4a33',surfaceB:'#05160f',ink:'#f6ffe9',muted:'#9fd4b2',
  band:'#05160f',plate:'rgba(5,22,15,0.72)',stats:'#05160f',statInk:'#f6ffe9',dark:true,
  accentA:'#f3c95d',accentB:'#3fd17f'};

(function(){
  const base = drawCollectionMotif;
  function rng(seed){let s=seed%2147483647;if(s<=0)s+=2147483646;return()=>(s=s*16807%2147483647)/2147483647;}
  function seedOf(){let h=7;for(const ch of (state.lastName+state.firstName))h=(h*31+ch.charCodeAt(0))%100000;return h;}
  drawCollectionMotif = function(c, theme){
    if(state.collection==='firstice'){
      c.save();
      const g=c.createLinearGradient(0,0,900,1060);
      [['#ff3d7f',0],['#ff8a3d',.17],['#ffd23d',.33],['#3dde8c',.5],['#3dd0ff',.67],['#5b6bff',.83],['#b64dff',1]].forEach(([col,at])=>g.addColorStop(at,col));
      c.fillStyle=g;c.fillRect(0,0,900,1260);
      const glow=c.createRadialGradient(560,420,40,560,420,520);glow.addColorStop(0,'rgba(255,255,255,0.55)');glow.addColorStop(1,'rgba(255,255,255,0)');
      c.fillStyle=glow;c.fillRect(0,0,900,1260);
      c.globalAlpha=.18;c.fillStyle='#ffffff';
      for(let i=-2;i<9;i++){c.beginPath();c.moveTo(i*140,0);c.lineTo(i*140+70,0);c.lineTo(i*140-330,1060);c.lineTo(i*140-400,1060);c.closePath();c.fill();}
      c.globalAlpha=.55;c.strokeStyle='#ffffff';c.lineWidth=3;
      c.beginPath();c.arc(660,400,300,0,Math.PI*2);c.stroke();c.beginPath();c.arc(660,400,200,0,Math.PI*2);c.stroke();
      c.restore();return;
    }
    if(state.collection==='nhlmake'){
      c.save();
      // squared notebook paper
      c.strokeStyle='rgba(32,120,220,0.16)';c.lineWidth=2;
      for(let x=0;x<=900;x+=36){c.beginPath();c.moveTo(x,0);c.lineTo(x,1060);c.stroke();}
      for(let y=0;y<=1060;y+=36){c.beginPath();c.moveTo(0,y);c.lineTo(900,y);c.stroke();}
      const r=rng(seedOf());
      // marker strokes
      [['rgba(255,45,135,0.55)',46],['rgba(32,196,255,0.55)',40],['rgba(255,214,0,0.6)',52]].forEach(([col,w],k)=>{
        c.strokeStyle=col;c.lineWidth=w;c.lineCap='round';c.beginPath();
        const y0=180+k*230+r()*60;c.moveTo(330+r()*60,y0);
        for(let i=1;i<=4;i++)c.lineTo(330+i*140+r()*30,y0+(i%2?-70:60)+r()*30);
        c.stroke();
      });
      // doodles: stars and an arrow
      c.strokeStyle='#111114';c.lineWidth=5;c.lineJoin='round';
      for(let k=0;k<3;k++){const cx=420+r()*420,cy=140+r()*620,R=22+r()*14;c.beginPath();
        for(let i=0;i<10;i++){const a=-Math.PI/2+i*Math.PI/5,rr=i%2?R*0.45:R;const x=cx+rr*Math.cos(a),y=cy+rr*Math.sin(a);i?c.lineTo(x,y):c.moveTo(x,y);}c.closePath();c.stroke();}
      c.beginPath();c.moveTo(760,820);c.quadraticCurveTo(840,700,780,600);c.stroke();
      c.beginPath();c.moveTo(760,612);c.lineTo(780,600);c.lineTo(790,624);c.stroke();
      // stamp
      c.translate(700,980);c.rotate(-0.12);c.strokeStyle='#ff2d87';c.lineWidth=5;
      c.strokeRect(-190,-38,380,76);drawText(c,'MADE BY FUCKPHYSICS',0,12,24,'#ff2d87',350,'Termina','center');
      c.restore();return;
    }
    if(state.collection==='caphit'){
      c.save();
      const r=rng(seedOf()+11);
      const sym=state.league==='KHL'?'₽':'$';
      // falling money: banknotes with motion streaks and gold coins
      for(let i=0;i<26;i++){
        const x=r()*960-30,y=r()*1060-60,a=(r()-0.5)*1.4,w=150+r()*60,h=w*0.46,depth=0.35+r()*0.65;
        c.save();c.globalAlpha=0.18*depth;c.strokeStyle='#9fffc4';c.lineWidth=2;
        c.beginPath();c.moveTo(x,y-40);c.lineTo(x,y-40-120*depth);c.stroke();c.restore();
        c.save();c.translate(x,y);c.rotate(a);c.globalAlpha=0.35+0.55*depth;
        c.fillStyle=i%3?'#2f9a5f':'#3fbf74';c.beginPath();c.roundRect(-w/2,-h/2,w,h,8);c.fill();
        c.strokeStyle='rgba(220,255,230,0.7)';c.lineWidth=3;c.beginPath();c.roundRect(-w/2+8,-h/2+8,w-16,h-16,6);c.stroke();
        c.fillStyle='rgba(230,255,236,0.85)';c.beginPath();c.arc(0,0,h*0.32,0,Math.PI*2);c.fill();
        c.fillStyle='#1d6b41';c.font=`900 ${Math.round(h*0.42)}px Arial`;c.textAlign='center';c.textBaseline='middle';c.fillText(sym,0,2);
        c.restore();
      }
      for(let i=0;i<10;i++){
        const x=r()*900,y=r()*1000,R=16+r()*16;
        c.save();c.globalAlpha=0.9;const g=c.createRadialGradient(x-R/3,y-R/3,2,x,y,R);g.addColorStop(0,'#fff3b0');g.addColorStop(1,'#c8941e');
        c.fillStyle=g;c.beginPath();c.arc(x,y,R,0,Math.PI*2);c.fill();c.strokeStyle='#8a6410';c.lineWidth=2;c.stroke();c.restore();
      }
      const shade=c.createLinearGradient(0,0,0,1060);shade.addColorStop(0,'rgba(5,22,15,0.15)');shade.addColorStop(1,'rgba(5,22,15,0.55)');
      c.fillStyle=shade;c.fillRect(0,0,900,1060);
      c.restore();return;
    }
    return base(c, theme);
  };
})();
this.drawCard = drawCard;
