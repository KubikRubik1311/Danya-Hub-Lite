/* Danya Bake Engine — mesh cleanup for the Lite 3D lab. */
(function(global){
 'use strict';
 function bake(vertices,faces){
  const beforeV=vertices.length,beforeF=faces.length,map=new Map(),welded=[],remap=[];
  for(const v of vertices){const key=v.map(n=>Math.round(Number(n)*1e6)).join(',');let id=map.get(key);if(id===undefined){id=welded.length;map.set(key,id);welded.push(v.map(Number))}remap.push(id)}
  const polygons=[];
  for(const face of faces){const f=[];for(const old of face){const id=remap[old-1];if(id!==undefined&&(f.length===0||f[f.length-1]!==id+1))f.push(id+1)}if(f.length>2&&f[0]===f[f.length-1])f.pop();if(new Set(f).size>=3)polygons.push(f)}
  const used=new Set(polygons.flat().map(id=>id-1)),verticesOut=[],compact=new Map();
  for(let i=0;i<welded.length;i++)if(used.has(i)){compact.set(i,verticesOut.length+1);verticesOut.push(welded[i])}
  const facesOut=polygons.map(f=>f.map(id=>compact.get(id-1))).filter(f=>f.length>=3&&new Set(f).size>=3);
  const normals=verticesOut.map(()=>[0,0,0]),sub=(a,b)=>a.map((v,i)=>v-b[i]),cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
  for(const f of facesOut){const a=verticesOut[f[0]-1];for(let j=1;j<f.length-1;j++){const n=cross(sub(verticesOut[f[j]-1],a),sub(verticesOut[f[j+1]-1],a));for(const id of [f[0]-1,f[j]-1,f[j+1]-1])for(let k=0;k<3;k++)normals[id][k]+=n[k]}}
  for(const n of normals){const len=Math.hypot(...n)||1;for(let k=0;k<3;k++)n[k]/=len}
  return {vertices:verticesOut,faces:facesOut,normals,stats:{verticesBefore:beforeV,verticesAfter:verticesOut.length,facesBefore:beforeF,facesAfter:facesOut.length}};
 }
 global.DanyaBakeEngine={bake};
})(window);
