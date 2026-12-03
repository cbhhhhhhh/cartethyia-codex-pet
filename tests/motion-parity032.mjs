// Export a compact, renderer-independent trace to compare a native surface at exact input times.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {createRequire} from "node:module";
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),".."),require=createRequire(import.meta.url);
require(path.join(root,"src/web/phrases.js"));require(path.join(root,"src/web/motion.js"));
const titles={
 cartethyia:["拉一段小提琴","写下旅途一笔"],lily:["轻闻指间的百合","给花枝换上清水"],
 phrolova:["用棒尖标出四拍节奏","提弓拉过一段短旋律"],phoebe:["双手摇响一枚金铃","一手按键一手拉开琴箱"],
 denia:["绕着小挂偶回身","将纸飞机举高掷出"],shorekeeper:["让蓝蝶从指尖起飞","轻拨小竖琴的一根弦"],
 sigrika:["给双辫各系一只紫蝴蝶","伸长手臂够高处的路标"]};
const trace={format:1,canvas:[288,312],origin:"top-left",fields:["x","y","clockwiseDegrees","width","height","reveal","textureCel"],roles:{}};
const round=x=>+(x.toFixed(4));
for(const [id,[first,second]] of Object.entries(titles)){
 const dir=path.join(root,["cartethyia","lily"].includes(id)?"art/pets":"characters/packs",id);
 const rig=JSON.parse(fs.readFileSync(path.join(dir,"motion/rig.json"))),actor=new PetMotion.Motion(rig),end=.65+rig.actions[first].seconds;
 const cues=[[0,"@idle",true,null],[.65,first,false,null],[end+.02,"@idle",true,null],[end+.85,first,false,null],[end+2.15,second,false,null],[end+2.33,first,false,null],[end+2.68,"@idle",true,4]];
 if(id==="cartethyia"){
   const tie=end+4.2,kick=tie+rig.actions["蹲下系好鞋带"].seconds*.15;
   cues.push([tie,"蹲下系好鞋带",false,null],[kick,"踢起一支羽毽",false,null],
     [kick+3.8,"@idle",true,null],[kick+5,"蹲下系好鞋带",false,null],[kick+10,"@idle",true,null]);
 }
 const samples=[];
 for(let i=0;i<cues.length;i++){
   const [start,key,loop,gaze]=cues[i];actor.cue(key,loop,start,gaze);
   const finish=i+1===cues.length?start+1.2:cues[i+1][0];
   const local=[0,1/60,.16,.36,.65,(finish-start)*.48,finish-start-1/60].filter(t=>t>=0&&t<finish-start);
   for(const offset of [...new Set(local.map(round))].sort((a,b)=>a-b)){
     const t=round(start+offset),layers={};
     for(const l of actor.layersAt(t)){
       if(l.show<.001)continue;
       layers[l.key]=[l.x,l.y,l.a,l.w,l.h,l.show,l.cel].map(round);
     }
     samples.push({t,layers});
   }
 }
 trace.roles[id]={pack:JSON.parse(fs.readFileSync(path.join(dir,"character.json"))).version,cues:cues.map(c=>[round(c[0]),...c.slice(1)]),samples};
}
const output=path.join(root,"docs/qa/0.3.2/parity.json");
if(process.argv.includes("--write"))fs.writeFileSync(output,JSON.stringify(trace)+"\n");
else assert.deepEqual(JSON.parse(JSON.stringify(trace)),JSON.parse(fs.readFileSync(output)));
console.log(Object.values(trace.roles).reduce((n,i)=>n+i.samples.length,0)+" cross-platform reference samples");
