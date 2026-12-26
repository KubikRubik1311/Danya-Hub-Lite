/* Danya 3D AI Lite — prompt primitives and photo relief reconstruction. */
(function(g){
 'use strict';
 const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
 function create(detail){
  const vertices=[],faces=[];
  function box(c,s){
   const [x,y,z]=c,[a,b,d]=s.map(v=>v/2),base=vertices.length;
   vertices.push([x-a,y-b,z-d],[x+a,y-b,z-d],[x+a,y+b,z-d],[x-a,y+b,z-d],[x-a,y-b,z+d],[x+a,y-b,z+d],[x+a,y+b,z+d],[x-a,y+b,z+d]);
   [[0,1,2,3],[4,7,6,5],[0,4,5,1],[1,5,6,2],[2,6,7,3],[3,7,4,0]].forEach(q=>faces.push(q.map(i=>base+i+1)));
  }
  function sphere(c,s){
   const seg=detail,rings=Math.max(6,Math.floor(detail/2)),base=vertices.length;
   for(let j=0;j<=rings;j++){const p=Math.PI*j/rings;for(let i=0;i<seg;i++){const t=2*Math.PI*i/seg;vertices.push([c[0]+s[0]*Math.sin(p)*Math.cos(t),c[1]+s[1]*Math.cos(p),c[2]+s[2]*Math.sin(p)*Math.sin(t)])}}
   for(let j=0;j<rings;j++)for(let i=0;i<seg;i++){const a=base+j*seg+i+1,b=base+j*seg+(i+1)%seg+1,d=base+(j+1)*seg+i+1,cx=base+(j+1)*seg+(i+1)%seg+1;faces.push([a,d,b],[b,d,cx])}
  }
  function cylinder(c,r,h){
   const seg=detail,base=vertices.length;
   for(const y of [-h/2,h/2])for(let i=0;i<seg;i++){const t=2*Math.PI*i/seg;vertices.push([c[0]+Math.cos(t)*r,c[1]+y,c[2]+Math.sin(t)*r])}
   const bot=vertices.length+1;vertices.push([c[0],c[1]-h/2,c[2]]);const top=vertices.length+1;vertices.push([c[0],c[1]+h/2,c[2]]);
   for(let i=0;i<seg;i++){const n=(i+1)%seg,a=base+i+1,b=base+n+1,d=base+seg+i+1,e=base+seg+n+1;faces.push([a,b,d],[b,e,d],[bot,b,a],[top,d,e])}
  }
  return {vertices,faces,box,sphere,cylinder};
 }
 function prompt(text,detail){
  const t=String(text||'').toLowerCase().trim();if(!t)throw Error('Введите описание модели.');
  const m=create(clamp(Number(detail)||24,8,64)),{box,sphere,cylinder}=m;
  if(/робот|robot|андроид/.test(t)){box([0,0,0],[.85,1,.48]);sphere([0,.82,0],[.38,.38,.38]);box([-.62,.02,0],[.28,.9,.3]);box([.62,.02,0],[.28,.9,.3]);box([-.24,-.82,0],[.28,.72,.34]);box([.24,-.82,0],[.28,.72,.34]);}
  else if(/дом|house|коттедж|здани/.test(t)){box([0,-.25,0],[1.6,1.25,1.35]);box([0,.48,0],[1.85,.12,1.55]);box([0,.84,0],[1.7,.62,1.4]);box([0,-.65,.69],[.35,.65,.08]);box([-.48,-.12,.7],[.32,.32,.08]);box([.48,-.12,.7],[.32,.32,.08]);}
  else if(/дерево|tree|ель/.test(t)){cylinder([0,-.35,0],.16,1.3);sphere([0,.55,0],[.72,.85,.72]);sphere([0,1.05,0],[.52,.62,.52]);}
  else if(/машин|авто|car|автомобил/.test(t)){box([0,-.12,0],[1.8,.48,.82]);box([0,.28,0],[.92,.48,.7]);cylinder([-.58,-.43,0],.23,.16);cylinder([.58,-.43,0],.23,.16);}
  else if(/меч|sword/.test(t)){box([0,.48,0],[.18,1.65,.12]);box([0,-.42,0],[.72,.13,.2]);box([0,-.78,0],[.2,.62,.2]);}
  else if(/стол|table/.test(t)){box([0,.25,0],[1.8,.18,1.2]);for(const x of [-.72,.72])for(const z of [-.43,.43])box([x,-.38,z],[.14,1.05,.14]);}
  else {sphere([0,0,0],[.72,.72,.72]);box([0,-.78,0],[.9,.18,.9]);}
  const baked=g.DanyaBakeEngine.bake(m.vertices,m.faces);
  return baked;
 }
 async function fromImage(file,detail){
  if(!file||!/^image\//.test(file.type))throw Error('Выберите файл изображения.');
  if(file.size>12*1024*1024)throw Error('Изображение больше 12 МБ.');
  const url=URL.createObjectURL(file);
  try{
   const img=await new Promise((resolve,reject)=>{const x=new Image();x.onload=()=>resolve(x);x.onerror=()=>reject(Error('Не удалось открыть изображение.'));x.src=url});
   const n=clamp(Number(detail)||48,16,96),aspect=img.width/Math.max(1,img.height),w=clamp(Math.round(n*aspect),16,128),h=n;
   const c=document.createElement('canvas');c.width=w;c.height=h;const cx=c.getContext('2d',{willReadFrequently:true});cx.drawImage(img,0,0,w,h);
   const data=cx.getImageData(0,0,w,h).data,vertices=[],faces=[];
   for(let y=0;y<h;y++)for(let x=0;x<w;x++){const k=(y*w+x)*4,lum=(data[k]*.2126+data[k+1]*.7152+data[k+2]*.0722)/255;const z=(lum-.5)*.32;vertices.push([(x/(w-1)-.5)*2,(.5-y/(h-1))*2,z])}
   for(let y=0;y<h-1;y++)for(let x=0;x<w-1;x++){const a=y*w+x+1,b=a+1,d=(y+1)*w+x+1,e=d+1;faces.push([a,d,b],[b,d,e])}
   const frontCount=vertices.length;
   for(let y=0;y<h;y++)for(let x=0;x<w;x++){const p=vertices[y*w+x];vertices.push([p[0],p[1],-.28])}
   for(let y=0;y<h-1;y++)for(let x=0;x<w-1;x++){const a=frontCount+y*w+x+1,b=a+1,d=frontCount+(y+1)*w+x+1,e=d+1;faces.push([a,b,d],[b,e,d])}
   for(let x=0;x<w-1;x++){faces.push([x+1,x+2,frontCount+x+2],[x+1,frontCount+x+2,frontCount+x+1]);const a=(h-1)*w+x+1;faces.push([a,frontCount+a,frontCount+a+1],[a,frontCount+a+1,a+1])}
   for(let y=0;y<h-1;y++){const a=y*w+1,b=(y+1)*w+1;faces.push([a,frontCount+a,frontCount+b],[a,frontCount+b,b]);const ar=y*w+w,br=(y+1)*w+w;faces.push([ar,br,frontCount+br],[ar,frontCount+br,frontCount+ar])}
   return g.DanyaBakeEngine.bake(vertices,faces);
  } finally {URL.revokeObjectURL(url)}
 }
 g.Danya3DAI={generateFromPrompt:prompt,fromImage};
})(window);
