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
  if(!file||!/^image\\//.test(file.type))throw Error('Выберите файл изображения.');
  if(file.size>12*1024*1024)throw Error('Изображение больше 12 МБ.');
  const url=URL.createObjectURL(file);
  try{
   const img=await new Promise((resolve,reject)=>{const x=new Image();x.onload=()=>resolve(x);x.onerror=()=>reject(Error('Не удалось открыть изображение.'));x.src=url});
   const n=clamp(Number(detail)||48,24,96),aspect=img.width/Math.max(1,img.height),w=clamp(Math.round(n*aspect),24,160),h=n;
   const c=document.createElement('canvas');c.width=w;c.height=h;const cx=c.getContext('2d',{willReadFrequently:true});cx.clearRect(0,0,w,h);cx.drawImage(img,0,0,w,h);
   const data=cx.getImageData(0,0,w,h).data,vertices=[],faces=[],mask=new Uint8Array(w*h),depth=new Float32Array(w*h);
   let br=0,bg=0,bb=0,bcount=0;
   for(let x=0;x<w;x++)for(const y of [0,h-1]){const k=(y*w+x)*4;br+=data[k];bg+=data[k+1];bb+=data[k+2];bcount++}
   for(let y=0;y<h;y++)for(const x of [0,w-1]){const k=(y*w+x)*4;br+=data[k];bg+=data[k+1];bb+=data[k+2];bcount++}
   br/=bcount;bg/=bcount;bb/=bcount;
   for(let y=0;y<h;y++)for(let x=0;x<w;x++){
    const i=y*w+x,k=i*4,r=data[k],g0=data[k+1],b=data[k+2],a=data[k+3];
    const dist=Math.hypot(r-br,g0-bg,b-bb)/441.67;
    mask[i]=(a>12&&dist>.105)?1:0;
    const lum=(r*.2126+g0*.7152+b*.0722)/255;
    const left=data[(y*w+Math.max(0,x-1))*4],right=data[(y*w+Math.min(w-1,x+1))*4];
    const up=data[(Math.max(0,y-1)*w+x)*4],down=data[(Math.min(h-1,y+1)*w+x)*4];
    const edge=(Math.abs(right-left)+Math.abs(down-up))/510;
    depth[i]=clamp((lum-.5)*.62+edge*.12,-.38,.38);
   }
   let foreground=0;for(const v of mask)foreground+=v;
   if(foreground<w*h*.025)mask.fill(1);
   const smoothed=depth.slice();
   for(let y=1;y<h-1;y++)for(let x=1;x<w-1;x++){const i=y*w+x;depth[i]=(smoothed[i]*4+smoothed[i-1]+smoothed[i+1]+smoothed[i-w]+smoothed[i+w])/8}
   const frontCount=w*h;
   for(let y=0;y<h;y++)for(let x=0;x<w;x++){
    const i=y*w+x;vertices.push([(x/(w-1)-.5)*2,(.5-y/(h-1))*2,depth[i]*.32]);
   }
   for(let y=0;y<h;y++)for(let x=0;x<w;x++)vertices.push([(x/(w-1)-.5)*2,(.5-y/(h-1))*2,-.24]);
   const back=frontCount;
   for(let y=0;y<h-1;y++)for(let x=0;x<w-1;x++){
    const a=y*w+x,b=a+1,d=(y+1)*w+x,e=d+1;
    if(mask[a]&&mask[b]&&mask[d]&&mask[e]){
     faces.push([a+1,d+1,b+1],[b+1,d+1,e+1]);
     faces.push([back+a+1,back+b+1,back+d+1],[back+b+1,back+e+1,back+d+1]);
    }
   }
   const addWall=(a,b)=>{faces.push([a+1,back+a+1,b+1],[b+1,back+a+1,back+b+1])};
   for(let y=0;y<h;y++)for(let x=0;x<w;x++){
    const i=y*w+x;if(!mask[i])continue;
    if(x===0||!mask[i-1])addWall(i,(y+1<h)?i+w:i);
    if(x===w-1||!mask[i+1])addWall((y+1<h)?i+w:i,i);
    if(y===0||!mask[i-w])addWall(i,(x+1<w)?i+1:i);
    if(y===h-1||!mask[i+w])addWall((x+1<w)?i+1:i,i);
   }
   const baked=g.DanyaBakeEngine.bake(vertices,faces);
   baked.colors=baked.vertices.map(v=>{
    const x=clamp(Math.round((v[0]/2+.5)*(w-1)),0,w-1),y=clamp(Math.round((.5-v[1]/2)*(h-1)),0,h-1),k=(y*w+x)*4;
    return [data[k]/255,data[k+1]/255,data[k+2]/255,1];
   });
   baked.imageDimensions={width:img.width,height:img.height};
   return baked;
  } finally {URL.revokeObjectURL(url)}
 }
 g.Danya3DAI={generateFromPrompt:prompt,fromImage};
})(window);
