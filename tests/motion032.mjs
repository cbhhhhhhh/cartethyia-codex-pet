import fs from "node:fs";
import path from "node:path";
import assert from "node:assert/strict";
import {createRequire} from "node:module";
import {fileURLToPath} from "node:url";
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),".."),require=createRequire(import.meta.url);
const paintedArm=require("./motion-arm-probe.cjs");
require(path.join(root,"src/web/phrases.js"));require(path.join(root,"src/web/motion.js"));
const {Motion,pose,geometry,delta}=globalThis.PetMotion,roles=["cartethyia","lily","phrolova","phoebe","denia","shorekeeper","sigrika"];
const report={canvas:[288,312],hz:60,roles:{},adjacentOrders:0,sequences:0};
function compare(a,b,label){
 const jdiff=Math.max(...a.j.map((v,i)=>Math.abs([2,3,6,9,10,11,12,13,14,15,16,17,18].includes(i)?delta(v,b.j[i]):v-b.j[i])));
 assert.ok(jdiff<.00001,label+" joint seam "+jdiff);
 const k=x=>x.k+"."+x.id,vis=x=>x.objects.filter(o=>o.show>1e-5);
 assert.deepEqual(vis(a).map(k).sort(),vis(b).map(k).sort(),label+" visible props");
 for(const o of vis(a)){
   const n=vis(b).find(n=>k(n)===k(o));assert.ok(n,label+" lost "+k(o));
   assert.ok(Math.max(Math.abs(o.x-n.x),Math.abs(o.y-n.y),Math.abs(delta(o.a,n.a)),Math.abs(o.show-n.show))<.0001,label+" detached "+k(o));
 }
}
for(const [ri,id] of roles.entries()){
 const dir=path.join(root,ri<2?"art/pets":"characters/packs",id);
 const r=JSON.parse(fs.readFileSync(path.join(dir,"motion/rig.json")));
 const clips=Object.keys(JSON.parse(fs.readFileSync(path.join(dir,"pet-plus.json"))).clips);
 const keys=Object.keys(r.actions);assert.equal(clips.length,ri<2?109:96);
 assert.ok(clips.every(k=>r.actions[k]));assert.equal(keys.length,clips.length+9+39);
 const scene=new Motion(r);let minHead=999,minWrist=999,maxHeadStep=0,maxFingerStep=0,frames=0;
 const perAction=[];let maxLayerAngle=0,maxLayerTravel=0,maxBridgeTravel=0,maxBridgeAngle=0;
 function travel(before,after){
   let d=0,turn=0;
   for(const a of after){
     const b=before.find(l=>l.key===a.key);
     if(!b||Math.min(a.show,b.show)<.2)continue;
     d=Math.max(d,Math.hypot(a.x-b.x,a.y-b.y));turn=Math.max(turn,Math.abs(delta(a.a,b.a)));
   }
   return [d,turn];
 }
 function scanBridge(s,t,duration){
   let prev=s.layersAt(t);
   for(let i=1;i<=Math.ceil(duration*60);i++){
     const layer=s.layersAt(t+Math.min(duration,i/60)),[p,a]=travel(prev,layer);
     assert.ok(p<14 && a<17,"abrupt prop handoff "+s.state.key+" "+[p,a]);
     maxBridgeTravel=Math.max(maxBridgeTravel,p);maxBridgeAngle=Math.max(maxBridgeAngle,a);
     prev=layer;
   }
 }
 for(const [ix,k] of keys.entries()){
   const a=r.actions[k],N=Math.ceil(a.seconds*60);
   const start=pose(r,k,0),end=pose(r,k,a.seconds);
   if(!k.startsWith("@")){compare(start,end,k);assert.ok(start.objects.every(o=>o.show===0));}
   let hmin=999,hmax=-999,vmin=999,vmax=-999,prev=null,active=0,held=0,worst=0,headstep=0,fingerstep=0;
   for(let f=0;f<=N;f++){
     const t=a.seconds*f/N,p=pose(r,k,t),parts=geometry(r,p);
     assert.ok(Array.from(p.j).every(Number.isFinite),k+" nonfinite");
     for(const b of parts){
       assert.ok([b.x,b.y,b.a,b.w,b.h,b.show].every(Number.isFinite)&&b.w>0&&b.h>0,b.key);
       if(r.parts[b.key]){
         if(r.legs && b.key.startsWith("thigh"))assert.ok(b.show>0 && b.show<=1);
         else assert.equal(b.show,1);
         assert.equal(b.w,r.parts[b.key].size[0]);assert.equal(b.h,r.parts[b.key].size[1]);
       }
     }
     if(a.gesture==="violin" && t/a.seconds>=1.22/7.05 && t/a.seconds<=5.85/7.05){
       for(const side of [0,1]){
         const n=9+3*side,j=p.j;let x=side?r.span:-r.span,y=9;
         for(const [angle,len] of [[j[n],r.upper],[j[n+1],r.lower],[j[n+2],8]]){
           const rad=angle*Math.PI/180;x-=Math.sin(rad)*len;y+=Math.cos(rad)*len;
         }
         const v=p.objects[side?0:1],rad=v.a*Math.PI/180,d=side?10:-30;
         const px=v.x+d*Math.cos(rad)-(side?2*Math.sin(rad):0),py=v.y+d*Math.sin(rad)+(side?2*Math.cos(rad):0);
         assert.ok(Math.hypot(x-px,y-py)<1.3,k+" hand lost the bow/instrument "+[side,t,Math.hypot(x-px,y-py)]);
       }
     }
     const H=parts.find(x=>x.key==="head"),arm=parts.find(x=>x.key==="arm0");
     const W=paintedArm(r,arm).grasp;
     if(f>.19*N&&f<.82*N){
       hmin=Math.min(hmin,p.j[3]);hmax=Math.max(hmax,p.j[3]);vmin=Math.min(vmin,W.y);vmax=Math.max(vmax,W.y);
       if(prev){const v=Math.hypot(W.x-prev.wx,W.y-prev.wy)+Math.abs(delta(H.a,prev.ha));
         held=v<.00001?held+1:0;worst=Math.max(worst,held);active++;}
     }
     if(prev){headstep=Math.max(headstep,Math.abs(delta(H.a,prev.ha)));fingerstep=Math.max(fingerstep,Math.hypot(W.x-prev.wx,W.y-prev.wy));}
     if(prev){
       const [d,a]=travel(prev.parts,parts);maxLayerTravel=Math.max(maxLayerTravel,d);maxLayerAngle=Math.max(maxLayerAngle,a);
       assert.ok(d<8.5 && a<15,k+" abrupt artwork: "+[d,a]);
     }
     prev={wx:W.x,wy:W.y,ha:H.a,parts};
   }
   minHead=Math.min(minHead,hmax-hmin);minWrist=Math.min(minWrist,vmax-vmin);maxHeadStep=Math.max(maxHeadStep,headstep);maxFingerStep=Math.max(maxFingerStep,fingerstep);
   assert.ok(hmax-hmin>2.2,k+" head is immobile: "+(hmax-hmin));assert.ok(worst<9,k+" frozen");
   frames+=N+1;perAction.push({title:k,seconds:a.seconds,headDegrees:+(hmax-hmin).toFixed(2),maxHeadStep:+headstep.toFixed(2),maxHandStep:+fingerstep.toFixed(2)});
   if(k.startsWith("@"))continue;
   for(const frac of [.15,.5,.82]){
      scene.cue("@idle",true,0);scene.cue(k,false,1);const now=1+a.seconds*frac,old=scene.poseAt(now),oldV=scene.poseAt(now-1/480);
      const next=clips[(ix+31)%clips.length];scene.cue(next,false,now);compare(old,scene.poseAt(now),id+"/"+k+"→"+next);
      const later=scene.poseAt(now+1/480);let headV0=(old.j[3]-oldV.j[3])*480,headV1=(later.j[3]-old.j[3])*480;
      assert.ok(Math.abs(headV0-headV1)<10,"Head velocity broke on "+k);
      scanBridge(scene,now,.17);
      const rapid=now+.17,visible=scene.poseAt(rapid);scene.cue(clips[(ix+47)%clips.length],false,rapid);
      compare(visible,scene.poseAt(rapid),"successive orders "+k);
      scanBridge(scene,rapid,.18);
      const stop=rapid+.18,recover=scene.poseAt(stop);scene.cue("@idle",true,stop);compare(recover,scene.poseAt(stop),"return "+k);
      assert.ok(scene.poseAt(stop+.8).objects.every(o=>o.show<=.00001));
      scanBridge(scene,stop,.8);
      report.adjacentOrders+=3;report.sequences++;
   }
 }
 report.roles[id]={actions:clips.length,base:9,system:39,samples:frames,minimumHeadTravelDeg:+minHead.toFixed(2),minHandYRange:+minWrist.toFixed(2),
                   maximumLayerPixels:+maxLayerTravel.toFixed(2),maximumLayerDegrees:+maxLayerAngle.toFixed(2),maximumInterruptedLayerPixels:+maxBridgeTravel.toFixed(2),maximumInterruptedLayerDegrees:+maxBridgeAngle.toFixed(2),maximumSingleTickHeadDegrees:+maxHeadStep.toFixed(2),maximumSingleTickHandPixels:+maxFingerStep.toFixed(2),perAction};
}
if(process.argv[2])fs.writeFileSync(process.argv[2],JSON.stringify(report,null,2)+"\n");
console.log(JSON.stringify({roles:Object.fromEntries(Object.entries(report.roles).map(([k,{perAction,...v}])=>[k,v])),adjacentOrders:report.adjacentOrders,sequences:report.sequences}));
