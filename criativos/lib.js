function Confetti(cv,bursts,W,H){
  const ctx=cv.getContext('2d');cv.width=W;cv.height=H;let s=7;const r=()=>(s=s*16807%2147483647)/2147483647;
  const C=['#0090ff','#ffc018','#ff3030','#48c048','#ffffff'];const P=[];
  bursts.forEach(b=>{for(let i=0;i<b.n;i++){const a=(b.dir??-Math.PI/2)+(r()-.5)*(b.spread??2.4);const v=900+r()*1300;
    P.push({t0:b.t+r()*.08,x:b.x,y:b.y,vx:Math.cos(a)*v,vy:Math.sin(a)*v,rot:r()*6,vr:(r()-.5)*14,c:C[i%C.length],w:16+r()*16,h:9+r()*10})}});
  return {draw(t){ctx.clearRect(0,0,W,H);for(const p of P){const d=t-p.t0;if(d<0||d>3.2)continue;
    const drag=Math.exp(-1.6*d);const x=p.x+p.vx*(1-drag)/1.6;const y=p.y+p.vy*(1-drag)/1.6+900*d*d*.5;
    ctx.save();ctx.globalAlpha=d>2.4?Math.max(0,1-(d-2.4)/.8):1;ctx.translate(x,y);ctx.rotate(p.rot+p.vr*d);ctx.fillStyle=p.c;ctx.fillRect(-p.w/2,-p.h/2,p.w,p.h*Math.abs(Math.cos(d*6+p.rot)));ctx.restore();}}};
}
function splitWords(el){if(el.querySelector('.w'))return el.querySelectorAll('.w');el.innerHTML=el.textContent.split(' ').map(w=>`<span class="w" style="display:inline-block">${w}</span>`).join(' ');return el.querySelectorAll('span');}
